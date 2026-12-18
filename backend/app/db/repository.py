"""Parameterized SQLite repository for observations, predictions, recommendations, and reports."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.db.database import atomic_transaction, get_connection


def _build_filter_clause(
    batch_id: int | None = None,
    product_type: str | None = None,
    risk_tier: str | None = None,
) -> tuple[str, list[Any]]:
    """Build a consistent parameterized WHERE clause across summaries, lists, and exports."""
    clauses: list[str] = []
    params: list[Any] = []
    if batch_id is not None:
        clauses.append("o.batch_id = ?")
        params.append(batch_id)
    if product_type is not None:
        clauses.append("o.product_type = ?")
        params.append(product_type)
    if risk_tier is not None:
        clauses.append("p.risk_tier = ?")
        params.append(risk_tier)
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return where_sql, params


class EquipmentRepository:
    """Data access layer using parameterized SQLite queries."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def save_batch_with_predictions(
        self,
        filename: str,
        total_rows: int,
        accepted_rows: list[dict[str, Any]],
        rejected_count: int,
        predictions: list[dict[str, Any]],
        recommendations_per_row: list[list[dict[str, Any]]],
    ) -> int:
        """Atomically persist import_batch, observations, predictions, and recommendations."""
        now_utc = datetime.now(timezone.utc).isoformat()
        with atomic_transaction(self.db_path) as conn:
            cur = conn.execute(
                """
                INSERT INTO import_batches (
                    filename, imported_at_utc, total_rows, accepted_rows, rejected_rows
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (filename, now_utc, total_rows, len(accepted_rows), rejected_count),
            )
            batch_id = int(cur.lastrowid)

            for row, pred, recs in zip(
                accepted_rows, predictions, recommendations_per_row, strict=True
            ):
                obs_cur = conn.execute(
                    """
                    INSERT INTO observations (
                        batch_id, udi, product_id, product_type,
                        air_temp_k, process_temp_k, rotational_speed_rpm,
                        torque_nm, tool_wear_min, actual_failure, created_at_utc
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        batch_id,
                        row.get("udi"),
                        row["product_id"],
                        row["product_type"],
                        row["air_temp_k"],
                        row["process_temp_k"],
                        row["rotational_speed_rpm"],
                        row["torque_nm"],
                        row["tool_wear_min"],
                        row.get("actual_failure"),
                        now_utc,
                    ),
                )
                obs_id = int(obs_cur.lastrowid)

                pred_cur = conn.execute(
                    """
                    INSERT INTO predictions (
                        observation_id, model_name, model_version,
                        failure_probability, predicted_failure, risk_tier, predicted_at_utc
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        obs_id,
                        pred["model_name"],
                        pred["model_version"],
                        pred["failure_probability"],
                        pred["predicted_failure"],
                        pred["risk_tier"],
                        now_utc,
                    ),
                )
                pred_id = int(pred_cur.lastrowid)

                if recs:
                    conn.executemany(
                        """
                        INSERT INTO recommendations (
                            prediction_id, rule_code, severity, title,
                            evidence, advisory_action, is_advisory
                        ) VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        [
                            (
                                pred_id,
                                r["rule_code"],
                                r["severity"],
                                r["title"],
                                r["evidence"],
                                r["advisory_action"],
                                1 if r.get("is_advisory", True) else 0,
                            )
                            for r in recs
                        ],
                    )
        return batch_id

    def list_observations(
        self,
        batch_id: int | None = None,
        product_type: str | None = None,
        risk_tier: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[int, list[dict[str, Any]]]:
        """Return total count and deterministically sorted paginated observations."""
        where_sql, params = _build_filter_clause(batch_id, product_type, risk_tier)
        conn = get_connection(self.db_path)
        try:
            count_row = conn.execute(
                f"""
                SELECT COUNT(*) AS cnt
                FROM observations o
                JOIN predictions p ON p.observation_id = o.id
                {where_sql}
                """,
                params,
            ).fetchone()
            total_count = int(count_row["cnt"]) if count_row else 0

            rows = conn.execute(
                f"""
                SELECT
                    o.id, o.batch_id, o.udi, o.product_id, o.product_type,
                    o.air_temp_k, o.process_temp_k, o.rotational_speed_rpm,
                    o.torque_nm, o.tool_wear_min, o.actual_failure, o.created_at_utc,
                    p.id AS prediction_id, p.model_name, p.model_version,
                    p.failure_probability, p.predicted_failure, p.risk_tier, p.predicted_at_utc
                FROM observations o
                JOIN predictions p ON p.observation_id = o.id
                {where_sql}
                ORDER BY o.id ASC
                LIMIT ? OFFSET ?
                """,
                [*params, limit, offset],
            ).fetchall()
            return total_count, [dict(r) for r in rows]
        finally:
            conn.close()

    def get_observation_detail(self, observation_id: int) -> dict[str, Any] | None:
        """Return observation, prediction, and recommendations for a single observation ID."""
        conn = get_connection(self.db_path)
        try:
            row = conn.execute(
                """
                SELECT
                    o.id, o.batch_id, o.udi, o.product_id, o.product_type,
                    o.air_temp_k, o.process_temp_k, o.rotational_speed_rpm,
                    o.torque_nm, o.tool_wear_min, o.actual_failure, o.created_at_utc,
                    p.id AS prediction_id, p.model_name, p.model_version,
                    p.failure_probability, p.predicted_failure, p.risk_tier, p.predicted_at_utc
                FROM observations o
                JOIN predictions p ON p.observation_id = o.id
                WHERE o.id = ?
                """,
                (observation_id,),
            ).fetchone()
            if row is None:
                return None

            rec_rows = conn.execute(
                """
                SELECT id, rule_code, severity, title, evidence, advisory_action, is_advisory
                FROM recommendations
                WHERE prediction_id = ?
                ORDER BY id ASC
                """,
                (int(row["prediction_id"]),),
            ).fetchall()

            detail = dict(row)
            detail["recommendations"] = [
                {**dict(r), "is_advisory": bool(r["is_advisory"])} for r in rec_rows
            ]
            return detail
        finally:
            conn.close()

    def get_dashboard_summary(
        self,
        batch_id: int | None = None,
        product_type: str | None = None,
        risk_tier: str | None = None,
    ) -> dict[str, Any]:
        """Return aggregated KPIs, risk distribution, and sensor statistics."""
        where_sql, params = _build_filter_clause(batch_id, product_type, risk_tier)
        conn = get_connection(self.db_path)
        try:
            agg = conn.execute(
                f"""
                SELECT
                    COUNT(*) AS total_observations,
                    COALESCE(SUM(p.predicted_failure), 0) AS predicted_failure_count,
                    COALESCE(SUM(CASE WHEN p.risk_tier IN ('High', 'Critical') THEN 1 ELSE 0 END), 0) AS high_risk_count,
                    COALESCE(AVG(p.failure_probability), 0.0) AS avg_failure_probability,
                    MIN(o.air_temp_k) AS air_temp_min,
                    AVG(o.air_temp_k) AS air_temp_avg,
                    MAX(o.air_temp_k) AS air_temp_max,
                    MIN(o.process_temp_k) AS process_temp_min,
                    AVG(o.process_temp_k) AS process_temp_avg,
                    MAX(o.process_temp_k) AS process_temp_max,
                    MIN(o.rotational_speed_rpm) AS speed_min,
                    AVG(o.rotational_speed_rpm) AS speed_avg,
                    MAX(o.rotational_speed_rpm) AS speed_max,
                    MIN(o.torque_nm) AS torque_min,
                    AVG(o.torque_nm) AS torque_avg,
                    MAX(o.torque_nm) AS torque_max,
                    MIN(o.tool_wear_min) AS wear_min,
                    AVG(o.tool_wear_min) AS wear_avg,
                    MAX(o.tool_wear_min) AS wear_max
                FROM observations o
                JOIN predictions p ON p.observation_id = o.id
                {where_sql}
                """,
                params,
            ).fetchone()

            risk_rows = conn.execute(
                f"""
                SELECT p.risk_tier, COUNT(*) AS cnt
                FROM observations o
                JOIN predictions p ON p.observation_id = o.id
                {where_sql}
                GROUP BY p.risk_tier
                """,
                params,
            ).fetchall()
            risk_distribution = {"Low": 0, "Moderate": 0, "High": 0, "Critical": 0}
            for r in risk_rows:
                risk_distribution[str(r["risk_tier"])] = int(r["cnt"])

            type_rows = conn.execute(
                f"""
                SELECT o.product_type, COUNT(*) AS cnt
                FROM observations o
                JOIN predictions p ON p.observation_id = o.id
                {where_sql}
                GROUP BY o.product_type
                """,
                params,
            ).fetchall()
            variant_distribution = {"L": 0, "M": 0, "H": 0}
            for r in type_rows:
                variant_distribution[str(r["product_type"])] = int(r["cnt"])

            total = int(agg["total_observations"]) if agg else 0
            return {
                "total_observations": total,
                "predicted_failure_count": int(agg["predicted_failure_count"]) if agg else 0,
                "high_risk_count": int(agg["high_risk_count"]) if agg else 0,
                "avg_failure_probability": round(float(agg["avg_failure_probability"]), 6) if agg else 0.0,
                "risk_distribution": risk_distribution,
                "product_variant_distribution": variant_distribution,
                "sensor_stats": {
                    "air_temp_k": {"min": agg["air_temp_min"], "avg": agg["air_temp_avg"], "max": agg["air_temp_max"]},
                    "process_temp_k": {"min": agg["process_temp_min"], "avg": agg["process_temp_avg"], "max": agg["process_temp_max"]},
                    "rotational_speed_rpm": {"min": agg["speed_min"], "avg": agg["speed_avg"], "max": agg["speed_max"]},
                    "torque_nm": {"min": agg["torque_min"], "avg": agg["torque_avg"], "max": agg["torque_max"]},
                    "tool_wear_min": {"min": agg["wear_min"], "avg": agg["wear_avg"], "max": agg["wear_max"]},
                } if total > 0 else {},
            }
        finally:
            conn.close()

    def list_all_for_export(
        self,
        batch_id: int | None = None,
        product_type: str | None = None,
        risk_tier: str | None = None,
    ) -> list[dict[str, Any]]:
        """Return all matching observations with predictions for CSV/PDF export."""
        where_sql, params = _build_filter_clause(batch_id, product_type, risk_tier)
        conn = get_connection(self.db_path)
        try:
            rows = conn.execute(
                f"""
                SELECT
                    o.id, o.batch_id, o.udi, o.product_id, o.product_type,
                    o.air_temp_k, o.process_temp_k, o.rotational_speed_rpm,
                    o.torque_nm, o.tool_wear_min, o.actual_failure,
                    p.model_name, p.model_version,
                    p.failure_probability, p.predicted_failure, p.risk_tier, p.predicted_at_utc
                FROM observations o
                JOIN predictions p ON p.observation_id = o.id
                {where_sql}
                ORDER BY o.id ASC
                """,
                params,
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def record_report_history(
        self,
        report_format: str,
        filename: str,
        observation_count: int,
        model_version: str,
    ) -> int:
        """Persist an exported report entry in report_history."""
        now_utc = datetime.now(timezone.utc).isoformat()
        with atomic_transaction(self.db_path) as conn:
            cur = conn.execute(
                """
                INSERT INTO report_history (
                    report_format, filename, observation_count, model_version, generated_at_utc
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (report_format, filename, observation_count, model_version, now_utc),
            )
            return int(cur.lastrowid)

    def list_report_history(self, limit: int = 50, offset: int = 0) -> tuple[int, list[dict[str, Any]]]:
        """Return paginated report export history ordered newest-first."""
        conn = get_connection(self.db_path)
        try:
            cnt_row = conn.execute("SELECT COUNT(*) AS cnt FROM report_history").fetchone()
            total = int(cnt_row["cnt"]) if cnt_row else 0
            rows = conn.execute(
                """
                SELECT id, report_format, filename, observation_count, model_version, generated_at_utc
                FROM report_history
                ORDER BY id DESC
                LIMIT ? OFFSET ?
                """,
                (limit, offset),
            ).fetchall()
            return total, [dict(r) for r in rows]
        finally:
            conn.close()
