"""Materi 2 - Penerapan Lima Prinsip SOLID pada Domain SUARA UINAM.

Membuktikan:
1. SRP: Pemisahan FacilityDataProcessor, SummaryReportGenerator, InMemoryFacilityStore
2. OCP: INotificationChannel dapat diperluas (Email, WhatsApp, Telegram) tanpa ubah Dispatcher
3. LSP: Setiap INotificationChannel menggantikan induknya tanpa isinstance()
4. ISP: IReportGenerator dan IDataExporter dipisah sesuai tanggung jawab
5. DIP: FacilityAlertService bergantung pada abstraksi melalui constructor injection
"""

from __future__ import annotations

import csv
import io
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, List, Protocol


@dataclass(frozen=True)
class FacilitySnapshot:
    code: str
    name: str
    building: str
    condition_status: str


# ==========================================
# 1. SRP - Single Responsibility Principle
# ==========================================
class FacilityDataProcessor:
    """Hanya bertugas mengolah dan menghitung statistik kondisi fasilitas."""

    def summarize(self, items: List[FacilitySnapshot]) -> Dict[str, int]:
        counts: Dict[str, int] = {
            "total": len(items),
            "baik": 0,
            "perlu_perawatan": 0,
            "rusak_ringan": 0,
            "rusak_berat": 0,
        }
        for item in items:
            if item.condition_status in counts:
                counts[item.condition_status] += 1
        return counts


# ==========================================
# 4. ISP - Interface Segregation Principle
# ==========================================
class IReportGenerator(ABC):
    """Interface khusus untuk menghasilkan ringkasan laporan."""

    @abstractmethod
    def generate_report(self, items: List[FacilitySnapshot]) -> str:
        raise NotImplementedError


class IDataExporter(ABC):
    """Interface khusus untuk mengekspor data ke format eksternal."""

    @abstractmethod
    def export_data(self, items: List[FacilitySnapshot]) -> str:
        raise NotImplementedError


class SummaryReportGenerator(IReportGenerator):
    """Hanya mengimplementasikan IReportGenerator (tidak dipaksa ekspor CSV/JSON)."""

    def __init__(self, processor: FacilityDataProcessor) -> None:
        self._processor = processor

    def generate_report(self, items: List[FacilitySnapshot]) -> str:
        stats = self._processor.summarize(items)
        return (
            f"Laporan SUARA UINAM | Total: {stats['total']} | "
            f"Baik: {stats['baik']} | Perlu Perawatan: {stats['perlu_perawatan']} | "
            f"Rusak Ringan: {stats['rusak_ringan']} | Rusak Berat: {stats['rusak_berat']}"
        )


class CsvDataExporter(IDataExporter):
    """Hanya mengimplementasikan IDataExporter untuk CSV."""

    def export_data(self, items: List[FacilitySnapshot]) -> str:
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(["code", "name", "building", "condition_status"])
        for item in items:
            writer.writerow([item.code, item.name, item.building, item.condition_status])
        return buffer.getvalue().strip()


class JsonDataExporter(IDataExporter):
    """Implementasi lain IDataExporter untuk JSON."""

    def export_data(self, items: List[FacilitySnapshot]) -> str:
        payload = [
            {
                "code": i.code,
                "name": i.name,
                "building": i.building,
                "condition_status": i.condition_status,
            }
            for i in items
        ]
        return json.dumps(payload, ensure_ascii=False, indent=2)


# ==========================================
# 2. OCP & 3. LSP - Open/Closed & Liskov Substitution
# ==========================================
class INotificationChannel(ABC):
    """Abstraksi saluran notifikasi laporan fasilitas kampus."""

    @abstractmethod
    def send(self, recipient: str, message: str) -> Dict[str, str]:
        """Mengirim notifikasi dan mengembalikan status standar."""
        raise NotImplementedError


class EmailNotification(INotificationChannel):
    """Implementasi kanal Email."""

    def send(self, recipient: str, message: str) -> Dict[str, str]:
        return {"channel": "email", "recipient": recipient, "status": "sent", "preview": message[:80]}


class WhatsAppNotification(INotificationChannel):
    """Implementasi kanal WhatsApp teknisi kampus."""

    def send(self, recipient: str, message: str) -> Dict[str, str]:
        return {"channel": "whatsapp", "recipient": recipient, "status": "sent", "preview": message[:80]}


class TelegramNotification(INotificationChannel):
    """Ekstensi baru untuk membuktikan OCP (tanpa mengubah kode dispatcher)."""

    def send(self, recipient: str, message: str) -> Dict[str, str]:
        return {"channel": "telegram", "recipient": recipient, "status": "sent", "preview": message[:80]}


# ==========================================
# 5. DIP - Dependency Inversion Principle
# ==========================================
class FacilityAlertService:
    """Bergantung pada abstraksi INotificationChannel melalui constructor injection."""

    def __init__(self, notifier: INotificationChannel) -> None:
        self._notifier = notifier

    def dispatch_alert(self, recipient: str, ticket_code: str, title: str) -> Dict[str, str]:
        # Tanpa isinstance() -> memenuhi LSP secara murni
        msg = f"[SUARA UINAM] Tiket {ticket_code}: {title}"
        return self._notifier.send(recipient=recipient, message=msg)


class IReadableFacilityRepo(Protocol):
    """Contoh abstraksi repository tipis untuk pengujian SOLID."""

    def list_snapshots(self) -> List[FacilitySnapshot]:
        ...
