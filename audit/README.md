# QMOF-Audit

Provenance-aware verification of claims in QMOF-Rec explanations. This folder
only reads QMOF-Rec outputs; it never changes rankings.

Status: **Phase B, steps 1 and 3 started** — schema (v1), a graph builder that
turns execution traces into a validated provenance graph, and the 40-case
pilot set awaiting its second labeller. Verifier, claim extraction and LLM
conditions are not implemented yet.

## Layout

```text
audit/
  schema/qmof_audit.ttl     vocabulary (PROV-O + QUDT + QMOF-Audit terms)
  schema/shapes.ttl         SHACL validation rules
  graph/build_graph.py      traces.jsonl -> RDF graph, validated with SHACL
  graph/export_viewer.py    one run -> interactive HTML viewer + Turtle (with pilot claims)
  examples/                 a small committed graph instance and its viewer
  verifier/claims.py        rule-based claim extraction (free text and QMOF-Rec templates)
  verifier/evidence.py      evidence graph (traces + metadata + CIF density) and no-tracing ablation
  verifier/verify.py        verifier rules: claim -> verdict, reason, inspected evidence
  verifier/evaluate_pilot.py           pilot-set evaluation, with and without tracing
  verifier/audit_template_explanations.py  verifies QMOF-Rec's own explanation strings
  results/                  evaluation outputs and the evidence graph they were computed on
  pilot/build_pilot_set.py  regenerates the 40-case pilot set from frozen results
  pilot/pilot_cases.jsonl   cases, evidence pointers, labeller-1 draft verdicts
  pilot/pilot_blind.csv     the same cases without verdicts, for labeller 2
  pilot/agreement.py        Cohen's kappa and adjudication sheet
  tests/                    schema, graph and pilot tests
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
- `QMOF_Audit_knowledge_graph.html` is a self-contained interactive viewer. Open it in a browser.

The verdicts are labeller-1 draft labels from the pilot set, attributed to
`qa:agent/labeller-1`; no automated verifier exists yet. Regenerate with:

```bash
python3 audit/graph/export_viewer.py OUTPUT_DIR/benchmark/execution_traces/traces.jsonl \
    audit/examples/QMOF_Audit_knowledge_graph.html \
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

Current results (`audit/results/`):

| | accuracy | macro-F1 | kappa | wrongly supported |
| --- | --- | --- | --- | --- |
| pilot set, with dependency tracing | 1.000 | 1.000 | 1.000 | 0 |
| pilot set, without dependency tracing | 0.725 | 0.729 | 0.600 | 1 |

Read these with care:

- The extraction rules were written against the 40 pilot cases, and the reference labels are labeller 1's
  drafts. The traced row is development-set agreement, not a held-out result. It becomes a real result once
  labeller 2's labels are adjudicated and the verifier is run on claims it was not developed on.
- The ablation keeps what QMOF-Rec's ranking outputs already expose (values, availability mask, scores,
  ranks) and drops what tracing adds. Without tracing the verifier cannot check fallbacks or evidence types
  (10 cases become insufficient evidence) and wrongly supports one claim (MISS-05: a masked band-gap score
  presented as contributing to the ranking).
- QMOF-Rec's own template explanations (9,994 claims over 700 rankings) are all supported, with and without
  tracing: the templates are tied directly to the scores. The verifier's value is expected on free-text
  (LLM) explanations, which are the next experiment.

## Pilot set and labelling protocol

40 cases, 8 per category (expose Section 7): `missing_inputs_fallbacks`,
`evidence_type`, `numerical_comparison`, `record_conflicts`,
`unsupported_application`. Every claim names real QMOF IDs and points to the
evidence needed to judge it (trace record, metadata field, CIF file, ranking
row or code location).

1. Labeller 1 has drafted a verdict and rationale for each case (`pilot_cases.jsonl`).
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
