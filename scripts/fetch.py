"""Fetch SWE-bench Verified rows, pick 30 by difficulty, fetch their oracle prompts."""
import json, random, sys, time, urllib.parse, urllib.request
from pathlib import Path

OUT = Path(sys.argv[1])
API = "https://datasets-server.huggingface.co"
LEVEL = {"<15 min fix": 1, "15 min - 1 hour": 2, "1-4 hours": 3, ">4 hours": 4}
PICK = {1: 9, 2: 9, 3: 9, 4: 3}


def get(url):
    for i in range(5):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return json.load(r)
        except Exception as e:
            print("retry", i, e, file=sys.stderr)
            time.sleep(3 * (i + 1))
    raise SystemExit(f"failed: {url}")


rows = []
for off in range(0, 500, 100):
    d = get(f"{API}/rows?dataset=princeton-nlp/SWE-bench_Verified&config=default&split=test&offset={off}&length=100")
    rows += [r["row"] for r in d["rows"]]
print("verified rows", len(rows))
by = {}
for r in rows:
    by.setdefault(LEVEL[r["difficulty"]], []).append(r)
rng = random.Random(7)
chosen = []
for lvl, n in PICK.items():
    pool = sorted(by[lvl], key=lambda r: r["instance_id"])
    rng.shuffle(pool)
    chosen.append((lvl, n, pool))
CAP = 200_000  # characters (~60k tokens) for levels 1-3; level 4 has only 3 tasks, keep all
with (OUT / "selected.jsonl").open("w", encoding="utf-8") as f:
  for lvl, n, pool in chosen:
    got = 0
    for r in pool:
        if got == n:
            break
        where = urllib.parse.quote(f"\"instance_id\"='{r['instance_id']}'")
        d = get(f"{API}/filter?dataset=princeton-nlp/SWE-bench_oracle&config=default&split=test&where={where}&length=1")
        if not d["rows"]:
            print("no oracle for", r["instance_id"], file=sys.stderr)
            continue
        o = d["rows"][0]["row"]
        if lvl < 4 and len(o["text"]) > CAP:
            print("skip, too long", r["instance_id"], len(o["text"]))
            continue
        got += 1
        f.write(json.dumps({"instance_id": r["instance_id"], "repo": r["repo"], "level": lvl,
                            "difficulty": r["difficulty"], "text": o["text"]}) + "\n")
        print(lvl, r["instance_id"], len(o["text"]))
