"""Script seed data awal SUARA UINAM (kompatibel MySQL & SQLite)."""

from __future__ import annotations

import sys
import uuid
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from api.auth import hash_password
from data_access.database import SessionLocal, init_db
from models.models import AIEvaluation, AuditLog, Building, Facility, Report, User


def run_seed() -> None:
    init_db()
    db = SessionLocal()
    try:
        # Users
        demo_users = [
            {
                "nim_nip": "198501012010",
                "full_name": "Administrator Sarpras",
                "email": "admin@suarauinam.ac.id",
                "password": "admin123",
                "role": "admin",
                "faculty": "Biro Sarana & Prasarana",
            },
            {
                "nim_nip": "199002022015",
                "full_name": "Teknisi Sarpras",
                "email": "teknisi@suarauinam.ac.id",
                "password": "teknisi123",
                "role": "teknisi",
                "faculty": "Biro Sarana & Prasarana",
            },
            {
                "nim_nip": "60900124099",
                "full_name": "Mahasiswa UINAM",
                "email": "mahasiswa@suarauinam.ac.id",
                "password": "mahasiswa123",
                "role": "mahasiswa",
                "faculty": "Sains dan Teknologi",
            },
        ]
        for u in demo_users:
            existing = db.query(User).filter(User.email == u["email"]).first()
            if not existing:
                db.add(
                    User(
                        nim_nip=u["nim_nip"],
                        full_name=u["full_name"],
                        email=u["email"],
                        password_hash=hash_password(u["password"]),
                        role=u["role"],
                        faculty=u["faculty"],
                    )
                )
            elif u["role"] in ("admin", "teknisi"):
                existing.full_name = u["full_name"]
                existing.faculty = u["faculty"]
        db.commit()

        # Buildings
        buildings_data = [
            ("GD-FST", "Gedung Fakultas Sains dan Teknologi", "Zona Barat Kampus II", 4, "Pusat perkuliahan dan laboratorium Sistem Informasi, TI, dan Sains."),
            ("GD-PERPUS", "Gedung Perpustakaan Pusat", "Zona Tengah Kampus II", 4, "Perpustakaan utama, ruang baca digital, dan ruang diskusi."),
            ("GD-AUD", "Auditorium Alauddin", "Zona Timur Kampus II", 2, "Gedung seminar nasional, kegiatan akademik, dan wisuda."),
            ("GD-REK", "Gedung Rektorat & Pusat Informasi", "Zona Utara Kampus II", 4, "Layanan akademik pusat, kemahasiswaan, dan administrasi."),
        ]
        code_to_building = {}
        for code, name, zone, floors, desc in buildings_data:
            b = db.query(Building).filter(Building.code == code).first()
            if not b:
                b = Building(code=code, name=name, faculty_zone=zone, floors=floors, description=desc)
                db.add(b)
                db.commit()
                db.refresh(b)
            code_to_building[code] = b

        # Facilities
        facilities_data = [
            ("FST-AC-301", "AC Split Ruang Kuliah 301", "AC", "R.301", "rusak_ringan", "GD-FST"),
            ("FST-PRJ-204", "Proyektor LCD Ruang 204", "Proyektor", "R.204", "baik", "GD-FST"),
            ("FST-LAB-SI2", "Lab Komputer Sistem Informasi 2", "Lab", "Lab.SI-2", "perlu_perawatan", "GD-FST"),
            ("FST-WIFI-LT3", "Access Point WiFi Lantai 3", "Jaringan", "Koridor Lt.3", "rusak_berat", "GD-FST"),
            ("PRP-AC-LT2", "AC Sentral Ruang Baca Lt.2", "AC", "Baca Lt.2", "baik", "GD-PERPUS"),
            ("PRP-SAN-LT1", "Toilet Pria Lantai 1", "Sanitasi", "WC-P1", "rusak_ringan", "GD-PERPUS"),
            ("AUD-LST-01", "Panel Listrik Panggung Utama", "Listrik", "Panggung", "baik", "GD-AUD"),
            ("REK-WIFI-01", "Access Point Lobby Utama", "Jaringan", "Lobby", "baik", "GD-REK"),
        ]
        code_to_facility = {}
        for code, name, cat, room, cond, bcode in facilities_data:
            f = db.query(Facility).filter(Facility.code == code).first()
            if not f:
                f = Facility(
                    code=code,
                    name=name,
                    category=cat,
                    room_number=room,
                    condition_status=cond,
                    building_id=code_to_building[bcode].id,
                )
                db.add(f)
                db.commit()
                db.refresh(f)
            code_to_facility[code] = f

        # Reports
        if db.query(Report).count() == 0:
            admin = db.query(User).filter(User.email == "admin@suarauinam.ac.id").first()
            mhs = db.query(User).filter(User.email == "mahasiswa@suarauinam.ac.id").first()
            sample_reports = [
                (
                    "AC Ruang 301 tidak dingin sejak pagi",
                    "Udara di ruang kuliah R.301 terasa sangat panas saat perkuliahan Pemrograman Lanjut. Unit outdoor berbunyi kasar dan air menetes dari pipa.",
                    "tinggi",
                    "diproses",
                    "FST-AC-301",
                    mhs.id if mhs else None,
                    "Nurul Hidayah",
                    "60900124099",
                    "B",
                    0.82,
                    "Tinggi - 24 Jam",
                ),
                (
                    "WiFi lantai 3 FST terputus total",
                    "Seluruh mahasiswa di koridor lantai 3 tidak dapat terhubung ke jaringan kampus. Lampu indikator access point mati total.",
                    "darurat",
                    "baru",
                    "FST-WIFI-LT3",
                    admin.id if admin else None,
                    "Ahmad Muyassar Sur'an",
                    "60900124068",
                    "A",
                    0.91,
                    "Kritis - Segera",
                ),
                (
                    "Keran air toilet pria lantai 1 bocor",
                    "Keran wastafel nomor 2 bocor terus-menerus sehingga lantai menjadi licin dan berisiko membuat pengunjung terpeleset.",
                    "sedang",
                    "diverifikasi",
                    "PRP-SAN-LT1",
                    mhs.id if mhs else None,
                    "Nurul Hidayah",
                    "60900124099",
                    "C",
                    0.68,
                    "Sedang - 3 Hari",
                ),
                (
                    "Proyektor R.204 sempat redup sudah diperbaiki",
                    "Kabel HDMI dan lampu proyektor sudah diganti oleh tim sarana prasarana, tampilan kembali tajam dan terang.",
                    "rendah",
                    "selesai",
                    "FST-PRJ-204",
                    admin.id if admin else None,
                    "Ahmad Muyassar Sur'an",
                    "60900124068",
                    "D",
                    0.54,
                    "Rendah - Terjadwal",
                ),
            ]
            for title, desc, sev, st, fcode, rid, rname, rnim, grade, score, plabel in sample_reports:
                rep = Report(
                    ticket_code=f"UINAM-{str(uuid.uuid4())[:8].upper()}",
                    title=title,
                    description=desc,
                    severity=sev,
                    status=st,
                    facility_id=code_to_facility[fcode].id,
                    reporter_id=rid,
                    reporter_name=rname,
                    reporter_nim=rnim,
                )
                db.add(rep)
                db.commit()
                db.refresh(rep)
                db.add(
                    AIEvaluation(
                        report_id=rep.id,
                        provider="MockAIEvaluator",
                        grade=grade,
                        similarity_score=score,
                        priority_label=plabel,
                        notes=f"[Seed Evaluation] Prioritas awal '{plabel}' berdasarkan analisis deskripsi kerusakan.",
                        is_fallback=False,
                        attempts=1,
                    )
                )
            db.commit()

        if db.query(AuditLog).count() == 0:
            db.add_all([
                AuditLog(correlation_id="seed-001", ip_address="127.0.0.1", endpoint="/health", method="GET", status_code=200, action_note="Initial health check"),
                AuditLog(correlation_id="seed-002", ip_address="127.0.0.1", endpoint="/api/v1/facilities", method="GET", status_code=200, action_note="Load daftar fasilitas"),
                AuditLog(correlation_id="seed-003", ip_address="192.168.1.14", endpoint="/api/v1/reports", method="POST", status_code=201, action_note="Laporan baru dikirim"),
            ])
            db.commit()

        print("Seed data SUARA UINAM berhasil dijalankan.")
    finally:
        db.close()


if __name__ == "__main__":
    run_seed()
