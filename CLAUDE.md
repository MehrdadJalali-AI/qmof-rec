# CLAUDE.md

Guidance for AI coding assistants (and people) working in this repository.

## What this repo is

- **QMOF-Rec**: a multi-objective recommender for QMOF metal-organic frameworks (published in
  *Computational Materials Today*, DOI 10.1016/j.commt.2026.100068). Backend in `backend/`, protocol
  scripts in `scripts/`, frozen results in `artifacts/final_scenario_rules/`.
- **ProvAudit** (`audit/`): provenance-aware verification of QMOF-Rec explanations. Execution traces,
  an RDF provenance graph (PROV-O, QUDT, SKOS, SHACL), a rule-based verifier, evaluations and an LLM
  experiment. Start with `audit/README.md`.

## Rules

- Work on a branch; never push to or merge into `main` without Prof. Mehrdad Jalali's approval.
  Audit work lives on `SOUMYA-BAN-BRANCH-QMOF` (pull request #2).
- The published results must stay reproducible: do not change `configs/final_scenario_rules.json` or
  `artifacts/final_scenario_rules/`. Tracing must never change a ranking
  (`scripts/check_ranking_invariance.py` checks this).
- A missing value is never stored or reported as 0. Fallbacks are declared, not hidden.
- `audit/heldout/heldout_cases.jsonl` is a frozen held-out set: do not edit it, and do not tune the
  extraction rules in `audit/verifier/claims.py` on it.
- Pilot verdicts in `audit/pilot/pilot_cases.jsonl` are labeller 1's expert labels (M. Jalali); never fill in labeller-2
  labels.
- Never commit API keys. The LLM experiment reads `OPENAI_API_KEY` (or `GEMINI_API_KEY`) from the
  environment; its response caches in `audit/results/llm/` are safe to commit.

## Setup

Python 3.11 is the tested version (numpy 1.26.4 does not install on 3.13).

```bash
python -m pip install -r requirements.txt -r backend/requirements.txt -r audit/requirements.txt
```

## Tests

```bash
python -m pytest -q backend/tests      # QMOF-Rec, including provenance traces
python -m pytest -q audit/tests        # ProvAudit (schema, pilot, verifier, held-out, LLM with fake provider)
```

## Common commands

```bash
# protocol run that writes execution traces to OUTPUT_DIR/benchmark/execution_traces/traces.jsonl
# (write to a new folder, never over artifacts/final_scenario_rules/)
python scripts/run_final_diversity_aware_masked_protocol.py --config configs/final_scenario_rules.json \
    --output-dir OUTPUT_DIR/benchmark --analysis-dir OUTPUT_DIR/representation_analysis
python scripts/check_ranking_invariance.py OUTPUT_DIR/benchmark artifacts/final_scenario_rules/benchmark

# provenance graph for one run, validated with SHACL
python audit/graph/build_graph.py TRACES.jsonl out.ttl --method LEA --seed 42

# verifier evaluations and manuscript tables
python audit/verifier/evaluate_pilot.py
python audit/verifier/evaluate_pilot.py --cases audit/heldout/heldout_cases.jsonl --name heldout
python audit/results/make_report.py

# LLM experiment (needs OPENAI_API_KEY; --provider fake runs offline)
python audit/llm/experiment.py TRACES.jsonl --provider openai
```

## Layout of `audit/`

| Folder | Contents |
| --- | --- |
| `schema/` | vocabulary (`provaudit.ttl`) and SHACL rules (`shapes.ttl`) |
| `graph/` | traces to graph (`build_graph.py`), interactive viewer (`export_viewer.py`) |
| `examples/` | committed one-run graph instance and viewer |
| `pilot/` | 40 labelled pilot cases, blind sheet, agreement (Cohen's kappa) |
| `heldout/` | frozen held-out cases and hand-written oracle frames |
| `verifier/` | claim extraction, evidence graph, verification rules, evaluation |
| `llm/` | LLM providers and cache, LLM claim extraction, four-condition experiment |
| `results/` | evaluation outputs, evidence graphs, `manuscript/` tables and figure |
| `tests/` | audit test suite |
