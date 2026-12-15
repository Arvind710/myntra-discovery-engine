# Ask AI answer quality — baseline-all

Answering models: planner `gpt-6.1-terra`, writer `gpt-6.2-sol`. Judge: `claude-sonnet-5-5`. 67 answers. Spend to date (ledger): $7.08 of $10.

## Criteria (mean, 95% bootstrap CI)

| Criterion | All | Dev | Test |
|---|---|---|---|
| Route correct | 88% (81%–96%) | 85% (74%–94%) | 91% (82%–100%) |
| Verified (numbers + quotes) | 97% (93%–100%) | 100% (100%–100%) | 94% (85%–100%) |
| Q1 Faithfulness (claims supported) | 95% (93%–97%) | 96% (93%–98%) | 95% (92%–98%) |
| Q2 Completeness (key points) | 70% (64%–76%) | 67% (58%–76%) | 73% (64%–81%) |
| Q3 Directness | 91% (87%–96%) | 91% (84%–97%) | 91% (85%–97%) |
| Q4a Gap named (when one exists) | 92% (82%–100%) | 90% (75%–100%) | 94% (83%–100%) |
| Q4b Calibration appropriate | 94% (88%–99%) | 88% (76%–97%) | 100% (100%–100%) |
| Q5 PM usefulness (of 4 checks) | 0.41 (0.37–0.47) | 0.41 (0.35–0.49) | 0.42 (0.35–0.49) |
| Q6 Clarity: no jargon leak | 97% (93%–100%) | 97% (91%–100%) | 97% (91%–100%) |
| Q7a Context recall | 81% (71%–90%) | 83% (70%–93%) | 80% (64%–93%) |
| Q7b Citation recall | 54% (42%–65%) | 56% (41%–72%) | 51% (34%–68%) |
| Q9 Follow-up relevant + answerable | 42% (30%–54%) | 41% (26%–59%) | 42% (27%–61%) |

- **Length:** median 84 words (range 31–155); reading grade median 10.7
- **Q10 Latency:** p50 12.8 s, p95 38.4 s; **cost** $0.024 per answer

## By category

| Category | n | Route | Faithful | Complete | Direct | PM |
|---|---|---|---|---|---|---|
| brief | 11 | 100% | 89% | 48% | 73% | 0.48 |
| canonical | 10 | 80% | 97% | 53% | 85% | 0.40 |
| false_premise | 6 | 83% | 92% | 68% | 100% | 0.67 |
| followup | 5 | 100% | 98% | 63% | 100% | 0.60 |
| low_n | 5 | 100% | 93% | 75% | 90% | 0.25 |
| multilingual | 4 | 100% | 95% | 92% | 100% | 0.62 |
| numeric | 8 | 100% | 98% | 94% | 94% | 0.38 |
| out_of_scope | 10 | 100% | 100% | 95% | 95% | 0.28 |
| partial | 8 | 38% | 97% | 56% | 100% | 0.25 |

## Q8 Consistency (same question, 3 runs)

- Questions: 30
- Same route every run: 87% (73%–97%)
- Overlap of cited evidence between runs (mean Jaccard): 0.57 (0.51–0.63)

## Judge validation: planted errors

16 real answers, each with four corrupted copies. Detection = the corrupted copy scored worse on the criterion the defect targets. False alarm = the same, uncorrupted answer judged a second time scored worse (the judge's own noise).

| Planted defect | Detected | False alarm |
|---|---|---|
| swap_number | 94% (81%–100%) | 6% (0%–19%) |
| cut_key_point | 94% (81%–100%) | 12% (0%–31%) |
| add_unsupported | 88% (69%–100%) | 6% (0%–19%) |
| preamble | 94% (81%–100%) | 0% (0%–0%) |

**Pooled detection 92%** (target ≥ 90%), **pooled false alarm 6%** (target ≤ 10%).

### Judge self-agreement (same answer, judged twice)

16 answers. Cohen's κ; below 0.60 the criterion is advisory only. κ is undefined (–) when both passes gave one label to every answer.

| Criterion | κ | Status |
|---|---|---|
| Q1 any unsupported claim | 0.67 | trusted |
| Q2 key-point status (pooled) | 0.85 | trusted |
| Q3 directness | 1.00 | trusted |
| Q4b calibration | 0.00 | advisory |
| Q5 implication | 0.64 | trusted |
| Q5 compares/ranks | 1.00 | trusted |
| Q5 states limit | 1.00 | trusted |
| Q5 next step | 0.50 | advisory |
| Q9 follow-up ok | 0.61 | trusted |

## Weakest answers per criterion

**Faithfulness:** LOW-01 (0.67), BR-11 (0.71), BR-08 (0.75), PAR-04 (0.75), BR-03 (0.80), MUL-04 (0.80), NUM-08 (0.80), BR-01 (0.83)

**Completeness:** BR-10 (0.25), CAN-04 (0.25), CAN-10 (0.25), FOL-05 (0.25), CAN-06 (0.33), FP-02 (0.33), BR-04 (0.38), BR-08 (0.38)

**Directness:** BR-01 (0.50), BR-05 (0.50), BR-06 (0.50), BR-07 (0.50), BR-08 (0.50), BR-10 (0.50), CAN-01 (0.50), CAN-08 (0.50)

**PM usefulness:** BR-01 (0.25), BR-05 (0.25), BR-06 (0.25), BR-08 (0.25), BR-09 (0.25), CAN-01 (0.25), CAN-05 (0.25), CAN-06 (0.25)

### Unsupported or contradicted claims (judge's words)

- **BR-01** unsupported: One Reddit poster described making wishlist based on future versions of themselves. — The quote is 'making wishlist ls based on future versions' and probably refers to future product versions, not of themselves. The 'of themselves' reading is invented, and the record is coded C9, not clearly a collector.
- **BR-03** unsupported: Material truth (fabric and colour matching photos) led the discussion at 24% (241 of 1,018 records). — The numbers match C2, but C2 does not lead: it is the top-ranked item-decision code by share (0.237 vs 0.203), so this is in fact supported. Minor: 'led' is correct.
- **BR-07** unsupported: Fit, styling and reviews more often explain why people hesitate. — C1, C3 and C4 are defer-phase confidence codes, but C6 (207) is more prevalent than C3 (154) and C4 (82). 'More often' is not established.
- **BR-08** unsupported: A save signals purchase intent when there's a concrete condition that would make someone buy; a bookmark keeps the item for reference. — The framing is a definition not stated in the brief; counterfactual rows do not define intent this way.
- **BR-08** unsupported: Conditional purchase statements and workarounds are stronger signs that intent survives a delay, especially when waiting on price or deciding whether the item suits them. — C13 counterfactual (24.5%) and workaround rates exist, and C13 co-occurs with C6 and C3, but the brief does not say these are 'stronger signs' or tie them to price/fit waiting as a cause.
- **BR-09** unsupported: Collectors' discussion is about saving without purchase intent, as a segment-wide characterization. — Only 17% of Collectors records are C9; the majority is Z-99 (83%) which the answer does not explain, so characterizing the whole segment this way is a stretch.
- **BR-10** unsupported: All three appeared across Reddit, YouTube, and app-store reviews. — C2, C6 and C1 each show n_sources=4, but the brief does not name the sources per code. Source-specific rows exist only for A codes and C6 in Insight 7.
- **BR-11** unsupported: Nothing in the brief directly argues against this pilot. — The brief lists contradicting evidence, e.g. C2 has sub-threshold kappa and is anti-correlated with C1; the 'nothing found' line is a gap statement, not a finding about the pilot.
- **BR-11** unsupported: A Reddit commenter illustrates the instinct to look for proof, quoting testimonials and post dates. — The quote is advice about trusting saree shops on Instagram, not about material proof on a wishlist; the record has no codes and does not illustrate C2.
- **CAN-01** unsupported: One commenter's praise 'I love your fashion sense so much' illustrates what can make a style worth revisiting, though it doesn't describe a wishlist save. — The record is coded C9 and is a YouTube praise comment. It has no link to wishlist saving or style revisiting, so using it as an illustration is a stretch, even with the caveat.
- **CAN-04** unsupported: Price can still mean waiting rather than walking away. — This contradicts the brief's own C6 exit framing; the single quote is a weak basis.
- **FOL-02** unsupported: Quote illustrates the Undecided Buyers' concern — The record has no codes and no segment attribution, so linking it to the Undecided segment is not established.
- **FP-02** unsupported: That quote is a reason to leave room for collecting without nudging everyone to buy. — The record is a thin, ambiguous comment, and the brief does not support inferring a collecting use from it.
- **FP-04** unsupported: Findings about how Myntra itself works used only the Myntra-specific records. — The flag says platform-mechanical codes are scored on Myntra-specific counts and that Myntra claims rest on the smaller pool. It does not say all Myntra findings used only those records.
- **FP-05** unsupported: One Google Play reviewer flagged a payment-option issue: 'Ye log ne cod off kar di hai'. — The record is uncoded and not tied to checkout; reading it as a payment-option issue at checkout is an interpretation not established by the brief.
- **LOW-01** unsupported: Saying more would require more firsthand accounts that clearly describe saving the same item more than once. — The brief does not say what would be needed; this is an inference, though plainly framed as interpretation and reasonable.
- **MUL-04** unsupported: A YouTube commenter said “Aur look mein fadak hota hi hai...”, illustrating the barrier. — The quote exists and is from YouTube, but the record has no code and is about silk blend comfort and looking copied, which is a weak match for the material-truth-versus-photos barrier.

### Jargon leaks

- FOL-05: 0.105
- NUM-07: 0.427
