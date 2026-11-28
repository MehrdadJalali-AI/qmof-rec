# Verifier on the pilot set

Reference labels: `labeller_1_verdict` (draft until labeller 2 and adjudication). Evidence graph snapshot `d145d8361824bf6ad1bd90e9e0d60722ca333d59576a83650de30cf501fcec0c`. The extraction rules were developed on these 40 cases, so the traced row is development-set agreement, not a held-out result.

| condition | accuracy | macro-F1 | Cohen's kappa | wrongly supported | unparsed |
|---|---|---|---|---|---|
| with dependency tracing | 1.000 | 1.000 | 1.000 | 0 | 0 |
| without dependency tracing (ablation) | 0.725 | 0.729 | 0.600 | 1 | 0 |

The ablation graph keeps what QMOF-Rec's ranking outputs already expose (values, availability mask, scores, ranks) and drops what tracing adds (evidence types, source fields, transformations with their inputs, missing inputs, fallbacks, used-in-ranking flags).

Accuracy by category:

| category | with tracing | without tracing |
|---|---|---|
| evidence_type | 1.000 | 0.125 |
| missing_inputs_fallbacks | 1.000 | 0.625 |
| numerical_comparison | 1.000 | 1.000 |
| record_conflicts | 1.000 | 0.875 |
| unsupported_application | 1.000 | 1.000 |

## Confusion, with tracing

| reference \ verifier | supported | contradicted | insufficient |
|---|---|---|---|
| supported | 15 | 0 | 0 |
| contradicted | 0 | 15 | 0 |
| insufficient_evidence | 0 | 0 | 10 |

## Confusion, without tracing

| reference \ verifier | supported | contradicted | insufficient |
|---|---|---|---|
| supported | 10 | 0 | 5 |
| contradicted | 1 | 9 | 5 |
| insufficient_evidence | 0 | 0 | 10 |

## Cases the ablation gets wrong

| case | reference | without tracing | why |
|---|---|---|---|
| MISS-01 | supported | insufficient_evidence | The band_gap score is 0.0, but no transformation records why. |
| MISS-04 | supported | insufficient_evidence | No traced proxy_a transformation for qmof-08a8daa. |
| MISS-05 | contradicted | supported | The band_gap score (0.0) was used in ranking (no used-in-ranking flag; a score that exists is assumed used). |
| EVID-01 | supported | insufficient_evidence | The graph does not record the evidence type of the density of qmof-13a76dd. |
| EVID-02 | contradicted | insufficient_evidence | The graph does not record how the stability score was produced. |
| EVID-03 | supported | insufficient_evidence | The graph does not record how the stability score was produced. |
| EVID-04 | contradicted | insufficient_evidence | The graph does not record the evidence type of the band_gap of qmof-235f291. |
| EVID-05 | supported | insufficient_evidence | The graph does not record the evidence type of the band_gap of qmof-235f291. |
| EVID-06 | contradicted | insufficient_evidence | The graph does not record how the proxy_s score was produced. |
| EVID-08 | contradicted | insufficient_evidence | The graph does not record how the semantic_relevance score was produced. |
| RECO-08 | contradicted | insufficient_evidence | Fewer than two traced runs use the band_gap of qmof-235f291. |

## Cases the traced verifier gets wrong

None.
