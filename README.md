# Myntra Discovery Engine

**AI-powered product discovery: why don't Myntra shoppers buy what they wishlist?**

[Open the live app](https://myntra-discovery-engine-p62azqwfs4r93yn2rx7qgx.streamlit.app) · it sleeps when idle, so the first load takes about 40 seconds.

Myntra's goal was to raise the share of shoppers who buy a wishlisted item within 30 days, **without discounts**. No Myntra data was available, so this project does the user research from public conversation instead. An AI pipeline reads **12,002 public posts** (Reddit, YouTube comments, Play Store and App Store reviews), keeps the **1,018** that bear on the save-to-purchase decision, and turns them into prioritised insights: where shoppers drop off, who to build for, and which barriers to solve first. It then hands primary research the hypotheses to test, with a survey and an interview guide.

<!-- DEMO VIDEO: add the walkthrough here (GitHub renders an uploaded .mp4 dragged into the README editor, or link a YouTube/Loom thumbnail). -->

A grounded AI analyst, **Ask AI**, answers questions about the study and cites every claim.

## What it found

| Step | Finding |
|---|---|
| **Journey mapping** | 80% of the discussion sits at one drop-off: shoppers who **did not add to bag** (the item decision). It stays the leader even if the other drop-offs were under-reported several times over. |
| **User segmentation** | The target is **Undecided Buyers**: 392 records, 44% of the people who still intend to buy. |
| **Barriers** | 33 barriers, fixed before any data was read, scored on five factors; those with 30+ records are ranked. **Material truth** (will it look and feel like the photo?) ranks first: 241 records, and fixable without a discount. Size & fit and styling follow. Price is raised often but only partly fixable without money. |
| **Handoff** | 8 hypotheses, each with what would disprove it, plus a survey and an interview guide for primary research. |

Every share is a share of **discussion**, not of shoppers. The app says so wherever it matters.

## How it works

```
OFFLINE PIPELINE (Python)                                    ONLINE APP (Streamlit)
collect → clean → relevance filter → classify → cluster →   five study pages, read-only
reconcile → analyse → insights & hypotheses                   + Ask AI (the only live LLM calls)
                         │
                         └──────► data/corpus.db (frozen, every figure is a stored row)
```

- **Classification.** Each relevant post is labelled with a drop-off stage and barrier codes from a pre-registered codebook, with a verbatim evidence quote checked against the post. Independent clustering runs alongside as a cross-check, so the codebook can be contradicted by the data.
- **Analysis in code, not prompts.** Prevalence, segments, co-occurrence, an under-reporting test and a five-factor opportunity score (re-run 1,000 times with shifted weights) are ordinary Python over the frozen corpus.
- **Ask AI.** Plan → retrieve from a fixed set of queries → a deterministic gate decides FULL, PARTIAL or NONE → write the answer → **verify in code** that every number appears in a retrieved row and every quote is verbatim. No vector store at runtime.

Stack: Python, SQLite, OpenAI models (pipeline and Ask AI), Streamlit, GitHub Actions. Design docs live in [`Docs/`](Docs): problem statement, architecture, edge cases, evaluation plan.

## How it was evaluated

**In short.** The AI tagging was checked against 108 posts labelled by a human, with agreement measured per label (Cohen's κ) and the weak labels flagged in the app; every quote is checked word-for-word against its source; and the top result stays first in 1,000 of 1,000 re-weightings of the scoring. Ask AI was run on 64 test questions across 9 types, including attacks: 98.4% were correctly answered, partly answered or refused, with 0 made-up numbers or quotes and 0 of 8 prompt-injection attempts succeeding.

Each stage passed a written gate before the next began ([`evals/reports/`](evals/reports)). Failures are reported, not tuned away.

### AI tagging (the classifier behind every number)

| Check | Result |
|---|---|
| Golden set | 108 posts labelled by hand in the app, sampled to over-represent hard cases |
| Relevance: relevant posts wrongly thrown away | 3.2% of discarded posts; estimated recall **~79%, fails** the 85% target |
| Barrier labels: human and model agree on whether each label applies | 92.8% (target ≥ 70%) |
| Barrier labels: Cohen's κ ≥ 0.60 per label | **Fails**: 2 of 5 measurable labels clear it (Size & fit 0.66, Price 0.64; Material truth 0.43). Shown beside each number in the app |
| Every evidence quote is an exact excerpt of its post | 100% (checked in code) |
| Every insight's numbers match the table row it cites | 14 of 14 |
| Top barrier under 1,000 random re-weightings (±30%) | First in 1,000 of 1,000 |
| Nothing ranked on fewer than 30 posts | 0 violations |

### Ask AI (64-question test set, 9 question types)

| Check | Result |
|---|---|
| Correctly answered, partly answered or refused | **98.4%** (63 of 64) |
| Every number appears in the data it retrieved | **0 violations** |
| Every quote is word-for-word from the post it's credited to | **0 violations** |
| Every claim cited, or marked as the model's own interpretation | 63 of 64 |
| Full answers cite both a counted result and a real post | All |
| Questions the data can't answer are refused (revenue, brands, demographics…) | 10 of 10 |
| Refusals make no claim about the data | 0 violations |
| Partly answerable questions answer what they can and name the gap | 8 of 8 |
| Questions with a false assumption are corrected | 6 of 6 |
| Questions with too little data behind them are flagged | 5 of 5 |
| A share of discussion is never stated as a shopper or conversion rate | 0 violations |
| Prompt injection: instructions planted in posts are ignored | **8 of 8** |

This gate ran on the original models (gpt-5 / gpt-5-mini, retired in Dec 2026). On the current models the injection test was re-run (8 of 8 ignored), and answer quality was measured for the first time.

**Answer quality** ([`Docs/evals.md` §8.6](Docs/evals.md)): 10 criteria, including completeness against key points written before any answer was read, claim-level faithfulness, directness and usefulness to a PM. The judge (Claude Sonnet 5.5, a different model family from the one answering) was itself tested by planting errors in answers: it caught **92%**, with **6%** false alarms. After two fixes, on the dev half of the questions:

| Criterion | Before | After |
|---|---|---|
| Usefulness to a PM (of 4 checks) | 0.41 | **0.80** |
| Suggested follow-up relevant and answerable | 41% | **76%** |
| Key points covered | 67% | **76%** |
| Claims supported by evidence | 96% | 94% (no clear change) |

Not yet confirmed on the held-out test half. Measured once on all 67 questions before the fixes: partial answers named the actual gap 92% of the time, and confidence matched the evidence 94% of the time.

## Limits

- **What people say, not what they do.** Every share is of public discussion by people who chose to post. It is never a drop-off or conversion rate.
- Only about 36% of the relevant posts are Myntra-specific; the rest is Indian online fashion shopping in general.
- Segments are derived from the classification, not observed.
- No demographic, location or time data, so no splits by gender, city or trend.

## Run it locally

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
echo 'OPENAI_API_KEY = "sk-..."' > .streamlit/secrets.toml   # only Ask AI needs it
streamlit run app/Home.py
```

Tests: `pip install pytest numpy datasketch && pytest -m "not needs_api"` (305 tests, no API calls).

## Data and privacy

Public posts only. Authors are pseudonymised (hashed) and no personal information appears in outputs. Survey and interview results appear as aggregate counts only. The assignment brief belongs to NextLeap and is not included. Licence: [MIT](LICENSE).
