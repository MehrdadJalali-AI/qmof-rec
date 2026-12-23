#!/usr/bin/env python3
"""Material-level statistics for the language-model experiments, and extraction quality.

Explanations of the same material by two models (or for several queries) are not independent,
so every interval and test here treats the material as the unit.

    python3 audit/results/clustered_tests.py --llama EXP_DIR --qwen EXP_QWEN_DIR [--out OUT.json]

EXP_DIR holds the explanations.jsonl written by audit/llm/experiment.py. The missing-gap codes and the
extraction codes are read from audit/coding/.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

CODING = Path(__file__).resolve().parents[1] / "coding"
CONDS = ["C1_bare", "C2_values", "C3_provenance", "C4_feedback"]


def sign_flip(diffs) -> float:
    """Exact two-sided sign-flip test on per-cluster differences (integers or floats)."""
    d = [x for x in diffs if x]
    if not d:
        return 1.0
    sums = Counter({0: 1})
    for x in d:
        new = Counter()
        for s, n in sums.items():
            new[round(s + x, 9)] += n
            new[round(s - x, 9)] += n
        sums = new
    t = abs(sum(d))
    return sum(n for s, n in sums.items() if abs(s) >= t - 1e-9) / 2 ** len(d)


def boot(clusters: list, stat, n: int = 10000, seed: int = 0) -> list[float]:
    rng = random.Random(seed)
    v = []
    while len(v) < n:
        x = stat([rng.choice(clusters) for _ in clusters])
        if x is not None:
            v.append(x)
    v.sort()
    return [v[int(.025 * n)], v[int(.975 * n) - 1]]


def missing_gap() -> dict:
    rows = list(csv.DictReader((CODING / "missing_gap_coding.csv").open(encoding="utf-8")))
    out = {}

    def compare(code, a, b, model=None, skip_uncertain=False):
        per = defaultdict(lambda: [0, 0])
        k = Counter()
        for r in rows:
            if model and not r["model"].startswith(model):
                continue
            hit = r["pass2"] == code and not (skip_uncertain and r["uncertainty_note"])
            for j, c in enumerate((a, b)):
                if r["condition"] == c:
                    per[r["qmof_id"]][j] += hit
                    k[j, "n"] += 1
                    k[j, "k"] += hit
        diffs = [x - y for x, y in per.values()]
        m = k[0, "n"] / len(per)
        ci = boot(diffs, lambda s: 100 * sum(s) / len(s) / m)
        return {"a": [k[0, "k"], k[0, "n"]], "b": [k[1, "k"], k[1, "n"]], "materials": len(per),
                "materials_with_difference": sum(d != 0 for d in diffs), "difference_points": 100 * sum(diffs) / len(diffs) / m,
                "ci95": ci, "p_sign_flip": sign_flip(diffs)}

    for m in (None, "llama", "qwen"):
        t = m or "both"
        out[f"misleading_row_vs_values_{t}"] = compare("misleading", "M1_row", "M2_values", m)
        out[f"misleading_row_vs_provenance_{t}"] = compare("misleading", "M1_row", "M3_provenance", m)
        out[f"disclosed_provenance_vs_values_{t}"] = compare("disclosed", "M3_provenance", "M2_values", m)
    out["misleading_row_vs_values_both_certain_only"] = compare("misleading", "M1_row", "M2_values", None, True)
    return out


def four_conditions(path: Path) -> dict:
    rows = [json.loads(line) for line in path.open(encoding="utf-8")]
    out = {"materials": len({r["qmof_id"] for r in rows})}
    for unit, key in (("recommendation", lambda r: (r["run"], r["rank"])), ("material", lambda r: r["qmof_id"])):
        cl = defaultdict(lambda: {c: [0, 0] for c in CONDS})
        for r in rows:
            cell = cl[key(r)][r["condition"]]
            cell[0] += sum(c["verdict"] != "supported" for c in r["claims"])
            cell[1] += len(r["claims"])
        cl = list(cl.values())

        def share(s, c):
            n = sum(x[c][1] for x in s)
            return 100 * sum(x[c][0] for x in s) / n if n else None

        for a, b in zip(CONDS[1:], CONDS):
            def diff(s, a=a, b=b):
                x, y = share(s, a), share(s, b)
                return None if x is None or y is None else x - y
            # exact permutation: swap the two conditions within clusters
            obs = abs(diff(cl))
            flips = [sum(1 for f in product((0, 1), repeat=len(cl))
                         if abs(diff([{a: x[b], b: x[a]} if g else x for x, g in zip(cl, f)])) >= obs - 1e-9)] if len(cl) <= 10 else None
            out[f"{a}-{b}|{unit}"] = {"difference": diff(cl), "ci95": boot(cl, diff), "clusters": len(cl),
                                     "p_exact": flips[0] / 2 ** len(cl) if flips else None}
        for c in CONDS:
            out[f"{c}|{unit}"] = {"share": share(cl, c), "ci95": boot(cl, lambda s, c=c: share(s, c))}
    return out


def extraction() -> dict:
    ref = list(csv.DictReader((CODING / "extraction_reference_statements.csv").open(encoding="utf-8")))
    ext = list(csv.DictReader((CODING / "extraction_claim_codes.csv").open(encoding="utf-8")))
    out = {"explanations": len({r["sample_id"] for r in ref}), "statements": len(ref), "claims": len(ext),
           "status": Counter(r["status"] for r in ref), "claim_codes": Counter(r["code"] for r in ext)}
    out["by_type"] = {t: Counter(r["status"] for r in ref if r["type"] == t) for t in sorted({r["type"] for r in ref})}
    for col in ("writer", "condition"):
        out[f"by_{col}"] = {w: {"statements": Counter(r["status"] for r in ref if r[col] == w),
                                "claims": Counter(r["code"] for r in ext if r[col] == w)} for w in sorted({r[col] for r in ref})}
    ids = sorted({r["sample_id"] for r in ref})
    R = {i: [r["status"] == "faithful" for r in ref if r["sample_id"] == i] for i in ids}
    X = {i: [r["code"] == "faithful" for r in ext if r["sample_id"] == i] for i in ids}
    ratio = lambda d: lambda s: 100 * sum(sum(d[i]) for i in s) / sum(len(d[i]) for i in s)
    out["recall"] = [ratio(R)(ids), boot(ids, ratio(R))]
    out["precision"] = [ratio(X)(ids), boot(ids, ratio(X))]
    out["contradicted_not_faithful"] = [sum(r["verdict"] == "contradicted" and r["code"] != "faithful" for r in ext),
                                        sum(r["verdict"] == "contradicted" for r in ext)]
    out["supported_not_faithful"] = [sum(r["verdict"] == "supported" and r["code"] != "faithful" for r in ext),
                                     sum(r["verdict"] == "supported" for r in ext)]
    return out


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--llama", type=Path, required=True)
    p.add_argument("--qwen", type=Path, required=True)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    d = {"missing_gap": missing_gap(), "llama3.1": four_conditions(a.llama / "explanations.jsonl"),
         "qwen2.5": four_conditions(a.qwen / "explanations.jsonl"), "extraction": extraction()}
    s = json.dumps(d, indent=1)
    if a.out:
        a.out.write_text(s + "\n", encoding="utf-8")
    print(s)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
