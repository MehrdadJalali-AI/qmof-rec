# Verifier on the heldout_qwen2_5_7b set

Reference labels: `expected_verdict`. Evidence graph snapshot `08bb3dc9cdb624dbbe9d7b2ddd21018cb86cc1b08901e0eeb3b5f2576b8cb09f`. The verifier was not developed on these cases; the set was frozen before its first evaluation. Labels are constructed from the frozen data and still need a human check.

| condition | accuracy | macro-F1 | Cohen's kappa | wrongly supported | unparsed |
|---|---|---|---|---|---|
| with dependency tracing | 0.475 | 0.476 | 0.246 | 1 | 18 |
| without dependency tracing (ablation) | 0.425 | 0.413 | 0.178 | 2 | 18 |

The ablation graph keeps what QMOF-Rec's ranking outputs already expose (values, availability mask, scores, ranks) and drops what tracing adds (evidence types, source fields, transformations with their inputs, missing inputs, fallbacks, used-in-ranking flags).

Accuracy by category:

| category | with tracing | without tracing |
|---|---|---|
| evidence_type | 0.000 | 0.000 |
| missing_inputs_fallbacks | 0.500 | 0.375 |
| numerical_comparison | 0.375 | 0.375 |
| record_conflicts | 0.625 | 0.500 |
| unsupported_application | 0.875 | 0.875 |

## Confusion, with tracing

| reference \ verifier | supported | contradicted | insufficient |
|---|---|---|---|
| supported | 5 | 0 | 9 |
| contradicted | 1 | 5 | 9 |
| insufficient_evidence | 0 | 2 | 9 |

## Confusion, without tracing

| reference \ verifier | supported | contradicted | insufficient |
|---|---|---|---|
| supported | 5 | 0 | 9 |
| contradicted | 2 | 3 | 10 |
| insufficient_evidence | 0 | 2 | 9 |

## Cases the ablation gets wrong

| case | reference | without tracing | why |
|---|---|---|---|
| HO-MISS-01 | supported | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-MISS-02 | contradicted | supported | Rank 1 of q3_lightweight_storage|seed44|Random is qmof-a758683. |
| HO-MISS-04 | contradicted | supported | The band_gap score (0.0) was used in ranking (no used-in-ranking flag; a score that exists is assumed used). |
| HO-MISS-05 | supported | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-MISS-08 | contradicted | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-EVID-01 | supported | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-EVID-02 | contradicted | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-EVID-03 | supported | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-EVID-04 | contradicted | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-EVID-05 | supported | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-EVID-06 | contradicted | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-EVID-07 | contradicted | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-EVID-08 | insufficient_evidence | contradicted | The band_gap of qmof-9324158 is 3.145 eV; the claim states 3.5 eV (= 3.5 eV). |
| HO-NUME-02 | contradicted | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-NUME-04 | supported | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-NUME-05 | contradicted | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-NUME-06 | supported | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-NUME-07 | contradicted | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-RECO-01 | supported | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-RECO-02 | supported | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-RECO-05 | contradicted | insufficient_evidence | The graph holds no 3.34 eV, 3.63 eV band gap for qmof-aa7ff00, so the two cannot be compared. |
| HO-RECO-06 | contradicted | insufficient_evidence | Fewer than two traced runs use the band_gap of qmof-fbc9303. |
| HO-UNSU-06 | insufficient_evidence | contradicted | The stability score of qmof-dc694ac is 0.7; the claim states 400. |

## Cases the traced verifier gets wrong

- HO-MISS-01: reference supported, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-MISS-02: reference contradicted, verifier supported — Rank 1 of q3_lightweight_storage|seed44|Random is qmof-a758683.
- HO-MISS-05: reference supported, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-MISS-08: reference contradicted, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-EVID-01: reference supported, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-EVID-02: reference contradicted, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-EVID-03: reference supported, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-EVID-04: reference contradicted, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-EVID-05: reference supported, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-EVID-06: reference contradicted, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-EVID-07: reference contradicted, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-EVID-08: reference insufficient_evidence, verifier contradicted — The band_gap of qmof-9324158 is 3.145 eV; the claim states 3.5 eV (= 3.5 eV).
- HO-NUME-02: reference contradicted, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-NUME-04: reference supported, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-NUME-05: reference contradicted, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-NUME-06: reference supported, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-NUME-07: reference contradicted, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-RECO-01: reference supported, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-RECO-02: reference supported, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-RECO-05: reference contradicted, verifier insufficient_evidence — The graph holds no 3.34 eV, 3.63 eV band gap for qmof-aa7ff00, so the two cannot be compared.
- HO-UNSU-06: reference insufficient_evidence, verifier contradicted — The stability score of qmof-dc694ac is 0.7; the claim states 400.
