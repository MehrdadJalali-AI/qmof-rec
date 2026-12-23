"""How the tolerance for stated numbers trades rejected true statements against accepted wrong ones.

    python3 audit/results/value_tolerance.py TRACES.jsonl OUT.json

True statements: every traced density and band gap, rounded to 1, 2 or 3 decimals. Wrong statements: the value of
another material in the same shortlist, rounded to 2 decimals. A second rule accepts a number if it equals the
recorded value rounded to the number of decimals stated.
"""
import json
import sys
from collections import defaultdict

import numpy as np

lists = defaultdict(dict)
for line in open(sys.argv[1]):
    r = json.loads(line)
    if r["property"] in ("density", "band_gap") and r["raw_value"] is not None:
        lists[(r["run_id"], r["property"])][r["qmof_id"]] = r["raw_value"]
tol = np.round(np.logspace(-4, -1, 61), 6)
out = {"tolerance": tol.tolist()}
for prop in ("density", "band_gap"):
    mats, wrong = {}, set()
    for (run, p), v in lists.items():
        if p != prop:
            continue
        mats.update(v)
        wrong |= {(v[a], v[b]) for a in v for b in v if a != b}  # (actual, stated for another material)
    x = np.array(list(mats.values()))
    a, s = np.array(sorted(wrong)).T
    acc = lambda stated, actual, t: float((np.abs(stated - actual) <= np.maximum(t * actual, 1e-6)).mean())  # noqa: E731
    out[prop] = {"materials": len(x), "wrong_pairs": len(a),
                 "true_accepted": {d: [acc(np.round(x, d), x, t) for t in tol] for d in (1, 2, 3)},
                 "wrong_accepted": [acc(np.round(s, 2), a, t) for t in tol],
                 "rounding_rule": {d: {"true": 1.0, "wrong": float((np.round(s, d) == np.round(a, d)).mean())}
                                   for d in (1, 2, 3)},
                 "at_rule": {str(t): {**{f"true_{d}": acc(np.round(x, d), x, t) for d in (1, 2, 3)},
                                      "wrong_2": acc(np.round(s, 2), a, t)} for t in (0.005, 0.02)}}
json.dump(out, open(sys.argv[2], "w"))
for p in ("density", "band_gap"):
    print(p, {k: v for k, v in out[p].items() if k not in ("true_accepted", "wrong_accepted")})
