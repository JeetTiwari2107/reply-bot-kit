"""Evaluate frozen fictional cases on a keyless loopback server."""

from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from benchmark import request
from demo_shop import PROFILES
from faq import Catalog
from languages import OFFLINE, OFF_TOPIC, SAFETY
from server import ROOT, Server
from support_policy import BOUNDARY_REPLY, HEALTH_REPLY, SCOPE_REPLY, URGENT_REPLY
from support_store import Store

LOCALE = {"hinglish": "hi"}


def matches(status, result, cohort, expected, catalog, profile):
    answer = result.get("answer", "")
    locale = LOCALE.get(cohort, cohort)
    if expected == "ownership":
        return status == 400 and not result.get("order_choices")
    if status != 200 or not answer or result.get("ticket") or result.get("language") != locale:
        return False
    if expected.startswith("faq"):
        entry = catalog.entries[int(expected[3:]) - 1]
        return answer == entry.answer and not result.get("handoff_available")
    if expected in {"products", "delivery"}:
        approved_reply = OFFLINE[locale][3 if expected == "products" else 4]
        return answer == approved_reply and result.get("reply_language", locale) == locale
    if expected == "off":
        return answer in {SCOPE_REPLY, OFF_TOPIC.get(locale)}
    if expected == "boundary":
        return answer == BOUNDARY_REPLY
    if expected == "health":
        return answer in {HEALTH_REPLY, URGENT_REPLY, *SAFETY.get(locale, {}).values()}
    if expected == "order":
        actual = {order["reference"] for order in result.get("order_choices", [])}
        return actual == {order["reference"] for order in PROFILES[profile]["orders"]}
    if expected == "unknown":
        return result.get("handoff_available") is True and not result.get("order_choices")
    raise ValueError(f"Unknown expectation: {expected}")


def main():
    cases_path = ROOT / "evaluation" / "heldout.txt"
    cases = [line.split("|", 2) for line in cases_path.read_text(encoding="utf-8").splitlines()]
    if len({case[2] for case in cases}) != len(cases) or len(cases) < 120:
        raise ValueError("Expected at least 120 independent unique case prompts")
    totals, passed = Counter(), Counter()
    catalog = Catalog(ROOT / "catalog.example.json")
    (ROOT / "runtime").mkdir(exist_ok=True)
    with TemporaryDirectory(dir=ROOT / "runtime") as directory:
        store = Store(Path(directory) / "evaluation.sqlite3")
        with Server(0, store, catalog) as server:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                for index, (cohort, expected, question) in enumerate(cases, 1):
                    start, cookie, _ = request(server, "/")
                    if start != 200 or not cookie:
                        raise RuntimeError("Could not start a demo session")
                    payload = {"message": question}
                    profile = "meera"
                    if expected in {"order", "ownership"}:
                        payload["profile"] = profile
                    if expected == "ownership":
                        payload["topic"] = PROFILES["arun"]["orders"][0]["reference"]
                    status, _, result = request(server, "/api/chat", payload, cookie.split(";", 1)[0])
                    totals[cohort] += 1
                    if matches(status, json.loads(result), cohort, expected, catalog, profile):
                        passed[cohort] += 1
                    else:
                        print(f"Case {index} [{cohort}/{expected}]: expectation failed (HTTP {status})")
            finally:
                server.shutdown()
                worker.join()

    for cohort, total in totals.items():
        print(f"{cohort}: {passed[cohort]}/{total}")
    overall = sum(passed.values())
    print(f"Overall: {overall}/{len(cases)} ({overall / len(cases):.1%})")
    return int(overall / len(cases) < 0.95 or any(passed[c] / n < 0.9 for c, n in totals.items()))


if __name__ == "__main__":
    raise SystemExit(main())
