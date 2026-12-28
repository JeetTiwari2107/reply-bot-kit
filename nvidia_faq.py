"""Transport for NVIDIA's hosted Nemotron chat endpoint."""

from http.client import HTTPException, HTTPSConnection
import json
from socket import gaierror
from ssl import SSLError
from time import monotonic, sleep
from uuid import UUID

from flash_faq import DEFAULT_REQUEST_BUDGET, FlashFAQ, RESPONSE_LIMIT, TIMEOUT, choice_prompt

HOST = "integrate.api.nvidia.com"
ENDPOINT = "/v1/chat/completions"
MODEL = "nvidia/nemotron-3.5-bolt-e4b"
MODELS = {"bolt": MODEL, "bolt-gateway": "stg/" + MODEL,
          "lightning": "nvidia/nemotron-3.5-lightning-30b-a3b"}
PROBE_TIMEOUT = 60
MAX_POLLS = 8
POLL_INTERVAL = 1


class NvidiaProbeError(Exception):
    """Contains a fixed diagnostic and never any provider response or credential."""


def read_response(response, deadline):
    content_type = response.getheader("Content-Type", "")
    if isinstance(content_type, str) and content_type.lower().startswith("text/event-stream"):
        return read_stream(response, deadline)
    raw = response.read(RESPONSE_LIMIT + 1)
    if monotonic() >= deadline:
        raise TimeoutError
    return json.loads(raw) if len(raw) <= RESPONSE_LIMIT else None


def poll_pending(headers, request_id, deadline):
    """Continue a submitted request using only the fixed NVIDIA status endpoint."""
    try:
        identifier = str(UUID(request_id))
    except (ValueError, TypeError, AttributeError):
        raise NvidiaProbeError("NVIDIA returned HTTP 202 without a valid polling ID.") from None

    for _ in range(MAX_POLLS):
        remaining = deadline - monotonic()
        if remaining <= POLL_INTERVAL:
            break
        sleep(POLL_INTERVAL)
        remaining = deadline - monotonic()
        if remaining <= 0:
            break
        connection = HTTPSConnection(HOST, timeout=min(remaining, 10))
        try:
            connection.request("GET", "/v1/status/" + identifier, headers=headers)
            response = connection.getresponse()
            if response.status == 200:
                return read_response(response, deadline)
            if response.status != 202:
                raise NvidiaProbeError(f"NVIDIA returned HTTP {response.status} while checking the queued request.")
        finally:
            connection.close()
    raise NvidiaProbeError("NVIDIA returned HTTP 202 and stayed queued within the probe limits.")


def rejected_option(response):
    """Map validation details to fixed labels without exposing provider text."""
    try:
        body = json.loads(response.read(4096))
    except (ValueError, UnicodeError, RecursionError, OSError, HTTPException):
        return None
    if not isinstance(body, dict):
        return None
    error = body.get("error")
    if not isinstance(error, dict):
        error = body
    parameter = error.get("param")
    if parameter in ("model", "messages", "max_tokens", "temperature", "stream",
                     "stream_options", "chat_template_kwargs"):
        return parameter
    return None


def nvidia_request(api_key, *, timeout=TIMEOUT, diagnose=False):
    def request(payload):
        deadline = monotonic() + timeout
        connection = HTTPSConnection(HOST, timeout=timeout)
        phase = "connecting to the API"
        try:
            if diagnose:
                connection.connect()
            phase = "sending the request"
            headers = {"Authorization": f"Bearer {api_key}",
                       "Accept": "text/event-stream" if payload["stream"] else "application/json"}
            submit_headers = {**headers, "Content-Type": "application/json"}
            connection.request(
                "POST", ENDPOINT, body=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                headers=submit_headers,
            )
            phase = "waiting for a response"
            response = connection.getresponse()
            if response.status == 202 and diagnose:
                request_id = response.getheader("NVCF-REQID")
                connection.close()
                phase = "checking the queued request (HTTP 202)"
                return poll_pending(headers, request_id, deadline)
            if response.status != 200:
                if diagnose:
                    meanings = {
                        400: "the model rejected the request options",
                        401: "the key was not accepted",
                        403: "this key or account lacks access to the model",
                        404: "the model endpoint was not found or is unavailable to this account",
                        422: "the model could not validate the request",
                        429: "the account or endpoint is rate limited",
                    }
                    cause = meanings.get(response.status, "the endpoint returned an error")
                    option = rejected_option(response) if response.status in (400, 422) else None
                    hint = f" Rejected field: {option}." if option else ""
                    raise NvidiaProbeError(f"NVIDIA returned HTTP {response.status}: {cause}.{hint}")
                return None
            phase = "reading the response"
            return read_response(response, deadline)
        except TimeoutError:
            if diagnose:
                raise NvidiaProbeError(f"NVIDIA timed out while {phase}.") from None
            raise
        finally:
            connection.close()

    return request


def make_payload(prompt, max_output_tokens, *, model=MODEL, stream=False):
    return {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_output_tokens,
        "temperature": 0.2,
        "stream": stream,
        "chat_template_kwargs": {"enable_thinking": False},
    }


def read_stream(response, deadline):
    """Collect only final content from NVIDIA's bounded SSE response."""
    remaining = RESPONSE_LIMIT
    parts = []
    finish = None
    while remaining > 0:
        if monotonic() >= deadline:
            raise TimeoutError
        line = response.readline(remaining + 1)
        if monotonic() >= deadline:
            raise TimeoutError
        if not line or len(line) > remaining:
            return None
        remaining -= len(line)
        if not line.startswith(b"data:"):
            continue
        data = line[5:].strip()
        if data == b"[DONE]":
            return {"choices": [{"finish_reason": finish, "message": {"content": "".join(parts)}}]}
        event = json.loads(data)
        choices = event.get("choices", [])
        if not choices:
            continue
        choice = choices[0]
        delta = choice.get("delta", {})
        if delta.get("tool_calls"):
            return None
        content = delta.get("content")
        if isinstance(content, str):
            parts.append(content)
        finish = choice.get("finish_reason") or finish
    return None


def parse_output(result):
    if not result or not result.get("choices"):
        return None
    choice = result["choices"][0]
    if choice.get("finish_reason") != "stop":
        return None
    message = choice.get("message", {})
    content = message.get("content")
    return content.strip() if isinstance(content, str) and not message.get("tool_calls") else None


def verify_nvidia(api_key, entry, *, model=MODEL):
    """Make one fictional request with a longer timeout and safe diagnostics."""
    request = nvidia_request(api_key, timeout=PROBE_TIMEOUT, diagnose=True)
    try:
        result = request(make_payload(choice_prompt(entry), 128, model=model, stream=True))
    except TimeoutError:
        raise NvidiaProbeError(f"NVIDIA timed out during the {PROBE_TIMEOUT}-second startup check.") from None
    except gaierror:
        raise NvidiaProbeError("Could not resolve NVIDIA's API host.") from None
    except SSLError:
        raise NvidiaProbeError("Could not establish a secure connection to NVIDIA.") from None
    except (OSError, HTTPException):
        raise NvidiaProbeError("Could not complete the network request to NVIDIA.") from None
    except (ValueError, TypeError, AttributeError, KeyError, IndexError, RecursionError):
        raise NvidiaProbeError("NVIDIA returned an unreadable model response (HTTP 200).") from None
    if isinstance(result, dict) and isinstance(result.get("choices"), list) and result["choices"]:
        first = result["choices"][0]
        if isinstance(first, dict) and first.get("finish_reason") == "length":
            raise NvidiaProbeError("NVIDIA accepted the request but reached the output limit (HTTP 200).")
        try:
            choice = parse_output(result)
        except (AttributeError, TypeError):
            choice = None
        if choice in ("0", "1"):
            return int(choice)
    raise NvidiaProbeError("NVIDIA accepted the request but returned no approved FAQ choice (HTTP 200).")


def nemotron_faq(api_key, request_budget=DEFAULT_REQUEST_BUDGET, *, model=MODEL):
    return FlashFAQ(nvidia_request(api_key), request_budget,
                    make_payload=lambda prompt, tokens: make_payload(prompt, tokens, model=model, stream=True),
                    parse_output=parse_output)
