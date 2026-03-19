"""
Ground-First Geotechnical Soil Classification Models
Implements the Uganda-context soil logic from the Master Blueprint.
"""
from enum import Enum
from dataclasses import dataclass, field
from typing import Optional, List


class SoilType(str, Enum):
    SWAMPY_SOFT_CLAY = "swampy_soft_clay"
    LOOSE_SAND = "loose_sand"
    STIFF_CLAY_MURRAM = "stiff_clay_murram"
    ROCKY_TERRAIN = "rocky_terrain"
    EXPANSIVE_BLACK_COTTON = "expansive_black_cotton"
    LATERITE = "laterite"


class FoundationType(str, Enum):
    PILED_RAFT = "piled_raft"
    FLOATING_RAFT = "floating_raft"
    STRIP_FOUNDATION = "strip_foundation"
    PAD_FOOTING = "pad_footing"
    DEEP_PILE = "deep_pile"
    RAFT_SLAB = "raft_slab"


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class SoilProfile:
    """Represents the geotechnical profile of a building site."""
    site_id: str
    soil_type: SoilType
    bearing_capacity_kpa: float          # Allowable bearing capacity in kPa
    groundwater_depth_m: float           # Depth to groundwater table in metres
    plasticity_index: Optional[float] = None
    standard_penetration_test: Optional[int] = None  # SPT N-value
    site_latitude: Optional[float] = None
    site_longitude: Optional[float] = None
    notes: str = ""

    @property
    def risk_level(self) -> RiskLevel:
        if self.soil_type in (SoilType.SWAMPY_SOFT_CLAY, SoilType.EXPANSIVE_BLACK_COTTON):
            return RiskLevel.CRITICAL
        if self.soil_type == SoilType.LOOSE_SAND and self.groundwater_depth_m < 2.0:
            return RiskLevel.HIGH
        if self.bearing_capacity_kpa < 75:
            return RiskLevel.HIGH
        if self.bearing_capacity_kpa < 150:
            return RiskLevel.MEDIUM
        return RiskLevel.LOW


@dataclass
class FoundationSpec:
    """Output: the locked foundation type and associated cost flags."""
    foundation_type: FoundationType
    minimum_depth_m: float
    requires_dewatering: bool
    requires_rock_breaking: bool
    requires_soil_stabilization: bool
    requires_pile_driving: bool
    pile_depth_m: Optional[float]
    estimated_cost_multiplier: float     # Relative to standard strip (1.0 = baseline)
    special_machinery: List[str] = field(default_factory=list)
    engineer_notes: str = ""
    ugbc_clause_references: List[str] = field(default_factory=list)


# --------------------------------------------------------------------------- #
# SOIL → FOUNDATION CLASSIFICATION TABLE  (Blueprint §3)                      #
# --------------------------------------------------------------------------- #
SOIL_FOUNDATION_MAP: dict[SoilType, FoundationSpec] = {

    SoilType.SWAMPY_SOFT_CLAY: FoundationSpec(
        foundation_type=FoundationType.PILED_RAFT,
        minimum_depth_m=10.0,
        requires_dewatering=True,
        requires_rock_breaking=False,
        requires_soil_stabilization=True,
        requires_pile_driving=True,
        pile_depth_m=12.0,
        estimated_cost_multiplier=3.2,
        special_machinery=["vibro-piling rig", "dewatering pump", "soil stabiliser"],
        engineer_notes=(
            "Soft compressible layer. Bearing capacity < 50 kPa. "
            "Piled raft mandatory to transfer loads to competent strata. "
            "Dewatering required throughout construction."
        ),
        ugbc_clause_references=["UNBC2019-S4.3.1", "UNBC2019-S4.5"],
    ),

    SoilType.LOOSE_SAND: FoundationSpec(
        foundation_type=FoundationType.RAFT_SLAB,
        minimum_depth_m=1.5,
        requires_dewatering=True,
        requires_rock_breaking=False,
        requires_soil_stabilization=True,
        requires_pile_driving=False,
        pile_depth_m=None,
        estimated_cost_multiplier=2.1,
        special_machinery=["plate compactor", "dewatering pump"],
        engineer_notes=(
            "Loose sand susceptible to settlement and liquefaction. "
            "Dynamic compaction or vibro-compaction recommended before casting raft. "
            "High groundwater increases risk — monitor pore pressures."
        ),
        ugbc_clause_references=["UNBC2019-S4.3.2"],
    ),

    SoilType.STIFF_CLAY_MURRAM: FoundationSpec(
        foundation_type=FoundationType.STRIP_FOUNDATION,
        minimum_depth_m=0.9,
        requires_dewatering=False,
        requires_rock_breaking=False,
        requires_soil_stabilization=False,
        requires_pile_driving=False,
        pile_depth_m=None,
        estimated_cost_multiplier=1.0,
        special_machinery=[],
        engineer_notes=(
            "Standard Ugandan murram / stiff clay. Ideal baseline condition. "
            "Strip foundations at 0.9 m depth per UNBC2019. "
            "Monitor seasonal moisture variation for expansive clay sub-types."
        ),
        ugbc_clause_references=["UNBC2019-S4.2.1", "UNBC2019-S4.2.3"],
    ),

    SoilType.ROCKY_TERRAIN: FoundationSpec(
        foundation_type=FoundationType.PAD_FOOTING,
        minimum_depth_m=0.3,
        requires_dewatering=False,
        requires_rock_breaking=True,
        requires_soil_stabilization=False,
        requires_pile_driving=False,
        pile_depth_m=None,
        estimated_cost_multiplier=1.6,
        special_machinery=["hydraulic breaker", "rock drill", "blasting equipment (if licensed)"],
        engineer_notes=(
            "Hard rock — very high bearing capacity (> 3 000 kPa). "
            "Shallow pad footings adequate. Primary cost driver is rock excavation. "
            "Obtain blasting permit from NEMA/DPP if dynamite required."
        ),
        ugbc_clause_references=["UNBC2019-S4.4.1"],
    ),

    SoilType.EXPANSIVE_BLACK_COTTON: FoundationSpec(
        foundation_type=FoundationType.RAFT_SLAB,
        minimum_depth_m=1.2,
        requires_dewatering=False,
        requires_rock_breaking=False,
        requires_soil_stabilization=True,
        requires_pile_driving=False,
        pile_depth_m=None,
        estimated_cost_multiplier=2.4,
        special_machinery=["lime stabilisation equipment"],
        engineer_notes=(
            "High plasticity index (PI > 35). Severe seasonal volume change. "
            "Lime or cement stabilisation of sub-grade required. "
            "Raft slab with stiffening beams distributes differential movement."
        ),
        ugbc_clause_references=["UNBC2019-S4.3.3", "UNBC2019-S4.6"],
    ),

    SoilType.LATERITE: FoundationSpec(
        foundation_type=FoundationType.STRIP_FOUNDATION,
        minimum_depth_m=0.75,
        requires_dewatering=False,
        requires_rock_breaking=False,
        requires_soil_stabilization=False,
        requires_pile_driving=False,
        pile_depth_m=None,
        estimated_cost_multiplier=1.05,
        special_machinery=[],
        engineer_notes=(
            "Weathered laterite common in central Uganda. "
            "Generally suitable for residential and light commercial construction. "
            "Verify hardpan layer continuity across site."
        ),
        ugbc_clause_references=["UNBC2019-S4.2.2"],
    ),
}


def classify_foundation(profile: SoilProfile) -> FoundationSpec:
    """
    The core Ground-First logic: given a soil profile, return the
    locked foundation specification (including cost flags).
    """
    spec = SOIL_FOUNDATION_MAP[profile.soil_type]

    # Upgrade foundation if groundwater is unexpectedly high
    if profile.groundwater_depth_m < 1.0 and not spec.requires_dewatering:
        spec = FoundationSpec(
            **{**spec.__dict__, "requires_dewatering": True,
               "engineer_notes": spec.engineer_notes + " [OVERRIDE: dewatering added — high GWT]"}
        )

    return spec
