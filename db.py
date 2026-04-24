"""Tiny DB helper for trendwatch. One connection per run (cron-friendly)."""
import hashlib
import json
import os
from contextlib import contextmanager
from typing import Iterator

import psycopg
from dotenv import load_dotenv

load_dotenv(os.path.expanduser("~/.env"))
DATABASE_URL = os.environ["DATABASE_URL"]


@contextmanager
def connect() -> Iterator[psycopg.Connection]:
    with psycopg.connect(DATABASE_URL) as conn:
        yield conn


def make_hash(*parts: str) -> str:
    """Stable sha256 hash from arbitrary string parts. Used for dedup."""
    h = hashlib.sha256()
    for p in parts:
        h.update((p or "").encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()


def insert_item(
    conn: psycopg.Connection,
    *,
    source: str,
    hash: str,
    url: str | None = None,
    author: str | None = None,
    title: str | None = None,
    text: str | None = None,
    score: int | None = None,
    posted_at: str | None = None,
    raw: dict | None = None,
) -> bool:
    """Insert one item. Returns True if inserted, False if already existed (dedup)."""
    sql = """
        INSERT INTO trendwatch.items
            (source, url, author, title, text, score, posted_at, hash, raw)
        VALUES
            (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (hash) DO NOTHING
        RETURNING id
    """
    with conn.cursor() as cur:
        cur.execute(
            sql,
            (
                source,
                url,
                author,
                title,
                text,
                score,
                posted_at,
                hash,
                json.dumps(raw) if raw is not None else None,
            ),
        )
        row = cur.fetchone()
    return row is not None


def count_recent(conn: psycopg.Connection, source: str | None = None, days: int = 1) -> int:
    sql = "SELECT COUNT(*) FROM trendwatch.items WHERE seen_at > NOW() - INTERVAL '%s days'"
    params: list = [days]
    if source:
        sql += " AND source = %s"
        params.append(source)
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone()[0]
