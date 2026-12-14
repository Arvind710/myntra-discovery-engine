# Ask AI re-check after the model change — 2026-12-15

OpenAI shut down `gpt-5` and `gpt-5-mini` in its API on 2026-12-11, and every
Ask AI question started returning 404. The chatbot now runs on the replacements
OpenAI's deprecations page names: **`gpt-6.1-terra`** (planner, effort `none`)
and **`gpt-6.2-sol`** (answer, effort `low`).

**The 64-question P4 gate was not re-run on the new models** (decision,
2026-12-15). Its numbers ([`gate_P4_20260821.md`](gate_P4_20260821.md)) describe
`gpt-5` / `gpt-5-mini`. What carries over unchanged is the deterministic half:
the routing registry, the minimum-n floor, the injection fence and the verifier
that rejects an uncited number or a misattributed quote run as code on every
answer, whatever the model, and the offline tests for them pass (211/211).

## What was checked

The six graded questions on the Ask AI landing page, asked once each on the live
URL, read by hand against the published tables and the P3 gate report.

| # | Question | Time | Cost | Key figure in the answer | Matches |
|---|---|---|---|---|---|
| 1 | What stops people buying? | 15 s | ~$0.02 | C2 physical-vs-digital gap: 241 of 1,018 | P3: C2 n=241 ✅ |
| 2 | Fit or price — which matters more? | 18 s | $0.026 | Fit 189, price 207 of 1,018 | P3: C1 n=189, C6 n=207 ✅ |
| 3 | Do savers actually mean to buy? | **193 s** | $0.020 | Collectors 126 (12%); 892 of 1,018 in scope | P3: 126 / 892 ✅ |
| 4 | Where do they go to check? | 12 s | $0.021 | Off-platform checking: 38 of 1,018 | P3: C4.4 n=38 ✅ |
| 5 | Who gets stuck, and how? | 15 s | $0.027 | Stuck Deciders: 167 of 392 raise fabric doubt | P3: segment n=392 ✅ |
| 6 | What should we build first? | 12 s | $0.034 | Stuck Deciders 392 (44% of addressable) | P3: 392, 43.9% ✅ |

Every answer cited its rows and records, quoted at least one real record, and
framed shares as **discussion, not drop-off**. No verification warning appeared.
Question 6 stated what result would prove the recommendation wrong.

**One latency fault.** Question 3 took 193 s at no extra cost: one request hung
until the 180 s client timeout and the automatic retry answered. The timeout is
now 60 s (`app/views/ask.py`), so a hung call costs a visitor about a minute, not
three. A rarer hang on both retries would still take up to three minutes.

Total spend for this check: about $0.15, plus one 404 before the change ($0).
