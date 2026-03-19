"""
Professional Portal Models — Phase 1 of the Implementation Roadmap.
Handles verified architect, engineer, QS, foreman and owner identities.
"""
from enum import Enum
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional, List
import hashlib
import secrets


class ProfessionalRole(str, Enum):
    ARCHITECT = "architect"
    STRUCTURAL_ENGINEER = "structural_engineer"
    CIVIL_ENGINEER = "civil_engineer"
    QUANTITY_SURVEYOR = "quantity_surveyor"
    FOREMAN = "foreman"
    OWNER = "owner"
    CONTRACTOR = "contractor"


class VerificationStatus(str, Enum):
    PENDING = "pending"
    VERIFIED = "verified"
    SUSPENDED = "suspended"
    REVOKED = "revoked"


# Uganda-specific registration bodies
REGISTRATION_BODIES = {
    ProfessionalRole.ARCHITECT: "AAU",                  # Architects Association of Uganda
    ProfessionalRole.STRUCTURAL_ENGINEER: "UIE",        # Uganda Institution of Engineers
    ProfessionalRole.CIVIL_ENGINEER: "UIE",
    ProfessionalRole.QUANTITY_SURVEYOR: "AIQS-Uganda",  # Assoc. of Int'l QS – Uganda Chapter
    ProfessionalRole.FOREMAN: "NCTPE",                  # Natl Council for Technical / Voc. Ed.
    ProfessionalRole.OWNER: None,
    ProfessionalRole.CONTRACTOR: "PPDA-Uganda",         # Public Procurement & Disposal Authority
}


@dataclass
class Professional:
    """Represents a registered professional in the system."""
    id: str
    full_name: str
    role: ProfessionalRole
    registration_number: str          # e.g. "AAU/2019/0042"
    registration_body: str
    licence_expiry: date
    email: str
    phone: str
    verification_status: VerificationStatus = VerificationStatus.PENDING
    ai_agent_complement: str = ""     # Which AI agent serves this professional
    projects: List[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.utcnow)

    # Hashed API token — never store plaintext
    _api_token_hash: Optional[str] = field(default=None, repr=False)

    @property
    def is_active(self) -> bool:
        return (
            self.verification_status == VerificationStatus.VERIFIED
            and self.licence_expiry >= date.today()
        )

    def generate_api_token(self) -> str:
        """Generate a secure token and store its SHA-256 hash. Returns the raw token once."""
        raw = secrets.token_urlsafe(32)
        self._api_token_hash = hashlib.sha256(raw.encode()).hexdigest()
        return raw

    def verify_token(self, candidate: str) -> bool:
        if not self._api_token_hash:
            return False
        return self._api_token_hash == hashlib.sha256(candidate.encode()).hexdigest()


# Default AI agent assignments (Blueprint §2 — The Five Nodes)
AI_AGENT_COMPLEMENTS: dict[ProfessionalRole, str] = {
    ProfessionalRole.ARCHITECT: "Generative Intent Agent — translates prompts into parametric 3D BIM models",
    ProfessionalRole.STRUCTURAL_ENGINEER: "Validation Agent — real-time stress, load, and soil-bearing analysis",
    ProfessionalRole.CIVIL_ENGINEER: "Validation Agent — site, drainage, and infrastructure analysis",
    ProfessionalRole.QUANTITY_SURVEYOR: "Live-BoQ Agent — automated material takeoffs and live market pricing",
    ProfessionalRole.FOREMAN: "Temporal Engine — breaks 3D model into daily 4D site work-packages",
    ProfessionalRole.OWNER: "Insight Dashboard — tracks cash flow, milestones, and legal compliance",
    ProfessionalRole.CONTRACTOR: "Insight Dashboard — tracks cash flow, milestones, and legal compliance",
}


@dataclass
class ProfessionalRegistry:
    """In-memory registry (swap for database in production)."""
    _professionals: dict[str, Professional] = field(default_factory=dict)

    def register(self, professional: Professional) -> Professional:
        professional.ai_agent_complement = AI_AGENT_COMPLEMENTS.get(professional.role, "")
        self._professionals[professional.id] = professional
        return professional

    def get(self, professional_id: str) -> Optional[Professional]:
        return self._professionals.get(professional_id)

    def verify(self, professional_id: str) -> Optional[Professional]:
        p = self._professionals.get(professional_id)
        if p:
            p.verification_status = VerificationStatus.VERIFIED
        return p

    def get_by_role(self, role: ProfessionalRole) -> List[Professional]:
        return [p for p in self._professionals.values() if p.role == role]

    def get_active_for_project(self, project_id: str) -> List[Professional]:
        return [
            p for p in self._professionals.values()
            if project_id in p.projects and p.is_active
        ]
