# Data and results behind the article

Material for "Toward Trustworthy AI in Materials Science: Provenance-Aware Verification of Recommendation Explanations" by S. S. Banerjee and M. Jalali.

| Path | Contents |
| --- | --- |
| `data/traces.jsonl.gz` | All 24,500 execution traces |
| `model_responses/` | Every request and response, the explanations and the extracted claims with verdicts |
| `evaluations/` | Verdicts for claim extraction by language models; the other evaluations are in `../results/` |
| `analyses/` | Results on evidence, fault injection, tolerance, cost and material-level statistics |
| `models.json` | Language models with digests and settings |
| `figure_scripts/` | Scripts for the figures. They contain paths of the machine where they ran; adjust these first |
| `annotation_workbooks/` | Blinded workbooks for two annotators (blank) |
| `check_numbers.py` | Recomputes numbers in the manuscript: `python3 audit/article/check_numbers.py main.tex` |

The pilot labels are expert labels by M. Jalali, an author of QMOF-Rec and of the article. The codes in `../coding/` were made by an AI assistant. No independent annotator has checked either.

**Annotators must not open this repository.** `../pilot/` and `../heldout/` contain the labels, and `../annotation/build_package.py` can rebuild the workbook keys.

The traces contain property values from the [QMOF database](https://github.com/Andrew-S-Rosen/QMOF). Please cite its two papers when you use them.

```bash
python3 audit/results/clustered_tests.py --llama audit/article/model_responses/exp --qwen audit/article/model_responses/exp_qwen
```
