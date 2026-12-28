"""Presentation Layer Handlers: Mapping ORM ke Response & Domain Exception Handler."""

from __future__ import annotations

from fastapi import Request
from fastapi.responses import JSONResponse

from business_logic.exceptions import DomainError
from models.models import AIEvaluation, Facility, Report
from schemas.schemas import AIEvaluationResponse, FacilityResponse, ReportResponse


def map_facility(f: Facility) -> FacilityResponse:
    return FacilityResponse(
        id=f.id,
        code=f.code,
        name=f.name,
        category=f.category,
        room_number=f.room_number,
        condition_status=f.condition_status,
        building_id=f.building_id,
        building_name=f.building.name if f.building else None,
        last_checked_at=f.last_checked_at,
        created_at=f.created_at,
    )


def map_evaluation(ev: AIEvaluation) -> AIEvaluationResponse:
    return AIEvaluationResponse.model_validate(ev)


def map_report(r: Report) -> ReportResponse:
    latest = None
    if r.evaluations:
        latest_orm = sorted(r.evaluations, key=lambda x: x.created_at, reverse=True)[0]
        latest = map_evaluation(latest_orm)
    return ReportResponse(
        id=r.id,
        ticket_code=r.ticket_code,
        title=r.title,
        description=r.description,
        severity=r.severity,
        status=r.status,
        technician_notes=r.technician_notes,
        facility_id=r.facility_id,
        facility_name=r.facility.name if r.facility else None,
        building_name=r.facility.building.name if (r.facility and r.facility.building) else None,
        reporter_name=r.reporter_name,
        reporter_nim=r.reporter_nim,
        evidence_image=r.evidence_image,
        created_at=r.created_at,
        updated_at=r.updated_at,
        latest_evaluation=latest,
    )


async def domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
    """Menangkap DomainError di presentation layer tanpa membocorkan stack trace."""
    correlation_id = getattr(request.state, "correlation_id", None)
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": True,
            "error_code": exc.error_code,
            "message": exc.message,
            "correlation_id": correlation_id,
        },
    )


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handler aman untuk kegagalan sistem tak terduga (tanpa membocorkan detail internal)."""
    correlation_id = getattr(request.state, "correlation_id", None)
    return JSONResponse(
        status_code=500,
        content={
            "error": True,
            "error_code": "INTERNAL_SERVER_ERROR",
            "message": "Terjadi kesalahan pada server. Silakan hubungi administrator dengan correlation_id.",
            "correlation_id": correlation_id,
        },
    )
