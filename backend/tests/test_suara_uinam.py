"""Pengujian otomatis SUARA UINAM (Materi 1, 2, 4, 5, 6, 7, 8)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

# Gunakan database SQLite khusus test agar pytest berjalan cepat & terisolasi
os.environ["DATABASE_URL"] = "sqlite:///./test_suara_uinam.db"
os.environ["APP_ENV"] = "testing"
os.environ["AI_BACKOFF_BASE_SECONDS"] = "0.01"

from fastapi.testclient import TestClient
from pydantic import ValidationError

from ai_evaluator.evaluator import FallbackAIEvaluator, MockAIEvaluator, RuleBasedAIEvaluator
from api.auth import hash_password
from audit_log.tracker import LogEntry, MemoryLogTracker, memory_log_tracker
from business_logic.exceptions import InvalidStatusTransitionError
from data_access.database import Base, SessionLocal, engine
from main import app
from models.models import Building, User
from retry_fallback.resilience import ResilienceLogger, ResilientAIEvaluationRunner
from schemas.schemas import GradingSummary
from solid_principles.solid_demo import (
    CsvDataExporter,
    EmailNotification,
    FacilityAlertService,
    FacilityDataProcessor,
    FacilitySnapshot,
    JsonDataExporter,
    SummaryReportGenerator,
    TelegramNotification,
    WhatsAppNotification,
)


def _setup_fresh_db() -> int:
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    memory_log_tracker.reset()
    db = SessionLocal()
    try:
        b = Building(code="GD-TEST", name="Gedung FST Uji", faculty_zone="Barat", floors=4)
        db.add(b)
        db.add(
            User(
                nim_nip="198501012010",
                full_name="Administrator Sarpras",
                email="admin@suarauinam.ac.id",
                password_hash=hash_password("admin123"),
                role="admin",
                faculty="Biro Sarana & Prasarana",
            )
        )
        db.commit()
        db.refresh(b)
        return b.id
    finally:
        db.close()


# ---- Materi 1: Immutable LogEntry & MemoryLogTracker ----
def test_audit_log_tracker_data_structures():
    tracker = MemoryLogTracker()
    entry = LogEntry(ip_address="10.0.0.1", endpoint="/api/v1/facilities", status_code=200)
    tracker.record_log(entry)
    tracker.record_log(LogEntry("10.0.0.1", "/api/v1/unknown", 404))
    tracker.record_log(LogEntry("10.0.0.2", "/api/v1/crash", 500))

    summary = tracker.get_summary()
    assert summary["total_requests"] == 3
    assert summary["frequency_by_status"][200] == 1
    assert summary["frequency_by_status"][404] == 1
    assert summary["frequency_by_status"][500] == 1
    assert "/api/v1/unknown" in summary["endpoints_by_status"][404]
    assert summary["unique_ip_count"] == 2


# ---- Materi 2: SOLID Principles ----
def test_solid_principles():
    items = [
        FacilitySnapshot("F1", "AC 301", "FST", "baik"),
        FacilitySnapshot("F2", "WiFi Lt.3", "FST", "rusak_berat"),
    ]
    # SRP + ISP
    processor = FacilityDataProcessor()
    stats = processor.summarize(items)
    assert stats["total"] == 2 and stats["rusak_berat"] == 1
    report = SummaryReportGenerator(processor).generate_report(items)
    assert "SUARA UINAM" in report
    assert "code,name,building,condition_status" in CsvDataExporter().export_data(items)
    assert json.loads(JsonDataExporter().export_data(items))[0]["code"] == "F1"

    # OCP + LSP + DIP (tanpa isinstance)
    for channel, expected in [
        (EmailNotification(), "email"),
        (WhatsAppNotification(), "whatsapp"),
        (TelegramNotification(), "telegram"),
    ]:
        service = FacilityAlertService(notifier=channel)
        res = service.dispatch_alert("teknisi@uinam.ac.id", "UINAM-1234", "AC rusak")
        assert res["channel"] == expected and res["status"] == "sent"


# ---- Materi 7 & 8: AI Evaluator, Pydantic Validation, Retry & Fallback ----
def test_grading_summary_validation():
    valid = GradingSummary(grade="A", similarity_score=0.9, notes="Prioritas darurat.")
    assert valid.grade == "A"
    try:
        GradingSummary(grade="Z", similarity_score=1.5, notes="Invalid")  # type: ignore[arg-type]
        assert False, "Harusnya gagal validasi Pydantic"
    except ValidationError:
        assert True


def test_ai_evaluator_retry_and_fallback(tmp_path: Path):
    log_file = tmp_path / "resilience.jsonl"
    logger = ResilienceLogger(log_file=log_file)
    runner = ResilientAIEvaluationRunner(
        evaluator=MockAIEvaluator(),
        fallback=FallbackAIEvaluator(),
        max_retries=3,
        backoff_base_seconds=0.0,
        logger=logger,
    )

    # Skenario 1: sukses percobaan pertama
    r1 = runner.execute("AC mati", "AC ruang kuliah 301 mati total dan panas.", "tinggi", "AC", "none")
    assert r1.is_fallback is False and r1.attempts == 1

    # Skenario 2: gagal sementara lalu berhasil (percobaan ke-3)
    r2 = runner.execute("WiFi putus", "Jaringan WiFi lantai 3 mati sejak pagi.", "darurat", "Jaringan", "transient")
    assert r2.is_fallback is False and r2.attempts == 3

    # Skenario 3 & 4: gagal terus sampai retry habis -> fallback aktif
    r3 = runner.execute("Toilet bocor", "Pipa wastafel bocor di lantai 1 perpustakaan.", "sedang", "Sanitasi", "always_fail")
    assert r3.is_fallback is True and r3.provider == "LocalFallbackEvaluator"

    # Pergantian evaluator (DIP/LSP)
    alt_runner = ResilientAIEvaluationRunner(
        evaluator=RuleBasedAIEvaluator(),
        max_retries=1,
        backoff_base_seconds=0.0,
        logger=logger,
    )
    r4 = alt_runner.execute("Proyektor redup", "Proyektor ruang 204 sangat redup.", "rendah", "Proyektor", "none")
    assert r4.provider == "RuleBasedAIEvaluator" and r4.is_fallback is False

    # Pastikan file log JSONL tertulis rapi
    lines = [json.loads(line) for line in log_file.read_text(encoding="utf-8").strip().splitlines()]
    assert len(lines) >= 6
    assert {"timestamp", "service_name", "attempt", "status", "error_info", "fallback_activated"} <= set(lines[0].keys())


# ---- Materi 4, 5, 6: REST API, RBAC, DB CRUD, Validasi 422, & Custom Exception ----
def test_api_crud_and_validation():
    building_id = _setup_fresh_db()
    client = TestClient(app)

    # Health check
    h = client.get("/health")
    assert h.status_code == 200 and h.json()["database_connected"] is True

    # Tanpa login -> ditolak 401
    unauth = client.post(
        "/api/v1/facilities",
        json={
            "code": "TST-AC-01",
            "name": "AC Ruang Uji 101",
            "category": "AC",
            "room_number": "R.101",
            "condition_status": "baik",
            "building_id": building_id,
        },
    )
    assert unauth.status_code == 401

    # Login otomatis akun kampus mahasiswa (NIM@uin-alauddin.ac.id)
    mhs_login = client.post(
        "/api/v1/auth/login",
        json={"email": "60900124068@uin-alauddin.ac.id", "password": "password123"},
    )
    assert mhs_login.status_code == 200
    mhs_headers = {"Authorization": f"Bearer {mhs_login.json()['access_token']}"}

    # Mahasiswa tidak boleh menambah fasilitas -> 403 Forbidden
    forbidden = client.post(
        "/api/v1/facilities",
        headers=mhs_headers,
        json={
            "code": "TST-AC-01",
            "name": "AC Ruang Uji 101",
            "category": "AC",
            "room_number": "R.101",
            "condition_status": "baik",
            "building_id": building_id,
        },
    )
    assert forbidden.status_code == 403

    # Login sebagai Admin
    adm_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@suarauinam.ac.id", "password": "admin123"},
    )
    assert adm_login.status_code == 200
    adm_headers = {"Authorization": f"Bearer {adm_login.json()['access_token']}"}

    # Create facility oleh Admin (201)
    f_res = client.post(
        "/api/v1/facilities",
        headers=adm_headers,
        json={
            "code": "TST-AC-01",
            "name": "AC Ruang Uji 101",
            "category": "AC",
            "room_number": "R.101",
            "condition_status": "baik",
            "building_id": building_id,
        },
    )
    assert f_res.status_code == 201
    facility_id = f_res.json()["id"]

    # Create report valid oleh Mahasiswa (201 + UUID ticket_code)
    rep_res = client.post(
        "/api/v1/reports",
        headers=mhs_headers,
        json={
            "title": "AC Ruang Uji tidak dingin",
            "description": "Ruangan terasa sangat panas saat perkuliahan dimulai sejak pagi hari.",
            "severity": "tinggi",
            "facility_id": facility_id,
            "reporter_name": "Mahasiswa UINAM",
            "reporter_nim": "60900124068",
        },
    )
    assert rep_res.status_code == 201
    report = rep_res.json()
    assert report["ticket_code"].startswith("UINAM-")
    assert report["latest_evaluation"] is not None

    # Create report invalid -> 422
    bad_res = client.post(
        "/api/v1/reports",
        headers=mhs_headers,
        json={
            "title": "Hi",
            "description": "Pendek",
            "severity": "sangat_parah",
            "facility_id": facility_id,
            "reporter_name": "A",
            "reporter_nim": "abc",
        },
    )
    assert bad_res.status_code == 422

    # Admin ubah status (baru -> diproses -> selesai -> baru fleksibel)
    upd = client.patch(f"/api/v1/reports/{report['id']}", headers=adm_headers, json={"status": "diproses"})
    assert upd.status_code == 200 and upd.json()["status"] == "diproses"

    done = client.patch(f"/api/v1/reports/{report['id']}", headers=adm_headers, json={"status": "selesai"})
    assert done.status_code == 200 and done.json()["status"] == "selesai"

    reopen = client.patch(f"/api/v1/reports/{report['id']}", headers=adm_headers, json={"status": "baru"})
    assert reopen.status_code == 200 and reopen.json()["status"] == "baru"

    # Evaluate endpoint with fallback simulation
    ev_fb = client.post(
        f"/api/v1/reports/{report['id']}/evaluate",
        headers=adm_headers,
        json={"simulate_failure_mode": "always_fail", "provider": "mock"},
    )
    assert ev_fb.status_code == 200
    assert ev_fb.json()["is_fallback"] is True

    # Audit log summary populated (Admin only)
    audit = client.get("/api/v1/audit-logs", headers=adm_headers)
    assert audit.status_code == 200
    assert audit.json()["total_requests"] >= 5

    # Delete report & facility (Admin only)
    assert client.delete(f"/api/v1/reports/{report['id']}", headers=adm_headers).status_code == 204
    assert client.delete(f"/api/v1/facilities/{facility_id}", headers=adm_headers).status_code == 204


def test_domain_exception_unit():
    err = InvalidStatusTransitionError("selesai", "baru")
    assert err.status_code == 422
    assert "selesai" in err.message
