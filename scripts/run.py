"""One shot per (model, task): send the oracle prompt to an OpenRouter free model, save the patch.

    python run.py DATA_DIR [--models a,b,c] [--max-calls N]

Resumable: tasks already in predictions/<model>.jsonl are skipped. Stops on the daily limit.
"""
import argparse, json, os, re, sys, time, urllib.error, urllib.request
from pathlib import Path

MODELS = [
    "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
    "nvidia/nemotron-3.5-super-vl:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
]
URL = "https://openrouter.ai/api/v1/chat/completions"


def api_key() -> str:
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key and sys.platform == "win32":
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
            key = winreg.QueryValueEx(k, "OPENROUTER_API_KEY")[0]
    if not key:
        raise SystemExit("OPENROUTER_API_KEY not set")
    return key


def extract_patch(text: str) -> str:
    m = re.search(r"<patch>\s*(.*?)\s*</patch>", text, re.S)
    body = m.group(1) if m else text
    f = re.search(r"```(?:diff|patch)?\s*\n(.*?)```", body, re.S)
    if f:
        body = f.group(1)
    i = body.find("--- a/")
    if i < 0:
        i = body.find("diff --git")
    return (body[i:].rstrip() + "\n") if i >= 0 else ""


class DailyLimit(Exception):
    pass


def call(key: str, model: str, prompt: str) -> dict:
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}],
                       "max_tokens": 16000, "temperature": 0}).encode()
    req = urllib.request.Request(URL, body, {"Authorization": f"Bearer {key}",
                                             "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=900) as r:
        return json.load(r)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("data", type=Path)
    ap.add_argument("--models", default=",".join(MODELS))
    ap.add_argument("--max-calls", type=int, default=40)
    ap.add_argument("--tries", type=int, default=4)
    a = ap.parse_args()
    key = api_key()
    tasks = [json.loads(l) for l in (a.data / "selected.jsonl").read_text(encoding="utf-8").splitlines()]
    models = a.models.split(",")
    pred_dir = a.data / "predictions"; raw_dir = a.data / "raw"
    pred_dir.mkdir(exist_ok=True); raw_dir.mkdir(exist_ok=True)
    done = {}
    for m in models:
        p = pred_dir / (m.replace("/", "__").replace(":", "_") + ".jsonl")
        done[m] = {json.loads(l)["instance_id"] for l in p.read_text(encoding="utf-8").splitlines()} if p.exists() else set()
    calls = 0
    for t in tasks:  # interleave models so a partial run stays comparable
        for m in models:
            if t["instance_id"] in done[m]:
                continue
            if calls >= a.max_calls:
                print("max calls reached"); return 0
            for attempt in range(a.tries):
                calls += 1
                t0 = time.time()
                try:
                    resp = call(key, m, t["text"])
                    if "error" in resp:
                        raise RuntimeError(json.dumps(resp["error"])[:300])
                    break
                except urllib.error.HTTPError as e:
                    msg = e.read().decode(errors="replace")[:400]
                    print(f"  {m} {t['instance_id']} HTTP {e.code}: {msg}", flush=True)
                    if e.code == 429 and "per-day" in msg:
                        print("daily limit hit, stopping"); return 0
                    if e.code == 402 or (e.code == 429 and "credits" in msg.lower()):
                        print("limit/credits, stopping"); return 0
                    time.sleep(30 * (attempt + 1))
                except Exception as e:
                    print(f"  {m} {t['instance_id']} error: {e}", flush=True)
                    time.sleep(30 * (attempt + 1))
            else:
                print(f"  giving up on {m} {t['instance_id']} this run", flush=True)
                continue
            content = (resp["choices"][0]["message"].get("content") or "")
            patch = extract_patch(content)
            name = m.replace("/", "__").replace(":", "_")
            (raw_dir / f"{name}__{t['instance_id']}.json").write_text(json.dumps(resp), encoding="utf-8")
            with (pred_dir / f"{name}.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps({"instance_id": t["instance_id"], "model_name_or_path": m,
                                    "model_patch": patch}) + "\n")
            u = resp.get("usage", {})
            print(f"{m} {t['instance_id']} L{t['level']} {time.time()-t0:.0f}s "
                  f"in={u.get('prompt_tokens')} out={u.get('completion_tokens')} patch={'yes' if patch else 'NO'}", flush=True)
    print("all done"); return 0


if __name__ == "__main__":
    raise SystemExit(main())
