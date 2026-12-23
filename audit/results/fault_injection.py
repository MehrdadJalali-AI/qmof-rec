"""Controlled fault injection: which false statements does the verifier catch, and which trace component does it need?

    python3 audit/results/fault_injection.py TRACES.jsonl OUT.json [--per-fault 100] [--jobs 3]

Claims are generated as pairs from raw trace records (never from the graph): a true statement and the same statement
with one fault injected. They enter the verifier as frames, so claim extraction plays no part. Each claim is checked
against the full graph of its run and against graphs with one group of trace information removed. Because truth comes
from the same records as the graph, this tests whether the verifier behaves as designed, not agreement with people.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "verifier"), str(HERE.parent / "graph")]
from build_graph import QA, PROV, build_graph, read_traces  # noqa: E402
from claims import ClaimFrame  # noqa: E402
from evidence import strip_tracing  # noqa: E402
from rdflib import RDF, Graph  # noqa: E402
from verify import Verifier  # noqa: E402

COMPONENTS = {
    "evidence types": {QA.evidenceType, QA.standsInFor},
    "source fields": {QA.sourceField},
    "rules, inputs, fallbacks": {QA.missingInput, QA.fallbackPolicy},  # and the transformations themselves
    "ranking-use flags": {QA.usedInRanking, QA.usedInDiversity},
    "availability": {QA.availability},
}


def without(g: Graph, component: str) -> Graph:
    drop = COMPONENTS[component]
    tx = set(g.subjects(RDF.type, QA.Transformation)) if component.startswith("rules") else set()
    out = Graph()
    for s, p, o in g:
        if p in drop or s in tx or (p == PROV.wasGeneratedBy and o in tx):
            continue
        if component == "ranking-use flags" and p == PROV.used and (s, RDF.type, QA.RecommendationRun) in g:
            continue
        out.add((s, p, o))
    return out


def pairs(run: str, recs: list[dict], rng: random.Random) -> list[tuple[str, bool, ClaimFrame, str]]:
    """(fault, is_true, frame, verdict the design calls for) for one run."""
    by = defaultdict(dict)
    for r in recs:
        by[r["qmof_id"]][r["property"]] = r
    out = []

    def add(fault, true, false, expected="contradicted"):
        for ok, (kind, mats, prop, args) in ((True, true), (False, false)):
            out.append((fault, ok, ClaimFrame(kind, list(mats), prop, dict(args), run=run),
                        "supported" if ok else expected))

    ids = sorted(by)
    for q in ids:
        d, g = by[q]["density"], by[q]["band_gap"]
        rho, gap = d["raw_value"], g["raw_value"]
        factor = 1 + rng.choice([-1, 1]) * rng.uniform(0.02, 0.5)
        val = lambda x, u: {"value": x, "unit": u, "approx": False}  # noqa: E731
        add("Wrong number", ("value", [q], "density", val(rho, "g/cm3")),
            ("value", [q], "density", val(rho * factor, "g/cm3")))
        add("Wrong unit", ("value", [q], "density", val(rho * 1000, "kg/m3")),
            ("value", [q], "density", val(rho, "kg/m3")))
        r = d["rank"]
        add("Wrong rank", ("rank", [q], None, {"rank": r}), ("rank", [q], None, {"rank": r % 5 + 1}))
        other = rng.choice([x for x in ids if x != q])
        hi, lo = sorted((q, other), key=lambda x: -by[x]["density"]["raw_value"])
        if by[hi]["density"]["raw_value"] > by[lo]["density"]["raw_value"]:
            add("Reversed comparison", ("compare", [hi, lo], "density", {"op": "gt", "delta": 0.0}),
                ("compare", [lo, hi], "density", {"op": "gt", "delta": 0.0}))
        add("Proxy called a measurement",
            ("evidence_type", [q], "stability", {"type": "HeuristicProxy", "target": "score", "input": "density"}),
            ("evidence_type", [q], "stability", {"type": "Experimental", "target": "score"}))
        add("Rule called a trained model",
            ("evidence_type", [q], "semantic_relevance", {"type": "HeuristicProxy", "target": "score"}),
            ("evidence_type", [q], "semantic_relevance", {"type": "Predicted", "target": "score"}))
        if gap is not None:
            add("Calculation called a measurement", ("evidence_type", [q], "band_gap", {"type": "Computed"}),
                ("evidence_type", [q], "band_gap", {"type": "Experimental"}))
            add("Wrong functional", ("evidence_type", [q], "band_gap", {"type": "Computed", "functional": "HSE06"}),
                ("evidence_type", [q], "band_gap", {"type": "Computed", "functional": "PBE"}))
        else:
            add("Missing value given as 0 eV", ("missing_not_ranked", [q], "band_gap", {}),
                ("value", [q], "band_gap", val(0.0, "eV")), "insufficient_evidence")
            add("Wrong fallback value",
                ("proxy_input_replaced", [q], "band_gap", {"proxy": "proxy_a", "value": 0.0}),
                ("proxy_input_replaced", [q], "band_gap", {"proxy": "proxy_a", "value": 2.0}))
            # the true partner is the same statement about a material whose band gap was observed
            seen = [x for x in ids if by[x]["band_gap"]["raw_value"] is not None]
            if seen:
                x = rng.choice(seen)
                add("Fallback called an observed input", ("used_observed", [x], "band_gap", {}),
                    ("used_observed", [q], "band_gap", {}))
                add("Masked score called used", ("used_in_ranking", [x], "band_gap", {}),
                    ("used_in_ranking", [q], "band_gap", {}))
    return out


def check(job):
    run, recs, claims = job
    full = build_graph(recs)
    graphs = {"full": full, **{f"no {c}": without(full, c) for c in COMPONENTS}, "no tracing": strip_tracing(full)}
    rows = []
    for cond, g in graphs.items():
        v = Verifier(g)
        rows += [(f, ok, cond, exp, v.verify(fr).verdict) for f, ok, fr, exp in claims]
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("traces", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--per-fault", type=int, default=100)
    ap.add_argument("--jobs", type=int, default=3)
    a = ap.parse_args()
    by_run = defaultdict(list)
    for r in read_traces(a.traces):
        by_run[r["run_id"]].append(r)
    rng = random.Random(42)
    pool = defaultdict(list)
    for run in sorted(by_run):
        items = pairs(run, by_run[run], rng)
        for t, f in zip(items[::2], items[1::2]):
            pool[t[0]].append((run, t, f))
    jobs = defaultdict(list)
    for fault, items in pool.items():
        for run, t, f in rng.sample(items, min(a.per_fault, len(items))):
            jobs[run] += [t, f]
    counts = defaultdict(lambda: defaultdict(int))
    with Pool(a.jobs) as p:
        for rows in p.imap_unordered(check, [(r, by_run[r], c) for r, c in jobs.items()], chunksize=4):
            for fault, ok, cond, exp, got in rows:
                c = counts[f"{fault}|{cond}|{'true' if ok else 'false'}"]
                c["n"] += 1
                c["as_designed"] += got == exp
                c[got] += 1
    a.out.write_text(json.dumps({"per_fault": {k: len(v) for k, v in pool.items()}, "runs": len(jobs),
                                 "counts": counts}, indent=1))


if __name__ == "__main__":
    main()
