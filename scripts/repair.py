"""Rebuild model patches as clean unified diffs, the same way for every model.

    python repair.py DATA_DIR OUT_DIR

Models often write hunks with wrong line numbers or a bare "@@". For each hunk we take its
old side (context + '-' lines), find it in the original file (the oracle prompt carries the
full file), swap in the new side and regenerate the diff with difflib. A hunk that cannot be
found exactly is matched ignoring trailing whitespace, then ignoring all indentation-free
whitespace differences; if it still cannot be found, the file keeps the model's own text.
"""
import difflib, json, re, sys
from pathlib import Path


def oracle_files(text: str) -> dict[str, list[str]]:
    files = {}
    for m in re.finditer(r"\[start of (.+?)\]\n(.*?)\n\[end of \1\]", text, re.S):
        lines = []
        for ln in m.group(2).split("\n"):
            mm = re.match(r"^(\d+) ?(.*)$", ln)
            lines.append(mm.group(2) if mm else ln)
        files[m.group(1)] = lines
    return files


def split_files(patch: str):
    """[(path, [hunk_lines...]), ...] from a unified diff, tolerant of junk."""
    out, cur, hunk = [], None, None
    for ln in patch.split("\n"):
        if ln.startswith("--- "):
            continue
        if ln.startswith("+++ "):
            path = ln[4:].strip().split("\t")[0]
            path = path[2:] if path.startswith(("a/", "b/")) else path
            cur = (path, [])
            out.append(cur)
            hunk = None
            continue
        if cur is None or ln.startswith("diff --git") or ln.startswith("index "):
            continue
        if ln.startswith("@@"):
            hunk = []
            cur[1].append(hunk)
            continue
        if hunk is not None and (ln[:1] in (" ", "-", "+") or ln == ""):
            hunk.append(ln)
    return out


def find(block: list[str], lines: list[str], start: int, norm) -> int:
    nb = [norm(x) for x in block]
    nl = [norm(x) for x in lines]
    for i in range(start, len(lines) - len(block) + 1):
        if nl[i:i + len(block)] == nb:
            return i
    for i in range(0, min(start, len(lines) - len(block) + 1)):
        if nl[i:i + len(block)] == nb:
            return i
    return -1


NORMS = [lambda s: s, lambda s: s.rstrip(), lambda s: " ".join(s.split())]


def apply_hunks(lines: list[str], hunks) -> list[str] | None:
    new = list(lines)
    pos = 0
    for h in hunks:
        while h and h[-1] == "":
            h = h[:-1]
        old = [x[1:] if x else "" for x in h if not x.startswith("+")]
        rep = [x[1:] if x else "" for x in h if not x.startswith("-")]
        if not old:
            return None
        for norm in NORMS:
            i = find(old, new, pos, norm)
            if i >= 0:
                # keep the model's new lines, but reuse original text for unchanged context
                new = new[:i] + rep + new[i + len(old):]
                pos = i + len(rep)
                break
        else:
            return None
    return new


def repair(patch: str, files: dict[str, list[str]]) -> tuple[str, str]:
    parts = split_files(patch)
    if not parts:
        return patch, "unparsed"
    out, status = [], "repaired"
    for path, hunks in parts:
        if path not in files or not hunks:
            return patch, "kept"  # new file or unknown file: leave the model's patch alone
        new = apply_hunks(files[path], hunks)
        if new is None:
            return patch, "kept"
        d = difflib.unified_diff([l + "\n" for l in files[path]], [l + "\n" for l in new],
                                 f"a/{path}", f"b/{path}")
        out.append("".join(d))
    text = "".join(out)
    return (text, status) if text.strip() else (patch, "no_change")


def main() -> int:
    data, outdir = Path(sys.argv[1]), Path(sys.argv[2])
    outdir.mkdir(exist_ok=True, parents=True)
    oracle = {}
    for l in (data / "selected.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(l)
        oracle[r["instance_id"]] = oracle_files(r["text"])
    for f in sorted((data / "predictions").glob("*.jsonl")):
        stats = {}
        rows = []
        for l in f.read_text(encoding="utf-8").splitlines():
            r = json.loads(l)
            if r["model_patch"].strip():
                r["model_patch"], st = repair(r["model_patch"], oracle[r["instance_id"]])
            else:
                st = "empty"
            stats[st] = stats.get(st, 0) + 1
            r["repair"] = st
            rows.append(json.dumps(r))
        (outdir / f.name).write_text("\n".join(rows) + "\n", encoding="utf-8")
        print(f.name, stats)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
