# Verifier on the heldout set

Reference labels: `expected_verdict`. Evidence graph snapshot `08bb3dc9cdb624dbbe9d7b2ddd21018cb86cc1b08901e0eeb3b5f2576b8cb09f`. The verifier was not developed on these cases; the set was frozen before its first evaluation. Labels are constructed from the frozen data and still need a human check.

| condition | accuracy | macro-F1 | Cohen's kappa | wrongly supported | unparsed |
|---|---|---|---|---|---|
| with dependency tracing | 0.350 | 0.264 | 0.094 | 0 | 29 |
| without dependency tracing (ablation) | 0.350 | 0.264 | 0.094 | 0 | 29 |

The ablation graph keeps what QMOF-Rec's ranking outputs already expose (values, availability mask, scores, ranks) and drops what tracing adds (evidence types, source fields, transformations with their inputs, missing inputs, fallbacks, used-in-ranking flags).

Accuracy by category:

| category | with tracing | without tracing |
|---|---|---|
| evidence_type | 0.125 | 0.125 |
| missing_inputs_fallbacks | 0.125 | 0.125 |
| numerical_comparison | 0.500 | 0.500 |
| record_conflicts | 0.125 | 0.125 |
| unsupported_application | 0.875 | 0.875 |

## Confusion, with tracing

| reference \ verifier | supported | contradicted | insufficient |
|---|---|---|---|
| supported | 0 | 0 | 14 |
| contradicted | 0 | 3 | 12 |
| insufficient_evidence | 0 | 0 | 11 |

## Confusion, without tracing

| reference \ verifier | supported | contradicted | insufficient |
|---|---|---|---|
| supported | 0 | 0 | 14 |
| contradicted | 0 | 3 | 12 |
| insufficient_evidence | 0 | 0 | 11 |

## Cases the ablation gets wrong

| case | reference | without tracing | why |
|---|---|---|---|
| HO-MISS-01 | supported | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-MISS-02 | contradicted | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-MISS-04 | contradicted | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-MISS-05 | supported | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-MISS-06 | supported | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-MISS-07 | contradicted | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-MISS-08 | contradicted | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-EVID-01 | supported | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-EVID-02 | contradicted | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-EVID-03 | supported | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-EVID-04 | contradicted | insufficient_evidence | The graph holds no evidence about thermal stability: QMOF records computed electronic and structural properties only. |
| HO-EVID-05 | supported | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-EVID-06 | contradicted | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-EVID-07 | contradicted | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-NUME-01 | supported | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-NUME-03 | supported | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-NUME-04 | supported | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-NUME-06 | supported | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-RECO-01 | supported | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-RECO-02 | supported | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-RECO-03 | contradicted | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-RECO-04 | contradicted | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-RECO-05 | contradicted | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-RECO-06 | contradicted | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-RECO-08 | supported | insufficient_evidence | The claim could not be parsed into a checkable form. |
| HO-UNSU-08 | supported | insufficient_evidence | The claim could not be parsed into a checkable form. |

## Cases the traced verifier gets wrong

- HO-MISS-01: reference supported, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-MISS-02: reference contradicted, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-MISS-04: reference contradicted, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-MISS-05: reference supported, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-MISS-06: reference supported, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-MISS-07: reference contradicted, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-MISS-08: reference contradicted, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-EVID-01: reference supported, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-EVID-02: reference contradicted, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-EVID-03: reference supported, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-EVID-04: reference contradicted, verifier insufficient_evidence — The graph holds no evidence about thermal stability: QMOF records computed electronic and structural properties only.
- HO-EVID-05: reference supported, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-EVID-06: reference contradicted, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-EVID-07: reference contradicted, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-NUME-01: reference supported, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-NUME-03: reference supported, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-NUME-04: reference supported, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-NUME-06: reference supported, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-RECO-01: reference supported, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-RECO-02: reference supported, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-RECO-03: reference contradicted, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-RECO-04: reference contradicted, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-RECO-05: reference contradicted, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-RECO-06: reference contradicted, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-RECO-08: reference supported, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
- HO-UNSU-08: reference supported, verifier insufficient_evidence — The claim could not be parsed into a checkable form.
