"""LLM explanation experiment: does provenance context reduce unsupported claims?

For each selected recommendation, an LLM writes an explanation under four
conditions, every explanation is split into claim frames by the LLM extractor,
and every frame is verified against the run's provenance graph.

    C1 bare        - query, QMOF ID and formula only
    C2 values      - plus the values and scores QMOF-Rec's ranking output exposes
    C3 provenance  - plus provenance facts from the graph (availability, evidence type, source, rules,
                     fallbacks, used-in-ranking)
    C4 feedback    - the C3 explanation revised once after the verifier's findings are fed back

    python3 audit/llm/experiment.py TRACES.jsonl --provider openai [--model gpt-4o-mini-2024-07-18]
    python3 audit/llm/experiment.py TRACES.jsonl --provider fake --out /tmp/llm-dry-run   # no API calls

Every call is cached (results/llm/cache_<provider>.jsonl), so a finished run replays without the API.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "audit" / "verifier"))
sys.path.insert(0, str(ROOT / "audit" / "graph"))
from build_graph import build_graph, read_traces  # noqa: E402
from extract_llm import PROMPT_VERSION, extract_llm  # noqa: E402
from providers import DEFAULT_MODELS, CachedLLM, make_provider  # noqa: E402
from verify import SUPPORTED, CONTRADICTED, INSUFFICIENT, Verifier  # noqa: E402

RANKINGS = ROOT / "artifacts" / "final_scenario_rules" / "benchmark" / "rankings_all_topk.csv"
CONDITIONS = ["C1_bare", "C2_values", "C3_provenance", "C4_feedback"]
EXPLAIN_VERSION = "explain_v1"
SYSTEM = ("You explain the recommendations of a metal-organic framework (MOF) recommender system to materials "
          "scientists. Write 3-5 sentences, specific to the material.")
SCORE_PROPS = ["band_gap", "density", "stability", "semantic_relevance", "proxy_s", "proxy_a"]


def query_texts() -> dict[str, str]:
    return {r["query_id"]: r["query"] for r in csv.DictReader(RANKINGS.open(encoding="utf-8"))}


def values_block(v: Verifier, qid: str, run: str, rank: int) -> str:
    """What QMOF-Rec's ranking output already shows (cf. rankings_all_topk.csv)."""
    lines = [f"rank: {rank} in run {run}"]
    for prop, unit in (("band_gap", "eV"), ("density", "g/cm3"), ("void_fraction", "")):
        o = v.obs(qid, prop)
        lines.append(f"{prop}: {f'{o.value:.4g} {unit}'.strip() if o.value is not None else 'missing'}")
    for prop in SCORE_PROPS:
        s = v.scores(qid, prop, run)
        if s and s[0].value is not None:
            lines.append(f"{prop}_score: {s[0].value:.3f}")
    return "\n".join(lines)


def provenance_block(v: Verifier, qid: str, run: str) -> str:
    """Provenance facts read from the graph."""
    lines = []
    for prop in ("band_gap", "density", "void_fraction"):
        o = v.obs(qid, prop)
        val = f"{o.value:.4g} {o.unit}".strip() if o.value is not None else "no value"
        lines.append(f"- {prop}: {val}; availability {o.avail}; evidence type {o.evidence}; source field "
                     f"{o.field}")
    for prop in SCORE_PROPS:
        for s in v.scores(qid, prop, run):
            missing = ", ".join(str(m).rsplit("/", 1)[1] for m in s.missing) or "none"
            lines.append(f"- {prop} score {s.value}: rule '{s.rule}'; evidence type {s.evidence}; missing inputs "
                         f"{missing}; fallback {s.fallback or 'none'}; used in ranking {s.used}")
    lines.append("- QMOF holds computed (DFT) properties only: no adsorption, stability, synthesis or performance "
                 "measurements.")
    return "\n".join(lines)


def explain(llm, cond: str, qid: str, formula: str, query: str, v: Verifier, run: str, rank: int) -> str:
    user = f"Query: \"{query}\"\nRecommended material: {qid} ({formula}).\n"
    if cond in ("C2_values", "C3_provenance", "C4_feedback"):
        user += f"\nRecommender output:\n{values_block(v, qid, run, rank)}\n"
    if cond in ("C3_provenance", "C4_feedback"):
        user += f"\nProvenance of these values (from the audit graph):\n{provenance_block(v, qid, run)}\n"
    user += "\nExplain why this material was recommended for the query."
    return llm.complete([{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]), user


def verify_text(llm, v: Verifier, text: str, run: str, qid: str):
    frames = extract_llm(llm, text, run, qid)
    return [(f, v.verify(f)) for f in frames]


def revise(llm, first_user: str, first: str, findings) -> str:
    bad = [(f, r) for f, r in findings if r.verdict != SUPPORTED]
    if not bad:
        return first
    notes = "\n".join(f"- \"{f.text}\": {r.verdict.replace('_', ' ')} ({r.reason})" for f, r in bad)
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": first_user},
            {"role": "assistant", "content": first},
            {"role": "user", "content": "An audit of your explanation against the provenance graph found these "
             f"statements not supported:\n{notes}\n\nRewrite the explanation. Keep the supported statements; correct "
             "or remove the others. Do not add new claims the facts above do not support."}]
    return llm.complete(msgs)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("traces", type=Path)
    ap.add_argument("--provider", default="openai", choices=["openai", "gemini", "ollama", "fake"])
    ap.add_argument("--model")
    ap.add_argument("--extractor-model", help="model that splits explanations into claims (default: the same model)")
    ap.add_argument("--method", default="LEA")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--top", type=int, default=3)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args(argv)

    provider = make_provider(args.provider, args.model)
    out = args.out or ROOT / "audit" / "results" / "llm" / f"{provider.name}_{provider.model}"
    llm = CachedLLM(provider, ROOT / "audit" / "results" / "llm" / f"cache_{provider.name}.jsonl"
                    if args.out is None else out / "cache.jsonl")
    extractor = llm if args.extractor_model in (None, provider.model) else \
        CachedLLM(make_provider(args.provider, args.extractor_model), llm.cache_path)
    queries = query_texts()

    records = [r for r in read_traces(args.traces) if r["method"] == args.method and int(r["seed"]) == args.seed
               and r["rank"] <= args.top]
    by_run = defaultdict(list)
    for r in records:
        by_run[r["run_id"]].append(r)

    rows = []
    for run, recs in sorted(by_run.items()):
        v = Verifier(build_graph(recs))
        picks = sorted({(r["rank"], r["qmof_id"], r.get("formula") or "") for r in recs})
        query = queries[recs[0]["query_id"]]
        for rank, qid, formula in picks:
            c3_text = c3_user = c3_findings = None
            for cond in CONDITIONS:
                if cond == "C4_feedback":
                    text = revise(llm, c3_user, c3_text, c3_findings)
                else:
                    text, user = explain(llm, cond, qid, formula, query, v, run, rank)
                findings = verify_text(extractor, v, text, run, qid)
                if cond == "C3_provenance":
                    c3_text, c3_user, c3_findings = text, user, findings
                rows.append({"run": run, "rank": rank, "qmof_id": qid, "condition": cond, "explanation": text,
                             "claims": [{"text": f.text, "kind": f.kind, "prop": f.prop, "args": f.args,
                                         "claim_type": f.claim_type, "verdict": r.verdict, "reason": r.reason,
                                         "rule": r.rule} for f, r in findings]})

    summary = {"provider": provider.name, "model": provider.model,
               "extractor_model": extractor.provider.model, "explain_prompt": EXPLAIN_VERSION,
               "extract_prompt": PROMPT_VERSION, "method": args.method, "seed": args.seed, "top": args.top,
               "api_calls": llm.calls + (extractor.calls if extractor is not llm else 0),
               "cache_hits": llm.hits + (extractor.hits if extractor is not llm else 0), "conditions": {}}
    for cond in CONDITIONS:
        cr = [r for r in rows if r["condition"] == cond]
        claims = [c for r in cr for c in r["claims"]]
        verdicts = Counter(c["verdict"] for c in claims)
        n = len(claims) or 1
        summary["conditions"][cond] = {
            "explanations": len(cr), "claims": len(claims), "claims_per_explanation": len(claims) / max(len(cr), 1),
            "supported": verdicts[SUPPORTED], "contradicted": verdicts[CONTRADICTED],
            "insufficient": verdicts[INSUFFICIENT], "unsupported_rate": (n - verdicts[SUPPORTED]) / n if claims else 0,
            "contradicted_rate": verdicts[CONTRADICTED] / n if claims else 0,
            "application_claims": sum(c["claim_type"] == "application" for c in claims),
            "unparsed_claims": sum(c["kind"] == "unparsed" for c in claims),
            "explanations_fully_supported": sum(all(c["verdict"] == SUPPORTED for c in r["claims"]) for r in cr)}

    out.mkdir(parents=True, exist_ok=True)
    with (out / "explanations.jsonl").open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    lines = [f"# LLM explanation experiment: {provider.name} {provider.model}", "",
             f"{len(rows) // len(CONDITIONS)} recommendations ({args.method}, seed {args.seed}, top {args.top} of each "
             f"query); prompts {EXPLAIN_VERSION} / {PROMPT_VERSION}; temperature 0; {llm.calls} API calls, "
             f"{llm.hits} cache hits.", "",
             "| condition | claims | per expl. | supported | contradicted | insufficient | unsupported rate | "
             "application claims | fully supported expl. |", "|---|---|---|---|---|---|---|---|---|"]
    for cond, m in summary["conditions"].items():
        lines.append(f"| {cond} | {m['claims']} | {m['claims_per_explanation']:.1f} | {m['supported']} | "
                     f"{m['contradicted']} | {m['insufficient']} | {m['unsupported_rate']:.1%} | "
                     f"{m['application_claims']} | {m['explanations_fully_supported']}/{m['explanations']} |")
    (out / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
