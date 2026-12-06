"""Merge per-task harness reports into results/results.json and a markdown table."""
import json, sys
from pathlib import Path

reports = Path(sys.argv[1])  # folder with downloaded artifacts
levels = dict(l.split() for l in Path("instances.txt").read_text().split("\n") if l.strip())
out: dict[str, dict[str, str]] = {}
for f in reports.rglob("*.json"):
    for line in f.read_text().splitlines():
        if line.strip():
            r = json.loads(line)
            out.setdefault(r["instance_id"], {})[r["model"]] = r["status"]
models = sorted({m for v in out.values() for m in v})
Path("results").mkdir(exist_ok=True)
Path("results/results.json").write_text(json.dumps(out, indent=1, sort_keys=True))
def label(m: str) -> str:
    return m.split("/")[1].split(":")[0] + (" raw" if m.endswith("[raw]") else "")


lines = ["| task | level | " + " | ".join(label(m) for m in models) + " |",
         "|---|---:|" + "---|" * len(models)]
for iid in sorted(out, key=lambda i: (levels.get(i, "9"), i)):
    lines.append(f"| {iid} | {levels.get(iid, '?')} | " + " | ".join(out[iid].get(m, "-") for m in models) + " |")
tot = [sum(out[i].get(m) == "resolved" for i in out) for m in models]
lines.append("| **resolved** | | " + " | ".join(f"**{t}/{len(out)}**" for t in tot) + " |")
Path("results/results.md").write_text("\n".join(lines) + "\n")
print("\n".join(lines))
