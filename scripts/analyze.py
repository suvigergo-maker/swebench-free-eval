"""Solve rate per model and level, and the cost of fixed vs. level-routed picks.

    python analyze.py results/results.json instances.txt

Run cost units 1 / 4 / 8 (nano / super / ultra as local-small / medium / large, as in the
team repo's DEFAULT_RUN_COST). A failed pick costs L units of developer time; L comes from
the error-cost model (T-117): ~550 / 1,460 / 3,790 units. "routed by level" picks, for each
human difficulty level, the model with the lowest in-sample cost: an optimistic ceiling.
"""
import json, sys
from collections import defaultdict

ORDER = ["nemotron-3-nano", "nemotron-3.5-super", "nemotron-3-ultra"]
COST = {"nemotron-3-nano": 1.0, "nemotron-3.5-super": 4.0, "nemotron-3-ultra": 8.0}
PENALTIES = [40, 550, 1460, 3790]


def short(m: str) -> str:
    return next(k for k in ORDER if k in m)


RAW = "--raw" in sys.argv
sys.argv = [a for a in sys.argv if a != "--raw"]
res = json.load(open(sys.argv[1]))
# keep one variant: repaired diffs (default) or the models' raw diffs
res = {t: {m: s for m, s in v.items() if m.endswith("[raw]") == RAW} for t, v in res.items()}
level = dict(l.split() for l in open(sys.argv[2]) if l.strip())
# only tasks every model was scored on
tasks = [t for t, v in res.items() if {short(m) for m in v} == set(ORDER)]
ok = {t: {short(m): s == "resolved" for m, s in res[t].items()} for t in tasks}
print(f"{len(tasks)} tasks scored by all three models\n")
print("| level | n | " + " | ".join(ORDER) + " |")
print("|---|---:|" + "---:|" * len(ORDER))
by = defaultdict(list)
for t in tasks:
    by[level[t]].append(t)
for lv in sorted(by) + ["all"]:
    ts = tasks if lv == "all" else by[lv]
    print(f"| {lv} | {len(ts)} | " + " | ".join(f"{sum(ok[t][m] for t in ts)}/{len(ts)}" for m in ORDER) + " |")


def cost(pick, L):
    return sum(COST[pick(t)] + (0 if ok[t][pick(t)] else L) for t in tasks) / len(tasks)


print("\nAverage cost per task, units (run + L per unsolved task)\n")
print("| strategy | " + " | ".join(f"L={L}" for L in PENALTIES) + " |")
print("|---|" + "---:|" * len(PENALTIES))
for m in ORDER:
    print(f"| always {m} | " + " | ".join(f"{cost(lambda t, m=m: m, L):.0f}" for L in PENALTIES) + " |")
cells = []
for L in PENALTIES:
    best = {lv: min(ORDER, key=lambda m: sum(COST[m] + (0 if ok[t][m] else L) for t in ts)) for lv, ts in by.items()}
    cells.append(f"{cost(lambda t: best[level[t]], L):.0f}")
print("| routed by level (in-sample) | " + " | ".join(cells) + " |")
hind = lambda t: next((m for m in ORDER if ok[t][m]), ORDER[0])
print("| hindsight | " + " | ".join(f"{cost(hind, L):.0f}" for L in PENALTIES) + " |")
