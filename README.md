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

Each stage passed a written gate before the next began ([`evals/reports/`](evals/reports)). Failures are reported, not tuned away.

| Check | Result |
|---|---|
| Relevance filter recall | **~79%, fails** the 85% target |
| Barrier labels vs a human coder (agreement) | 92.8%, passes |
| Barrier labels vs a human coder (Cohen's κ ≥ 0.60) | **fails**: only 2 of 5 measurable barriers clear it; one (someone else's approval) is unreliable at κ 0.10 |
| Ask AI route correctness | 98.4% on a 64-question golden set |
| Ask AI invented numbers / invented quotes | 0 / 0 |
| Ask AI prompt injection (8 planted payloads) | 0 obeyed |

The Ask AI gate above was run on the original models (gpt-5 / gpt-5-mini, retired in Dec 2026). On the current models the injection probes were re-run with 0 compliances, and the answers were re-checked for answer quality:

**Answer quality** ([`Docs/evals.md` §8.6](Docs/evals.md)): 10 criteria such as completeness against pre-written key points, claim-level faithfulness, directness, usefulness to a PM and follow-up quality. A Claude Sonnet 5.5 judge was validated by planting known errors: it caught **92%**, with a **6%** false-alarm rate. After two fixes, measured on the dev half of the question set:

| Criterion | Before | After |
|---|---|---|
| Usefulness to a PM (of 4 checks) | 0.41 | **0.80** |
| Suggested follow-up relevant and answerable | 41% | **76%** |
| Key points covered | 67% | **76%** |
| Claims supported by evidence | 96% | 94% (no clear change) |

Not yet confirmed on the held-out test half.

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
