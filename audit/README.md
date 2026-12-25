# ProvAudit

ProvAudit (Provenance-Aware Explanation Verification) was called QMOF-Audit before version 4 of the
manuscript. The trace states, constraints and verdicts are not specific to one dataset. The claim
kinds and rules are written for QMOF-Rec, the only case tested so far.

Provenance-aware verification of claims in QMOF-Rec explanations. This folder
only reads QMOF-Rec outputs; it never changes rankings.

Status: **Phase B, steps 1 and 3 started** — schema (v1), a graph builder that
turns execution traces into a validated provenance graph, and the 40-case
pilot set awaiting its second labeller. Verifier, claim extraction and LLM
conditions are not implemented yet.

## Layout

```text
audit/
  schema/provaudit.ttl     vocabulary (PROV-O + QUDT + ProvAudit terms)
  schema/shapes.ttl         SHACL validation rules
  graph/build_graph.py      traces.jsonl -> RDF graph, validated with SHACL
  graph/export_viewer.py    one run -> interactive HTML viewer + Turtle (with pilot claims)
  examples/                 a small committed graph instance and its viewer
  verifier/claims.py        rule-based claim extraction (free text and QMOF-Rec templates)
  verifier/evidence.py      evidence graph (traces + metadata + CIF density) and no-tracing ablation
  verifier/verify.py        verifier rules: claim -> verdict, reason, inspected evidence
  verifier/evaluate_pilot.py           pilot-set evaluation, with and without tracing
  verifier/audit_template_explanations.py  verifies QMOF-Rec's own explanation strings
  heldout/                  held-out claim set (frozen), its generator and hand-written oracle frames
  llm/                      LLM experiment: providers + cache, LLM claim extraction, four conditions
  results/                  evaluation outputs, evidence graphs, make_report.py, manuscript/ tables + figure
  pilot/build_pilot_set.py  regenerates the 40-case pilot set from frozen results
  pilot/pilot_cases.jsonl   cases, evidence pointers, labeller-1 expert verdicts
  pilot/pilot_blind.csv     the same cases without verdicts, for labeller 2
  pilot/agreement.py        Cohen's kappa and adjudication sheet
  tests/                    schema, graph and pilot tests
  article/                  traces, model responses, analyses and workbooks behind the article
```

Extra dependencies: `rdflib`, `pyshacl`, `pymatgen` (see `audit/requirements.txt`).

## Schema mapping

| Expose node | Implemented as | Reused vocabulary |
| --- | --- | --- |
| Material | `qa:Material` | `prov:Entity` |
| PropertyObservation | `qa:PropertyObservation` (one per material and property, shared across runs) | `prov:Entity` |
| Value + Unit | `qa:hasValue` → `qudt:QuantityValue` with `qudt:numericValue`, `qudt:unit` | QUDT (`unit:EV`, `unit:GM-PER-CentiM3`) |
| EvidenceType | `qa:Computed`, `qa:Predicted`, `qa:HeuristicProxy`, `qa:Experimental` | SKOS concepts |
| AvailabilityStatus | `qa:Observed`, `qa:Missing`, `qa:Masked` — separate from evidence type | SKOS concepts |
| Source | `qa:Source` (metadata snapshot, identified by SHA-256), attributed to the QMOF database agent | `prov:Entity`, `prov:wasAttributedTo`, `prov:Agent` |
| Transformation | `qa:Transformation` with `qa:rule`, `prov:used`; output `qa:Score` via `prov:wasGeneratedBy` | `prov:Activity` |
| MissingInputStatus + FallbackPolicy | `qa:missingInput`, `qa:fallbackPolicy` on the transformation, not on the value | — |
| RecommendationRun | `qa:RecommendationRun` (query, seed, method, code version, config hash); `qa:Selection` per rank | `prov:Activity`, `prov:wasAssociatedWith` |
| Claim | `qa:Claim` with `qa:claimType` (computation / property / application) | `prov:Entity` |
| VerificationResult | `qa:VerificationResult` with verdict, reason, inspected evidence, rule version, graph snapshot hash | `prov:Entity` |

## Validation rules (shapes.ttl)

- A missing property must not carry a value — a fallback zero can never be stored as a calculated zero.
- An observed property must carry a value with a unit.
- A transformation with a missing input must declare its fallback policy, and the input must really be missing.
- A heuristic-proxy score must say what it stands in for (e.g. stability).
- Claims never carry verdicts; verdicts live on `VerificationResult`, which must cite inspected evidence when it is supported or contradicted.

## Build a graph

```bash
# after running the protocol, which writes execution_traces/traces.jsonl
python3 audit/graph/build_graph.py OUTPUT_DIR/benchmark/execution_traces/traces.jsonl \
    /tmp/graph_lea42.ttl --method LEA --seed 42
```

The graph is written only if it passes SHACL validation; the command prints
its snapshot hash, which a `VerificationResult` records for replay.

## Example graph instance and viewer

`audit/examples/` holds a small, real instance of the graph: the top 3 picks of
`q3_lightweight_storage|seed50|ParetoCrowding` (qmof-8fdee46, qmof-01be70a,
qmof-235f291) plus pilot claims MISS-01..03 and EVID-04..05 with their
VerificationResults (482 triples, SHACL-valid).

- `graph_q3_seed50_ParetoCrowding_top3.ttl` is the Turtle. It loads in GraphDB, Protege, or Neo4j via neosemantics.
- `ProvAudit_knowledge_graph.html` is a self-contained interactive viewer. Open it in a browser.

The verdicts are labeller-1 expert labels from the pilot set, attributed to
`qa:agent/labeller-1`; no automated verifier exists yet. Regenerate with:

```bash
python3 audit/graph/export_viewer.py OUTPUT_DIR/benchmark/execution_traces/traces.jsonl \
    audit/examples/ProvAudit_knowledge_graph.html \
    --ttl audit/examples/graph_q3_seed50_ParetoCrowding_top3.ttl \
    --run "q3_lightweight_storage|seed50|ParetoCrowding" --top 3 \
    --cases MISS-01,MISS-02,MISS-03,EVID-04,EVID-05
```

## Verifier

The verifier turns each claim into a structured frame (`claims.py`), checks it
against the provenance graph through SPARQL lookups (`verify.py`), and writes a
`qa:VerificationResult` with verdict, reason, inspected evidence, rule version
and graph snapshot hash. Results pass `shapes.ttl`.

```bash
# pilot set (rebuilds audit/results/pilot_evidence_graph.ttl from traces; omit --traces to reuse it)
python3 audit/verifier/evaluate_pilot.py --traces OUTPUT_DIR/benchmark/execution_traces/traces.jsonl
# QMOF-Rec's own template explanations over every ranking (about 6 minutes)
python3 audit/verifier/audit_template_explanations.py OUTPUT_DIR/benchmark/execution_traces/traces.jsonl
```

Current results (`audit/results/manuscript/results_tables.md`, regenerated by `make_report.py`):

| set | claim extraction | tracing | accuracy | wrongly supported | unparsed |
| --- | --- | --- | --- | --- | --- |
| pilot (development) | rule-based | yes | 1.000 | 0 | 0 |
| pilot (development) | rule-based | no | 0.725 | 1 | 0 |
| held-out | rule-based | yes / no | 0.350 | 0 | 29 |
| held-out | hand-written frames | yes | 1.000 | 0 | 0 |
| held-out | hand-written frames | no | 0.725 | 1 | 0 |

Read these with care:

- Pilot labels are labeller 1's expert labels, not independent ones, and the rules were developed on those 40 cases: development-set agreement.
- The held-out set (`audit/heldout/`) uses new materials, runs and wording and was committed before its first
  run. The rule-based extractor parses only 11 of its 40 sentences; the 29 it cannot parse fall back to
  insufficient evidence, so it fails safe (no wrongly supported claim), but extraction does not generalise.
  The extraction rules have not been tuned on it.
- With hand-written frames (`heldout_frames.jsonl`, written after that run, labels unchanged) the verifier
  gets all 40 right, and the no-tracing ablation loses the same 11 (10 insufficient, 1 wrongly supported) as
  on the pilot set. Held-out labels are constructed from the frozen data and need a human check; they
  follow the same reading of the data as the rules, so the 1.000 is an upper bound, not an independent score.
- The ablation keeps what QMOF-Rec's ranking outputs already expose (values, availability mask, scores,
  ranks) and drops what tracing adds.
- QMOF-Rec's own template explanations (9,994 claims over 700 rankings) are all supported, with and without
  tracing: the templates are tied directly to the scores.

### LLM claim extraction and the explanation experiment

`audit/llm/` replaces the rule-based extractor for free text: the LLM only turns sentences into frames
(validated against the frame schema); the verdict still comes from the deterministic verifier. Every call is
cached in `results/llm/cache_<provider>.jsonl`, so a finished run replays without the API.

```bash
export OPENAI_API_KEY=...            # QMOF-Rec's own provider; --provider gemini also works (GEMINI_API_KEY)
# 1. LLM extraction on the held-out set (the real held-out number)
python3 audit/verifier/evaluate_pilot.py --cases audit/heldout/heldout_cases.jsonl --name heldout_llm \
    --graph audit/results/heldout_evidence_graph.ttl --extractor llm --provider openai
# 2. explanation experiment: C1 bare, C2 values, C3 provenance, C4 provenance + verifier feedback
python3 audit/llm/experiment.py OUTPUT_DIR/benchmark/execution_traces/traces.jsonl --provider openai
# 3. tables and figure for the manuscript
python3 audit/results/make_report.py
```

The default model is pinned (`gpt-4o-mini-2024-07-18`, temperature 0, seed 42); pass `--model` to change it and
report the exact version used. `--provider fake` runs the whole pipeline offline for testing; its numbers mean
nothing.

### After the second labeller

```bash
python3 audit/pilot/agreement.py FILLED.csv --write-adjudication audit/pilot/adjudication.csv
# fill expected_verdict for the disagreements, then:
python3 audit/verifier/evaluate_pilot.py --adjudicated audit/pilot/adjudication.csv
python3 audit/results/make_report.py
```

## Pilot set and labelling protocol

40 cases, 8 per category (expose Section 7): `missing_inputs_fallbacks`,
`evidence_type`, `numerical_comparison`, `record_conflicts`,
`unsupported_application`. Every claim names real QMOF IDs and points to the
evidence needed to judge it (trace record, metadata field, CIF file, ranking
row or code location).

1. Labeller 1 (M. Jalali, domain expert) gave the verdict for each case (`pilot_cases.jsonl`, with a rationale).
   M. Jalali is an author of QMOF-Rec and of the article, so these are not independent labels. Until
   25 December 2026 these files named S. S. Banerjee as labeller 1 and called the labels drafts. The attribution was
   corrected on M. Jalali's statement; no verdict was changed. The labels entered the repository in commit d5b3d59.
2. **Labeller 2** fills `labeller_2_verdict` in a copy of `pilot_blind.csv` without
   seeing labeller 1's verdicts. Allowed values: `supported`, `contradicted`,
   `insufficient_evidence`.
3. Run `python3 audit/pilot/agreement.py FILLED.csv --write-adjudication adjudication.csv`
   for Cohen's kappa and the disagreements.
4. Disagreements are adjudicated; only then is `expected_verdict` filled in.

Verdict definitions:

| Verdict | Use when |
| --- | --- |
| supported | the cited records establish the claim |
| contradicted | the cited records establish the opposite (e.g. a documented fallback where the claim says "observed") |
| insufficient_evidence | nothing in the snapshot can establish or refute the claim (e.g. any uptake or application claim) |

Note on record conflicts: metadata density and density recomputed from the
relaxed CIF agree for all 20,372 records (largest relative difference about
5e-9), because both come from the same relaxed structure. The CIF check is
therefore a consistency check, not fully independent evidence. Different QMOF
IDs with the same formula are distinct structures, so different values for
them are not a conflict.
