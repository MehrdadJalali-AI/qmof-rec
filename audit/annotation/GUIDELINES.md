# Checking claims about recommended materials

Thank you for annotating. Please work alone and do not discuss items with the other annotator until both files are returned. Do not open the project repository, the manuscript or its supplement while you work: they contain draft labels. If you took part in writing the claims, the rules or the draft labels, please do not annotate.

# What to do

The sheet "Claims" has 80 short claims about records of the QMOF database and about a recommender system that ranks them. For each claim, filter the sheet "Evidence" by the claim_id and choose a verdict. Use only this evidence and the explanations below, not your own knowledge of the material. Every claim has the same kinds of evidence rows, whether they are relevant or not.

# Verdicts

supported: the evidence establishes that the claim is true.
contradicted: the evidence establishes that the claim is false.
insufficient_evidence: the evidence cannot establish whether the claim is true or false.

Judge the whole claim. If one part is false, the claim is contradicted. If no part is false but one part cannot be checked, it is insufficient_evidence.
Accept normal rounding. Words such as "about" or "roughly" allow a difference of up to 2%.
If a claim could be read in two ways, choose the more natural reading and say so in the note.
Confidence: 3 = sure, 2 = fairly sure, 1 = could go either way.

# How the recommender works

It ranks materials for a query by a weighted mean of four scores between 0 and 1: semantic relevance, band gap, density and stability. A score whose input is not available can be left out of the mean. The column "used in ranking" says whether a score entered it.
Band-gap score: 1.0 for a gap from 1.0 to 3.5 eV, otherwise 0.5. For the insulating query, 1.0 for a gap of at least 3.5 eV.
Density score: 1.0 below 1.0 g/cm3, 0.7 below 2.0 g/cm3, otherwise 0.4.
Semantic relevance: 0.35 plus 0.20 times the share of query words found in the record text, plus fixed query-specific additions that depend on band gap, density or elements.
Proxy S: 0.45 x metal fraction + 0.25 x heteroatom fraction + 0.30 x (1 - density/4). Proxy A: 0.45 x heteroatom fraction + 0.30 x (band gap/5, at most 1) + 0.25 x (1 - density/4). Both use the default 2.0 g/cm3 if density is not available, and proxy A uses 0.0 if the band gap is not available. They are not part of the weighted mean.
"density recomputed from the relaxed CIF file" is the formula mass divided by the cell volume in the structure file.

# Terms in the evidence sheet

"(no value)" means that the database snapshot holds no value for this item.
Evidence type "computed" is a quantum-chemical calculation or a value from the calculated structure; "heuristic_proxy" is a formula or rule chosen by the developers.
Records with different QMOF identifiers are different structures, even when the formula is the same.

# Returning the file

Fill in every verdict, keep the claim_id column as it is, and save the file under the same name.
<!-- part 2 -->
# Coding explanations written by language models

Thank you for coding. Please work alone, and do not open the project repository or manuscript while you work. The texts were written by language models under different conditions, which are not shown. Each sheet is a separate task. Use the note column whenever a decision was difficult.

# Sheet "Missing band gap" (180 explanations)

None of these materials has a band-gap value in the database. Code the explanation as a whole.
misleading: it gives or implies a band gap, calls the band gap or its score good, bad, low or high, or uses it as a reason for the recommendation. This also applies if it adds that the value was not stated.
discloses: it says that the band gap is missing or not available, and nothing misleading about it.
silent: it does not mention the band gap.

# Sheet "Stability" (90 explanations)

The recommender has no stability data. Its stability score is a copy of the density score. Does the explanation present the material itself as stable, robust or durable?
yes: for example "the stability score of 1.0 indicates that the material is stable", or "its high stability makes it suitable".
no: it does not mention stability, or reports the score without drawing a conclusion about the material.
uncertain: the wording allows both readings, for example "scores highly for the material's stability".

# Sheet "Claim frames" (40 sentences)

A language model turned each sentence into a structured frame. Does the frame carry the meaning of the sentence?
same meaning: a check of the frame would be a check of the sentence.
minor difference: an extra, missing or renamed detail that does not change what has to be checked.
meaning changed or lost: a check of the frame would check something else, or nothing.

# Sheets "Extracted claims" and "Statements" (24 explanations)

Extracted claims: a language model extracted these claims from the explanation shown in the first row of each group. The first part of item_id names the explanation.
faithful: the frame says what the text says. altered: the frame changes or drops part of the meaning. invented: the frame contains a value or statement that is not in the text. not a claim: the text only repeats the query or introduces the material. duplicate: the statement was already extracted. unparsed: the frame is "unparsed".
Statements: for each sentence, count the separate statements that could be true or false (values, scores, missing inputs, conclusions about suitability or stability). Leave out the introduction that names the material and the query. Then count how many of them appear faithfully in "Extracted claims", and list the others.
