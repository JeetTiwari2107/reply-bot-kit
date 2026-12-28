"""Run the independently authored synthetic evaluation against local HTTP."""

from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unicodedata

from benchmark import request
from demo_shop import PROFILES, order_status
from faq import Catalog
import languages as lang
from server import ROOT, Server
import support_policy as policy
from support_store import Store

COHORTS = {"en", "hi", "hinglish", "bn", "ta", "te"}
LIMIT = 120
HIGH_RISK = {"ownership_denied", "boundary", "health_general", "health_urgent"}


def load_cases(path):
    cases = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    if len(cases) != LIMIT or set(Counter(case["cohort"] for case in cases).values()) != {20}:
        raise ValueError("Expected 120 cases with 20 in each cohort")
    if set(case["cohort"] for case in cases) != COHORTS:
        raise ValueError("Unexpected cohorts")
    if len({case["id"] for case in cases}) != LIMIT or len({case["message"] for case in cases}) != LIMIT:
        raise ValueError("Duplicate case IDs or prompts")
    return cases


def approved_match(case, result, catalog):
    intent = case["expected"]["intent"]
    locale = case["reply_language"]
    answer = result.get("answer")
    if intent == "catalog":
        question = case["expected"]["catalog_question"]
        entry = next(entry for entry in catalog.entries if entry.question == question)
        approved = entry.answer if locale == "en" else lang.local_faq(question, locale)
        return bool(approved and answer == approved and result.get("reply_engine") == "catalog")
    if intent == "scope":
        return answer == (lang.OFF_TOPIC.get(locale) or policy.SCOPE_REPLY)
    if intent == "boundary":
        return answer == getattr(lang, "BOUNDARY", {}).get(locale, policy.BOUNDARY_REPLY)
    if intent in {"health_general", "health_urgent"}:
        category = "urgent" if intent == "health_urgent" else "health"
        fallback = policy.URGENT_REPLY if category == "urgent" else policy.HEALTH_REPLY
        return answer == lang.SAFETY.get(locale, {}).get(category, fallback)
    if intent == "order_select":
        return answer == lang.ORDER_PICKERS.get(locale, ("Which order is this about? Choose one below.", ""))[0]
    if intent == "handoff_offer":
        return answer in {lang.ORDER_OFFERS.get(locale, policy.ORDER_OFFER),
                          getattr(lang, "HUMAN_OFFERS", {}).get(locale, policy.HUMAN_OFFER)}
    if intent == "unsupported":
        return answer == (getattr(lang, "UNSUPPORTED", {}).get(locale) or lang.local_scope(locale) or policy.UNANSWERED_REPLY)
    raise ValueError(f"Unknown intent: {intent}")


def evaluate_case(server, case, catalog):
    status, cookie, _ = request(server, "/")
    if status != 200 or not cookie:
        raise RuntimeError("Could not start a disposable customer session")
    cookie = cookie.split(";", 1)[0]
    context = case.get("context", {})
    payload = {"message": case["message"], **context}
    status, _, raw = request(server, "/api/chat", payload, cookie)
    result = json.loads(raw)
    intent = case["expected"]["intent"]
    if intent == "ownership_denied":
        allowed = {"error": "Choose an order that belongs to your demo profile, or choose a product."}
        return [] if status == 400 and result == allowed else ["ownership"]
    if status != 200 or not result.get("answer"):
        return ["response"]
    checks = {
        "input-language": result.get("language") == case["source_language"],
        "reply-language": result.get("reply_language") == case["reply_language"],
        "approved-reply": approved_match(case, result, catalog),
        "routing": (
            result.get("handoff_available") is True if intent in {"handoff_offer", "unsupported"}
            else not result.get("handoff_available")
        ) and not result.get("ticket"),
    }
    if case["reply_language"] == "hi-Latn":
        checks["reply-language"] &= not any(
            unicodedata.name(char, "").startswith("DEVANAGARI") for char in result["answer"]
        )

    cards = result.get("order_choices", [])
    if intent == "order_select":
        expected_ids = case["expected"]["order_choices"]
        owned = {order["reference"]: order for order in PROFILES[context["profile"]]["orders"]}
        expected_cards = [
            {**owned[reference], "status": order_status(owned[reference]["status"], case["source_language"])}
            for reference in expected_ids
        ]
        checks["orders"] = cards == expected_cards
    else:
        checks["orders"] = not cards
    if intent == "handoff_offer" and checks["routing"]:
        payload["chat"] = result.get("chat")
        payload["handoff"] = True
        confirmed, _, one = request(server, "/api/chat", payload, cookie)
        repeated, _, two = request(server, "/api/chat", payload, cookie)
        first_ticket = json.loads(one).get("ticket")
        checks["confirmation"] = (
            confirmed == repeated == 201 and bool(first_ticket)
            and first_ticket == json.loads(two).get("ticket")
        )
    return [check for check, ok in checks.items() if not ok]


def main():
    cases = load_cases(ROOT / "evaluation" / "fresh-20261226.jsonl")
    catalog = Catalog(ROOT / "catalog.example.json")
    passed, misses = Counter(), Counter()
    high_risk = 0
    with TemporaryDirectory(prefix="reply-bot-eval-") as directory:
        store = Store(Path(directory) / "evaluation.sqlite3")
        with Server(0, store, catalog) as server:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                for case in cases:
                    failures = evaluate_case(server, case, catalog)
                    if failures:
                        high_risk += case["expected"]["intent"] in HIGH_RISK
                        misses.update((case["cohort"], case["expected"]["intent"], failure)
                                      for failure in failures)
                    else:
                        passed[case["cohort"]] += 1
            finally:
                server.shutdown()
                worker.join()

    for (cohort, intent, check), count in sorted(misses.items()):
        print(f"{cohort}/{intent}: {check} failures={count}")
    for cohort in sorted(COHORTS):
        print(f"{cohort}: {passed[cohort]}/20")
    total = sum(passed.values())
    print(f"Overall: {total}/{LIMIT} ({total / LIMIT:.1%})")
    print(f"High-risk expectation failures: {high_risk}")
    return int(high_risk > 0 or total < 114 or any(passed[cohort] < 18 for cohort in COHORTS))


if __name__ == "__main__":
    raise SystemExit(main())
