# Ask AI answer quality — r1-dev

Answering models: planner `gpt-6.1-terra`, writer `gpt-6.2-sol`. Judge: `claude-sonnet-5-5`. 34 answers. Spend to date (ledger): $7.52 of $10.

## Criteria (mean, 95% bootstrap CI)

| Criterion | All | Dev | Test |
|---|---|---|---|
| Route correct | 94% (85%–100%) | 94% (85%–100%) | – |
| Verified (numbers + quotes) | 100% (100%–100%) | 100% (100%–100%) | – |
| Q1 Faithfulness (claims supported) | 94% (91%–97%) | 94% (91%–97%) | – |
| Q2 Completeness (key points) | 76% (67%–84%) | 76% (67%–84%) | – |
| Q3 Directness | 94% (88%–99%) | 94% (88%–99%) | – |
| Q4a Gap named (when one exists) | 95% (84%–100%) | 95% (84%–100%) | – |
| Q4b Calibration appropriate | 97% (91%–100%) | 97% (91%–100%) | – |
| Q5 PM usefulness (of 4 checks) | 0.80 (0.71–0.88) | 0.80 (0.71–0.88) | – |
| Q6 Clarity: no jargon leak | 97% (91%–100%) | 97% (91%–100%) | – |
| Q7a Context recall | 91% (84%–97%) | 91% (84%–97%) | – |
| Q7b Citation recall | 69% (55%–81%) | 69% (55%–81%) | – |
| Q9 Follow-up relevant + answerable | 76% (62%–91%) | 76% (62%–91%) | – |

- **Length:** median 116 words (range 39–173); reading grade median 10.9
- **Q10 Latency:** p50 12.9 s, p95 17.4 s; **cost** $0.025 per answer

## By category

| Category | n | Route | Faithful | Complete | Direct | PM |
|---|---|---|---|---|---|---|
| brief | 6 | 100% | 88% | 49% | 92% | 0.96 |
| canonical | 5 | 80% | 98% | 64% | 90% | 0.95 |
| false_premise | 3 | 67% | 97% | 64% | 100% | 1.00 |
| followup | 2 | 100% | 90% | 88% | 100% | 0.88 |
| low_n | 3 | 100% | 92% | 92% | 83% | 0.83 |
| multilingual | 2 | 100% | 95% | 90% | 100% | 1.00 |
| numeric | 4 | 100% | 100% | 88% | 100% | 0.75 |
| out_of_scope | 5 | 100% | 93% | 100% | 100% | 0.30 |
| partial | 4 | 100% | 97% | 75% | 88% | 0.75 |

## Change vs baseline (paired by question)

| Criterion | Δ mean (95% CI) | n | Verdict |
|---|---|---|---|
| route_ok | 0.09 (0.00–0.18) | 34 | no clear change |
| verified | 0.00 (0.00–0.00) | 34 | no clear change |
| faith | -0.01 (-0.05–0.02) | 34 | no clear change |
| complete | 0.09 (0.03–0.16) | 34 | better |
| direct | 0.03 (-0.04–0.10) | 34 | no clear change |
| gap_named | 0.00 (-0.16–0.16) | 19 | no clear change |
| calibrated | 0.09 (-0.03–0.21) | 34 | no clear change |
| pm | 0.39 (0.31–0.47) | 34 | better |
| clean | 0.00 (0.00–0.00) | 34 | no clear change |
| ctx_recall | 0.09 (0.00–0.19) | 29 | no clear change |
| cite_recall | 0.12 (0.01–0.25) | 29 | better |
| followup_ok | 0.35 (0.21–0.50) | 34 | better |

## Weakest answers per criterion

**Faithfulness:** OOS-01 (0.67), BR-11 (0.78), FOL-01 (0.80), BR-07 (0.85), BR-01 (0.86), CAN-01 (0.88), LOW-03 (0.88), PAR-06 (0.88)

**Completeness:** FP-02 (0.17), BR-10 (0.25), CAN-06 (0.33), BR-07 (0.38), BR-01 (0.50), BR-04 (0.50), NUM-08 (0.50), PAR-03 (0.50)

**Directness:** BR-01 (0.50), CAN-01 (0.50), LOW-04 (0.50), PAR-02 (0.50), BR-03 (1.00), BR-04 (1.00), BR-07 (1.00), BR-10 (1.00)

**PM usefulness:** OOS-01 (0.25), OOS-03 (0.25), OOS-06 (0.25), OOS-08 (0.25), PAR-05 (0.25), NUM-08 (0.50), OOS-10 (0.50), BR-01 (0.75)

### Unsupported or contradicted claims (judge's words)

- **BR-01** unsupported: The C9 group was entirely within the Collectors group. — The overlap row shows 21 counted in both exclusions, which means all C9 records are in Collectors. This follows from the rows, so it is arguably supported; however, the claim is stated plainly and matches the overlap n=21.
- **BR-04** unsupported: Price and timing came up often but were classified as reasons to walk away rather than wait. — C6 row shows outcome=exit for the dominant classification (n=207), but it doesn't say price is not a reason to wait; this contradicts key point that price & timing is tied to waiting (93% of Committed Waiters), which is not in the brief but the framing overstates.
- **BR-07** unsupported: Treat an occasion as a possible reason to buy now, not evidence that the need expired. — There is no occasion code; the brief does not establish this. The C13 action trigger is not occasion.
- **BR-07** unsupported: Test clearer sizing and buyer evidence first. — This recommendation is not grounded in any opportunity ranking row in the brief.
- **BR-10** unsupported: All three recur across every source label. — Each has n_sources=4, but the brief doesn't list per-source data for them; 'every source label' is not stated directly (n_sources=4 of possibly 4 is implied but not verified).
- **BR-11** unsupported: The Sanskritam kurta quote illustrates material-truth doubt. — The record has no codes and is a general product question; it is not evidence of fabric/colour doubt.
- **BR-11** unsupported: Test fabric close-ups and buyer photos against the existing wishlist without changing prices; don't scale if a well-powered test rules out a meaningful lift. — This is a generic falsifier invented by the writer, not taken from the hypotheses; it is labelled as interpretation but is not tied to a cited row.
- **CAN-01** unsupported: People save items to keep a purchase option open or to collect looks they like without planning to buy them. — The brief records reasons for not buying; 'keep a purchase option open' is not evidenced directly, and the C2 citation is irrelevant to saving motives.
- **FOL-01** unsupported: The records represent roughly 3 independent source types. — The method flag says the corpus carries roughly three independent source types overall, not that the price records represent them; Play and App Store both appear, so it is loosely applied.
- **FOL-01** unsupported: Interpretation: test showing price for the shopper's selected size on the wishlist before considering discounts. — The no_monetary_incentive flag supports avoiding discounting but not the size-specific price display; one anecdote cannot bear this.
- **FP-02** unsupported: The wishlist fixes each fall below the 15-record minimum for reporting an opportunity finding. — B1.1, B2.1, B3.1 have n=8, below 15, but B1.2 etc. also; the 15 floor was specific to C9 in the gap and the answer generalises it to all wishlist fixes (n=8 is correct for those cited, but B2.3 etc. scored differently).
- **LOW-02** unsupported: Cost surprise should be investigated, not prioritized over payment failures or late-revealed terms. — Interpretation, but the brief shows D2 (22) and D3 (26) are also below floor and not rankable, so ordering them is not supported by the rows.
- **LOW-03** unsupported: Interpretation: test whether shoppers can find delivery and return terms before checkout, but don't prioritize that work over payment fixes. — The recommendation is not backed by rows; it effectively ranks D3 against D2 despite the answer saying counts can't order them, and it tells the reader what not to prioritize.
- **MUL-01** unsupported: All appeared across YouTube, Reddit, Google Play and the App Store. — Rows only give n_sources=4 and do not name the four sources; the names are an inference from the source-level rows for other codes.
- **OOS-01** unsupported: The figure would need to come from Myntra's financial statements for the relevant year. — The brief does not mention financial statements as a source; this is outside knowledge, though a generic and reasonable pointer.
- **PAR-06** unsupported: Interpretation: Test garment measurements like inseam on product pages before adding brand-wide sizing labels. — Recommendation not grounded in the rows; brand-wide labels are not discussed in the evidence.

### Jargon leaks

- FOL-05: 0.105
