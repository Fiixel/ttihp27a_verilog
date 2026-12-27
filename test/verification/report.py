"""Report every Verilator point, preserving raw counts and constant exceptions."""
from collections import defaultdict
from pathlib import Path
import re

root = Path(__file__).resolve().parents[2]
out = root / "test/sim_build/coverage"
sources = {str(p.relative_to(root)): p.read_text().splitlines()
           for p in (root / "src").glob("*.v")}
seen = set()
counts = defaultdict(list)
missing = []
details = []
for row in (out / "coverage.dat").read_text().splitlines():
    if not row.startswith("C '"):
        continue
    metadata, hits = row[3:].rsplit("' ", 1)
    fields = dict(item.split("\x02", 1) for item in metadata.split("\x01") if item)
    filename = fields["f"]
    source = sources[filename]
    seen.add(filename)
    kind, point = fields["t"], fields["o"]
    line = int(fields["l"])
    # These are the constants asserted in properties.vh. Never waive a line
    # or branch, or other expressions on the same line.
    constant = filename == "src/project.v" and ((
        kind == "toggle" and re.fullmatch(r"uio_(out|oe)\[[4-7]\]:(0->1|1->0)", point)
    ) or (
        kind == "expr" and source[line-1].strip() ==
        "wire _unused = &{ena, ui_in[7:5], uio_in[7:4], 1'b0};"
        and point.endswith("=> 1")
    ))
    status = "hit" if int(hits) else "constant" if constant else "MISS"
    counts[kind].append(status)
    details.append(f"{filename}:{line}:{fields['n']} {kind} {hits} {status} {point}")
    if status == "MISS":
        missing.append(details[-1])

if seen != sources.keys():
    raise ValueError(f"Uninstrumented sources: {sources.keys() - seen}")
if not {"line", "branch", "expr", "toggle"} <= counts.keys():
    raise ValueError("Missing coverage categories")
summary = []
for kind, points in sorted(counts.items()):
    hit = points.count("hit")
    total = len(points)
    reachable = total - points.count("constant")
    summary.append(f"{kind:8} {hit}/{total} ({hit/total:.2%}) raw, "
                   f"{hit}/{reachable} ({hit/reachable:.2%}) excluding constants")
report = "\n".join(summary + [""] + details) + "\n"
(out / "report.txt").write_text(report)
print("\n".join(summary + missing))
if missing:
    raise SystemExit(1)
