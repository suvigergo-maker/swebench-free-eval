# swebench-free-eval

Temporary evaluation repo for a student competition project (smart model routing).
30 SWE-bench Verified tasks (stratified by difficulty), one shot per model with the
standard "oracle" prompt, three sizes of one free model family on OpenRouter:

- `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` (small)
- `nvidia/nemotron-3.5-super-vl:free` (medium)
- `nvidia/nemotron-3-ultra-550b-a55b:free` (large)

`predictions/*.jsonl` are the model patches. GitHub Actions runs the official SWE-bench
harness (prebuilt Docker images) per task and commits `results/results.json`.

`scripts/fetch.py` picks the tasks, `scripts/run.py` queries the models. This repo will be
deleted after the competition.
