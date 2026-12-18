"""Tests for SQLite schema, atomic transactions, foreign-key cascades, and repository queries."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.db.database import get_connection, init_db
from app.db.repository import EquipmentRepository


def _sample_row(uid: int, ptype: str = "L") -> dict:
    return {
        "udi": uid,
        "product_id": f"{ptype}{10000 + uid}",
        "product_type": ptype,
        "air_temp_k": 300.0,
        "process_temp_k": 310.0,
        "rotational_speed_rpm": 1500.0,
        "torque_nm": 40.0,
        "tool_wear_min": 50.0,
        "actual_failure": 0,
    }


def test_atomic_transaction_rolls_back_on_error(tmp_path: Path) -> None:
    db_path = tmp_path / "atomic.db"
    init_db(db_path)
    repo = EquipmentRepository(db_path)

    # Second prediction violates CHECK (failure_probability <= 1.0)
    with pytest.raises(Exception):
        repo.save_batch_with_predictions(
            filename="bad_batch.csv",
            total_rows=2,
            accepted_rows=[_sample_row(1), _sample_row(2)],
            rejected_count=0,
            predictions=[
                {
                    "model_name": "RF",
                    "model_version": "1.0.0",
                    "failure_probability": 0.1,
                    "predicted_failure": 0,
                    "risk_tier": "Low",
                },
                {
                    "model_name": "RF",
                    "model_version": "1.0.0",
                    "failure_probability": 1.5,  # violates CHECK constraint
                    "predicted_failure": 1,
                    "risk_tier": "Critical",
                },
            ],
            recommendations_per_row=[[], []],
        )

    conn = get_connection(db_path)
    try:
        assert conn.execute("SELECT COUNT(*) FROM import_batches").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM predictions").fetchone()[0] == 0
    finally:
        conn.close()


def test_foreign_key_cascade_deletes_children(tmp_path: Path) -> None:
    db_path = tmp_path / "cascade.db"
    init_db(db_path)
    repo = EquipmentRepository(db_path)

    batch_id = repo.save_batch_with_predictions(
        filename="good.csv",
        total_rows=1,
        accepted_rows=[_sample_row(1, "H")],
        rejected_count=0,
        predictions=[
            {
                "model_name": "RF",
                "model_version": "1.0.0",
                "failure_probability": 0.8,
                "predicted_failure": 1,
                "risk_tier": "Critical",
            }
        ],
        recommendations_per_row=[
            [
                {
                    "rule_code": "TEST_RULE",
                    "severity": "Critical",
                    "title": "Test",
                    "evidence": "Evidence",
                    "advisory_action": "Action",
                    "is_advisory": True,
                }
            ]
        ],
    )

    conn = get_connection(db_path)
    try:
        conn.execute("DELETE FROM import_batches WHERE id = ?", (batch_id,))
        conn.commit()
        assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM predictions").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM recommendations").fetchone()[0] == 0
    finally:
        conn.close()
