"""Match customer questions against a reviewed product catalog."""

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import unicodedata

from example_search import ExampleSearch


def words(text):
    normalized = unicodedata.normalize("NFKC", text).casefold()
    return tuple("".join(char if unicodedata.category(char)[0] in "LMN" else " "
                         for char in normalized).split())


def contains(tokens, phrase):
    return any(tokens[i:i + len(phrase)] == phrase
               for i in range(len(tokens) - len(phrase) + 1))


@dataclass(frozen=True)
class FAQ:
    answer: str
    phrases: tuple
    question: str = ""
    brief_answer: str = ""
    suggest: bool = True


class Catalog:
    def __init__(self, path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        self.product = data["product"]
        if not isinstance(self.product, str) or not self.product.strip():
            raise ValueError("product must be a non-empty string")
        self.entries = []
        intents = {}
        examples = {-1: self.validate_examples(data.get("out_of_scope_examples", []))}
        used = set()
        for entry in data["entries"]:
            answer = entry["answer"]
            triggers = entry["phrases"]
            question = entry.get("question", "")
            brief = entry.get("brief_answer", "")
            suggest = entry.get("suggest", True)
            if not isinstance(answer, str) or not answer.strip():
                raise ValueError("Every entry needs an answer")
            if not isinstance(triggers, list) or not triggers:
                raise ValueError("Every entry needs a list of phrases")
            if not isinstance(question, str) or (question and not words(question)):
                raise ValueError("Suggested questions must contain words")
            if (not isinstance(brief, str)
                    or (brief and (not brief.strip() or not question or brief == answer))):
                raise ValueError("A brief answer needs a suggested question and distinct text")
            if not isinstance(suggest, bool):
                raise ValueError("suggest must be true or false")
            training = self.validate_examples(entry.get("examples", []))
            phrases = tuple(words(phrase) for phrase in triggers)
            suggested = words(question)
            if suggested and suggested not in phrases:
                phrases += (suggested,)
            for phrase in phrases:
                if not phrase or phrase in used:
                    raise ValueError("Phrases must be non-empty and unique after normalization")
                used.add(phrase)
            groups = entry.get("intent_terms", [])
            if groups and (not isinstance(groups, list) or len(groups) < 2):
                raise ValueError("intent_terms needs at least two groups")
            for group in groups:
                if not self.validate_examples(group):
                    raise ValueError("Intent groups cannot be empty")
            if groups:
                intents[len(self.entries)] = groups
            examples[len(self.entries)] = [*training, *triggers, question]
            self.entries.append(FAQ(answer, phrases, question, brief, suggest))
        if not self.entries:
            raise ValueError("Catalog needs at least one entry")
        # Formatting, FAQ order and matching cues do not change translated facts.
        facts = [self.product, sorted((entry.question, entry.answer) for entry in self.entries)]
        encoded = json.dumps(facts, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.facts_revision = sha256(encoded).hexdigest()
        self.example_search = ExampleSearch(examples, words)
        self.intents = {
            label: [tuple(tuple(self.example_search.normal_form(word) for word in words(term))
                          for term in group) for group in groups]
            for label, groups in intents.items()
        }
        self.intent_exclusions = tuple(words(term) for term in self.validate_examples(
            data.get("intent_exclusions", []),
        ))

    @staticmethod
    def validate_examples(examples):
        if not isinstance(examples, list) or any(
            not isinstance(text, str) or not text.strip() for text in examples
        ):
            raise ValueError("FAQ examples must be a list of non-empty strings")
        return examples

    @property
    def suggestions(self):
        return [entry.question for entry in self.entries if entry.question and entry.suggest]

    def intent_match(self, tokens):
        if any(contains(tokens, phrase) for phrase in self.intent_exclusions):
            return None
        normalized = tuple(self.example_search.normal_form(word) for word in tokens)
        candidates = [label for label, groups in self.intents.items()
                      if all(any(contains(normalized, cue) for cue in group) for group in groups)]
        return candidates[0] if len(candidates) == 1 else None

    def resolve(self, question, use_examples=False):
        tokens = words(question)
        matches = []
        for entry in self.entries:
            score = max((len(p) for p in entry.phrases if contains(tokens, p)), default=0)
            if score:
                matches.append((score, entry))
        if not matches:
            if not use_examples:
                return None, ""
            index = self.example_search.find(question)
            if index is None:
                index = self.intent_match(tokens)
            return (self.entries[index], "retrieved") if index is not None else (None, "")
        best = max(score for score, _ in matches)
        winners = [entry for score, entry in matches if score == best]
        return (winners[0], "catalog") if len(winners) == 1 else (None, "")

    def match(self, question):
        return self.resolve(question)[0]

    def answer(self, question):
        entry = self.match(question)
        return entry.answer if entry else None
