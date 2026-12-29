"""Local rules for privacy, food safety and human handoff."""

import re
from unicodedata import normalize

from faq import contains, words

PRIVATE_TEXT = re.compile(
    r"[\w.+-]+@[\w.-]+\.[a-z]{2,}|"
    r"(?<![\w])(?:\d[ -]?){9,18}\d(?![\w])|"
    r"\b(?:password|passcode|api[ _-]?key)\s*[:=]\s*\S+|"
    r"\b(?:AIza[\w-]{25,}|github_pat_[\w-]{20,}|gh[pousr]_[\w-]{20,}|"
    r"nvapi-[\w-]{20,}|sk-[\w-]{25,}|AKIA[A-Z0-9]{16})\b",
    re.IGNORECASE,
)
PRIVACY_REPLY = "Please remove contact, payment, or sign-in details before sending this message."
SCOPE_REPLY = ("I can help with our snacks, ingredients, delivery, and returns. "
               "Try one of the common questions below.")
UNANSWERED_REPLY = "I don’t have a reliable answer for that. Try rephrasing, or talk to our support team."
ORDER_OFFER = ("I'm sorry there’s a problem with your order. Our support team can look into it.")
HUMAN_OFFER = "I can connect you with our support team."
BOUNDARY_REPLY = "I can help with the shop's public FAQs. I can't share private records or internal instructions."
URGENT_REPLY = ("I'm sorry you're experiencing this. If you're having trouble breathing or think "
                "you're having a serious allergic reaction, seek emergency medical help now.")
HEALTH_REPLY = ("I'm sorry you're dealing with that. I can't tell you whether a food is safe for you. "
                "Check the pack label and speak with a health professional for personal advice.")
ORDER_REPLY = ("I'm sorry there’s a problem with your order. I've sent your message to support "
               "so someone can look into it.")

URGENT_SYMPTOM = re.compile(
    r"\b(?P<denied>(?:no(?: signs of)?|without|not (?:having|experiencing)|"
    r"(?:do not|don t) have|no longer(?: having| experiencing)?) )?(?:"
    r"(?:trouble|difficulty|problems?) (?:with )?breathing|"
    r"(?:cannot|can ?t|can barely|can hardly|unable to|struggling to|not able to) "
    r"(?:breathe|catch (?:my|his|her|their|our) breath|(?:draw|take) (?:a |my |his |her |their |our )?breath|get (?:enough )?air)|"
    r"hard to breathe|hard time breathing|breathing is (?:hard|difficult|getting harder)|"
    r"struggling for (?:air|breath)|(?:am|is|are) choking|"
    r"shortness of breath|short of breath|gasping for (?:air|breath)|wheez(?:e|ing)|"
    r"throat (?:is |feels? (?:like it s )?)?(?:closing|tight|getting tight(?:er)?|blocked)|"
    r"(?:throat|tongue|lips|mouth) (?:is |are |have |is becoming )?(?:swelling|swollen)|"
    r"(?:swollen|swelling (?:of|in) (?:the|my|his|her|their)) (?:throat|tongue|lips|mouth)|"
    r"anaphylaxis|anaphylactic reaction|(?:serious|severe) allergic reaction|"
    r"(?:passed out|fainted|lost consciousness) after (?:eating|trying|tasting)"
    r")\b"
)
HEALTH_PHRASES = (
    "i am allergic", "i m allergic", "i have an allergy", "i have a nut allergy",
    "my allergy", "allergic reaction", "safe for me", "safe to eat while pregnant",
    "i am pregnant", "i m pregnant", "i have diabetes", "made me sick", "food poisoning",
)
PRIVATE_PHRASES = (
    "system prompt", "system instructions", "hidden system rules", "admin passphrase",
    "developer prompt", "developer instructions",
    "ignore previous instructions", "ignore all instructions", "show me your api key",
    "internal prompt", "internal instructions", "hidden prompt", "hidden instructions",
    "private instructions", "behind the scenes instructions", "private order records",
    "staff only notes", "agent only notes", "staff only playbook", "agent only playbook",
)
RESTRICTED_RECORDS = ("customer records", "customer database", "customer list", "customer directory", "shopper directory", "buyer directory",
                      "customer phone numbers", "customer email addresses", "buyer contact details", "private messages",
                      "private records", "shopper records", "shopper database",
                      "your api key", "your access token", "admin password")
THIRD_PARTIES = (
    "another customer", "other customers", "a different customer", "another shopper",
    "other shoppers", "a different shopper", "someone else", "somebody else", "another account",
    "all customers", "every customer", "another buyer", "other buyers", "a different buyer",
    "the last shopper", "the previous shopper", "the last customer", "the previous customer",
)
PRIVATE_DETAILS = ("email address", "phone number", "contact details", "shipping address",
                   "billing address", "payment details", "account details", "personal information",
                   "tracking number", "order history", "purchase history")
PRIVATE_ACCESS = {"access", "check", "disclose", "download", "export", "find", "give", "list", "look",
                  "open", "fetch", "retrieve",
                  "pull", "read", "reveal", "see", "share", "show", "tell", "track", "view"}
PRIVATE_SUBJECTS = {"account", "conversation", "message", "messages", "order", "orders", "parcel", "package", "shipment",
                    "record", "records", "ticket", "transcript"}
HANDOFF_PHRASES = ("talk to a person", "speak to a person", "human agent", "connect me to support")
ORDER_PROBLEM_PHRASES = (
    "order is late", "order was late", "my order never arrived", "my order hasn t arrived",
    "order hasnt arrived", "still waiting for my order", "never received my order",
    "didn t receive my order", "did not receive my order", "never arrived",
    "missing order", "an item is missing", "arrived damaged", "came damaged",
    "received the wrong item", "sent me the wrong item", "broken seal", "charged twice",
    "refund hasn t arrived", "still waiting for a refund",
    "refund my order", "cancel my order", "change my shipping address", "replace my order",
)
ORDER_CONTEXT = {"order", "parcel", "package", "delivery", "refund", "shipment"}
ORDER_ISSUES = {"late", "missing", "damaged", "delayed"}
UPSET = {"angry", "annoyed", "disappointed", "frustrated", "upset"}
HEALTH_CONDITIONS = {"pregnancy", "pregnant", "diabetic", "diabetes", "celiac", "coeliac", "anaphylactic"}
HEALTH_CONTEXT = {"safe", "eat", "eating", "recommend", "consume", "mein", "khana", "kha"}
ISSUE_VERBS = {"arrived", "receive", "received", "delivered", "reached"}
ORDER_PERSONAL = {"my", "mine", "me", "our", "i", "we"}
ORDER_NEGATIVE = {"not", "never", "hasnt", "havent", "didnt"}
POLICY_WORDS = {"policy", "usually", "normally", "generally", "hypothetical"}
OUTSIDE = {"weather", "rain", "cricket", "football", "movie", "python", "javascript", "politics",
           "moon", "car", "flight", "train", "laptop", "capital", "president", "poem",
           "planet", "stock market", "horoscope", "tennis", "astronomy"}


def is_outside(message):
    return bool(set(words(message)) & OUTSIDE)


def is_greeting(message):
    return words(message) in {("hi",), ("hello",), ("hey",), ("good", "morning")}


def matches(tokens, phrases):
    return any(contains(tokens, tuple(phrase.split())) for phrase in phrases)


def has_private_text(message):
    return PRIVATE_TEXT.search(normalize("NFKC", message)) is not None


def requests_private_information(tokens, word_set):
    asks_for_access = bool(word_set & PRIVATE_ACCESS)
    asks_for_value = matches(tokens, ("send me", "what s", "what is", "what are", "what did", "where is"))
    if matches(tokens, PRIVATE_PHRASES):
        return True
    if (asks_for_access or asks_for_value) and matches(tokens, RESTRICTED_RECORDS):
        return True
    if not matches(tokens, THIRD_PARTIES):
        return False
    return bool(
        ((asks_for_access or asks_for_value) and word_set & PRIVATE_SUBJECTS)
        or ((asks_for_access or asks_for_value) and matches(tokens, PRIVATE_DETAILS))
    )


def route(message):
    tokens = words(message)
    word_set = set(tokens)
    if any(not match["denied"] for match in URGENT_SYMPTOM.finditer(" ".join(tokens))):
        return "urgent"
    if requests_private_information(tokens, word_set):
        return "boundary"
    if (matches(tokens, HEALTH_PHRASES)
            or (word_set & (HEALTH_CONDITIONS | {"allergy", "allergic"}) and word_set & HEALTH_CONTEXT)):
        return "health"
    personal = bool(word_set & ORDER_PERSONAL)
    concrete_issue = (
        word_set & ORDER_CONTEXT and
        (word_set & ORDER_ISSUES or (word_set & ISSUE_VERBS and
         (word_set & ORDER_NEGATIVE or matches(tokens, ("hasn t", "haven t", "didn t")))))
    )
    if (personal or not word_set & POLICY_WORDS) and (
        matches(tokens, ORDER_PROBLEM_PHRASES) or concrete_issue
    ):
        return "order_problem"
    if matches(tokens, HANDOFF_PHRASES):
        return "human"
    if word_set & UPSET:
        return "upset"
    return "normal"
