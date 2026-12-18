"""SQLite database initialization, connection management, and atomic transactions."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS import_batches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    filename TEXT NOT NULL,
    imported_at_utc TEXT NOT NULL,
    total_rows INTEGER NOT NULL,
    accepted_rows INTEGER NOT NULL,
    rejected_rows INTEGER NOT NULL,
    source_note TEXT NOT NULL DEFAULT 'UCI AI4I 2020 Synthetic Dataset'
);

CREATE TABLE IF NOT EXISTS observations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id INTEGER NOT NULL,
    udi INTEGER,
    product_id TEXT NOT NULL,
    product_type TEXT NOT NULL CHECK (product_type IN ('L', 'M', 'H')),
    air_temp_k REAL NOT NULL,
    process_temp_k REAL NOT NULL,
    rotational_speed_rpm REAL NOT NULL,
    torque_nm REAL NOT NULL,
    tool_wear_min REAL NOT NULL,
    actual_failure INTEGER,
    created_at_utc TEXT NOT NULL,
    FOREIGN KEY (batch_id) REFERENCES import_batches(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    observation_id INTEGER NOT NULL,
    model_name TEXT NOT NULL,
    model_version TEXT NOT NULL,
    failure_probability REAL NOT NULL CHECK (failure_probability >= 0.0 AND failure_probability <= 1.0),
    predicted_failure INTEGER NOT NULL CHECK (predicted_failure IN (0, 1)),
    risk_tier TEXT NOT NULL CHECK (risk_tier IN ('Low', 'Moderate', 'High', 'Critical')),
    predicted_at_utc TEXT NOT NULL,
    FOREIGN KEY (observation_id) REFERENCES observations(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS recommendations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    prediction_id INTEGER NOT NULL,
    rule_code TEXT NOT NULL,
    severity TEXT NOT NULL CHECK (severity IN ('Info', 'Advisory', 'Warning', 'Critical')),
    title TEXT NOT NULL,
    evidence TEXT NOT NULL,
    advisory_action TEXT NOT NULL,
    is_advisory INTEGER NOT NULL DEFAULT 1,
    FOREIGN KEY (prediction_id) REFERENCES predictions(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS report_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_format TEXT NOT NULL CHECK (report_format IN ('CSV', 'PDF')),
    filename TEXT NOT NULL,
    observation_count INTEGER NOT NULL,
    model_version TEXT NOT NULL,
    generated_at_utc TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_observations_batch ON observations(batch_id);
CREATE INDEX IF NOT EXISTS idx_observations_type ON observations(product_type);
CREATE INDEX IF NOT EXISTS idx_predictions_obs ON predictions(observation_id);
CREATE INDEX IF NOT EXISTS idx_predictions_risk ON predictions(risk_tier);
"""


def get_connection(db_path: Path) -> sqlite3.Connection:
    """Open a SQLite connection with foreign keys and WAL mode enabled."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def init_db(db_path: Path) -> None:
    """Create tables and indexes if they do not exist."""
    conn = get_connection(db_path)
    try:
        conn.executescript(SCHEMA_SQL)
        conn.commit()
    finally:
        conn.close()


@contextmanager
def atomic_transaction(db_path: Path) -> Iterator[sqlite3.Connection]:
    """Provide an atomic SQLite transaction that rolls back on any exception."""
    conn = get_connection(db_path)
    try:
        conn.execute("BEGIN;")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
