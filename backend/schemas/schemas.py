"""Skema Pydantic v2 untuk validasi REST API & AI Evaluator (Materi 6 & 7)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


# =========================
# AUTH SCHEMAS
# =========================
class RegisterRequest(BaseModel):
    nim_nip: str = Field(..., min_length=6, max_length=20, pattern=r"^[0-9]+$")
    full_name: str = Field(..., min_length=3, max_length=120)
    email: str = Field(..., min_length=5, max_length=120)
    password: str = Field(..., min_length=6, max_length=100)
    faculty: str = Field(default="Sains dan Teknologi", min_length=3, max_length=100)
    role: Literal["mahasiswa", "teknisi", "admin"] = "mahasiswa"

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        v = v.strip().lower()
        if "@" not in v or "." not in v.split("@")[-1]:
            raise ValueError("Format email tidak valid.")
        return v


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=120)
    password: str = Field(..., min_length=6, max_length=100)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nim_nip: str
    full_name: str
    email: str
    role: str
    faculty: str
    is_active: bool
    created_at: datetime


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# =========================
# BUILDING SCHEMAS
# =========================
class BuildingCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=20)
    name: str = Field(..., min_length=3, max_length=120)
    faculty_zone: str = Field(..., min_length=3, max_length=100)
    floors: int = Field(..., ge=1, le=20)
    description: Optional[str] = Field(default=None, max_length=500)


class BuildingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    faculty_zone: str
    floors: int
    description: Optional[str] = None
    created_at: datetime


# =========================
# FACILITY SCHEMAS
# =========================
ConditionLiteral = Literal["baik", "perlu_perawatan", "rusak_ringan", "rusak_berat"]
CategoryLiteral = Literal["AC", "Proyektor", "Lab", "Sanitasi", "Jaringan", "Listrik", "Lainnya"]


class FacilityCreate(BaseModel):
    code: str = Field(..., min_length=3, max_length=30)
    name: str = Field(..., min_length=3, max_length=140)
    category: CategoryLiteral
    room_number: str = Field(..., min_length=2, max_length=40)
    condition_status: ConditionLiteral = "baik"
    building_id: int = Field(..., gt=0)


class FacilityUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=3, max_length=140)
    category: Optional[CategoryLiteral] = None
    room_number: Optional[str] = Field(default=None, min_length=2, max_length=40)
    condition_status: Optional[ConditionLiteral] = None
    building_id: Optional[int] = Field(default=None, gt=0)


class FacilityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    category: str
    room_number: str
    condition_status: str
    building_id: int
    building_name: Optional[str] = None
    last_checked_at: datetime
    created_at: datetime


# =========================
# REPORT SCHEMAS
# =========================
SeverityLiteral = Literal["rendah", "sedang", "tinggi", "darurat"]
StatusLiteral = Literal["baru", "diverifikasi", "diproses", "selesai", "ditolak"]


class ReportCreate(BaseModel):
    title: str = Field(..., min_length=5, max_length=160)
    description: str = Field(..., min_length=15, max_length=2000)
    severity: SeverityLiteral = "sedang"
    facility_id: int = Field(..., gt=0)
    reporter_name: str = Field(..., min_length=3, max_length=120)
    reporter_nim: str = Field(..., min_length=8, max_length=20, pattern=r"^[0-9]+$")
    evidence_image_data: Optional[str] = Field(default=None)


class ReportUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=5, max_length=160)
    description: Optional[str] = Field(default=None, min_length=15, max_length=2000)
    severity: Optional[SeverityLiteral] = None
    status: Optional[StatusLiteral] = None
    technician_notes: Optional[str] = Field(default=None, max_length=1000)


class AIEvaluationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    report_id: int
    provider: str
    grade: Literal["A", "B", "C", "D"]
    similarity_score: float = Field(..., ge=0.0, le=1.0)
    priority_label: str
    notes: str
    is_fallback: bool
    attempts: int
    created_at: datetime


class ReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_code: str
    title: str
    description: str
    severity: str
    status: str
    technician_notes: Optional[str] = None
    facility_id: int
    facility_name: Optional[str] = None
    building_name: Optional[str] = None
    reporter_name: str
    reporter_nim: str
    evidence_image: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    latest_evaluation: Optional[AIEvaluationResponse] = None


# =========================
# AI EVALUATOR SCHEMAS (Materi 7)
# =========================
class GradingSummary(BaseModel):
    """Skema wajib Materi 7: grade (A/B/C/D), similarity_score (0.0-1.0), notes."""

    grade: Literal["A", "B", "C", "D"]
    similarity_score: float = Field(..., ge=0.0, le=1.0)
    notes: str = Field(..., min_length=5, max_length=1000)
    priority_label: str = Field(default="Normal", max_length=40)
    is_fallback: bool = Field(default=False)
    provider: str = Field(default="MockAIEvaluator", max_length=60)
    attempts: int = Field(default=1, ge=1)


class EvaluateRequest(BaseModel):
    simulate_failure_mode: Literal["none", "transient", "always_fail"] = "none"
    provider: Literal["mock", "rule_based"] = "mock"


# =========================
# AUDIT LOG & DASHBOARD
# =========================
class AuditLogItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    correlation_id: Optional[str] = None
    ip_address: str
    endpoint: str
    method: str
    status_code: int
    action_note: Optional[str] = None
    created_at: datetime


class AuditSummaryResponse(BaseModel):
    total_requests: int
    frequency_by_status: dict[str, int]
    endpoints_by_status: dict[str, list[str]]
    unique_ip_count: int
    unique_ips: list[str]
    recent_db_logs: list[AuditLogItem]


class DashboardSummaryResponse(BaseModel):
    total_buildings: int
    total_facilities: int
    total_reports: int
    open_reports: int
    resolved_reports: int
    damaged_facilities: int
    reports_by_status: dict[str, int]
    facilities_by_condition: dict[str, int]
    recent_reports: list[ReportResponse]
