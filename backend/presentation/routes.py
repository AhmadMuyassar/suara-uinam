"""Presentation Layer Routes: REST API FastAPI v1 untuk SUARA UINAM (Materi 6)."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from api.auth import (
    create_ws_ticket,
    get_current_user_optional,
    require_admin,
    require_staff,
    require_user,
)
from api.config import settings
from business_logic.service import AuthService, SuaraUinamService
from data_access.database import check_database_connection, get_db
from models.models import User
from presentation.handlers import map_evaluation, map_facility, map_report
from schemas.schemas import (
    AIEvaluationResponse,
    AuditSummaryResponse,
    AuthResponse,
    BuildingCreate,
    BuildingResponse,
    DashboardSummaryResponse,
    EvaluateRequest,
    FacilityCreate,
    FacilityResponse,
    FacilityUpdate,
    LoginRequest,
    RegisterRequest,
    ReportCreate,
    ReportResponse,
    ReportUpdate,
    UserResponse,
)

router = APIRouter()


@router.get("/health", tags=["Sistem"])
def health_check():
    """Health check kesiapan API, koneksi MySQL, dan status konfigurasi aman."""
    db_ok = check_database_connection()
    status_code = status.HTTP_200_OK if db_ok else status.HTTP_503_SERVICE_UNAVAILABLE
    payload = {
        "status": "healthy" if db_ok else "degraded",
        "service": settings.app_name,
        "database_connected": db_ok,
        "config": settings.masked_secret_status(),
    }
    if not db_ok:
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=status_code, content=payload)
    return payload


# =========================
# AUTHENTICATION
# =========================
@router.post("/api/v1/auth/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED, tags=["Auth"])
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    token, user = AuthService(db).register(payload)
    return AuthResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/api/v1/auth/login", response_model=AuthResponse, tags=["Auth"])
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    token, user = AuthService(db).login(payload)
    return AuthResponse(access_token=token, user=UserResponse.model_validate(user))


@router.get("/api/v1/auth/me", response_model=UserResponse, tags=["Auth"])
def me(current_user: User = Depends(require_user)):
    return UserResponse.model_validate(current_user)


@router.post("/api/v1/auth/ws-ticket", tags=["Auth", "WebSocket"])
def issue_ws_ticket(current_user: Optional[User] = Depends(get_current_user_optional)):
    """Menerbitkan One-Time Ticket untuk autentikasi handshake WebSocket."""
    if current_user:
        return create_ws_ticket(user_id=current_user.id, role=current_user.role)
    return create_ws_ticket(user_id=0, role="tamu")


# =========================
# DASHBOARD
# =========================
@router.get("/api/v1/dashboard/summary", response_model=DashboardSummaryResponse, tags=["Dashboard"])
def dashboard_summary(db: Session = Depends(get_db)):
    data = SuaraUinamService(db).get_dashboard_summary()
    data["recent_reports"] = [map_report(r) for r in data["recent_reports"]]  # type: ignore[index,union-attr]
    return data


# =========================
# BUILDINGS
# =========================
@router.get("/api/v1/buildings", response_model=List[BuildingResponse], tags=["Gedung"])
def list_buildings(db: Session = Depends(get_db)):
    return SuaraUinamService(db).list_buildings()


@router.post("/api/v1/buildings", response_model=BuildingResponse, status_code=status.HTTP_201_CREATED, tags=["Gedung"])
def create_building(
    payload: BuildingCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    return SuaraUinamService(db).create_building(payload)


# =========================
# FACILITIES (CRUD)
# =========================
@router.get("/api/v1/facilities", response_model=List[FacilityResponse], tags=["Fasilitas"])
def list_facilities(
    building_id: Optional[int] = Query(default=None),
    category: Optional[str] = Query(default=None),
    condition_status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    rows = SuaraUinamService(db).list_facilities(
        building_id=building_id,
        category=category,
        condition_status=condition_status,
    )
    return [map_facility(f) for f in rows]


@router.get("/api/v1/facilities/{facility_id}", response_model=FacilityResponse, tags=["Fasilitas"])
def get_facility(facility_id: int, db: Session = Depends(get_db)):
    return map_facility(SuaraUinamService(db).get_facility(facility_id))


@router.post("/api/v1/facilities", response_model=FacilityResponse, status_code=status.HTTP_201_CREATED, tags=["Fasilitas"])
def create_facility(
    payload: FacilityCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    return map_facility(SuaraUinamService(db).create_facility(payload))


@router.put("/api/v1/facilities/{facility_id}", response_model=FacilityResponse, tags=["Fasilitas"])
def update_facility(
    facility_id: int,
    payload: FacilityUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    return map_facility(SuaraUinamService(db).update_facility(facility_id, payload))


@router.delete("/api/v1/facilities/{facility_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Fasilitas"])
def delete_facility(
    facility_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    SuaraUinamService(db).delete_facility(facility_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# =========================
# REPORTS (CRUD)
# =========================
@router.get("/api/v1/reports", response_model=List[ReportResponse], tags=["Laporan"])
def list_reports(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    severity: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    rows = SuaraUinamService(db).list_reports(status=status_filter, severity=severity, limit=limit)
    if current_user and current_user.role == "mahasiswa":
        rows = [r for r in rows if r.reporter_id == current_user.id or r.reporter_nim == current_user.nim_nip]
    return [map_report(r) for r in rows]


@router.get("/api/v1/reports/{report_id}", response_model=ReportResponse, tags=["Laporan"])
def get_report(report_id: int, db: Session = Depends(get_db)):
    return map_report(SuaraUinamService(db).get_report(report_id))


@router.post("/api/v1/reports", response_model=ReportResponse, status_code=status.HTTP_201_CREATED, tags=["Laporan"])
def create_report(
    payload: ReportCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
):
    report = SuaraUinamService(db).create_report(
        payload,
        reporter_id=current_user.id,
    )
    return map_report(report)


@router.patch("/api/v1/reports/{report_id}", response_model=ReportResponse, tags=["Laporan"])
def update_report(
    report_id: int,
    payload: ReportUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
):
    service = SuaraUinamService(db)
    existing = service.get_report(report_id)
    if current_user.role == "mahasiswa":
        is_owner = (
            existing.reporter_id == current_user.id
            or existing.reporter_nim == current_user.nim_nip
        )
        if not is_owner:
            from fastapi import HTTPException
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Anda hanya dapat mengedit laporan milik Anda sendiri.",
            )
        if payload.status is not None or payload.technician_notes is not None:
            from fastapi import HTTPException
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Mahasiswa tidak dapat mengubah status verifikasi atau catatan teknisi.",
            )
    return map_report(service.update_report(report_id, payload))


@router.delete("/api/v1/reports/{report_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Laporan"])
def delete_report(
    report_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
):
    service = SuaraUinamService(db)
    existing = service.get_report(report_id)
    if current_user.role == "mahasiswa":
        is_owner = (
            existing.reporter_id == current_user.id
            or existing.reporter_nim == current_user.nim_nip
        )
        if not is_owner:
            from fastapi import HTTPException
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Anda hanya dapat menghapus laporan milik Anda sendiri.",
            )
    elif current_user.role != "admin":
        from fastapi import HTTPException
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Hanya pemilik laporan atau Administrator yang dapat menghapus laporan.",
        )
    service.delete_report(report_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# =========================
# AI EVALUATOR & RESILIENCE
# =========================
@router.post(
    "/api/v1/reports/{report_id}/evaluate",
    response_model=AIEvaluationResponse,
    tags=["AI Evaluator"],
)
def evaluate_report(
    report_id: int,
    payload: EvaluateRequest = EvaluateRequest(),
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
):
    ev = SuaraUinamService(db).evaluate_report(
        report_id=report_id,
        simulate_failure_mode=payload.simulate_failure_mode,
        provider=payload.provider,
    )
    return map_evaluation(ev)


# =========================
# AUDIT LOG & METRICS
# =========================
@router.get("/api/v1/audit-logs", response_model=AuditSummaryResponse, tags=["Audit Log"])
def get_audit_logs(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    return SuaraUinamService(db).get_audit_summary()
