# rtm-trendwatcher

A small personal content-curation pipeline. Collects public posts from a handful of sources, deduplicates them into a Postgres database, and delivers a weekly digest to a personal Telegram channel. Read-only consumer of public APIs; no reposting, no commenting, no model training on collected content.

## Why this exists

I read a lot of scattered AI/SMB content across Hacker News, a few subreddits, and YouTube. Rather than scroll each one daily, this pipeline does the scroll once, scores and clusters the signal, and drops a short digest into Telegram. Output is for me only — one channel, one reader.

## Architecture

```
          ┌───────────────────────┐
          │  Sources (public)     │
          │  - Hacker News (done) │
          │  - Reddit (planned)   │
          │  - YouTube (planned)  │
          │  - RSS feeds (planned)│
          └───────────┬───────────┘
                      │
              collectors/*.py
                      │
              ┌───────▼───────┐
              │  Postgres 16  │
              │  trendwatch.* │
              └───────┬───────┘
                      │
                 curator
                 (LLM scoring +
                  clustering)
                      │
              ┌───────▼───────┐
              │  Telegram bot │
              │  (private)    │
              └───────────────┘
```

All sources pull public content through official APIs or official public endpoints. Items are deduplicated by content hash over a 14-day window. The curator step scores candidates against a fixed set of content pillars and emits a ranked shortlist.

## Status

| Layer | Component | Status |
|-------|-----------|--------|
| A.1 | Hacker News collector (Algolia) | ✅ working |
| A.1 | Reddit collector (OAuth script-app) | 🟡 pending Reddit API approval |
| A.1 | YouTube collector (Data API v3) | 📋 planned |
| A.1 | RSS collector (Import AI, Latent Space, …) | 📋 planned |
| A.3 | Postgres schema | ✅ applied |
| A.4 | LLM curator + digest formatter | 📋 planned |
| B   | Telegram delivery | 📋 planned |

## Reddit usage (what the app will do)

- OAuth2 script-app, authenticated via `oauth.reddit.com`.
- Read-only: `GET /r/<sub>/search`, `GET /r/<sub>/hot`, `GET /r/<sub>/top`.
- Target subreddits: a small fixed list in the SMB / AI-tooling / indie-SaaS space (`r/smallbusiness`, `r/SaaS`, `r/AI_Agents`, `r/n8n`, `r/Entrepreneur`, etc.). Full list in `config/sources.example.yaml` when added.
- Volume: ~1 request per subreddit per day. Well under the 100 req/min limit.
- **The app account posts nothing, comments nothing, votes on nothing, and sends no DMs.** Collected post titles and URLs are written to a private database and summarized in a private Telegram channel with a single reader.
- No Reddit content is used to train machine-learning models.
- No Reddit content is resold or relicensed.

## Stack

- Python 3.12
- Postgres 16
- `requests` + `psycopg[binary]` + `python-dotenv` (minimal deps)

## Running locally

```bash
# 1. Postgres: create database and apply schema
createdb rtm
psql rtm -f schema.sql

# 2. Install deps
pip install -r requirements.txt

# 3. Env: copy example and fill DATABASE_URL
cp .env.example ~/.env
# then edit ~/.env

# 4. Run HN collector once
python collector_hn.py
```

Currently the repo ships only the HN collector as a reference. Reddit and YouTube collectors land when their respective API access is approved / enabled.

## Schema highlights

Three tables in the `trendwatch` schema:

- `items` — one row per collected post, indexed by `source`, `seen_at`, `score`, and `pillar`. Deduplication on `hash` (sha256 of URL).
- `sources` — runtime config of enabled collectors. Lets the operator turn a source on/off without code changes.
- `digests` — history of curator-produced digests, including which item IDs were included.

Full DDL in `schema.sql`.

## License

MIT. See `LICENSE`.

## Author

Artem Mon (`@chefrtm`). Personal project, not affiliated with any company or product.
