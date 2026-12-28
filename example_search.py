"""Retrieve approved FAQs by overlap with example questions."""

from collections import Counter

COMMON = set(("a about am an and any are at can could do does for from has have how i in is it "
              "me my of on or our please should some tell that the their them these they this "
              "those to us want we what when where which will with would you your").split())
WORD_FORMS = {
    "catalogue": "catalog", "colour": "color", "favourite": "favorite", "flavour": "flavor",
    "fridge": "refrigerator", "pricing": "price", "savoury": "savory",
    "sealed": "seal", "re-seal": "reseal", "resealed": "reseal",
    "carries": "carry", "stocked": "stock", "payment": "pay", "accepted": "accept",
    "returning": "return", "returned": "return", "selling": "sell", "sold": "sell",
}
UNCHANGED = {"series", "species", "news"}


class ExampleSearch:
    def __init__(self, examples, tokenize):
        self.tokenize = tokenize
        self.written_terms = {token for prompts in examples.values() for text in prompts
                              for token in tokenize(text)}
        self.rows = {label: {frozenset(self.terms(text)) for text in prompts if text}
                     for label, prompts in examples.items()}
        self.label_terms = {label: set().union(*rows) for label, rows in self.rows.items()}
        self.term_frequency = Counter(term for terms in self.label_terms.values() for term in terms)

    def normal_form(self, token):
        if (len(token) > 3 and token.isascii() and token.isalpha() and token not in UNCHANGED):
            if token.endswith("ies"):
                # A reviewed singular can distinguish cookies from regular y plurals like berries.
                token = token[:-1] if token[:-1] in self.written_terms else token[:-3] + "y"
            elif token.endswith(("ches", "shes", "xes", "zzes", "sses")):
                token = token[:-2]
            elif token.endswith("s") and not token.endswith(("is", "ss", "us")):
                token = token[:-1]
        return WORD_FORMS.get(token, token)

    def terms(self, question):
        return {self.normal_form(token) for token in self.tokenize(question) if token not in COMMON}

    def find(self, question):
        query = self.terms(question)
        known = query & self.term_frequency.keys()
        if len(known) < 2 or len(known) * 2 < len(query):
            return None
        scores = {}
        for label, rows in self.rows.items():
            for row in rows:
                overlap = row & query
                if len(overlap) < 2:
                    continue
                if label != -1:
                    if 2 * len(overlap) < len(query):
                        continue
                    if any(overlap <= terms for other, terms in self.label_terms.items() if other != label):
                        continue
                score = 2 * len(overlap) / (len(query) + len(row))
                scores[label] = max(scores.get(label, 0), score)
            overlap = self.label_terms[label] & known
            # Related terms can occur in separate reviewed rows. Require a term specific
            # to this FAQ and give the combined evidence less weight than a full match.
            if (label != -1 and len(overlap) >= 2 and 3 * len(overlap) >= 2 * len(query)
                    and any(self.term_frequency[term] == 1 for term in overlap)):
                score = 0.66 * len(overlap) / len(query)
                scores[label] = max(scores.get(label, 0), score)
        ranked = sorted(((score, label) for label, score in scores.items()), reverse=True)
        if not ranked:
            return None
        score, label = ranked[0]
        runner_up = ranked[1][0] if len(ranked) > 1 else 0
        return label if label != -1 and score >= 0.4 and score - runner_up >= 0.08 else None
