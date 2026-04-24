# Architecture notes

## Layers

Three layers, two independent loops.

### Layer A — Trendwatch (automated)

Runs on a cron schedule (07:00 EU). Each enabled source is polled, new items are inserted into `trendwatch.items`, duplicates are dropped.

- **A.1 — Collectors.** One Python module per source. Each collector is standalone: it knows how to fetch its source and how to call `db.insert_item`. No orchestrator.
- **A.2 — Manual inbox (planned).** A Telegram bot handler accepts screenshots, URLs, and voice notes from the operator. Items flow into the same `items` table with `source=manual_<platform>`.
- **A.3 — Storage.** Postgres 16, schema `trendwatch`, isolated from any future application schemas (linkedin, outreach, etc.). Deduplication on `hash` over a 14-day window.
- **A.4 — Curator + Digest (planned).** An LLM scores the most recent items against a fixed set of content pillars and emits a ranked shortlist. The digest is posted to a private Telegram channel.

### Layer B — Post production (human-in-the-loop)

Out of scope for this repo. Handled via separate CLI tooling.

### Layer C — Engagement & learning

Out of scope for this repo. Manual work on the publishing platform after posts go live.

## Source contract

Each collector must:

1. Read its credentials from environment (`~/.env`).
2. Fetch a bounded batch of items (typically 20–50).
3. Compute `hash = sha256(url)` (or `sha256(source+title+text[:200])` when no URL).
4. Call `db.insert_item(...)`. The DB-level `ON CONFLICT (hash) DO NOTHING` handles dedup.
5. Print a one-line summary: `[ingest] seen=N inserted=M dup=K`.
6. Exit non-zero on unrecoverable failure so cron surfaces it.

## API access principles

- Use **official** APIs wherever they exist (`oauth.reddit.com`, YouTube Data API v3, HN Algolia).
- Never scrape UI, never spoof user-agents, never re-authenticate to rotate quotas.
- Stay well under published rate limits (target: ≤ 10% of quota per day).
- When an API requires pre-approval (Reddit, post-November-2025), submit the approval request and wait. No workarounds.

## Deduplication

`trendwatch.items.hash` is a `UNIQUE NOT NULL TEXT`. Default strategy:

- If the item has a stable canonical URL → `sha256(url)`.
- Else → `sha256(source + "\x00" + title + "\x00" + text[:200])`.

The 14-day uniqueness window is enforced at the application level; rows are not deleted, only ignored on insert.

## Pillars

A small closed enum of content themes used by the curator (Layer A.4). The shortlist is produced by scoring each item against the active pillar set. Current draft pillars:

- `daily_work` — AI tools and workflows for solo operators / small teams.
- `smb_ops` — operational automation for small businesses (customer support, ops, marketing).
- `futures` — forward-looking signals (new platforms, policy shifts, category movement).

Pillars live in configuration, not code, so they can evolve without migration.
