"""Verify NVIDIA routing without a credential or network call."""

from http.client import HTTPConnection
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
import unittest
from unittest.mock import patch

from faq import FAQ
from nvidia_faq import ENDPOINT, HOST, MAX_POLLS, MODEL, MODELS, PROBE_TIMEOUT, NvidiaProbeError
from nvidia_faq import nemotron_faq, parse_output, verify_nvidia
import server

ENTRY = FAQ("We sell fictional apple oat bites.", (("oat", "bites"),),
            "What snacks do you sell?", "Try our apple oat bites.")


class NvidiaTests(unittest.TestCase):
    @patch("nvidia_faq.HTTPSConnection")
    def test_nemotron_request_shape_and_cached_approved_answer(self, connection):
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = json.dumps({"choices": [{
            "finish_reason": "stop", "message": {"content": "1"},
        }]}).encode("utf-8")
        model = nemotron_faq("", request_budget=1)
        self.assertEqual(model.answer(ENTRY), ENTRY.brief_answer)
        self.assertEqual(model.answer(ENTRY), ENTRY.brief_answer)
        connection.assert_called_once_with(HOST, timeout=2)
        send = connection.return_value.request
        self.assertEqual(send.call_args.args, ("POST", ENDPOINT))
        request = json.loads(send.call_args.kwargs["body"])
        self.assertEqual(request["model"], MODEL)
        self.assertIn(ENTRY.question, request["messages"][0]["content"])
        self.assertFalse(request["chat_template_kwargs"]["enable_thinking"])
        self.assertTrue(request["stream"])
        self.assertEqual(request["max_tokens"], 32)
        self.assertIn("Authorization", send.call_args.kwargs["headers"])
        connection.return_value.close.assert_called_once()

    @patch("nvidia_faq.HTTPSConnection")
    def test_rate_limit_falls_back_to_catalog_without_retry(self, connection):
        response = connection.return_value.getresponse.return_value
        response.status = 429
        model = nemotron_faq("")
        self.assertEqual(model.answer(ENTRY), ENTRY.answer)
        self.assertEqual(model.answer(ENTRY), ENTRY.answer)
        connection.return_value.request.assert_called_once()
        response.read.assert_not_called()

    def test_rejects_partial_output_and_tool_calls(self):
        for result in (
            {"choices": [{"finish_reason": "length", "message": {"content": "1"}}]},
            {"choices": [{"finish_reason": "stop", "message": {"content": "1", "tool_calls": [1]}}]},
            {"choices": []},
        ):
            with self.subTest(result=result):
                self.assertIsNone(parse_output(result))

    @patch("nvidia_faq.HTTPSConnection")
    def test_probe_distinguishes_http_errors_without_reading_the_body(self, connection):
        response = connection.return_value.getresponse.return_value
        for status, message in ((401, "key was not accepted"), (403, "lacks access"),
                                (429, "rate limited"), (503, "returned an error")):
            with self.subTest(status=status):
                response.status = status
                with self.assertRaisesRegex(NvidiaProbeError, f"HTTP {status}.*{message}"):
                    verify_nvidia("synthetic-fixture", ENTRY)
        response.read.assert_not_called()

    @patch("nvidia_faq.HTTPSConnection")
    def test_probe_distinguishes_timeout_from_accepted_but_truncated_output(self, connection):
        client = connection.return_value
        client.getresponse.side_effect = TimeoutError("simulated diagnostic with private data")
        with self.assertRaisesRegex(NvidiaProbeError, "timed out") as caught:
            verify_nvidia("synthetic-fixture", ENTRY)
        self.assertNotIn("private data", str(caught.exception))
        client.getresponse.side_effect = None
        response = client.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"choices":[{"finish_reason":"length"}]}'
        with self.assertRaisesRegex(NvidiaProbeError, "output limit"):
            verify_nvidia("synthetic-fixture", ENTRY)
        response.read.return_value = b'{"choices":[{"finish_reason":"stop","message":{"content":"example"}}]}'
        with self.assertRaisesRegex(NvidiaProbeError, "no approved FAQ choice"):
            verify_nvidia("synthetic-fixture", ENTRY)

    @patch("nvidia_faq.HTTPSConnection")
    def test_lightning_probe_reads_only_approved_final_stream_content(self, connection):
        client = connection.return_value
        response = client.getresponse.return_value
        response.status = 200
        response.getheader.return_value = "text/event-stream"
        response.readline.side_effect = iter((
            b'data: {"choices":[{"delta":{"reasoning_content":"discarded"}}]}\n',
            b'data: {"choices":[{"delta":{"content":"1"}}]}\n',
            b'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n',
            b'data: [DONE]\n',
        ))
        self.assertEqual(verify_nvidia("synthetic-fixture", ENTRY, model=MODELS["lightning"]), 1)
        payload = json.loads(client.request.call_args.kwargs["body"])
        self.assertEqual(payload["model"], MODELS["lightning"])
        self.assertTrue(payload["stream"])
        self.assertEqual(client.request.call_args.kwargs["headers"]["Accept"], "text/event-stream")
        client.request.assert_called_once()

    @patch("nvidia_faq.HTTPSConnection")
    def test_validation_errors_expose_only_an_approved_field_label(self, connection):
        response = connection.return_value.getresponse.return_value
        response.status = 400
        response.read.return_value = b'{"error":{"param":"model","message":"private detail"}}'
        with self.assertRaisesRegex(NvidiaProbeError, "HTTP 400.*Rejected field: model") as caught:
            verify_nvidia("synthetic-fixture", ENTRY)
        self.assertNotIn("private detail", str(caught.exception))
        response.read.return_value = b'{"error":{"param":"private detail"}}'
        with self.assertRaisesRegex(NvidiaProbeError, "HTTP 400") as caught:
            verify_nvidia("synthetic-fixture", ENTRY)
        self.assertNotIn("private detail", str(caught.exception))

    @patch("nvidia_faq.sleep")
    @patch("nvidia_faq.HTTPSConnection")
    def test_pending_probe_polls_one_request_until_success(self, connection, wait):
        client = connection.return_value
        response = client.getresponse.return_value
        request_id = "c5055240-56aa-4d78-8dc9-ffdf7c168a35"
        response.getheader.return_value = request_id
        response.read.return_value = b'{"choices":[{"finish_reason":"stop","message":{"content":"1"}}]}'
        statuses = iter((202, 202, 200))

        def next_response():
            response.status = next(statuses)
            return response

        client.getresponse.side_effect = next_response
        self.assertEqual(verify_nvidia("synthetic-fixture", ENTRY, model=MODELS["bolt-gateway"]), 1)
        requests = client.request.call_args_list
        self.assertEqual(requests[0].args, ("POST", ENDPOINT))
        self.assertNotIn("NVCF-POLL-SECONDS", requests[0].kwargs["headers"])
        self.assertEqual([request.args for request in requests[1:]], [
            ("GET", "/v1/status/" + request_id), ("GET", "/v1/status/" + request_id),
        ])
        self.assertTrue(all(call.args[0] == HOST for call in connection.call_args_list))
        self.assertEqual(wait.call_count, 2)

    @patch("nvidia_faq.sleep")
    @patch("nvidia_faq.HTTPSConnection")
    def test_pending_probe_has_a_poll_limit(self, connection, wait):
        client = connection.return_value
        response = client.getresponse.return_value
        response.status = 202
        response.getheader.return_value = "c5055240-56aa-4d78-8dc9-ffdf7c168a35"
        with self.assertRaisesRegex(NvidiaProbeError, "HTTP 202.*stayed queued"):
            verify_nvidia("synthetic-fixture", ENTRY)
        self.assertEqual(client.request.call_count, MAX_POLLS + 1)
        self.assertEqual(wait.call_count, MAX_POLLS)
        response.read.assert_not_called()

    @patch("nvidia_faq.monotonic", side_effect=(0, PROBE_TIMEOUT))
    @patch("nvidia_faq.HTTPSConnection")
    def test_pending_probe_stops_at_the_deadline(self, connection, clock):
        client = connection.return_value
        response = client.getresponse.return_value
        response.status = 202
        response.getheader.return_value = "c5055240-56aa-4d78-8dc9-ffdf7c168a35"
        with self.assertRaisesRegex(NvidiaProbeError, "HTTP 202.*stayed queued"):
            verify_nvidia("synthetic-fixture", ENTRY)
        client.request.assert_called_once()

    @patch("nvidia_faq.HTTPSConnection")
    def test_pending_probe_rejects_missing_or_invalid_id(self, connection):
        client = connection.return_value
        response = client.getresponse.return_value
        response.status = 202
        for request_id in (None, "/unexpected/path"):
            with self.subTest(request_id=request_id):
                client.request.reset_mock()
                response.getheader.return_value = request_id
                with self.assertRaisesRegex(NvidiaProbeError, "without a valid polling ID"):
                    verify_nvidia("synthetic-fixture", ENTRY)
                client.request.assert_called_once()
        response.read.assert_not_called()

    @patch("server.nemotron_faq")
    @patch("server.Server")
    @patch("server.os.getenv", return_value="")
    def test_explicit_nvidia_without_key_starts_in_catalog_mode(self, getenv, factory, nemotron):
        runtime = Path(server.ROOT) / "runtime"
        runtime.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=runtime) as directory:
            db = str(Path(directory) / "keyless.sqlite3")
            with patch("sys.argv", ["server.py", "--nvidia", "--db", db]):
                with patch("builtins.print"):
                    server.main()
        self.assertEqual([call.args for call in getenv.call_args_list],
                         [("REPLY_BOT_KIT_NVIDIA_KEY", ""), ("REPLYJETTY_NVIDIA_KEY", ""), ("NVIDIA_API_KEY", "")])
        nemotron.assert_not_called()
        self.assertIsNone(factory.call_args.args[-1])

    @patch("nvidia_faq.HTTPSConnection")
    @patch("server.Server")
    def test_interactive_prompt_starts_server_and_checks_one_demo_faq(self, factory, connection):
        runtime = Path(server.ROOT) / "runtime"
        runtime.mkdir(exist_ok=True)
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"choices":[{"finish_reason":"stop","message":{"content":"0"}}]}'
        workers = []
        start_probe = server.start_nvidia_probe

        def record_probe(*args):
            workers.append(start_probe(*args))

        with TemporaryDirectory(dir=runtime) as directory:
            argv = ["server.py", "--nvidia", "--prompt-nvidia-key", "--db",
                    str(Path(directory) / "nvidia-demo.sqlite3")]
            with patch("sys.argv", argv), patch("server.getpass", return_value="synthetic-fixture"):
                with patch("builtins.print"), patch("server.start_nvidia_probe", side_effect=record_probe):
                    server.main()
                    # The mocked serve loop returns immediately. Let the real probe finish under the mocks.
                    self.assertEqual(len(workers), 1)
                    workers[0].join(2)
                    self.assertFalse(workers[0].is_alive())
        connection.assert_called_once_with(HOST, timeout=PROBE_TIMEOUT)
        payload = connection.return_value.request.call_args.kwargs["body"].decode("utf-8")
        self.assertIn("What snacks do you sell?", payload)
        self.assertEqual(json.loads(payload)["max_tokens"], 128)
        self.assertNotIn("synthetic-fixture", payload)
        factory.return_value.__enter__.return_value.serve_forever.assert_called_once()

    def test_nvidia_timeout_leaves_catalog_online(self):
        runtime = Path(server.ROOT) / "runtime"
        runtime.mkdir(exist_ok=True)
        started, release = Event(), Event()

        def timeout(key, example, *, model):
            started.set()
            release.wait(5)
            raise NvidiaProbeError("Simulated NVIDIA timeout.")

        def get(port, path):
            connection = HTTPConnection("127.0.0.1", port, timeout=2)
            try:
                connection.request("GET", path)
                response = connection.getresponse()
                return response.status, json.loads(response.read())
            finally:
                connection.close()

        with TemporaryDirectory(dir=runtime) as directory:
            store = server.Store(Path(directory) / "timeout.sqlite3")
            catalog = server.Catalog(server.ROOT / "catalog.example.json")
            with server.Server(0, store, catalog) as demo:
                with patch("server.verify_nvidia", side_effect=timeout) as verify, patch("builtins.print"):
                    probe = server.start_nvidia_probe(demo, "synthetic-fixture", 2)
                    http = Thread(target=demo.serve_forever, daemon=True)
                    http.start()
                    try:
                        self.assertTrue(started.wait(2))
                        self.assertEqual(get(demo.server_port, "/api/model-status"), (200, {"mode": "checking"}))
                        self.assertEqual(get(demo.server_port, "/api/product")[1]["product"], "Pebble Pantry")
                        release.set()
                        probe.join(2)
                        self.assertEqual(get(demo.server_port, "/api/model-status"),
                                         (200, {"mode": "catalog", "diagnostic": "Simulated NVIDIA timeout."}))
                        self.assertIsNone(demo.flash)
                        verify.assert_called_once()
                    finally:
                        release.set()
                        probe.join(2)
                        demo.shutdown()
                        http.join(2)

    @patch("server.Server")
    @patch("server.getpass", side_effect=server.GetPassWarning)
    def test_unsafe_prompt_stops_before_any_network_call(self, getpass, factory):
        runtime = Path(server.ROOT) / "runtime"
        runtime.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=runtime) as directory:
            argv = ["server.py", "--nvidia", "--prompt-nvidia-key", "--db",
                    str(Path(directory) / "nvidia-demo.sqlite3")]
            with patch("sys.argv", argv), patch("sys.stderr"), self.assertRaises(SystemExit):
                server.main()
        factory.assert_not_called()
