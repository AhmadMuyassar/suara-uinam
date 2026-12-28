"""Business Logic Layer (Materi 4) dengan Dependency Injection & Aturan Bisnis."""

from __future__ import annotations

import base64
import uuid
from pathlib import Path
from typing import List, Optional

from sqlalchemy.orm import Session

from ai_evaluator.evaluator import IAIEvaluator, get_evaluator_by_name
from api.auth import create_access_token, hash_password, verify_password
from api.config import settings
from audit_log.tracker import LogEntry, MemoryLogTracker, memory_log_tracker
from business_logic.exceptions import (
    BusinessRuleViolationError,
    DuplicateEntityError,
    EntityNotFoundError,
    InvalidStatusTransitionError,
)
from data_access.repository import (
    AuditLogRepository,
    BuildingRepository,
    FacilityRepository,
    ReportRepository,
    UserRepository,
)
from models.models import AIEvaluation, AuditLog, Building, Facility, Report, User
from retry_fallback.resilience import ResilientAIEvaluationRunner
from schemas.schemas import (
    BuildingCreate,
    FacilityCreate,
    FacilityUpdate,
    LoginRequest,
    RegisterRequest,
    ReportCreate,
    ReportUpdate,
)

UPLOADS_DIR = Path(__file__).resolve().parents[1] / "uploads"
MAX_EVIDENCE_BYTES = 2 * 1024 * 1024  # 2 MB
ALLOWED_IMAGE_TYPES = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}


def _save_evidence_image(data_url: Optional[str]) -> Optional[str]:
    """Memvalidasi dan menyimpan bukti foto laporan (data URL) ke folder uploads/."""
    if not data_url:
        return None
    if "," not in data_url or not data_url.startswith("data:image/"):
        raise BusinessRuleViolationError("Format bukti gambar harus JPG, PNG, atau WEBP.", status_code=422)
    header, b64_data = data_url.split(",", 1)
    mime = header.split(";", 1)[0].replace("data:", "").strip().lower()
    ext = ALLOWED_IMAGE_TYPES.get(mime)
    if not ext:
        raise BusinessRuleViolationError("Format bukti gambar tidak didukung. Gunakan JPG, PNG, atau WEBP.", status_code=422)
    try:
        raw = base64.b64decode(b64_data, validate=True)
    except Exception:
        raise BusinessRuleViolationError("Data bukti gambar rusak atau tidak valid.", status_code=422)
    if len(raw) > MAX_EVIDENCE_BYTES:
        raise BusinessRuleViolationError("Ukuran bukti gambar maksimal 2 MB.", status_code=422)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"evidence_{uuid.uuid4().hex[:12]}{ext}"
    (UPLOADS_DIR / filename).write_bytes(raw)
    return f"/uploads/{filename}"


# Daftar status resmi laporan (Admin/Teknisi dapat mengatur ulang kapan pun)
ALLOWED_STATUS_TRANSITIONS: dict[str, set[str]] = {
    "baru": {"baru", "diverifikasi", "diproses", "selesai", "ditolak"},
    "diverifikasi": {"baru", "diverifikasi", "diproses", "selesai", "ditolak"},
    "diproses": {"baru", "diverifikasi", "diproses", "selesai", "ditolak"},
    "selesai": {"baru", "diverifikasi", "diproses", "selesai", "ditolak"},
    "ditolak": {"baru", "diverifikasi", "diproses", "selesai", "ditolak"},
}


class AuthService:
    def __init__(self, db: Session) -> None:
        self.users = UserRepository(db)

    def register(self, payload: RegisterRequest) -> tuple[str, User]:
        if self.users.get_by_email(payload.email):
            raise DuplicateEntityError(f"Email '{payload.email}' sudah terdaftar.")
        if self.users.get_by_nim_nip(payload.nim_nip):
            raise DuplicateEntityError(f"NIM/NIP '{payload.nim_nip}' sudah terdaftar.")
        user = User(
            nim_nip=payload.nim_nip.strip(),
            full_name=payload.full_name.strip(),
            email=payload.email.strip().lower(),
            password_hash=hash_password(payload.password),
            faculty=payload.faculty.strip(),
            role=payload.role,
        )
        saved = self.users.create(user)
        token = create_access_token(saved.id, saved.email, saved.role)
        return token, saved

    def login(self, payload: LoginRequest) -> tuple[str, User]:
        email = payload.email.strip().lower()
        user = self.users.get_by_email(email)

        if not user:
            # Login otomatis khusus akun kampus UINAM (contoh: 60900124068@uin-alauddin.ac.id)
            if email.endswith("@uin-alauddin.ac.id"):
                nim_part = email.split("@", 1)[0].strip()
                if not (nim_part.isdigit() and 8 <= len(nim_part) <= 20):
                    raise BusinessRuleViolationError(
                        "Format email kampus tidak valid. Gunakan NIM angka, contoh: 60900124068@uin-alauddin.ac.id.",
                        status_code=422,
                    )
                if len(payload.password) < 6:
                    raise BusinessRuleViolationError(
                        "Password akun kampus minimal 6 karakter.",
                        status_code=422,
                    )
                existing_nim = self.users.get_by_nim_nip(nim_part)
                if existing_nim:
                    raise BusinessRuleViolationError(
                        f"NIM '{nim_part}' sudah terdaftar dengan email lain ({existing_nim.email}).",
                        status_code=409,
                    )
                new_user = User(
                    nim_nip=nim_part,
                    full_name=f"Mahasiswa ({nim_part})",
                    email=email,
                    password_hash=hash_password(payload.password),
                    faculty="UIN Alauddin Makassar",
                    role="mahasiswa",
                )
                saved = self.users.create(new_user)
                token = create_access_token(saved.id, saved.email, saved.role)
                return token, saved

            raise BusinessRuleViolationError(
                "Email tidak terdaftar. Gunakan akun kampus (NIM@uin-alauddin.ac.id) atau akun Admin/Teknisi yang valid.",
                status_code=401,
            )

        if not verify_password(payload.password, user.password_hash):
            raise BusinessRuleViolationError(
                "Password yang Anda masukkan salah. Silakan periksa kembali.",
                status_code=401,
            )
        if not user.is_active:
            raise BusinessRuleViolationError(
                "Akun Anda sedang dinonaktifkan oleh Administrator.",
                status_code=403,
            )
        token = create_access_token(user.id, user.email, user.role)
        return token, user


class SuaraUinamService:
    """Service utama yang mengelola gedung, fasilitas, laporan, AI evaluator, dan audit."""

    def __init__(
        self,
        db: Session,
        evaluator: Optional[IAIEvaluator] = None,
        log_tracker: Optional[MemoryLogTracker] = None,
    ) -> None:
        self.db = db
        self.buildings = BuildingRepository(db)
        self.facilities = FacilityRepository(db)
        self.reports = ReportRepository(db)
        self.audits = AuditLogRepository(db)
        self.evaluator = evaluator or get_evaluator_by_name(settings.ai_provider)
        self.log_tracker = log_tracker or memory_log_tracker

    # ---- Buildings ----
    def list_buildings(self) -> List[Building]:
        return self.buildings.list_all()

    def create_building(self, payload: BuildingCreate) -> Building:
        code = payload.code.strip().upper()
        if self.buildings.get_by_code(code):
            raise DuplicateEntityError(f"Kode gedung '{code}' sudah digunakan.")
        building = Building(
            code=code,
            name=payload.name.strip(),
            faculty_zone=payload.faculty_zone.strip(),
            floors=payload.floors,
            description=payload.description,
        )
        return self.buildings.create(building)

    # ---- Facilities ----
    def list_facilities(
        self,
        building_id: Optional[int] = None,
        category: Optional[str] = None,
        condition_status: Optional[str] = None,
    ) -> List[Facility]:
        return self.facilities.list_all(
            building_id=building_id,
            category=category,
            condition_status=condition_status,
        )

    def get_facility(self, facility_id: int) -> Facility:
        facility = self.facilities.get_by_id(facility_id)
        if not facility:
            raise EntityNotFoundError("Fasilitas", facility_id)
        return facility

    def create_facility(self, payload: FacilityCreate) -> Facility:
        code = payload.code.strip().upper()
        if len(payload.name.strip()) < 3:
            raise BusinessRuleViolationError("Nama fasilitas minimal 3 karakter.")
        if self.facilities.get_by_code(code):
            raise DuplicateEntityError(f"Kode fasilitas '{code}' sudah terdaftar.")
        if not self.buildings.get_by_id(payload.building_id):
            raise EntityNotFoundError("Gedung", payload.building_id)
        facility = Facility(
            code=code,
            name=payload.name.strip(),
            category=payload.category,
            room_number=payload.room_number.strip(),
            condition_status=payload.condition_status,
            building_id=payload.building_id,
        )
        return self.facilities.create(facility)

    def update_facility(self, facility_id: int, payload: FacilityUpdate) -> Facility:
        facility = self.get_facility(facility_id)
        if payload.building_id is not None and not self.buildings.get_by_id(payload.building_id):
            raise EntityNotFoundError("Gedung", payload.building_id)
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(facility, field, value)
        return self.facilities.update(facility)

    def delete_facility(self, facility_id: int) -> None:
        facility = self.get_facility(facility_id)
        self.facilities.delete(facility)

    # ---- Reports ----
    def list_reports(
        self,
        status: Optional[str] = None,
        severity: Optional[str] = None,
        limit: int = 100,
    ) -> List[Report]:
        return self.reports.list_all(status=status, severity=severity, limit=limit)

    def get_report(self, report_id: int) -> Report:
        report = self.reports.get_by_id(report_id)
        if not report:
            raise EntityNotFoundError("Laporan", report_id)
        return report

    def create_report(self, payload: ReportCreate, reporter_id: Optional[int] = None) -> Report:
        # Aturan bisnis 1: fasilitas harus terdaftar di database
        facility = self.get_facility(payload.facility_id)
        # Aturan bisnis 2: deskripsi harus substantif (minimal 15 karakter)
        if len(payload.description.strip()) < 15:
            raise BusinessRuleViolationError("Deskripsi laporan kerusakan minimal 15 karakter.")

        # Simpan bukti foto jika diunggah oleh pengguna
        evidence_path = _save_evidence_image(payload.evidence_image_data)

        ticket_code = f"UINAM-{str(uuid.uuid4())[:8].upper()}"
        report = Report(
            ticket_code=ticket_code,
            title=payload.title.strip(),
            description=payload.description.strip(),
            severity=payload.severity,
            status="baru",
            facility_id=facility.id,
            reporter_id=reporter_id,
            reporter_name=payload.reporter_name.strip(),
            reporter_nim=payload.reporter_nim.strip(),
            evidence_image=evidence_path,
        )
        saved = self.reports.create(report)

        # Jika laporan darurat/tinggi, perbarui kondisi fasilitas secara otomatis
        if payload.severity == "darurat" and facility.condition_status != "rusak_berat":
            facility.condition_status = "rusak_berat"
            self.facilities.update(facility)
        elif payload.severity == "tinggi" and facility.condition_status == "baik":
            facility.condition_status = "rusak_ringan"
            self.facilities.update(facility)

        # Jalankan evaluasi AI awal secara resilient (tidak menghentikan pembuatan laporan)
        try:
            self.evaluate_report(saved.id, simulate_failure_mode="none", provider=settings.ai_provider)
        except Exception:
            pass

        return self.get_report(saved.id)

    def update_report(self, report_id: int, payload: ReportUpdate) -> Report:
        report = self.get_report(report_id)
        data = payload.model_dump(exclude_unset=True)

        # Validasi transisi status berdasarkan aturan bisnis
        if "status" in data and data["status"] != report.status:
            allowed = ALLOWED_STATUS_TRANSITIONS.get(report.status, set())
            if data["status"] not in allowed:
                raise InvalidStatusTransitionError(report.status, data["status"])

        for field, value in data.items():
            setattr(report, field, value)

        updated = self.reports.update(report)

        # Jika laporan selesai, kembalikan status fasilitas menjadi baik
        if updated.status == "selesai":
            facility = self.get_facility(updated.facility_id)
            facility.condition_status = "baik"
            self.facilities.update(facility)

        return updated

    def delete_report(self, report_id: int) -> None:
        report = self.get_report(report_id)
        self.reports.delete(report)

    # ---- AI Evaluation + Retry/Fallback ----
    def evaluate_report(
        self,
        report_id: int,
        simulate_failure_mode: str = "none",
        provider: Optional[str] = None,
    ) -> AIEvaluation:
        report = self.get_report(report_id)
        evaluator = get_evaluator_by_name(provider) if provider else self.evaluator
        runner = ResilientAIEvaluationRunner(
            evaluator=evaluator,
            max_retries=settings.ai_max_retries,
            backoff_base_seconds=settings.ai_backoff_base_seconds,
        )
        summary = runner.execute(
            title=report.title,
            description=report.description,
            severity=report.severity,
            category=report.facility.category if report.facility else "Lainnya",
            simulate_failure_mode=simulate_failure_mode,
        )
        record = AIEvaluation(
            report_id=report.id,
            provider=summary.provider,
            grade=summary.grade,
            similarity_score=summary.similarity_score,
            priority_label=summary.priority_label,
            notes=summary.notes,
            is_fallback=summary.is_fallback,
            attempts=summary.attempts,
        )
        return self.reports.save_evaluation(record)

    # ---- Audit Log & Dashboard ----
    def record_audit(
        self,
        ip_address: str,
        endpoint: str,
        method: str,
        status_code: int,
        correlation_id: Optional[str] = None,
        action_note: Optional[str] = None,
    ) -> None:
        entry = LogEntry(
            ip_address=ip_address,
            endpoint=endpoint,
            status_code=int(status_code),
        )
        self.log_tracker.record_log(entry)
        try:
            self.audits.create(
                AuditLog(
                    correlation_id=correlation_id,
                    ip_address=ip_address,
                    endpoint=endpoint[:200],
                    method=method[:10],
                    status_code=int(status_code),
                    action_note=action_note[:255] if action_note else None,
                )
            )
        except Exception:
            self.db.rollback()

    def get_audit_summary(self) -> dict[str, object]:
        summary = self.log_tracker.get_summary()
        freq = {str(k): v for k, v in summary["frequency_by_status"].items()}  # type: ignore[union-attr]
        endpoints = {str(k): v for k, v in summary["endpoints_by_status"].items()}  # type: ignore[union-attr]
        return {
            "total_requests": summary["total_requests"],
            "frequency_by_status": freq,
            "endpoints_by_status": endpoints,
            "unique_ip_count": summary["unique_ip_count"],
            "unique_ips": summary["unique_ips"],
            "recent_db_logs": self.audits.list_recent(limit=40),
        }

    def get_dashboard_summary(self) -> dict[str, object]:
        buildings = self.buildings.list_all()
        facilities = self.facilities.list_all()
        reports = self.reports.list_all(limit=200)

        reports_by_status: dict[str, int] = {
            "baru": 0,
            "diverifikasi": 0,
            "diproses": 0,
            "selesai": 0,
            "ditolak": 0,
        }
        for r in reports:
            reports_by_status[r.status] = reports_by_status.get(r.status, 0) + 1

        facilities_by_condition: dict[str, int] = {
            "baik": 0,
            "perlu_perawatan": 0,
            "rusak_ringan": 0,
            "rusak_berat": 0,
        }
        for f in facilities:
            facilities_by_condition[f.condition_status] = (
                facilities_by_condition.get(f.condition_status, 0) + 1
            )

        open_reports = (
            reports_by_status.get("baru", 0)
            + reports_by_status.get("diverifikasi", 0)
            + reports_by_status.get("diproses", 0)
        )
        damaged = (
            facilities_by_condition.get("rusak_ringan", 0)
            + facilities_by_condition.get("rusak_berat", 0)
        )

        return {
            "total_buildings": len(buildings),
            "total_facilities": len(facilities),
            "total_reports": len(reports),
            "open_reports": open_reports,
            "resolved_reports": reports_by_status.get("selesai", 0),
            "damaged_facilities": damaged,
            "reports_by_status": reports_by_status,
            "facilities_by_condition": facilities_by_condition,
            "recent_reports": reports[:6],
        }
