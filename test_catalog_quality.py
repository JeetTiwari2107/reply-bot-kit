"""Check that adapted catalogs support bounded lexical retrieval."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from faq import Catalog


class CatalogQualityTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / "fixture.json"
        path.write_text(json.dumps({
            "product": "North Lanterns",
            "out_of_scope_examples": ["A lantern warranty provided by a bicycle repair shop"],
            "entries": [
                {
                    "question": "What colors does the lantern come in?",
                    "phrases": ["lantern color options"],
                    "answer": "The lantern comes in blue and grey.",
                },
                {
                    "question": "What is the lamp runtime?",
                    "phrases": ["lamp runtime"],
                    "examples": ["How many hours does a battery last?"],
                    "answer": "The lamp runs for five hours on one battery.",
                },
                {
                    "question": "What warranty covers the lantern?",
                    "phrases": ["warranty terms"],
                    "answer": "The lantern has a one-year warranty.",
                },
                {
                    "question": "When does the lamp warranty start?",
                    "phrases": ["lamp warranty start"],
                    "answer": "The lamp warranty starts on the purchase date.",
                },
            ],
        }), encoding="utf-8")
        self.catalog = Catalog(path)

    def test_curated_question_and_phrase_are_evidence_without_examples(self):
        exact = self.catalog.resolve("lantern color options", use_examples=True)
        self.assertEqual((exact[0].answer, exact[1]), ("The lantern comes in blue and grey.", "catalog"))
        paraphrase = self.catalog.resolve("Which colours are the lanterns?", use_examples=True)
        self.assertEqual((paraphrase[0].answer, paraphrase[1]),
                         ("The lantern comes in blue and grey.", "retrieved"))
        self.assertIsNone(self.catalog.match("Which colours are the lanterns?"))

    def test_combines_distinctive_evidence_from_separate_reviewed_rows(self):
        entry, source = self.catalog.resolve("What is the battery runtime?", use_examples=True)
        self.assertEqual((entry.answer, source),
                         ("The lamp runs for five hours on one battery.", "retrieved"))

    def test_abstains_when_evidence_is_weak_shared_or_out_of_scope(self):
        for question in ("Can you paint a bicycle to match these lantern colours?",
                         "What about the warranty?",
                         "Who provides the warranty for lanterns at a bicycle repair shop?"):
            with self.subTest(question=question):
                self.assertEqual(self.catalog.resolve(question, use_examples=True), (None, ""))


if __name__ == "__main__":
    unittest.main()
