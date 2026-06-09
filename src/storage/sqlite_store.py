from __future__ import annotations

import json
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from src.models.product_result import ProductResult

_ARCHIVE_DIR = Path("data_stored")
_DEFAULT_PATH = Path("data/results.sqlite3")

_DDL = """
CREATE TABLE IF NOT EXISTS crawl_results (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    product_query     TEXT    NOT NULL,
    retailer          TEXT    NOT NULL,
    rank              INTEGER NOT NULL DEFAULT 1,
    brand             TEXT,
    product_name      TEXT,
    raw_product_title TEXT,
    price             TEXT,
    review_score      REAL,
    review_count      TEXT,
    availability      TEXT,
    source_url        TEXT,
    crawled_at        TEXT    NOT NULL,
    raw_json          TEXT    NOT NULL
)
"""

_IDX = "CREATE INDEX IF NOT EXISTS idx_crawl_results_lookup ON crawl_results (retailer, product_query)"

_INSERT = """
INSERT INTO crawl_results (
    product_query, retailer, rank, brand,
    product_name, raw_product_title,
    price, review_score, review_count,
    availability, source_url, crawled_at, raw_json
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""


def _rows(results: Iterable[ProductResult]) -> list[tuple]:
    return [
        (
            r.product_query,
            r.retailer,
            r.rank,
            r.brand,
            r.product_name,
            r.raw_product_title,
            r.price,
            r.review_score,
            r.review_count,
            r.availability,
            r.source_url,
            r.crawled_at,
            json.dumps(r.raw, ensure_ascii=False),
        )
        for r in results
    ]


def _migrate_db(conn: sqlite3.Connection) -> None:
    """Add any columns that exist in the schema but not in the table (forward migration)."""
    cursor = conn.execute("PRAGMA table_info(crawl_results)")
    existing = {row[1] for row in cursor.fetchall()}
    migrations = {
        "rank":              "ALTER TABLE crawl_results ADD COLUMN rank INTEGER NOT NULL DEFAULT 1",
        "brand":             "ALTER TABLE crawl_results ADD COLUMN brand TEXT",
        "raw_product_title": "ALTER TABLE crawl_results ADD COLUMN raw_product_title TEXT",
        "review_score":      "ALTER TABLE crawl_results ADD COLUMN review_score REAL",
        "review_count":      "ALTER TABLE crawl_results ADD COLUMN review_count TEXT",
    }
    for col, sql in migrations.items():
        if col not in existing:
            conn.execute(sql)
    for col in ("unit_price", "unit_price_str"):
        if col in existing:
            conn.execute(f"ALTER TABLE crawl_results DROP COLUMN {col}")
    conn.commit()


def _init_db(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as conn:
        conn.execute(_DDL)
        conn.execute(_IDX)
        _migrate_db(conn)
        conn.commit()


class SqliteStore:
    def __init__(self, path: str | Path = _DEFAULT_PATH) -> None:
        self.path = Path(path)
        _init_db(self.path)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def clear(self) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM crawl_results")
            conn.commit()

    def write(self, results: Iterable[ProductResult]) -> Path:
        """Replace data/results.sqlite3 with current run results."""
        self.clear()
        rows = _rows(results)
        with self._connect() as conn:
            conn.executemany(_INSERT, rows)
            conn.commit()
        return self.path

    def write_archive(self, results: Iterable[ProductResult]) -> Path:
        """Write a timestamped archive to data_stored/ and return its path."""
        _ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        archive_path = _ARCHIVE_DIR / f"results_{timestamp}.sqlite3"
        _init_db(archive_path)
        rows = _rows(results)
        with sqlite3.connect(archive_path) as conn:
            conn.executemany(_INSERT, rows)
            conn.commit()
        return archive_path

    def count_rows(self) -> int:
        with self._connect() as conn:
            cursor = conn.execute("SELECT COUNT(*) AS total FROM crawl_results")
            row = cursor.fetchone()
            return int(row["total"] if row else 0)
