"""Export reviewed fictional FAQ examples for supervised tuning of a pretrained model."""

import argparse
import json
from pathlib import Path

from faq import words
import languages
import support_policy as policy

ROOT = Path(__file__).resolve().parent
RULES = (
    "You support this shop. Use only the approved answer included here. "
    "Return a JSON object with answer (a short string) and offer_handoff (a boolean). "
    "Offer a human for unresolved shop problems. Never claim a ticket was created."
)


def row(question, answer, offer=False):
    if policy.has_private_text(question) or policy.has_private_text(answer):
        raise ValueError("Remove private details from tuning examples")
    return {"messages": [
        {"role": "system", "content": RULES + "\nApproved answer: " + answer},
        {"role": "user", "content": question},
        {"role": "assistant", "content": json.dumps({"answer": answer, "offer_handoff": offer},
                                                   ensure_ascii=False)},
    ]}


def splits(catalog):
    train, validation = [], []
    for entry in catalog["entries"]:
        examples = entry.get("examples", [])
        if len(examples) < 2:
            raise ValueError("Add at least two distinct examples per FAQ")
        train.extend(row(q, entry["answer"]) for q in [entry["question"], *examples[:-1]])
        validation.append(row(examples[-1], entry["answer"]))
    negatives = catalog["out_of_scope_examples"]
    train.extend(row(q, policy.SCOPE_REPLY) for q in negatives[:-2])
    validation.extend(row(q, policy.SCOPE_REPLY) for q in negatives[-2:])
    train.extend([
        row("My order hasn't arrived", policy.ORDER_OFFER, True),
        row("I received a damaged packet", policy.ORDER_OFFER, True),
        row("Do you have a gift subscription?", policy.UNANSWERED_REPLY, True),
        row("I am allergic to nuts. Is this safe?", policy.HEALTH_REPLY),
    ])
    validation.extend([
        row("I still haven't received my parcel", policy.ORDER_OFFER, True),
        row("Do you have subscriptions for businesses?", policy.UNANSWERED_REPLY, True),
        row("Would this be safe for someone with an allergy?", policy.HEALTH_REPLY),
    ])
    for language, first, second in (
        ("hi", "क्या बेचते हैं?", "डिलीवरी कब आएगा?"),
        ("bn", "কোন স্ন্যাকস আছে?", "ডেলিভারি কত দিন লাগে?"),
        ("ta", "என்ன தின்பண்டங்கள் கிடைக்கும்?", "டெலிவரி எத்தனை நாட்கள்?"),
    ):
        # These prompts have explicit approved targets independent of runtime matching.
        train.append(row(first, languages.local_faq(languages.PRODUCTS_QUESTION, language)))
        validation.append(row(second, languages.local_faq(languages.DELIVERY_QUESTION, language)))
    all_prompts = [words(item["messages"][1]["content"]) for item in train + validation]
    if len(set(all_prompts)) != len(all_prompts):
        raise ValueError("Duplicate prompts between tuning or validation examples")
    return train, validation


def export(output):
    catalog = json.loads((ROOT / "catalog.example.json").read_text(encoding="utf-8"))
    train, validation = splits(catalog)
    output.mkdir(parents=True, exist_ok=True)
    for name, rows in (("train", train), ("validation", validation)):
        file = output / (name + ".jsonl")
        file.write_text("".join(json.dumps(item, ensure_ascii=False) + "\n" for item in rows),
                        encoding="utf-8")
    return len(train), len(validation)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "runtime" / "tuning")
    args = parser.parse_args()
    train, validation = export(args.out)
    print(f"Training examples: {train}. Validation examples: {validation}.")


if __name__ == "__main__":
    main()
