"""
FastAPI Routes — the REST API consumed by the n8n Automation Flywheel.
All five professional node endpoints are wired here.
"""
from fastapi import APIRouter, HTTPException, Depends, Header
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import date

from ..models.soil import SoilProfile, SoilType
from ..models.professional import Professional, ProfessionalRole, ProfessionalRegistry, VerificationStatus
from ..services.geotechnical import GeotechnicalService
from ..services.quantity_surveyor import QuantitySurveyorService
from ..services.scheduler import SchedulerService
from ..core.compliance import UGBCComplianceEngine
from ..core.auth import register_user, login_user, get_current_user, decode_token

router = APIRouter()

# Service singletons
geo_svc = GeotechnicalService()
qs_svc = QuantitySurveyorService()
sched_svc = SchedulerService()
compliance_engine = UGBCComplianceEngine()
registry = ProfessionalRegistry()


# =========================================================================== #
# PYDANTIC REQUEST / RESPONSE SCHEMAS                                          #
# =========================================================================== #

class SoilAnalysisRequest(BaseModel):
    site_id: str
    soil_type: str
    bearing_capacity_kpa: float = 150.0
    groundwater_depth_m: float = 3.0
    plasticity_index: Optional[float] = None
    spt_n_value: Optional[int] = None
    site_latitude: Optional[float] = None
    site_longitude: Optional[float] = None


class FoundationValidationRequest(BaseModel):
    site_id: str
    soil_type: str
    bearing_capacity_kpa: float
    groundwater_depth_m: float
    proposed_foundation: str


class BoQRequest(BaseModel):
    project_id: str
    floor_area_m2: float
    number_of_storeys: int = 1
    building_class: str = "1a_single_dwelling"
    foundation_cost_multiplier: float = 1.0
    has_dewatering: bool = False
    has_rock_breaking: bool = False
    has_soil_stabilisation: bool = False
    pile_depth_m: Optional[float] = None
    num_piles: int = 0


class ScheduleRequest(BaseModel):
    project_id: str
    start_date: date
    floor_area_m2: float
    number_of_storeys: int = 1
    foundation_type: str = "strip_foundation"
    has_pile_driving: bool = False


class ComplianceRequest(BaseModel):
    project_id: str
    building_class: str
    number_of_storeys: int
    floor_area_m2: float
    soil_type: str
    foundation_type: str
    groundwater_depth_m: float = 3.0
    has_geotechnical_report: bool = False
    has_architect_stamp: bool = False
    has_engineer_stamp: bool = False
    has_nema_clearance: bool = False
    setback_road_m: float = 0.0
    setback_side_m: float = 0.0
    ceiling_height_m: float = 2.4


class ProfessionalRequest(BaseModel):
    id: str
    full_name: str
    role: str
    registration_number: str
    registration_body: str
    licence_expiry: date
    email: str
    phone: str


class ValidateProfessionalRequest(BaseModel):
    professional_id: str
    role: str


class RegisterRequest(BaseModel):
    email: str
    password: str
    full_name: str
    role: str
    registration_number: str = ""
    registration_body: str = ""
    phone: str = ""


class LoginRequest(BaseModel):
    email: str
    password: str


# =========================================================================== #
# AUTH ENDPOINTS                                                                #
# =========================================================================== #

@router.post("/auth/register", tags=["Auth"])
async def auth_register(req: RegisterRequest) -> Dict[str, Any]:
    """Register a new professional account. Returns a JWT token."""
    return register_user(
        email=req.email,
        password=req.password,
        full_name=req.full_name,
        role=req.role,
        registration_number=req.registration_number,
        registration_body=req.registration_body,
        phone=req.phone,
    )


@router.post("/auth/login", tags=["Auth"])
async def auth_login(req: LoginRequest) -> Dict[str, Any]:
    """Log in with email and password. Returns a JWT token."""
    return login_user(req.email, req.password)


@router.get("/auth/me", tags=["Auth"])
async def auth_me(authorization: str = Header(default="")) -> Dict[str, Any]:
    """Get the current user profile from the JWT token in the Authorization header."""
    token = authorization.replace("Bearer ", "") if authorization.startswith("Bearer ") else authorization
    if not token:
        raise HTTPException(status_code=401, detail="Authorization header required.")
    return get_current_user(token)


# =========================================================================== #
# GEOTECHNICAL ENDPOINTS (Ground-First Logic)                                  #
# =========================================================================== #

@router.post("/geotechnical/analyse", tags=["Ground-First"])
async def analyse_soil(req: SoilAnalysisRequest) -> Dict[str, Any]:
    """
    Step 1 of the n8n Flywheel.
    Classifies soil, locks foundation type, returns cost flags.
    """
    try:
        soil_type = SoilType(req.soil_type)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown soil_type '{req.soil_type}'. Valid types: {[t.value for t in SoilType]}"
        )

    profile = SoilProfile(
        site_id=req.site_id,
        soil_type=soil_type,
        bearing_capacity_kpa=req.bearing_capacity_kpa,
        groundwater_depth_m=req.groundwater_depth_m,
        plasticity_index=req.plasticity_index,
        standard_penetration_test=req.spt_n_value,
        site_latitude=req.site_latitude,
        site_longitude=req.site_longitude,
    )
    result = geo_svc.analyse_site(profile)
    return result


@router.post("/geotechnical/validate-foundation", tags=["Ground-First"])
async def validate_foundation(req: FoundationValidationRequest) -> Dict[str, Any]:
    """
    Checks if the architect's proposed foundation matches the soil-locked spec.
    Called by n8n structural validation node.
    """
    try:
        soil_type = SoilType(req.soil_type)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid soil_type: {req.soil_type}")

    profile = SoilProfile(
        site_id=req.site_id,
        soil_type=soil_type,
        bearing_capacity_kpa=req.bearing_capacity_kpa,
        groundwater_depth_m=req.groundwater_depth_m,
    )
    is_valid, message = geo_svc.validate_foundation_match(profile, req.proposed_foundation)
    return {"is_valid": is_valid, "message": message, "site_id": req.site_id}


# =========================================================================== #
# BILL OF QUANTITIES ENDPOINTS (QS Agent)                                      #
# =========================================================================== #

@router.post("/boq/generate", tags=["QS Agent"])
async def generate_boq(req: BoQRequest) -> Dict[str, Any]:
    """
    Step 3 of the n8n Flywheel.
    Generates a full parametric Bill of Quantities.
    """
    boq = qs_svc.generate_boq_from_bim(
        project_id=req.project_id,
        floor_area_m2=req.floor_area_m2,
        number_of_storeys=req.number_of_storeys,
        building_class=req.building_class,
        foundation_cost_multiplier=req.foundation_cost_multiplier,
        has_dewatering=req.has_dewatering,
        has_rock_breaking=req.has_rock_breaking,
        has_soil_stabilisation=req.has_soil_stabilisation,
        pile_depth_m=req.pile_depth_m,
        num_piles=req.num_piles,
    )
    return qs_svc.format_summary(boq)


@router.post("/boq/bulk-price-update", tags=["QS Agent"])
async def bulk_price_update(price_changes: Dict[str, float]) -> Dict[str, Any]:
    """
    Zero-Wait Revision: updates live market rates across all active BoQs.
    Triggered by the daily price-update n8n workflow.
    """
    return {
        "status": "price_update_queued",
        "updated_materials": list(price_changes.keys()),
        "note": "In production, this updates all BoQs in the database with new rates.",
    }


# =========================================================================== #
# SCHEDULE ENDPOINTS (Foreman Temporal Engine)                                 #
# =========================================================================== #

@router.post("/schedule/generate", tags=["Temporal Engine"])
async def generate_schedule(req: ScheduleRequest) -> Dict[str, Any]:
    """
    Step 4 of the n8n Flywheel.
    Generates a weather-adaptive 4D Master Schedule.
    """
    schedule = sched_svc.generate_master_schedule(
        project_id=req.project_id,
        start_date=req.start_date,
        floor_area_m2=req.floor_area_m2,
        number_of_storeys=req.number_of_storeys,
        foundation_type=req.foundation_type,
        has_pile_driving=req.has_pile_driving,
    )
    savings = sched_svc.compute_time_savings_report(schedule)
    return {
        "schedule_id": schedule.schedule_id,
        "project_id": schedule.project_id,
        "start_date": schedule.start_date.isoformat(),
        "planned_end_date": schedule.planned_end_date.isoformat(),
        "total_duration_days": schedule.total_duration_days,
        "total_packages": len(schedule.packages),
        "critical_path_packages": len(schedule.critical_path_ids),
        "time_saving_vs_linear_pct": schedule.time_saving_vs_linear_pct,
        "time_savings_report": savings,
    }


@router.get("/schedule/daily-brief", tags=["Temporal Engine"])
async def daily_brief(
    project_id: str,
    date_str: str,
    weather_filter: str = "all"
) -> Dict[str, Any]:
    """
    Returns the Foreman's daily task brief.
    Called by the foreman_daily_brief n8n workflow.
    """
    try:
        on_date = date.fromisoformat(date_str)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD.")

    # In production, load schedule from DB; here we generate a sample
    schedule = sched_svc.generate_master_schedule(
        project_id=project_id,
        start_date=on_date,
        floor_area_m2=150.0,
        number_of_storeys=2,
        foundation_type="strip_foundation",
    )
    brief = sched_svc.get_foreman_daily_brief(schedule, on_date)

    if weather_filter == "indoor_only":
        brief["outdoor_tasks"] = []
        brief["total_active_tasks"] = len(brief.get("indoor_tasks", []))
        brief["weather_note"] = "RAIN DAY — All outdoor works suspended. Indoor trades active."

    return brief


# =========================================================================== #
# COMPLIANCE ENDPOINT (UNBC2019)                                               #
# =========================================================================== #

@router.post("/compliance/assess", tags=["Compliance"])
async def assess_compliance(req: ComplianceRequest) -> Dict[str, Any]:
    """
    Runs a full Uganda National Building Code 2019 compliance check.
    """
    report = compliance_engine.assess_project(
        project_id=req.project_id,
        building_class=req.building_class,
        number_of_storeys=req.number_of_storeys,
        floor_area_m2=req.floor_area_m2,
        soil_type=req.soil_type,
        foundation_type=req.foundation_type,
        groundwater_depth_m=req.groundwater_depth_m,
        has_geotechnical_report=req.has_geotechnical_report,
        has_architect_stamp=req.has_architect_stamp,
        has_engineer_stamp=req.has_engineer_stamp,
        has_nema_clearance=req.has_nema_clearance,
        setback_road_m=req.setback_road_m,
        setback_side_m=req.setback_side_m,
        ceiling_height_m=req.ceiling_height_m,
    )
    return compliance_engine.format_report(report)


# =========================================================================== #
# PROFESSIONAL PORTAL ENDPOINTS                                                #
# =========================================================================== #

@router.post("/professionals/register", tags=["Professional Portal"])
async def register_professional(req: ProfessionalRequest) -> Dict[str, Any]:
    """Phase 1: Register a professional and assign their AI agent complement."""
    from ..models.professional import AI_AGENT_COMPLEMENTS, REGISTRATION_BODIES
    try:
        role = ProfessionalRole(req.role)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid role: {req.role}")

    professional = Professional(
        id=req.id, full_name=req.full_name, role=role,
        registration_number=req.registration_number,
        registration_body=req.registration_body,
        licence_expiry=req.licence_expiry,
        email=req.email, phone=req.phone,
    )
    registry.register(professional)
    token = professional.generate_api_token()

    return {
        "id": professional.id,
        "full_name": professional.full_name,
        "role": professional.role.value,
        "ai_agent_complement": professional.ai_agent_complement,
        "verification_status": professional.verification_status.value,
        "api_token": token,
        "note": "Store this token securely. It will not be shown again.",
    }


@router.post("/professionals/validate", tags=["Professional Portal"])
async def validate_professional(req: ValidateProfessionalRequest) -> Dict[str, Any]:
    """n8n node: checks if a professional is active and verified."""
    p = registry.get(req.professional_id)
    if not p:
        return {"is_active": False, "reason": "Professional not found in registry."}
    return {
        "is_active": p.is_active,
        "full_name": p.full_name,
        "role": p.role.value,
        "verification_status": p.verification_status.value,
        "licence_expiry": p.licence_expiry.isoformat(),
        "ai_agent": p.ai_agent_complement,
        "reason": "Active and verified." if p.is_active else "Not verified or licence expired.",
    }


@router.post("/professionals/{professional_id}/verify", tags=["Professional Portal"])
async def verify_professional(professional_id: str) -> Dict[str, Any]:
    """Admin: marks a professional as verified after manual credential check."""
    p = registry.verify(professional_id)
    if not p:
        raise HTTPException(status_code=404, detail="Professional not found.")
    return {
        "id": p.id,
        "full_name": p.full_name,
        "verification_status": p.verification_status.value,
        "message": f"{p.full_name} verified successfully.",
    }
