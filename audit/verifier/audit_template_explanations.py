"""Verify QMOF-Rec's own explanation strings for every selection in a protocol run.

For each (run, rank) in the traces, the explanation is regenerated with the
real ``ExplainabilityEngine`` from the traced scores, split into its template
claims, and each claim is verified against that run's provenance graph, with
and without dependency tracing.

    python3 audit/verifier/audit_template_explanations.py OUTPUT_DIR/benchmark/execution_traces/traces.jsonl
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "backend"))
from app.recommendation.explainability_engine import ExplainabilityEngine  # noqa: E402
from claims import template_frames  # noqa: E402
from evidence import strip_tracing  # noqa: E402
from verify import Verifier  # noqa: E402

sys.path.insert(0, str(ROOT / "audit" / "graph"))
from build_graph import build_graph, read_traces  # noqa: E402

RESULTS = ROOT / "audit" / "results"


def explain_inputs(recs: list[dict]) -> dict:
    by_prop = {r["property"]: r for r in recs}
    score = lambda p: float(by_prop[p]["output_score"]) if p in by_prop and by_prop[p].get("output_score") not in (None, "") else 0.0  # noqa: E731,E501
    return {"band_gap_score": score("band_gap"), "density_score": score("density"),
            "void_fraction_available": by_prop.get("void_fraction", {}).get("availability") == "observed"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("traces", type=Path)
    ap.add_argument("--out", type=Path, default=RESULTS)
    args = ap.parse_args(argv)

    engine = ExplainabilityEngine()
    runs = defaultdict(list)
    for rec in read_traces(args.traces):
        runs[rec["run_id"]].append(rec)

    counts = {c: defaultdict(Counter) for c in ("with_tracing", "without_tracing")}
    examples = defaultdict(list)
    n_sel = n_claims = 0
    for run_id, recs in sorted(runs.items()):
        graph = build_graph(recs)
        verifiers = {"with_tracing": Verifier(graph), "without_tracing": Verifier(strip_tracing(graph))}
        by_sel = defaultdict(list)
        for r in recs:
            by_sel[(r["rank"], r["qmof_id"])].append(r)
        for (rank, qid), sel in sorted(by_sel.items()):
            n_sel += 1
            frames = template_frames(engine.explain({"qmof_id": qid}, explain_inputs(sel)), qid, run_id)
            for frame in frames:
                n_claims += 1
                for cond, v in verifiers.items():
                    res = v.verify(frame)
                    counts[cond][frame.text][res.verdict] += 1
                    if cond == "with_tracing" and res.verdict != "supported" and len(examples[frame.text]) < 5:
                        examples[frame.text].append({"run": run_id, "rank": rank, "qmof_id": qid,
                                                     "verdict": res.verdict, "reason": res.reason})

    summary = {"runs": len(runs), "selections": n_sel, "claims": n_claims,
               "counts": {c: {t: dict(v) for t, v in d.items()} for c, d in counts.items()},
               "non_supported_examples": examples}
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "template_explanations.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    labels = ["supported", "contradicted", "insufficient_evidence"]
    lines = ["# QMOF-Rec template explanations, verified", "",
             f"{len(runs)} rankings, {n_sel} selections, {n_claims} template claims. Each explanation was "
             "regenerated with `ExplainabilityEngine` from the traced scores and checked against that run's graph.",
             "", "| template claim | condition | supported | contradicted | insufficient |", "|---|---|---|---|---|"]
    for text in sorted(counts["with_tracing"]):
        for cond in ("with_tracing", "without_tracing"):
            c = counts[cond][text]
            lines.append(f"| {text} | {cond.replace('_', ' ')} | " + " | ".join(str(c.get(l, 0)) for l in labels) + " |")
    if any(examples.values()):
        lines += ["", "## Non-supported claims (with tracing), first examples", ""]
        for text, exs in examples.items():
            for e in exs:
                lines.append(f"- \"{text}\" — {e['qmof_id']} in {e['run']} rank {e['rank']}: {e['verdict']}. "
                             f"{e['reason']}")
    (args.out / "template_explanations.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:4 + 2 * len(counts['with_tracing']) + 4]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
