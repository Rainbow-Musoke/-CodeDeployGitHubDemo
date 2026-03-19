"""
Uganda National Building Code 2019 (UNBC2019) Compliance Engine.
Implements the legal and structural standards for Uganda building projects.
This is the compliance layer referenced throughout the Blueprint.
"""
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any
from enum import Enum


class ComplianceStatus(str, Enum):
    COMPLIANT = "compliant"
    NON_COMPLIANT = "non_compliant"
    CONDITIONAL = "conditional"        # Compliant with conditions
    REQUIRES_REVIEW = "requires_review"


class ComplianceCategory(str, Enum):
    STRUCTURAL = "structural"
    FIRE_SAFETY = "fire_safety"
    ACCESSIBILITY = "accessibility"
    HEALTH_SANITATION = "health_sanitation"
    PLANNING = "planning"
    GEOTECHNICAL = "geotechnical"
    ENVIRONMENTAL = "environmental"
    SERVICES = "services"


@dataclass
class ComplianceItem:
    """A single UNBC2019 compliance check result."""
    clause: str
    category: ComplianceCategory
    description: str
    status: ComplianceStatus
    requirement: str
    finding: str
    remediation: str = ""
    is_critical: bool = False   # Critical items block permit issuance


@dataclass
class ComplianceReport:
    """Full compliance assessment against UNBC2019."""
    project_id: str
    building_class: str
    assessor: str = "AI Compliance Engine (Validation Agent)"
    items: List[ComplianceItem] = field(default_factory=list)

    @property
    def is_permit_ready(self) -> bool:
        """No critical non-compliances blocking permit."""
        return not any(
            i.status == ComplianceStatus.NON_COMPLIANT and i.is_critical
            for i in self.items
        )

    @property
    def summary(self) -> Dict[str, int]:
        return {
            "compliant": sum(1 for i in self.items if i.status == ComplianceStatus.COMPLIANT),
            "non_compliant": sum(1 for i in self.items if i.status == ComplianceStatus.NON_COMPLIANT),
            "conditional": sum(1 for i in self.items if i.status == ComplianceStatus.CONDITIONAL),
            "requires_review": sum(1 for i in self.items if i.status == ComplianceStatus.REQUIRES_REVIEW),
            "critical_failures": sum(
                1 for i in self.items
                if i.status == ComplianceStatus.NON_COMPLIANT and i.is_critical
            ),
        }


# --------------------------------------------------------------------------- #
# UNBC2019 KEY CLAUSES — extracted from the Uganda National Building Code 2019 #
# --------------------------------------------------------------------------- #
UNBC2019_CLAUSES = {
    # Part 1: Administration & Approvals
    "S1.2.1": "Building permit required for all structures > 15m² floor area",
    "S1.3.1": "Plans must be prepared and signed by a registered architect (AAU)",
    "S1.3.2": "Structural drawings must be signed by a UIE-registered engineer",

    # Part 2: Site & Environmental
    "S2.1.1": "Site survey and soil investigation required for all Class 2+ buildings",
    "S2.2.1": "Minimum setback from road reserve: 4.5m (residential), 6.0m (commercial)",
    "S2.2.2": "Minimum side boundary setback: 1.5m",
    "S2.3.1": "Stormwater drainage plan required for all impervious areas > 100m²",
    "S2.4.1": "NEMA Environmental Impact Assessment (EIA) for buildings > 500m² GFA",

    # Part 3: Structural Requirements
    "S3.1.1": "All structural designs must comply with BS 8110 or Eurocode 2",
    "S3.2.1": "Minimum concrete grade: C20 for footings, C25 for slabs/beams",
    "S3.2.2": "Concrete cover to reinforcement: 40mm (external), 25mm (internal)",
    "S3.3.1": "Wind load design per UNBC2019 Annex B (basic wind speed 28 m/s, Kampala)",
    "S3.4.1": "Foundation design must account for seasonal groundwater variation",

    # Part 4: Geotechnical
    "S4.1.2": "Geotechnical Investigation Report (GIR) mandatory for: soft clay, loose sand, fill sites",
    "S4.2.1": "Strip foundations: min depth 0.9m in stiff clay / murram",
    "S4.2.2": "Strip foundations: min width 0.6m for single storey, 0.75m for two storey",
    "S4.2.3": "Foundation concrete: minimum C20, minimum 200mm thick",
    "S4.3.1": "Piled foundations: design by registered geotechnical engineer",
    "S4.3.2": "Raft foundations: minimum 200mm slab with stiffening beams",
    "S4.3.3": "Black cotton soil: mandatory sub-grade stabilisation (lime/cement)",
    "S4.4.1": "Rock foundations: clean to sound rock surface, min 75mm blinding",
    "S4.5":   "Dewatering plan required where GWT < 1.0m below founding level",
    "S4.6":   "Movement joints required in slabs on expansive soils at max 6m centres",

    # Part 5: Fire Safety
    "S5.1.1": "Minimum 1-hour fire resistance for all structural elements (Class 5+)",
    "S5.2.1": "Escape routes: max 30m travel distance to exit (Class 6+)",
    "S5.3.1": "Fire extinguishers: 1 per 200m² floor area",
    "S5.4.1": "Smoke detectors mandatory in all habitable rooms (Class 1A+)",

    # Part 6: Health & Sanitation
    "S6.1.1": "Minimum ceiling height: 2.4m habitable rooms, 2.1m bathrooms",
    "S6.2.1": "Natural ventilation: window area min 10% of floor area",
    "S6.2.2": "Natural lighting: glazed area min 10% of floor area",
    "S6.3.1": "Sanitary facilities: 1 WC per 20 persons (commercial)",
    "S6.4.1": "Potable water supply required; rainwater harvesting acceptable with treatment",

    # Part 7: Accessibility (Universal Design)
    "S7.1.1": "Ramp access required for all public buildings (max gradient 1:12)",
    "S7.2.1": "Door clear opening min 850mm for accessible buildings",
    "S7.3.1": "Accessible parking: 2% of total spaces, min 1 per building",

    # Part 8: Building Services
    "S8.1.1": "Electrical installations must comply with Uganda Electricity Act",
    "S8.2.1": "Plumbing to comply with Uganda Water Act",
    "S8.3.1": "Lightning protection required for buildings > 15m height",
}


class UGBCComplianceEngine:
    """
    Automated compliance checker against the Uganda National Building Code 2019.
    This is the AI 'Validation Agent' complement to the Structural/Civil Engineer.
    """

    def assess_project(
        self,
        project_id: str,
        building_class: str,
        number_of_storeys: int,
        floor_area_m2: float,
        soil_type: str,
        foundation_type: str,
        groundwater_depth_m: float,
        has_geotechnical_report: bool,
        has_architect_stamp: bool,
        has_engineer_stamp: bool,
        has_nema_clearance: bool,
        setback_road_m: float = 0.0,
        setback_side_m: float = 0.0,
        ceiling_height_m: float = 2.4,
    ) -> ComplianceReport:
        """Run the full UNBC2019 compliance assessment."""
        report = ComplianceReport(project_id=project_id, building_class=building_class)
        items = report.items

        # -----------------------------------------------------------------  #
        # ADMINISTRATION CHECKS                                               #
        # -----------------------------------------------------------------  #
        items.append(ComplianceItem(
            clause="S1.3.1", category=ComplianceCategory.PLANNING,
            description="Registered Architect required",
            requirement="Plans signed by AAU-registered architect",
            finding="Architect stamp present" if has_architect_stamp else "No architect stamp",
            status=ComplianceStatus.COMPLIANT if has_architect_stamp else ComplianceStatus.NON_COMPLIANT,
            remediation="Engage an AAU-registered architect to prepare and sign drawings.",
            is_critical=True,
        ))
        items.append(ComplianceItem(
            clause="S1.3.2", category=ComplianceCategory.STRUCTURAL,
            description="Registered Engineer required",
            requirement="Structural drawings signed by UIE-registered engineer",
            finding="Engineer stamp present" if has_engineer_stamp else "No engineer stamp",
            status=ComplianceStatus.COMPLIANT if has_engineer_stamp else ComplianceStatus.NON_COMPLIANT,
            remediation="Engage a UIE-registered structural engineer.",
            is_critical=True,
        ))

        # -----------------------------------------------------------------  #
        # GEOTECHNICAL CHECKS                                                 #
        # -----------------------------------------------------------------  #
        soft_soils = {"swampy_soft_clay", "loose_sand", "expansive_black_cotton"}
        requires_gir = soil_type in soft_soils or number_of_storeys >= 3

        if requires_gir:
            items.append(ComplianceItem(
                clause="S4.1.2", category=ComplianceCategory.GEOTECHNICAL,
                description="Geotechnical Investigation Report (GIR)",
                requirement=f"GIR mandatory for {soil_type} soil",
                finding="GIR submitted" if has_geotechnical_report else "GIR NOT submitted",
                status=ComplianceStatus.COMPLIANT if has_geotechnical_report else ComplianceStatus.NON_COMPLIANT,
                remediation="Commission a GIR from a UIE-certified geotechnical engineer.",
                is_critical=True,
            ))

        if groundwater_depth_m < 1.0:
            items.append(ComplianceItem(
                clause="S4.5", category=ComplianceCategory.GEOTECHNICAL,
                description="Dewatering plan required",
                requirement="Dewatering plan where GWT < 1.0m",
                finding=f"Groundwater at {groundwater_depth_m}m — dewatering plan required",
                status=ComplianceStatus.REQUIRES_REVIEW,
                remediation="Submit dewatering methodology with foundation drawings.",
            ))

        # Foundation depth check
        min_depths = {
            "strip_foundation": 0.9,
            "pad_footing": 0.3,
            "raft_slab": 0.2,
            "piled_raft": 10.0,
            "deep_pile": 12.0,
        }
        foundation_min = min_depths.get(foundation_type, 0.9)
        items.append(ComplianceItem(
            clause="S4.2.1", category=ComplianceCategory.GEOTECHNICAL,
            description=f"Foundation depth — {foundation_type}",
            requirement=f"Minimum {foundation_min}m depth for {foundation_type}",
            finding=f"Foundation type {foundation_type} specified — depth to be confirmed on drawings",
            status=ComplianceStatus.CONDITIONAL,
            remediation="Confirm founding depth on structural drawings.",
        ))

        # -----------------------------------------------------------------  #
        # STRUCTURAL CHECKS                                                   #
        # -----------------------------------------------------------------  #
        items.append(ComplianceItem(
            clause="S3.2.1", category=ComplianceCategory.STRUCTURAL,
            description="Minimum concrete grade",
            requirement="C20 footings, C25 slabs and beams",
            finding="Compliant if C25/C30 specified in structural drawings",
            status=ComplianceStatus.CONDITIONAL,
            remediation="Confirm concrete grades on structural drawings.",
        ))

        # -----------------------------------------------------------------  #
        # ENVIRONMENTAL / PLANNING CHECKS                                     #
        # -----------------------------------------------------------------  #
        if floor_area_m2 >= 500:
            items.append(ComplianceItem(
                clause="S2.4.1", category=ComplianceCategory.ENVIRONMENTAL,
                description="NEMA Environmental Impact Assessment",
                requirement="EIA required for GFA ≥ 500m²",
                finding=f"GFA = {floor_area_m2}m² — NEMA clearance {'obtained' if has_nema_clearance else 'NOT obtained'}",
                status=ComplianceStatus.COMPLIANT if has_nema_clearance else ComplianceStatus.NON_COMPLIANT,
                remediation="Submit EIA to NEMA and obtain clearance certificate.",
                is_critical=True,
            ))

        if setback_road_m > 0:
            is_commercial = building_class.startswith(("5", "6", "7", "8", "9"))
            required_setback = 6.0 if is_commercial else 4.5
            items.append(ComplianceItem(
                clause="S2.2.1", category=ComplianceCategory.PLANNING,
                description="Road reserve setback",
                requirement=f"Min {required_setback}m from road reserve",
                finding=f"Proposed setback: {setback_road_m}m",
                status=(
                    ComplianceStatus.COMPLIANT if setback_road_m >= required_setback
                    else ComplianceStatus.NON_COMPLIANT
                ),
                remediation=f"Increase road setback to minimum {required_setback}m. Revise site layout.",
                is_critical=False,
            ))

        if setback_side_m > 0:
            items.append(ComplianceItem(
                clause="S2.2.2", category=ComplianceCategory.PLANNING,
                description="Side boundary setback",
                requirement="Min 1.5m from side boundaries",
                finding=f"Proposed side setback: {setback_side_m}m",
                status=(
                    ComplianceStatus.COMPLIANT if setback_side_m >= 1.5
                    else ComplianceStatus.NON_COMPLIANT
                ),
                remediation="Increase side setback to minimum 1.5m.",
            ))

        # -----------------------------------------------------------------  #
        # HEALTH & SANITATION CHECKS                                          #
        # -----------------------------------------------------------------  #
        items.append(ComplianceItem(
            clause="S6.1.1", category=ComplianceCategory.HEALTH_SANITATION,
            description="Minimum ceiling height",
            requirement="Min 2.4m habitable rooms",
            finding=f"Ceiling height: {ceiling_height_m}m",
            status=(
                ComplianceStatus.COMPLIANT if ceiling_height_m >= 2.4
                else ComplianceStatus.NON_COMPLIANT
            ),
            remediation="Increase floor-to-ceiling height to minimum 2.4m.",
        ))

        # -----------------------------------------------------------------  #
        # FIRE SAFETY (Class 5+ commercial)                                   #
        # -----------------------------------------------------------------  #
        if not building_class.startswith("1"):
            required_count = max(1, int(floor_area_m2 / 200))
            items.append(ComplianceItem(
                clause="S5.3.1", category=ComplianceCategory.FIRE_SAFETY,
                description="Fire extinguisher provision",
                requirement=f"Min {required_count} extinguisher(s) for {floor_area_m2}m²",
                finding="To be confirmed at fitting-out stage",
                status=ComplianceStatus.REQUIRES_REVIEW,
            ))

        # Accessibility (all public buildings)
        if not building_class.startswith("1"):
            items.append(ComplianceItem(
                clause="S7.1.1", category=ComplianceCategory.ACCESSIBILITY,
                description="Accessible ramp requirement",
                requirement="Ramp at all level changes, max gradient 1:12",
                finding="Ramp provision to be shown on architectural drawings",
                status=ComplianceStatus.REQUIRES_REVIEW,
                remediation="Add accessible ramp to all entrance level changes.",
            ))

        return report

    def format_report(self, report: ComplianceReport) -> Dict[str, Any]:
        s = report.summary
        return {
            "project_id": report.project_id,
            "building_class": report.building_class,
            "permit_ready": report.is_permit_ready,
            "summary": s,
            "items": [
                {
                    "clause": i.clause,
                    "category": i.category.value,
                    "description": i.description,
                    "status": i.status.value,
                    "finding": i.finding,
                    "remediation": i.remediation,
                    "is_critical": i.is_critical,
                }
                for i in report.items
            ],
            "action_required": (
                "BLOCKED: Resolve critical non-compliances before permit application."
                if not report.is_permit_ready
                else "Proceed with building permit application to local authority."
            ),
        }
