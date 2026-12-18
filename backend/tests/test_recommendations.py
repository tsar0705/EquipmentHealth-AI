"""Tests for transparent deterministic rule-based advisory engine."""

from __future__ import annotations

from app.recommendations.rules import generate_recommendations


def test_heat_dissipation_rule_boundary() -> None:
    recs = generate_recommendations(
        product_type="L",
        air_temp_k=302.0,
        process_temp_k=310.0,  # ΔT = 8.0 K < 8.6
        rotational_speed_rpm=1350.0,  # < 1380
        torque_nm=40.0,
        tool_wear_min=50.0,
        failure_probability=0.60,
        risk_tier="High",
    )
    codes = {r["rule_code"] for r in recs}
    assert "HEAT_DISSIPATION_ADVISORY" in codes
    assert all(r["is_advisory"] is True for r in recs)


def test_power_envelope_and_overstrain_and_tool_wear_rules() -> None:
    # Torque 60 * speed 1800 * 2pi/60 = 11309.7 W (> 9000 W)
    # Tool wear 225 (>= 200), overstrain 225 * 60 = 13500 (>= 11000 for L)
    recs = generate_recommendations(
        product_type="L",
        air_temp_k=300.0,
        process_temp_k=310.0,
        rotational_speed_rpm=1800.0,
        torque_nm=60.0,
        tool_wear_min=225.0,
        failure_probability=0.90,
        risk_tier="Critical",
    )
    codes = {r["rule_code"] for r in recs}
    assert "POWER_ENVELOPE_ADVISORY" in codes
    assert "TOOL_WEAR_INSPECTION" in codes
    assert "OVERSTRAIN_ADVISORY" in codes


def test_nominal_operating_range_when_no_thresholds_breached() -> None:
    recs = generate_recommendations(
        product_type="M",
        air_temp_k=298.0,
        process_temp_k=308.5,  # ΔT = 10.5 K
        rotational_speed_rpm=1500.0,
        torque_nm=40.0,  # Power = 6283 W
        tool_wear_min=50.0,
        failure_probability=0.05,
        risk_tier="Low",
    )
    assert len(recs) == 1
    assert recs[0]["rule_code"] == "NOMINAL_SYNTHETIC_RANGE"
    assert recs[0]["severity"] == "Info"
    assert recs[0]["is_advisory"] is True
