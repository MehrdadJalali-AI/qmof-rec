"""What the published utility rests on, for every QMOF record and query.

    python3 audit/results/evidence_anatomy.py OUT.json

Uses QMOF-Rec's own scoring code (score_record) and weights; changes nothing. For each query it reports
  * utility weight by evidence type, with and without a band gap;
  * how many distinct utility values the catalogue takes;
  * the share of utility variance explained by density alone, by the band gap alone, and by both;
  * what masking a missing band gap does compared with an observed but unsuitable gap.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "audit" / "verifier")]
import run_final_diversity_aware_masked_protocol as P  # noqa: E402
from evidence import finite, load_metadata  # noqa: E402


def explained(y: np.ndarray, groups: list) -> float:
    """Share of the variance of y between groups (eta squared)."""
    idx = {}
    for i, g in enumerate(groups):
        idx.setdefault(g, []).append(i)
    return float(sum(len(v) * (y[v].mean() - y.mean()) ** 2 for v in idx.values()) / ((y - y.mean()) ** 2).sum())


def main(out: str) -> None:
    cfg = json.loads((ROOT / "configs" / "final_scenario_rules.json").read_text())
    meta = [{**r, "band_gap": finite(r.get("band_gap")), "density": finite(r.get("density"))}
            for r in load_metadata().values()]
    ranges = P.physical_ranges(meta)
    gap = np.array([np.nan if r["band_gap"] is None else r["band_gap"] for r in meta])
    rho = np.array([r["density"] for r in meta])
    miss = np.isnan(gap)
    dens_bin = ["<1.0" if d < 1 else "1.0-1.5" if d < 1.5 else "1.5-1.8" if d < 1.8 else "1.8-2.0" if d < 2 else ">=2.0"
                for d in rho]
    gap_bin = ["missing" if m else "<1.0" if g < 1 else "1.0-3.5" if g < 3.5 else ">=3.5" for g, m in zip(gap, miss)]
    res = {"n": len(meta), "missing_gap": int(miss.sum()),
           "missing_gap_by_density_bin": {b: [sum(m for m, d in zip(miss, dens_bin) if d == b), dens_bin.count(b)]
                                          for b in sorted(set(dens_bin))}, "queries": {}}
    res["missing_gap_by_density_bin"] = {k: [int(a), b] for k, (a, b) in res["missing_gap_by_density_bin"].items()}
    for q in cfg["query_scenarios"]:
        w = P.dynamic_weight_engine.generate_weights(q["query"])
        nw = {k: float(v) for k, v in P.normalize_weights(w).items()}
        scored = [P.score_record(r, q["query_id"], q["query"], w, ranges) for r in meta]
        y = np.array([s["relevance_score"] for s in scored])
        unsuitable = (np.array([s["band_gap_score"] for s in scored]) == 0.5) & ~miss
        # same record, band gap unknown versus known-but-unsuitable: only the band-gap term changes
        wb = q["normalized_weights"]["band_gap"]
        other = np.array([(s["relevance_score"] * (1 - (0 if not m else wb)) - (0 if m else wb * s["band_gap_score"]))
                          / (1 if m else 1) for s, m in zip(scored, miss)])
        # utility of each missing-gap record if the gap were observed with score 0.5 / 1.0 or taken as 0.0
        if_bad, if_good, if_zero = other + wb * 0.5, other + wb, other
        order = np.sort(y)[::-1]
        thr = order[99]
        res["queries"][q["query_id"]] = {
            "weights": q["normalized_weights"], "engine_weights": nw, "distinct_utilities": len(set(np.round(y, 10))),
            "largest_tie": Counter(np.round(y, 10)).most_common(1)[0][1],
            "ties_at_best": int((y >= order[0] - 1e-10).sum()),
            "eta_density": explained(y, dens_bin), "eta_gap": explained(y, gap_bin),
            "eta_both": explained(y, list(zip(dens_bin, gap_bin))),
            "mean_missing": float(y[miss].mean()), "mean_unsuitable": float(y[unsuitable].mean()),
            "mean_suitable": float(y[~miss & ~unsuitable].mean()), "n_unsuitable": int(unsuitable.sum()),
            "masked_minus_unsuitable": float((y - if_bad)[miss].mean()),
            "share_masked_above_unsuitable": float(((y - if_bad)[miss] > 1e-12).mean()),
            "masked_minus_zero": float((y - if_zero)[miss].mean()),
            "masked_minus_suitable": float((y - if_good)[miss].mean()),
            "threshold_top100": float(thr), "missing_at_or_above_top100": int((y[miss] >= thr - 1e-12).sum()),
            "all_at_or_above_top100": int((y >= thr - 1e-12).sum()),
            "utility": [round(float(v), 6) for v in y]}
    res["gap"] = [None if m else float(g) for g, m in zip(gap, miss)]
    res["density"] = [float(d) for d in rho]
    Path(out).write_text(json.dumps(res))
    for k, v in res["queries"].items():
        print(k, {a: (round(b, 4) if isinstance(b, float) else b) for a, b in v.items() if a != "utility"})
    print({k: v for k, v in res.items() if k not in ("queries", "gap", "density")})


if __name__ == "__main__":
    main(sys.argv[1])
