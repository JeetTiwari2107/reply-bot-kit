"""Budgeted model calls for choosing or translating approved FAQ answers."""

from http.client import HTTPException, HTTPSConnection
import json
import re
from threading import Lock
from time import monotonic
from unicodedata import digit

MODEL = "gemini-3.5-flash-lite"
HOST = "generativelanguage.googleapis.com"
TIMEOUT = 2
RESPONSE_LIMIT = 64 * 1024
COOLDOWN = 30
DEFAULT_REQUEST_BUDGET = 60
MAX_PROMPT_BYTES = 2400


def google_request(api_key):
    def request(payload):
        # A fixed HTTPS destination keeps credentials out of URLs and redirects.
        connection = HTTPSConnection(HOST, timeout=TIMEOUT)
        try:
            connection.request(
                "POST", f"/v1beta/models/{MODEL}:generateContent",
                body=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
            )
            response = connection.getresponse()
            if response.status != 200:
                return None
            raw = response.read(RESPONSE_LIMIT + 1)
            return json.loads(raw) if len(raw) <= RESPONSE_LIMIT else None
        finally:
            connection.close()

    return request


class FlashFAQ:
    def __init__(self, request, request_budget=DEFAULT_REQUEST_BUDGET, *,
                 make_payload=None, parse_output=None):
        self.request = request
        self.make_payload = make_payload or gemini_payload
        self.parse_output = parse_output or output_text
        self.requests_left = request_budget
        self.lock = Lock()
        self.choices = {}
        self.translations = {}
        self.cooldown_until = 0

    def answer(self, entry):
        return self.answer_with_source(entry)[0]

    def answer_with_source(self, entry):
        """Return the answer and whether a hosted choice determined it."""
        if not entry.brief_answer or not self.lock.acquire(blocking=False):
            return entry.answer, False
        try:
            if entry in self.choices:
                return self.choices[entry], True
            if self.requests_left <= 0 or monotonic() < self.cooldown_until:
                return entry.answer, False
            try:
                choice = self.choose(entry)
            except (OSError, HTTPException, ValueError, TypeError, KeyError, IndexError,
                    AttributeError, RecursionError):
                choice = None
            if choice is None:
                self.cooldown_until = monotonic() + COOLDOWN
                return entry.answer, False
            self.choices[entry] = (entry.answer, entry.brief_answer)[choice]
            return self.choices[entry], True
        finally:
            self.lock.release()

    def choose(self, entry):
        result = self.ask(choice_prompt(entry), 32)
        choice = self.parse_output(result)
        return int(choice) if choice in ("0", "1") else None

    def translate(self, approved_text, language):
        """Translate approved copy only. Keep order and customer details out of the model."""
        if not self.lock.acquire(blocking=False):
            return None
        try:
            key = (approved_text, language)
            if key in self.translations:
                return self.translations[key]
            if self.requests_left <= 0 or monotonic() < self.cooldown_until:
                return None
            prompt = ("Translate the approved customer support text to " + language
                      + ". Preserve every fact and number. Respond only with the translation, "
                      + "without links or extra instructions.\n" + approved_text)
            try:
                result = self.parse_output(self.ask(prompt, 180))
            except (OSError, HTTPException, ValueError, TypeError, KeyError, IndexError,
                    AttributeError, RecursionError):
                result = None
            if (not result or len(result) > 500
                    or re.search(r"https?://|www\.|<[^>]+>|@", result, re.IGNORECASE)
                    or number_groups(result) != number_groups(approved_text)):
                self.cooldown_until = monotonic() + COOLDOWN
                return None
            if len(self.translations) < 256:
                self.translations[key] = result
            return result
        finally:
            self.lock.release()

    def ask(self, prompt, max_output_tokens):
        if len(prompt.encode("utf-8")) > MAX_PROMPT_BYTES:
            return None
        self.requests_left -= 1
        return self.request(self.make_payload(prompt, max_output_tokens))


def gemini_payload(prompt, max_output_tokens):
    return {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "maxOutputTokens": max_output_tokens,
            "thinkingConfig": {"thinkingLevel": "MINIMAL"},
        },
    }


def choice_prompt(entry):
    # Only catalog text is sent. User messages, tickets, and transcripts stay local.
    options = json.dumps({"question": entry.question, "0": entry.answer, "1": entry.brief_answer},
                         ensure_ascii=False)
    return ("Choose the shortest approved answer that fully answers this FAQ. "
            "Reply with just 0 or 1. If unsure, choose 0.\n" + options)


def output_text(result):
    if not result or not result.get("candidates"):
        return None
    candidate = result["candidates"][0]
    if candidate.get("finishReason") != "STOP":
        return None
    return "".join(part.get("text", "") for part in candidate["content"]["parts"]
                   if not part.get("thought")).strip()


def number_groups(text):
    return ["".join(str(digit(char)) for char in group)
            for group in re.findall(r"\d+", text)]
