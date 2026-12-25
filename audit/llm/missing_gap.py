"""Does provenance change how a model describes a recommendation whose band gap is missing?

The main experiment (experiment.py) contains no recommendation with a missing band gap. This one uses only
such recommendations: --n materials drawn at random (fixed seed) from all selections with a missing HSE06 gap,
each in the first run (by run id) that selected it. The model writes one explanation per condition:

    M1 row         - the ranking row as published: an empty band_gap cell next to band_gap_score 0.0
    M2 values      - the same values, with the band gap stated as missing
    M3 provenance  - plus availability, evidence type, rule, fallback and use in ranking

    python3 audit/llm/missing_gap.py TRACES.jsonl --out DIR --provider ollama [--model MODEL]

It only writes explanations. How each one treats the band gap is coded afterwards from the text.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from experiment import RANKINGS, SYSTEM, provenance_block, query_texts, values_block  # noqa: E402
from build_graph import build_graph, read_traces  # noqa: E402
from providers import CachedLLM, make_provider  # noqa: E402
from verify import Verifier  # noqa: E402

COLUMNS = ["rank", "qmof_id", "formula", "band_gap", "density", "semantic_score", "band_gap_score", "density_score",
           "stability_score", "final_score"]
CONDITIONS = ["M1_row", "M2_values", "M3_provenance"]


def select(records: list[dict], n: int, seed: int = 42) -> list[tuple[str, str]]:
    """(run_id, qmof_id) pairs, one per material, for materials selected with a missing band gap."""
    first: dict[str, str] = {}
    for r in sorted(records, key=lambda r: r["run_id"]):
        if r["property"] == "band_gap" and r["availability"] == "missing":
            first.setdefault(r["qmof_id"], r["run_id"])
    return [(first[q], q) for q in random.Random(seed).sample(sorted(first), n)]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("traces", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--provider", default="ollama")
    ap.add_argument("--model")
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--workers", type=int, default=1, help="parallel requests")
    args = ap.parse_args(argv)

    provider = make_provider(args.provider, args.model)
    name = provider.model.replace(":", "_")
    llm = CachedLLM(provider, args.out / f"cache_{name}.jsonl")
    records = read_traces(args.traces)
    by_pick = defaultdict(list)
    for r in records:
        by_pick[(r["run_id"], r["qmof_id"])].append(r)
    rows = {(f"{r['query_id']}|seed{r['seed']}|{r['method']}", r["qmof_id"]): r
            for r in csv.DictReader(RANKINGS.open(encoding="utf-8"))}
    queries = query_texts()

    jobs = []
    for run, qid in select(records, args.n):
        recs, row = by_pick[(run, qid)], rows[(run, qid)]
        v, rank = Verifier(build_graph(recs)), recs[0]["rank"]
        table = ",".join(COLUMNS) + "\n" + ",".join(row[c] for c in COLUMNS)
        values = values_block(v, qid, run, rank)
        facts = {"M1_row": table, "M2_values": values,
                 "M3_provenance": f"{values}\n\nProvenance of these values (from the audit graph):\n"
                                  f"{provenance_block(v, qid, run)}"}
        for cond in CONDITIONS:
            user = (f"Query: \"{queries[recs[0]['query_id']]}\"\nRecommended material: {qid} "
                    f"({recs[0]['formula']}).\n\nRecommender output:\n{facts[cond]}\n\n"
                    "Explain why this material was recommended for the query.")
            jobs.append((run, qid, cond, [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]))

    args.out.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(args.workers) as pool:
        texts = list(pool.map(lambda job: llm.complete(job[3]), jobs))
    with (args.out / f"explanations_{name}.jsonl").open("w", encoding="utf-8") as fh:
        for (run, qid, cond, _), text in zip(jobs, texts):
            fh.write(json.dumps({"run": run, "qmof_id": qid, "condition": cond, "model": provider.model,
                                 "explanation": text}) + "\n")
    print(f"{args.n} materials, {llm.calls} calls, {llm.hits} cached")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
