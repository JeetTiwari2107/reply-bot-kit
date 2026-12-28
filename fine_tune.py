"""Tune the final decoder block of an existing local Qwen3 model."""

import argparse
import json
from pathlib import Path
import time


def read_rows(path):
    with path.open(encoding="utf-8") as source:
        return [json.loads(line)["messages"] for line in source if line.strip()]


def prompt_ids(tokenizer, messages):
    prompt = tokenizer.apply_chat_template(messages[:-1], tokenize=False,
                                          add_generation_prompt=True, enable_thinking=False)
    return tokenizer.encode(prompt, add_special_tokens=False)


def training_sample(tokenizer, messages):
    prefix = prompt_ids(tokenizer, messages)
    target = tokenizer.encode(messages[-1]["content"], add_special_tokens=False)
    target += [tokenizer.eos_token_id]
    if len(prefix) + len(target) > 512:
        raise ValueError("Example exceeds 512 tokens")
    return prefix + target, [-100] * len(prefix) + target


def evaluate(model, tokenizer, rows, torch, device):
    model.eval()
    matched = correct_route = 0
    elapsed = 0
    for messages in rows:
        prefix = prompt_ids(tokenizer, messages)
        ids = torch.tensor([prefix], device=device)
        started = time.perf_counter()
        with torch.inference_mode():
            result = model.generate(ids, attention_mask=torch.ones_like(ids),
                                    max_new_tokens=100, do_sample=False,
                                    pad_token_id=tokenizer.eos_token_id)
        elapsed += time.perf_counter() - started
        expected = json.loads(messages[-1]["content"])
        try:
            output = json.loads(tokenizer.decode(result[0, len(prefix):], skip_special_tokens=True).strip())
        except ValueError:
            continue
        if isinstance(output, dict):
            matched += output == expected
            correct_route += output.get("offer_handoff") is expected["offer_handoff"]
    return {"rows": len(rows), "exact_matches": matched, "correct_handoff_flags": correct_route,
            "mean_reply_ms": round(elapsed * 1000 / len(rows), 2)}


def fine_tune(args):
    import torch
    from safetensors.torch import save_file
    from transformers import AutoModelForCausalLM, AutoTokenizer

    if args.out.exists():
        raise SystemExit("Output directory already exists. Choose a new path.")
    if not (args.model / "model.safetensors").is_file():
        raise SystemExit("Choose a local Qwen3 model directory with model.safetensors.")
    torch.manual_seed(17)
    tokenizer = AutoTokenizer.from_pretrained(args.model, local_files_only=True, trust_remote_code=False)
    model = AutoModelForCausalLM.from_pretrained(args.model, local_files_only=True,
                                               trust_remote_code=False, use_safetensors=True)
    if model.config.model_type != "qwen3":
        raise SystemExit("This tuning script expects a Qwen3 base model.")
    model.to(args.device)
    model.requires_grad_(False)
    block = model.model.layers[-1]
    block.requires_grad_(True)
    train = read_rows(args.data / "train.jsonl")
    validation = read_rows(args.data / "validation.jsonl")
    if not train or not validation:
        raise SystemExit("Both example splits must contain at least one row.")
    before = evaluate(model, tokenizer, validation, torch, args.device)
    optimizer = torch.optim.AdamW(block.parameters(), lr=1e-5)
    model.train()
    for _ in range(args.epochs):
        for index in torch.randperm(len(train)).tolist():
            ids, labels = training_sample(tokenizer, train[index])
            optimizer.zero_grad()
            result = model(input_ids=torch.tensor([ids], device=args.device),
                           labels=torch.tensor([labels], device=args.device), use_cache=False)
            result.loss.backward()
            optimizer.step()
    after = evaluate(model, tokenizer, validation, torch, args.device)
    args.out.mkdir(parents=True)
    save_file({key: value.detach().cpu().contiguous() for key, value in block.state_dict().items()},
              str(args.out / "last-block.safetensors"))
    report = {"method": "supervised tuning of final decoder block", "before": before, "after": after}
    summary = json.dumps(report, indent=2)
    (args.out / "report.json").write_text(summary + "\n", encoding="utf-8")
    print(summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--epochs", type=int, choices=(1, 2, 3), default=1)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    fine_tune(parser.parse_args())


if __name__ == "__main__":
    main()
