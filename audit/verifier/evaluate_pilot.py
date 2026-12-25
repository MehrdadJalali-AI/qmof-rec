"""Evaluate the verifier on the 40-case pilot set, with and without dependency tracing.

    # first run: build the evidence graph from traces (writes it for replay)
    python3 audit/verifier/evaluate_pilot.py --traces OUTPUT_DIR/benchmark/execution_traces/traces.jsonl
    # later runs: reuse the committed evidence graph
    python3 audit/verifier/evaluate_pilot.py

Reference labels are labeller 1's expert verdicts until labeller 2 has labelled
``pilot_blind.csv`` and disagreements are adjudicated (``--reference`` then
points at the adjudicated column). The extraction rules were written against
this set, so the traced score is development-set agreement; the ablation
difference is the result of interest.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from rdflib import Graph

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "pilot"))
from agreement import cohen_kappa  # noqa: E402
from claims import extract  # noqa: E402
from evidence import build_evidence_graph, strip_tracing  # noqa: E402
from verify import Verifier, add_result, SUPPORTED, CONTRADICTED, INSUFFICIENT  # noqa: E402

sys.path.insert(0, str(HERE.parent / "graph"))
from build_graph import graph_snapshot_hash, read_traces, validate  # noqa: E402

PILOT = HERE.parent / "pilot" / "pilot_cases.jsonl"
RESULTS = HERE.parent / "results"
LABELS = [SUPPORTED, CONTRADICTED, INSUFFICIENT]


def load_cases(path: Path = PILOT) -> list[dict]:
    return [json.loads(line) for line in path.open(encoding="utf-8")]


def needed_runs(cases: list[dict]) -> set[str]:
    runs = set()
    for c in cases:
        frame = extract(c["claim"], c.get("context"))
        if frame.run:
            runs.add(frame.run)
        for ev in c["evidence"]:
            ref = ev["ref"]
            if ev["kind"] in ("trace", "ranking") and ref.count("|") >= 2:
                runs.add("|".join(ref.split("/")[0].split("|")[:3]))
    return runs


def build_from_traces(traces: Path, cases: list[dict]) -> Graph:
    runs = needed_runs(cases)
    records = [r for r in read_traces(traces) if r["run_id"] in runs]
    found = {r["run_id"] for r in records}
    if runs - found:
        print(f"warning: runs not in traces: {sorted(runs - found)}", file=sys.stderr)
    materials = {q for c in cases for q in c["qmof_ids"]}
    return build_evidence_graph(records, materials)


def metrics(gold: list[str], pred: list[str]) -> dict:
    n = len(gold)
    conf = {g: {p: 0 for p in LABELS} for g in LABELS}
    for g, p in zip(gold, pred):
        conf[g][p] += 1
    per = {}
    for lab in LABELS:
        tp = conf[lab][lab]
        fp = sum(conf[g][lab] for g in LABELS) - tp
        fn = sum(conf[lab].values()) - tp
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        per[lab] = {"precision": prec, "recall": rec,
                    "f1": 2 * prec * rec / (prec + rec) if prec + rec else 0.0, "support": tp + fn}
    return {"n": n, "accuracy": sum(g == p for g, p in zip(gold, pred)) / n,
            "macro_f1": sum(v["f1"] for v in per.values()) / len(LABELS),
            "kappa": cohen_kappa(gold, pred), "per_class": per, "confusion": conf}


def run_condition(graph: Graph, cases: list[dict], reference: str,
                  frames: dict | None = None) -> tuple[list[dict], dict]:
    verifier = Verifier(graph)
    rows = []
    for c in cases:
        frame = frames[c["case_id"]] if frames else extract(c["claim"], c.get("context"))
        res = verifier.verify(frame)
        rows.append({"case_id": c["case_id"], "category": c["category"], "claim": c["claim"],
                     "frame": frame.kind, "reference": c[reference], "verdict": res.verdict,
                     "reason": res.reason, "rule": res.rule, "inspected": [str(n) for n in res.inspected],
                     "_frame": frame, "_result": res})
    gold, pred = [r["reference"] for r in rows], [r["verdict"] for r in rows]
    m = metrics(gold, pred)
    by_cat = defaultdict(list)
    for r in rows:
        by_cat[r["category"]].append(r["reference"] == r["verdict"])
    m["per_category"] = {k: sum(v) / len(v) for k, v in sorted(by_cat.items())}
    m["unparsed"] = sum(r["frame"] == "unparsed" for r in rows)
    m["false_supported"] = sum(r["verdict"] == SUPPORTED != r["reference"] for r in rows)
    m["predicted"] = dict(Counter(pred))
    return rows, m


def write_markdown(path: Path, traced: dict, ablation: dict, rows_t: list, rows_a: list, snapshot: str,
                   reference: str, name: str = "pilot") -> None:
    def table(m):
        lines = ["| reference \\ verifier | supported | contradicted | insufficient |", "|---|---|---|---|"]
        for g in LABELS:
            lines.append(f"| {g} | " + " | ".join(str(m['confusion'][g][p]) for p in LABELS) + " |")
        return "\n".join(lines)

    cats = sorted(traced["per_category"])
    out = [
        f"# Verifier on the {name} set",
        "",
        f"Reference labels: `{reference}`. Evidence graph snapshot `{snapshot}`. "
        + ("The extraction rules were developed on these cases, so the traced row is development-set agreement, "
           "not a held-out result." if name == "pilot" else
           "The verifier was not developed on these cases; the set was frozen before its first evaluation. "
           "Labels are constructed from the frozen data and still need a human check."),
        "",
        "| condition | accuracy | macro-F1 | Cohen's kappa | wrongly supported | unparsed |",
        "|---|---|---|---|---|---|",
        f"| with dependency tracing | {traced['accuracy']:.3f} | {traced['macro_f1']:.3f} | {traced['kappa']:.3f} "
        f"| {traced['false_supported']} | {traced['unparsed']} |",
        f"| without dependency tracing (ablation) | {ablation['accuracy']:.3f} | {ablation['macro_f1']:.3f} | "
        f"{ablation['kappa']:.3f} | {ablation['false_supported']} | {ablation['unparsed']} |",
        "",
        "The ablation graph keeps what QMOF-Rec's ranking outputs already expose (values, availability mask, "
        "scores, ranks) and drops what tracing adds (evidence types, source fields, transformations with their "
        "inputs, missing inputs, fallbacks, used-in-ranking flags).",
        "",
        "Accuracy by category:",
        "",
        "| category | with tracing | without tracing |",
        "|---|---|---|",
        *[f"| {c} | {traced['per_category'][c]:.3f} | {ablation['per_category'][c]:.3f} |" for c in cats],
        "",
        "## Confusion, with tracing",
        "",
        table(traced),
        "",
        "## Confusion, without tracing",
        "",
        table(ablation),
        "",
        "## Cases the ablation gets wrong",
        "",
        "| case | reference | without tracing | why |",
        "|---|---|---|---|",
    ]
    for t, a in zip(rows_t, rows_a):
        if a["verdict"] != a["reference"]:
            out.append(f"| {a['case_id']} | {a['reference']} | {a['verdict']} | {a['reason']} |")
    wrong_t = [r for r in rows_t if r["verdict"] != r["reference"]]
    out += ["", "## Cases the traced verifier gets wrong", ""]
    out += [f"- {r['case_id']}: reference {r['reference']}, verifier {r['verdict']} — {r['reason']}"
            for r in wrong_t] or ["None."]
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--traces", type=Path, help="build the evidence graph from these traces")
    ap.add_argument("--cases", type=Path, default=PILOT)
    ap.add_argument("--name", default="pilot", help="output prefix, e.g. pilot or heldout")
    ap.add_argument("--graph", type=Path, help="evidence graph (default results/<name>_evidence_graph.ttl)")
    ap.add_argument("--reference", default=None,
                    help="label field (default labeller_1_verdict for pilot, expected_verdict otherwise)")
    ap.add_argument("--adjudicated", type=Path,
                    help="adjudication CSV from agreement.py; its expected_verdict column becomes the reference")
    ap.add_argument("--frames", type=Path,
                    help="use these hand-written frames instead of the extractor (oracle extraction)")
    ap.add_argument("--extractor", choices=["rules", "llm"], default="rules")
    ap.add_argument("--provider", default="openai", help="LLM provider for --extractor llm")
    ap.add_argument("--model")
    ap.add_argument("--out", type=Path, default=RESULTS)
    args = ap.parse_args(argv)
    frames = None
    if args.frames:
        from claims import ClaimFrame
        frames = {}
        for line in args.frames.open(encoding="utf-8"):
            d = json.loads(line)
            cid = d.pop("case_id")
            frames[cid] = ClaimFrame(**d)

    cases = load_cases(args.cases)
    args.graph = args.graph or args.out / f"{args.name}_evidence_graph.ttl"
    args.reference = args.reference or ("labeller_1_verdict" if args.name == "pilot" else "expected_verdict")
    if args.adjudicated:
        import csv
        adj = {r["case_id"]: r["expected_verdict"].strip() for r in csv.DictReader(args.adjudicated.open())}
        if any(not adj.get(c["case_id"]) for c in cases):
            print("adjudication incomplete: every case needs an expected_verdict", file=sys.stderr)
            return 1
        for c in cases:
            c["adjudicated_verdict"] = adj[c["case_id"]]
        args.reference = "adjudicated_verdict"
    if args.traces:
        graph = build_from_traces(args.traces, cases)
        ok, report = validate(graph)
        if not ok:
            print(report, file=sys.stderr)
            return 1
        args.graph.parent.mkdir(parents=True, exist_ok=True)
        graph.serialize(args.graph, format="turtle")
    graph = Graph().parse(args.graph)  # always evaluate the file, so the snapshot hash is the file's
    snapshot = graph_snapshot_hash(graph)

    if args.extractor == "llm" and frames is None:
        sys.path.insert(0, str(HERE.parent / "llm"))
        from extract_llm import extract_llm
        from providers import CachedLLM, make_provider
        provider = make_provider(args.provider, args.model)
        llm = CachedLLM(provider, args.out / "llm" / f"cache_{provider.name}.jsonl")
        frames = {}
        for c in cases:
            got = extract_llm(llm, c["claim"], "|".join(c["context"].split("|")[:3]) if c.get("context") else None)
            # a pilot claim is one statement; keep the first frame (several frames: score the first, note it)
            frames[c["case_id"]] = got[0] if got else extract("")
            frames[c["case_id"]].text = c["claim"]
        print(f"LLM extraction ({provider.name} {provider.model}): {llm.calls} calls, {llm.hits} cached")
    rows_t, m_t = run_condition(graph, cases, args.reference, frames)
    rows_a, m_a = run_condition(strip_tracing(graph), cases, args.reference, frames)

    # write the traced verdicts back as VerificationResults and validate them
    results_graph = Graph()
    for prefix, ns in graph.namespaces():
        results_graph.bind(prefix, ns)
    for r in rows_t:
        add_result(results_graph, f"{args.name}/{r['case_id']}", r["_frame"], r["_result"], snapshot)
    ok, report = validate(graph + results_graph)
    if not ok:
        print(report, file=sys.stderr)
        return 1

    args.out.mkdir(parents=True, exist_ok=True)
    results_graph.serialize(args.out / f"{args.name}_verification_results.ttl", format="turtle")
    clean = lambda rows: [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows]  # noqa: E731
    (args.out / f"{args.name}_eval.json").write_text(json.dumps(
        {"reference": args.reference, "evidence_graph_snapshot": snapshot, "evidence_graph_triples": len(graph),
         "with_tracing": {"metrics": m_t, "cases": clean(rows_t)},
         "without_tracing": {"metrics": m_a, "cases": clean(rows_a)}}, indent=2), encoding="utf-8")
    write_markdown(args.out / f"{args.name}_eval.md", m_t, m_a, rows_t, rows_a, snapshot, args.reference,
                   args.name)

    print(f"evidence graph: {len(graph)} triples, snapshot {snapshot[:12]}")
    for name, m in (("with tracing", m_t), ("without tracing", m_a)):
        print(f"{name:16s} accuracy {m['accuracy']:.3f}  macro-F1 {m['macro_f1']:.3f}  kappa {m['kappa']:.3f}  "
              f"wrongly supported {m['false_supported']}  unparsed {m['unparsed']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
