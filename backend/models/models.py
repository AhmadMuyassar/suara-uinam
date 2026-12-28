"""Model ORM SQLAlchemy (6 tabel relasional ternormalisasi untuk MySQL)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from data_access.database import Base


class User(Base):
    """Tabel pengguna aplikasi (Mahasiswa, Teknisi, Admin)."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    nim_nip = Column(String(20), unique=True, nullable=False, index=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(120), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="mahasiswa")  # mahasiswa | teknisi | admin
    faculty = Column(String(100), nullable=False, default="Sains dan Teknologi")
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    reports = relationship("Report", back_populates="reporter", foreign_keys="Report.reporter_id")


class Building(Base):
    """Tabel master gedung/area kampus UIN Alauddin Makassar."""

    __tablename__ = "buildings"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    code = Column(String(20), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    faculty_zone = Column(String(100), nullable=False)
    floors = Column(Integer, nullable=False, default=1)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    facilities = relationship("Facility", back_populates="building", cascade="all, delete-orphan")


class Facility(Base):
    """Tabel fasilitas kampus yang dipantau."""

    __tablename__ = "facilities"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    code = Column(String(30), unique=True, nullable=False, index=True)
    name = Column(String(140), nullable=False)
    category = Column(String(50), nullable=False)  # AC | Proyektor | Lab | Sanitasi | Jaringan | Listrik | Lainnya
    room_number = Column(String(40), nullable=False)
    condition_status = Column(String(30), nullable=False, default="baik")  # baik | perlu_perawatan | rusak_ringan | rusak_berat
    building_id = Column(Integer, ForeignKey("buildings.id", ondelete="RESTRICT"), nullable=False, index=True)
    last_checked_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    building = relationship("Building", back_populates="facilities")
    reports = relationship("Report", back_populates="facility", cascade="all, delete-orphan")


class Report(Base):
    """Tabel laporan kerusakan / keluhan fasilitas kampus."""

    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    ticket_code = Column(String(40), unique=True, nullable=False, index=True)  # UUID
    title = Column(String(160), nullable=False)
    description = Column(Text, nullable=False)
    severity = Column(String(20), nullable=False, default="sedang")  # rendah | sedang | tinggi | darurat
    status = Column(String(25), nullable=False, default="baru", index=True)  # baru | diverifikasi | diproses | selesai | ditolak
    technician_notes = Column(Text, nullable=True)
    facility_id = Column(Integer, ForeignKey("facilities.id", ondelete="RESTRICT"), nullable=False, index=True)
    reporter_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    reporter_name = Column(String(120), nullable=False)
    reporter_nim = Column(String(20), nullable=False)
    evidence_image = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    facility = relationship("Facility", back_populates="reports")
    reporter = relationship("User", back_populates="reports", foreign_keys=[reporter_id])
    evaluations = relationship("AIEvaluation", back_populates="report", cascade="all, delete-orphan")


class AIEvaluation(Base):
    """Tabel hasil evaluasi otomatis berbasis AI Evaluator (Materi 7 & 8)."""

    __tablename__ = "ai_evaluations"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    report_id = Column(Integer, ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True)
    provider = Column(String(60), nullable=False)
    grade = Column(String(2), nullable=False)  # A | B | C | D
    similarity_score = Column(Float, nullable=False)  # 0.0 - 1.0
    priority_label = Column(String(30), nullable=False)
    notes = Column(Text, nullable=False)
    is_fallback = Column(Boolean, default=False, nullable=False)
    attempts = Column(Integer, default=1, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    report = relationship("Report", back_populates="evaluations")


class AuditLog(Base):
    """Tabel penyimpanan permanen Audit Log (Materi 1 & 5)."""

    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    correlation_id = Column(String(64), nullable=True, index=True)
    ip_address = Column(String(64), nullable=False, index=True)
    endpoint = Column(String(200), nullable=False)
    method = Column(String(10), nullable=False, default="GET")
    status_code = Column(Integer, nullable=False, index=True)
    action_note = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
