"""Validate data and label boundaries without loading model weights."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fine_tune import read_rows, training_sample
from prepare_tuning import ROOT, export, row


class FakeTokenizer:
    eos_token_id = 9

    def apply_chat_template(self, messages, **options):
        if [message["role"] for message in messages] != ["system", "user"]:
            raise AssertionError("The assistant target must stay out of the model prompt.")
        return "prompt"

    def encode(self, text, **options):
        return [1, 2] if text == "prompt" else [3, 4]


class TuningTests(unittest.TestCase):
    def test_export_has_distinct_prompts_and_both_handoff_labels(self):
        (ROOT / "runtime").mkdir(exist_ok=True)
        with TemporaryDirectory(dir=ROOT / "runtime") as directory:
            output = Path(directory)
            self.assertEqual(export(output), (51, 20))
            train = read_rows(output / "train.jsonl")
            validation = read_rows(output / "validation.jsonl")
        self.assertFalse({example[1]["content"] for example in train}
                         & {example[1]["content"] for example in validation})
        self.assertTrue(any('"offer_handoff": true' in example[2]["content"] for example in train))
        self.assertTrue(any('"offer_handoff": false' in example[2]["content"] for example in train))

    def test_prompt_tokens_are_excluded_from_training_labels(self):
        messages = row("How long is delivery?", "3–5 business days.")["messages"]
        ids, labels = training_sample(FakeTokenizer(), messages)
        self.assertEqual(ids, [1, 2, 3, 4, 9])
        self.assertEqual(labels, [-100, -100, 3, 4, 9])

    def test_private_text_is_excluded(self):
        with self.assertRaisesRegex(ValueError, "private"):
            row("My email is synthetic@example.invalid", "Example response")
