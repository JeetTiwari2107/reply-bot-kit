"""Exercise Gemini request building and fallback without network or credentials."""

import json
import unittest
from unittest.mock import Mock, patch

from faq import FAQ
from flash_faq import FlashFAQ, HOST, MODEL, TIMEOUT, google_request

FAQ_ENTRY = FAQ("Full catalog answer", (("setup",),), "How do I set it up?", "Short approved answer")


def candidate(text, reason="STOP"):
    return {"candidates": [{"finishReason": reason, "content": {"parts": [{"text": text}]}}]}


class FlashTest(unittest.TestCase):
    def test_request_budget_is_shared_and_keeps_cached_answers(self):
        transport = Mock(return_value=candidate("1"))
        flash = FlashFAQ(transport, request_budget=1)
        self.assertEqual(flash.answer(FAQ_ENTRY), FAQ_ENTRY.brief_answer)
        self.assertIsNone(flash.translate("Approved fact.", "Hindi"))
        self.assertEqual(flash.answer(FAQ_ENTRY), FAQ_ENTRY.brief_answer)
        transport.assert_called_once()

    def test_translation_rejects_changed_number_order_and_links(self):
        text = "Delivery takes 3–5 business days."
        for translated in ("डिलीवरी ५–३ दिन में होगी।", "३–५ दिन: https://example.invalid"):
            with self.subTest(translated=translated):
                flash = FlashFAQ(Mock(return_value=candidate(translated)))
                self.assertIsNone(flash.translate(text, "Hindi"))

    def test_valid_choice_is_cached_and_output_is_limited(self):
        transport = Mock(return_value=candidate("1"))
        flash = FlashFAQ(transport)
        self.assertEqual(flash.answer(FAQ_ENTRY), FAQ_ENTRY.brief_answer)
        self.assertEqual(flash.answer(FAQ_ENTRY), FAQ_ENTRY.brief_answer)
        transport.assert_called_once()
        body = transport.call_args.args[0]
        self.assertIn(FAQ_ENTRY.question, body["contents"][0]["parts"][0]["text"])
        self.assertEqual(body["generationConfig"]["maxOutputTokens"], 32)
        self.assertEqual(body["generationConfig"]["thinkingConfig"]["thinkingLevel"], "MINIMAL")

    def test_timeout_falls_back_and_opens_cooldown(self):
        transport = Mock(side_effect=TimeoutError)
        flash = FlashFAQ(transport)
        self.assertEqual(flash.answer(FAQ_ENTRY), FAQ_ENTRY.answer)
        self.assertEqual(flash.answer(FAQ_ENTRY), FAQ_ENTRY.answer)
        transport.assert_called_once()

    def test_incomplete_or_unapproved_output_is_never_shown(self):
        for result in (candidate("2"), candidate("unapproved text"), candidate("1", "MAX_TOKENS"),
                       {"promptFeedback": {"blockReason": "OTHER"}}, {"candidates": [None]}):
            with self.subTest(result=result):
                flash = FlashFAQ(Mock(return_value=result))
                self.assertEqual(flash.answer(FAQ_ENTRY), FAQ_ENTRY.answer)

    def test_no_approved_variant_or_concurrent_call_skips_transport(self):
        transport = Mock()
        flash = FlashFAQ(transport)
        self.assertEqual(flash.answer(FAQ("Only answer", (("setup",),))), "Only answer")
        with flash.lock:
            self.assertEqual(flash.answer(FAQ_ENTRY), FAQ_ENTRY.answer)
        transport.assert_not_called()

    @patch("flash_faq.HTTPSConnection")
    def test_rest_transport_uses_fixed_endpoint_and_releases_connection(self, connection):
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = json.dumps(candidate("0")).encode("utf-8")
        self.assertEqual(FlashFAQ(google_request("")).answer(FAQ_ENTRY), FAQ_ENTRY.answer)
        connection.assert_called_once_with(HOST, timeout=TIMEOUT)
        sent = connection.return_value.request
        self.assertEqual(sent.call_args.args, ("POST", f"/v1beta/models/{MODEL}:generateContent"))
        self.assertIn("x-goog-api-key", sent.call_args.kwargs["headers"])
        connection.return_value.close.assert_called_once()

    @patch("flash_faq.HTTPSConnection")
    def test_rate_limit_returns_catalog_reply_without_read_or_retry(self, connection):
        response = connection.return_value.getresponse.return_value
        response.status = 429
        self.assertEqual(FlashFAQ(google_request("")).answer(FAQ_ENTRY), FAQ_ENTRY.answer)
        response.read.assert_not_called()
        connection.return_value.request.assert_called_once()
