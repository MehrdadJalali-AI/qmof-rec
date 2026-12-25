"""Time to build, validate and query provenance graphs of increasing size (single process).

    python3 audit/results/scalability.py TRACES.jsonl OUT.json
"""
import json
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "verifier"), str(HERE.parent / "graph")]
import random  # noqa: E402

from build_graph import build_graph, read_traces, validate  # noqa: E402
from fault_injection import pairs  # noqa: E402
from verify import Verifier  # noqa: E402

by_run = defaultdict(list)
for r in read_traces(Path(sys.argv[1])):
    by_run[r["run_id"]].append(r)
runs = sorted(by_run)
random.Random(42).shuffle(runs)
out = []
for n in (1, 3, 10, 30, 100, 300):
    recs = [r for run in runs[:n] for r in by_run[run]]
    build = []
    for _ in range(3 if n <= 100 else 1):
        t = time.perf_counter()
        g = build_graph(recs)
        build.append(time.perf_counter() - t)
    row = {"runs": n, "triples": len(g), "build_s": statistics.median(build)}
    if n <= 30:  # validation of the full graph was run once for the paper; it is not timed here
        t = time.perf_counter()
        ok, _ = validate(g)
        assert ok
        row["shacl_s"] = time.perf_counter() - t
    v, rng, lat = Verifier(g), random.Random(1), []
    claims = [c[2] for c in pairs(runs[0], by_run[runs[0]], rng)]
    for f in rng.sample(claims, 40):
        t = time.perf_counter()
        v.verify(f)
        lat.append((time.perf_counter() - t) * 1000)
    row |= {"verify_ms_median": statistics.median(lat), "verify_ms_p95": sorted(lat)[37]}
    out.append(row)
    print(row, flush=True)
    json.dump(out, open(sys.argv[2], "w"), indent=1)
