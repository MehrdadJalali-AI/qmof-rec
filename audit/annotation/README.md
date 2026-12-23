# Independent annotation

- `GUIDELINES.md`: instructions for the claim labels (part 1) and the four coding tasks (part 2). `build_package.py` copies them into the workbooks.
- `build_package.py`: writes one blinded workbook per annotator and task group, and the keys in a separate folder.
- `analyse.py`: Cohen's kappa with a bootstrap interval, an adjudication sheet, and Table 3 recomputed from adjudicated labels. It refuses blank labels and never fills one in.

Annotators should not have written the claims, the rules or the draft labels, and must not read this repository first: `../pilot` and `../heldout` contain labels.
`../coding/` holds the coding made by an AI assistant. It is provisional until people have coded the same items.
