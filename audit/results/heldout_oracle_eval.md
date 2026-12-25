# Verifier on the heldout_oracle set

Reference labels: `expected_verdict`. Evidence graph snapshot `08bb3dc9cdb624dbbe9d7b2ddd21018cb86cc1b08901e0eeb3b5f2576b8cb09f`. The verifier was not developed on these cases; the set was frozen before its first evaluation. Labels are constructed from the frozen data and still need a human check.

| condition | accuracy | macro-F1 | Cohen's kappa | wrongly supported | unparsed |
|---|---|---|---|---|---|
| with dependency tracing | 1.000 | 1.000 | 1.000 | 0 | 0 |
| without dependency tracing (ablation) | 0.725 | 0.729 | 0.598 | 1 | 0 |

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
| supported | 14 | 0 | 0 |
| contradicted | 0 | 15 | 0 |
| insufficient_evidence | 0 | 0 | 11 |

## Confusion, without tracing

| reference \ verifier | supported | contradicted | insufficient |
|---|---|---|---|
| supported | 9 | 0 | 5 |
| contradicted | 1 | 9 | 5 |
| insufficient_evidence | 0 | 0 | 11 |

## Cases the ablation gets wrong

| case | reference | without tracing | why |
|---|---|---|---|
| HO-MISS-01 | supported | insufficient_evidence | The band_gap score is 0.0, but no transformation records why. |
| HO-MISS-04 | contradicted | supported | The band_gap score (0.0) was used in ranking (no used-in-ranking flag; a score that exists is assumed used). |
| HO-MISS-05 | supported | insufficient_evidence | No traced proxy_a transformation for qmof-f55a288. |
| HO-EVID-01 | supported | insufficient_evidence | The graph does not record the evidence type of the density of qmof-f58baa7. |
| HO-EVID-02 | contradicted | insufficient_evidence | The graph does not record the evidence type of the band_gap of qmof-9324158. |
| HO-EVID-03 | supported | insufficient_evidence | The graph does not record the evidence type of the band_gap of qmof-f839aa6. |
| HO-EVID-04 | contradicted | insufficient_evidence | The graph does not record how the stability score was produced. |
| HO-EVID-05 | supported | insufficient_evidence | The graph does not record how the stability score was produced. |
| HO-EVID-06 | contradicted | insufficient_evidence | The graph does not record how the proxy_a score was produced. |
| HO-EVID-07 | contradicted | insufficient_evidence | The graph does not record how the semantic_relevance score was produced. |
| HO-RECO-06 | contradicted | insufficient_evidence | Fewer than two traced runs use the band_gap of qmof-fbc9303. |

## Cases the traced verifier gets wrong

None.
