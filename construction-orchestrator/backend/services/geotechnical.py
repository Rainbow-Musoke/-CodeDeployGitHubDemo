"""
Ground-First Geotechnical Service
The "soil first" validation pipeline — runs before the architect draws a single line.
"""
from typing import Dict, Any, Tuple
from ..models.soil import (
    SoilProfile, SoilType, FoundationSpec, RiskLevel,
    classify_foundation, SOIL_FOUNDATION_MAP,
)


# Uganda market cost rates (UGX per m², 2024 baseline)
FOUNDATION_UNIT_COSTS_UGX: Dict[str, float] = {
    "strip_foundation":   850_000,
    "pad_footing":      1_200_000,
    "raft_slab":        1_900_000,
    "floating_raft":    2_300_000,
    "piled_raft":       3_500_000,
    "deep_pile":        4_200_000,
}

DEWATERING_DAY_COST_UGX = 350_000
ROCK_BREAKING_M3_COST_UGX = 280_000
SOIL_STABILISATION_M2_COST_UGX = 95_000
PILE_DRIVING_M_COST_UGX = 420_000


class GeotechnicalService:
    """
    Implements the Blueprint §3 Ground-First logic.
    Classifies soil → locks foundation type → produces cost impact report.
    """

    def analyse_site(self, profile: SoilProfile) -> Dict[str, Any]:
        """
        Main entry point for the n8n Structural Validator trigger.
        Returns a dict suitable for JSON serialisation and downstream agents.
        """
        foundation_spec = classify_foundation(profile)
        risk = profile.risk_level
        warnings = self._build_warnings(profile, foundation_spec)
        cost_flags = self._compute_cost_flags(profile, foundation_spec)

        return {
            "site_id": profile.site_id,
            "soil_classification": {
                "type": profile.soil_type.value,
                "bearing_capacity_kpa": profile.bearing_capacity_kpa,
                "groundwater_depth_m": profile.groundwater_depth_m,
                "risk_level": risk.value,
            },
            "foundation_lock": {
                "type": foundation_spec.foundation_type.value,
                "minimum_depth_m": foundation_spec.minimum_depth_m,
                "pile_depth_m": foundation_spec.pile_depth_m,
                "cost_multiplier": foundation_spec.estimated_cost_multiplier,
                "special_machinery": foundation_spec.special_machinery,
                "engineer_notes": foundation_spec.engineer_notes,
                "ugbc_clauses": foundation_spec.ugbc_clause_references,
            },
            "required_measures": {
                "dewatering": foundation_spec.requires_dewatering,
                "rock_breaking": foundation_spec.requires_rock_breaking,
                "soil_stabilisation": foundation_spec.requires_soil_stabilization,
                "pile_driving": foundation_spec.requires_pile_driving,
            },
            "cost_flags": cost_flags,
            "warnings": warnings,
            "blueprint_action": self._get_blueprint_action(profile.soil_type),
        }

    def validate_foundation_match(
        self,
        profile: SoilProfile,
        proposed_foundation: str,
    ) -> Tuple[bool, str]:
        """
        n8n validation step: checks if architect's proposed foundation
        matches the locked soil-driven specification.
        Returns (is_valid, reason_message).
        """
        locked = classify_foundation(profile)
        locked_name = locked.foundation_type.value

        if proposed_foundation == locked_name:
            return True, f"Foundation '{proposed_foundation}' matches soil classification. Approved."

        # Some upgrades are acceptable (e.g. piled_raft instead of strip)
        upgrade_hierarchy = [
            "strip_foundation",
            "pad_footing",
            "raft_slab",
            "floating_raft",
            "piled_raft",
            "deep_pile",
        ]
        locked_idx = upgrade_hierarchy.index(locked_name) if locked_name in upgrade_hierarchy else -1
        proposed_idx = upgrade_hierarchy.index(proposed_foundation) if proposed_foundation in upgrade_hierarchy else -1

        if proposed_idx > locked_idx:
            return True, (
                f"Proposed '{proposed_foundation}' is an upgrade over locked '{locked_name}'. "
                f"Structurally acceptable but review cost impact."
            )

        return False, (
            f"REJECTED: Proposed '{proposed_foundation}' is inadequate for "
            f"'{profile.soil_type.value}' soil. Locked specification: '{locked_name}'. "
            f"Ref: {', '.join(locked.ugbc_clause_references)}"
        )

    def _build_warnings(
        self, profile: SoilProfile, spec: FoundationSpec
    ) -> list[str]:
        warnings = []
        if profile.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL):
            warnings.append(
                f"CRITICAL RISK: {profile.soil_type.value} soil detected. "
                f"Independent Geotechnical Investigation Report (GIR) required before "
                f"construction permit (UNBC2019-S4.1.2)."
            )
        if spec.requires_dewatering:
            warnings.append(
                "Dewatering system must be operational BEFORE excavation commences. "
                "Budget: UGX 350,000/day minimum."
            )
        if spec.requires_pile_driving and spec.pile_depth_m:
            warnings.append(
                f"Pile driving to {spec.pile_depth_m}m requires UIE-certified "
                f"geotechnical engineer on-site. Noise / vibration permit required in urban areas."
            )
        if profile.soil_type == SoilType.EXPANSIVE_BLACK_COTTON:
            warnings.append(
                "Black cotton soil: all sub-grade fill must be lime-stabilised (min 3% CaO). "
                "Seasonal cracking risk — include movement joints in slab design."
            )
        if profile.groundwater_depth_m < 0.5:
            warnings.append(
                "Groundwater < 0.5 m: waterproofing membrane on all below-grade elements mandatory."
            )
        return warnings

    def _compute_cost_flags(
        self, profile: SoilProfile, spec: FoundationSpec
    ) -> Dict[str, Any]:
        """Produces line-item cost additions that feed into the BoQ engine."""
        flags: Dict[str, Any] = {
            "foundation_unit_cost_ugx_per_m2": FOUNDATION_UNIT_COSTS_UGX.get(
                spec.foundation_type.value, 0
            ),
            "additional_items": [],
        }

        if spec.requires_dewatering:
            flags["additional_items"].append({
                "item": "Dewatering",
                "rate_ugx": DEWATERING_DAY_COST_UGX,
                "unit": "day",
                "note": "Estimated 30–60 days during foundation works",
            })
        if spec.requires_rock_breaking:
            flags["additional_items"].append({
                "item": "Rock Breaking / Excavation",
                "rate_ugx": ROCK_BREAKING_M3_COST_UGX,
                "unit": "m³",
                "note": "Volume depends on pad size and rock depth",
            })
        if spec.requires_soil_stabilization:
            flags["additional_items"].append({
                "item": "Soil Stabilisation",
                "rate_ugx": SOIL_STABILISATION_M2_COST_UGX,
                "unit": "m²",
                "note": "Lime / cement treatment of sub-grade layer",
            })
        if spec.requires_pile_driving and spec.pile_depth_m:
            flags["additional_items"].append({
                "item": "Pile Driving",
                "rate_ugx": PILE_DRIVING_M_COST_UGX,
                "unit": "m",
                "note": f"Estimated pile length: {spec.pile_depth_m}m per pile",
            })

        return flags

    @staticmethod
    def _get_blueprint_action(soil_type: SoilType) -> str:
        actions = {
            SoilType.SWAMPY_SOFT_CLAY: (
                "LOCK → Piled Raft. Auto-add dewatering & stabilisation costs. "
                "Block architectural design until GIR approved."
            ),
            SoilType.ROCKY_TERRAIN: (
                "LOCK → Pad Footings. Flag rock-breaking machinery in logistics plan. "
                "Ping QS Agent to update BoQ."
            ),
            SoilType.STIFF_CLAY_MURRAM: (
                "LOCK → Strip Foundations. Proceed to architectural design phase."
            ),
            SoilType.EXPANSIVE_BLACK_COTTON: (
                "LOCK → Raft Slab. Require lime-stabilisation specification from Engineer."
            ),
            SoilType.LOOSE_SAND: (
                "LOCK → Raft Slab. Require compaction test results before concreting."
            ),
            SoilType.LATERITE: (
                "LOCK → Strip Foundations. Proceed to architectural design phase."
            ),
        }
        return actions.get(soil_type, "Consult geotechnical engineer.")
