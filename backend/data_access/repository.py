"""Data Access Layer (Materi 4 & 5) berbasis SQLAlchemy ORM."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload

from models.models import AIEvaluation, AuditLog, Building, Facility, Report, User


class UserRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_email(self, email: str) -> Optional[User]:
        return self.db.query(User).filter(User.email == email.lower()).first()

    def get_by_nim_nip(self, nim_nip: str) -> Optional[User]:
        return self.db.query(User).filter(User.nim_nip == nim_nip).first()

    def create(self, user: User) -> User:
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user


class BuildingRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_all(self) -> List[Building]:
        return self.db.query(Building).order_by(Building.code.asc()).all()

    def get_by_id(self, building_id: int) -> Optional[Building]:
        return self.db.query(Building).filter(Building.id == building_id).first()

    def get_by_code(self, code: str) -> Optional[Building]:
        return self.db.query(Building).filter(Building.code == code.upper()).first()

    def create(self, building: Building) -> Building:
        self.db.add(building)
        self.db.commit()
        self.db.refresh(building)
        return building


class FacilityRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_all(
        self,
        building_id: Optional[int] = None,
        category: Optional[str] = None,
        condition_status: Optional[str] = None,
    ) -> List[Facility]:
        q = self.db.query(Facility).options(joinedload(Facility.building))
        if building_id:
            q = q.filter(Facility.building_id == building_id)
        if category:
            q = q.filter(Facility.category == category)
        if condition_status:
            q = q.filter(Facility.condition_status == condition_status)
        return q.order_by(Facility.code.asc()).all()

    def get_by_id(self, facility_id: int) -> Optional[Facility]:
        return (
            self.db.query(Facility)
            .options(joinedload(Facility.building))
            .filter(Facility.id == facility_id)
            .first()
        )

    def get_by_code(self, code: str) -> Optional[Facility]:
        return self.db.query(Facility).filter(Facility.code == code.upper()).first()

    def create(self, facility: Facility) -> Facility:
        self.db.add(facility)
        self.db.commit()
        self.db.refresh(facility)
        return self.get_by_id(facility.id) or facility

    def update(self, facility: Facility) -> Facility:
        facility.last_checked_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(facility)
        return self.get_by_id(facility.id) or facility

    def delete(self, facility: Facility) -> None:
        self.db.delete(facility)
        self.db.commit()


class ReportRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_all(
        self,
        status: Optional[str] = None,
        severity: Optional[str] = None,
        limit: int = 100,
    ) -> List[Report]:
        q = self.db.query(Report).options(
            joinedload(Report.facility).joinedload(Facility.building),
            joinedload(Report.evaluations),
        )
        if status:
            q = q.filter(Report.status == status)
        if severity:
            q = q.filter(Report.severity == severity)
        return q.order_by(desc(Report.created_at)).limit(limit).all()

    def get_by_id(self, report_id: int) -> Optional[Report]:
        return (
            self.db.query(Report)
            .options(
                joinedload(Report.facility).joinedload(Facility.building),
                joinedload(Report.evaluations),
            )
            .filter(Report.id == report_id)
            .first()
        )

    def create(self, report: Report) -> Report:
        self.db.add(report)
        self.db.commit()
        self.db.refresh(report)
        return self.get_by_id(report.id) or report

    def update(self, report: Report) -> Report:
        report.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(report)
        return self.get_by_id(report.id) or report

    def delete(self, report: Report) -> None:
        self.db.delete(report)
        self.db.commit()

    def save_evaluation(self, evaluation: AIEvaluation) -> AIEvaluation:
        self.db.add(evaluation)
        self.db.commit()
        self.db.refresh(evaluation)
        return evaluation


class AuditLogRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, log: AuditLog) -> AuditLog:
        self.db.add(log)
        self.db.commit()
        self.db.refresh(log)
        return log

    def list_recent(self, limit: int = 50) -> List[AuditLog]:
        return (
            self.db.query(AuditLog)
            .order_by(desc(AuditLog.created_at))
            .limit(limit)
            .all()
        )
