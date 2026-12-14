# Security Policy

## Reporting a vulnerability

Please do **not** open a public issue. Use **Security → Report a vulnerability** on this repository, with a description, steps to reproduce and the likely impact. I'll acknowledge within 48 hours.

## Secrets

The deployed app needs one secret; the offline pipeline needs a few more. None is ever committed: `.streamlit/secrets.toml` and `.env` are git-ignored, and [`.streamlit/secrets.toml.example`](.streamlit/secrets.toml.example) lists the names.

| Secret | Used by | Purpose |
|---|---|---|
| `OPENAI_API_KEY` | App (Ask AI) and pipeline | Model calls. Without it the app still renders and Ask AI says it is not configured |
| `LABEL_PASSWORD` | Local labelling page only | Gates the gold-set labelling tool |
| `AUTHOR_SALT` | Pipeline only | Salts author hashes (below) |
| `youtube.api_key` | Pipeline only | YouTube Data API v3 collection |

## Personal data

- **No author handles are stored.** Each author becomes a salted SHA-256 hash at collection time (`pipeline/collect/base.py`); the salt never left the machine, so the hashes in the committed `data/corpus.db` cannot be reversed. The pipeline refuses to write an unsalted hash.
- The corpus is public posts, reviews and comments. Records keep their source URL so every claim can be checked.
- The app shows quotes and counts, never profiles of individuals.

## Ask AI on a public URL

- At most 15 questions per browser session and 150 per day across all visitors (both unit-tested), and empty or gibberish input is rejected before any paid call. The API key also has a monthly spend limit in the OpenAI dashboard.
- Answers come only from the frozen corpus and analysis tables (BM25 + routed SQL); the model has no tools, browsing or write access.
- Instructions planted in the corpus are treated as evidence, never obeyed: 8 of 8 injection payloads resisted in the P4 gate ([`evals/reports/gate_P4_20260821.md`](evals/reports/gate_P4_20260821.md)).
