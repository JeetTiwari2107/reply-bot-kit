# Supervised tuning experiment

The experiment adapts the last decoder block of a pretrained Qwen3-0.6B model. It uses the fictional Pebble Pantry catalog. The runtime chatbot still keeps order lookups, privacy checks and ticket creation in server code.

Run `python -B prepare_tuning.py` to export 51 training and 20 validation conversations to `runtime/tuning/`. The two splits contain distinct questions, and many share approved answers by design. They cover FAQ paraphrases, refusals, requests that should offer staff, and a few Hindi, Bengali and Tamil examples. This is an initial experiment, so test new questions and languages before making quality claims.

The optional trainer uses PyTorch, Transformers, and Safetensors. It reads model files from a local directory, disables remote model code, and uses a single CPU epoch by default. The [upstream model files](https://huggingface.co/Qwen/Qwen3-0.6B/tree/main) total about 1.52 GB and require download approval.

After the model files are available locally, run:

```powershell
python -B fine_tune.py --model runtime/qwen3-0.6b --data runtime/tuning --out runtime/tuning-run-1
```

The report compares base and tuned outputs on the held-out questions. It records exact response matches, the correct handoff flags and mean reply latency. The output only includes the changed decoder block and its report. Assess quality and local latency before serving those weights. Runtime data and generated weights stay in the ignored `runtime/` directory.
