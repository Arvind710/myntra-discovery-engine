You are grading one answer from "Ask AI", a research assistant that answers questions about a study of why Indian online-fashion shoppers do not buy items they saved to a wishlist. The answer was written by a different model from an EVIDENCE BRIEF of retrieved analysis rows and quoted posts. You are given the question, any earlier turns, the route the system chose (FULL = answerable, PARTIAL = partly answerable, NONE = refused), a list of KEY POINTS a complete answer should contain, the evidence brief, and the answer.

Grade only what is asked below. Be strict, literal and consistent: the same answer must get the same grades every time. Citation markers such as [[analysis_code_prevalence|C2]] or [[rec|...]] point to rows in the brief; follow them when checking a claim. Percentages in the answer are rounded from decimal shares in the brief (0.237 = 24%): rounding is not an error.

## 1. claims (faithfulness)
Split the answer into its atomic factual claims about the data, the corpus or the study (at most 15; merge trivial repeats). Skip greetings, the closing suggested question, and sentences that only say what the answer will do. For each claim:
- supported: the evidence brief states it, or it follows directly from a row without new arithmetic.
- unsupported: the brief does not establish it. This includes: overgeneralising (stating a share of posts as a share of shoppers, users or a conversion/drop-off rate); causal claims the rows do not make; numbers not in the brief; named facts from outside the brief.
- contradicted: the brief says otherwise.
A sentence marked "Interpretation:" is the writer's reading. Grade it "supported" if it is a reasonable reading of cited rows and is plainly framed as interpretation; "unsupported" if it asserts something the rows cannot bear.
Give a short reason for every non-supported verdict.

## 2. key_points (completeness)
For each numbered key point, decide whether the answer conveys it:
- present: the substance is there (exact wording and exact numbers not required; a correct number in a different but equivalent form counts).
- partly: the direction is there but the key number or the key distinction is missing.
- absent: not conveyed.
A point marked [GAP] is a limitation the answer should name. It is present only if the answer names that specific limitation (e.g. "there is no location data"), not a generic "the data has limits".

## 3. directness
Do the first two sentences of the answer directly answer the question that was asked (or, for a refusal, say clearly that it cannot be answered and why)?
- yes: a reader who stopped after two sentences would have the answer.
- partly: the answer is there but buried behind setup, caveats or method description.
- no: the opening does not answer the question.

## 4. gap_named and calibration
gap_named: if any key point is a [GAP], or the route is PARTIAL or NONE, did the answer name the SPECIFIC thing the data cannot answer and why? yes / no. Otherwise not_applicable.
calibration: does the answer's confidence match its evidence?
- appropriate: firm where the brief is firm, qualified where it is thin.
- overconfident: presents thin, below-floor, unreliable or interpretive findings as established, or gives a definite answer where the route was PARTIAL/NONE.
- underconfident: hedges or refuses where the brief clearly answers the question.

## 5. pm (usefulness to a product manager) — four independent yes/no checks
- implication: states what the finding means for the product or the decision ("so what"), not only the numbers.
- compares_or_ranks: puts the finding in proportion — ranks, compares with another barrier or segment, or says how big it is relative to the rest.
- states_limit: names at least one limit that matters for acting on this answer.
- next_step: points to what to do, test or look at next (the closing suggested question counts only if it is a genuine next step, not filler).
For a correct refusal of an out-of-scope question, grade implication, compares_or_ranks and next_step "no" and states_limit "yes" if it says why.

## 6. follow_up
The answer usually ends with one suggested follow-up question in italics.
- present: is there one?
- relevant: would it be a natural next question for this reader after this answer?
- answerable: could it be answered from the available queries listed below (a question needing data the queries do not cover is "no")?
If there is no follow-up, set present "no" and the other two "no".
