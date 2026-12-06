# swebench-free-eval

Temporary evaluation repo for a student competition project (smart model routing).
30 SWE-bench Verified tasks (stratified by difficulty), one shot per model with the
standard "oracle" prompt, three sizes of one free model family on OpenRouter:

- `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` (small)
- `nvidia/nemotron-3.5-super-vl:free` (medium)
- `nvidia/nemotron-3-ultra-550b-a55b:free` (large)

`predictions_raw/*.jsonl` are the model outputs as written; `predictions/*.jsonl` are the same
patches rebuilt as clean unified diffs by `scripts/repair.py` (same procedure for every
model: find each hunk's old side in the original file, regenerate the diff; field `repair`
says what happened). The evaluation uses `predictions/`. GitHub Actions runs the official SWE-bench
harness (prebuilt Docker images) per task and commits `results/results.json`.

`scripts/fetch.py` picks the tasks, `scripts/run.py` queries the models. This repo will be
deleted after the competition.
