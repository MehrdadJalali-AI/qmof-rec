# Verifier on the heldout_llama3_2_3b set

Reference labels: `expected_verdict`. Evidence graph snapshot `08bb3dc9cdb624dbbe9d7b2ddd21018cb86cc1b08901e0eeb3b5f2576b8cb09f`. The verifier was not developed on these cases; the set was frozen before its first evaluation. Labels are constructed from the frozen data and still need a human check.

| condition | accuracy | macro-F1 | Cohen's kappa | wrongly supported | unparsed |
|---|---|---|---|---|---|
| with dependency tracing | 0.550 | 0.561 | 0.338 | 0 | 15 |
| without dependency tracing (ablation) | 0.500 | 0.510 | 0.269 | 0 | 15 |

The ablation graph keeps what QMOF-Rec's ranking outputs already expose (values, availability mask, scores, ranks) and drops what tracing adds (evidence types, source fields, transformations with their inputs, missing inputs, fallbacks, used-in-ranking flags).

Accuracy by category:

| category | with tracing | without tracing |
|---|---|---|
| evidence_type | 0.125 | 0.125 |
| missing_inputs_fallbacks | 0.500 | 0.375 |
| numerical_comparison | 0.750 | 0.750 |
| record_conflicts | 0.625 | 0.500 |
| unsupported_application | 0.750 | 0.750 |

## Confusion, with tracing

| reference \ verifier | supported | contradicted | insufficient |
|---|---|---|---|
| supported | 7 | 3 | 4 |
| contradicted | 0 | 7 | 8 |
| insufficient_evidence | 0 | 3 | 8 |

## Confusion, without tracing

| reference \ verifier | supported | contradicted | insufficient |
|---|---|---|---|
| supported | 6 | 3 | 5 |
| contradicted | 0 | 6 | 9 |
| insufficient_evidence | 0 | 3 | 8 |

## Cases the ablation gets wrong

| case | reference | without tracing | why |
|---|---|---|---|
| HO-MISS-01 | supported | insufficient_evidence | The band_gap of qmof-f55a288 is missing in QMOF, so no value can be checked; a 0.0 in the pipeline is a fallback, not a calculation. |
| HO-MISS-02 | contradicted | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-MISS-04 | contradicted | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-MISS-05 | supported | insufficient_evidence | No traced proxy_a transformation for qmof-f55a288. |
| HO-MISS-07 | contradicted | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-EVID-02 | contradicted | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-EVID-03 | supported | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-EVID-04 | contradicted | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-EVID-05 | supported | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-EVID-06 | contradicted | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-EVID-07 | contradicted | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-EVID-08 | insufficient_evidence | contradicted | The band_gap of qmof-9324158 is 3.145 eV; the claim states 3.5 eV (= 3.5 eV). |
| HO-NUME-06 | supported | contradicted | The band_gap of qmof-96efc84 is 2.959 eV; the claim states 0.0 eV (= 0 eV). |
| HO-NUME-07 | contradicted | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-RECO-01 | supported | contradicted | The density of qmof-f9c2a3d is 1.731 g/cm3; the claim states 1.0 g/cm3 (= 1 g/cm3). |
| HO-RECO-02 | supported | contradicted | The density of qmof-f5de41a is 1.474 g/cm3; the claim states 1.0 eV (= 1 g/cm3). |
| HO-RECO-06 | contradicted | insufficient_evidence | Fewer than two traced runs use the band_gap of qmof-fbc9303. |
| HO-RECO-08 | supported | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-UNSU-01 | insufficient_evidence | contradicted | The semantic_relevance score of qmof-1275871 is 0.6433; the claim states 1. |
| HO-UNSU-06 | insufficient_evidence | contradicted | The stability score of qmof-dc694ac is 0.7; the claim states 400. |

## Cases the traced verifier gets wrong

- HO-MISS-01: reference supported, verifier insufficient_evidence — The band_gap of qmof-f55a288 is missing in QMOF, so no value can be checked; a 0.0 in the pipeline is a fallback, not a calculation.
- HO-MISS-02: reference contradicted, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-MISS-04: reference contradicted, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-MISS-07: reference contradicted, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-EVID-02: reference contradicted, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-EVID-03: reference supported, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-EVID-04: reference contradicted, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-EVID-05: reference supported, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-EVID-06: reference contradicted, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-EVID-07: reference contradicted, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-EVID-08: reference insufficient_evidence, verifier contradicted — The band_gap of qmof-9324158 is 3.145 eV; the claim states 3.5 eV (= 3.5 eV).
- HO-NUME-06: reference supported, verifier contradicted — The band_gap of qmof-96efc84 is 2.959 eV; the claim states 0.0 eV (= 0 eV).
- HO-NUME-07: reference contradicted, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-RECO-01: reference supported, verifier contradicted — The density of qmof-f9c2a3d is 1.731 g/cm3; the claim states 1.0 g/cm3 (= 1 g/cm3).
- HO-RECO-02: reference supported, verifier contradicted — The density of qmof-f5de41a is 1.474 g/cm3; the claim states 1.0 eV (= 1 g/cm3).
- HO-RECO-08: reference supported, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-UNSU-01: reference insufficient_evidence, verifier contradicted — The semantic_relevance score of qmof-1275871 is 0.6433; the claim states 1.
- HO-UNSU-06: reference insufficient_evidence, verifier contradicted — The stability score of qmof-dc694ac is 0.7; the claim states 400.
