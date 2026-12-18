"""Transparent, deterministic rule-based advisory engine inspired by AI4I 2020."""

from __future__ import annotations

import math
from typing import Any

OVERSTRAIN_LIMITS_MIN_NM: dict[str, float] = {
    "L": 11_000.0,
    "M": 12_000.0,
    "H": 13_000.0,
}


def generate_recommendations(
    product_type: str,
    air_temp_k: float,
    process_temp_k: float,
    rotational_speed_rpm: float,
    torque_nm: float,
    tool_wear_min: float,
    failure_probability: float,
    risk_tier: str,
) -> list[dict[str, Any]]:
    """Generate transparent, evidence-backed advisory recommendations."""
    temp_diff_k = process_temp_k - air_temp_k
    mechanical_power_w = torque_nm * rotational_speed_rpm * (2.0 * math.pi / 60.0)
    overstrain_index = tool_wear_min * torque_nm

    recs: list[dict[str, Any]] = []

    # 1. Heat dissipation advisory (synthetic AI4I HDF-inspired rule)
    if temp_diff_k < 8.6 and rotational_speed_rpm < 1380.0:
        recs.append(
            {
                "rule_code": "HEAT_DISSIPATION_ADVISORY",
                "severity": "Critical" if risk_tier == "Critical" else "Warning",
                "title": "Low Temperature Differential & Low Speed (Heat Dissipation Advisory)",
                "evidence": (
                    f"Observed ΔT = {temp_diff_k:.2f} K (< 8.6 K threshold) and "
                    f"Rotational speed = {rotational_speed_rpm:.1f} rpm (< 1380 rpm threshold)."
                ),
                "advisory_action": (
                    "Advisory Only: Inspect cooling/heat dissipation airflow and thermal "
                    "sensors; verify against manufacturer operating limits."
                ),
                "is_advisory": True,
            }
        )

    # 2. Mechanical power envelope advisory (synthetic AI4I PWF-inspired rule)
    if mechanical_power_w < 3500.0 or mechanical_power_w > 9000.0:
        recs.append(
            {
                "rule_code": "POWER_ENVELOPE_ADVISORY",
                "severity": "Critical" if risk_tier == "Critical" else "Warning",
                "title": "Mechanical Power Outside Synthetic Envelope",
                "evidence": (
                    f"Observed Mechanical Power = {mechanical_power_w:.1f} W "
                    f"(Torque {torque_nm:.1f} Nm × {rotational_speed_rpm:.1f} rpm; "
                    f"synthetic envelope: 3500–9000 W)."
                ),
                "advisory_action": (
                    "Advisory Only: Review drive load, torque demand, and spindle speed "
                    "parameters against equipment design specifications."
                ),
                "is_advisory": True,
            }
        )

    # 3. Tool wear inspection advisory (synthetic AI4I TWF-inspired rule)
    if tool_wear_min >= 200.0:
        recs.append(
            {
                "rule_code": "TOOL_WEAR_INSPECTION",
                "severity": "Warning" if tool_wear_min >= 220.0 else "Advisory",
                "title": "Elevated Cumulative Tool Wear",
                "evidence": (
                    f"Observed Tool wear = {tool_wear_min:.1f} min "
                    f"(synthetic inspection threshold: >= 200 min)."
                ),
                "advisory_action": (
                    "Advisory Only: Schedule physical cutting-tool inspection and verify "
                    "surface finish/dimensional tolerances."
                ),
                "is_advisory": True,
            }
        )

    # 4. Overstrain interaction advisory (synthetic AI4I OSF-inspired rule)
    strain_limit = OVERSTRAIN_LIMITS_MIN_NM.get(product_type, 11_000.0)
    if overstrain_index >= strain_limit:
        recs.append(
            {
                "rule_code": "OVERSTRAIN_ADVISORY",
                "severity": "Critical" if risk_tier == "Critical" else "Warning",
                "title": "High Tool-Wear × Torque Interaction (Overstrain Advisory)",
                "evidence": (
                    f"Observed Overstrain Index = {overstrain_index:.1f} min·Nm "
                    f"(>= {strain_limit:.0f} min·Nm synthetic threshold for variant '{product_type}')."
                ),
                "advisory_action": (
                    "Advisory Only: Evaluate reducing cutting torque or replacing worn "
                    "tooling to mitigate mechanical overstrain."
                ),
                "is_advisory": True,
            }
        )

    # 5. Model-level probabilistic risk advisory
    if risk_tier in ("High", "Critical") and not recs:
        recs.append(
            {
                "rule_code": "ELEVATED_MODEL_RISK",
                "severity": "Critical" if risk_tier == "Critical" else "Warning",
                "title": f"{risk_tier} Model-Estimated Failure Risk",
                "evidence": (
                    f"Calibrated failure probability = {failure_probability:.4f} "
                    f"(Risk Tier: {risk_tier}) without a single breached univariate rule."
                ),
                "advisory_action": (
                    "Advisory Only: Conduct combined multi-sensor inspection; model risk "
                    "reflects multivariate operating pattern rather than a guaranteed failure."
                ),
                "is_advisory": True,
            }
        )

    # 6. Nominal baseline if no alerts fired
    if not recs:
        recs.append(
            {
                "rule_code": "NOMINAL_SYNTHETIC_RANGE",
                "severity": "Info",
                "title": "Readings Within Synthetic Demonstration Envelope",
                "evidence": (
                    f"ΔT = {temp_diff_k:.2f} K, Power = {mechanical_power_w:.1f} W, "
                    f"Tool wear = {tool_wear_min:.1f} min, Probability = {failure_probability:.4f}."
                ),
                "advisory_action": (
                    "Advisory Only: Continue routine monitoring per standard operating procedures."
                ),
                "is_advisory": True,
            }
        )

    return recs
