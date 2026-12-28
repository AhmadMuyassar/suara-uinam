"""Materi 7 - AI Evaluator dengan Pydantic dan Abstract Interface.

Menerapkan:
- Interface IAIEvaluator (abc.ABC)
- MockAIEvaluator (berbasis simulasi analisis kemiripan kata kunci fasilitas)
- RuleBasedAIEvaluator (implementasi alternatif untuk pembuktian DIP/LSP)
- Validasi output ketat menggunakan skema Pydantic GradingSummary
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Dict

from business_logic.exceptions import NonRetryableServiceError, RetryableServiceError
from schemas.schemas import GradingSummary


class IAIEvaluator(ABC):
    """Abstract interface layanan evaluasi otomatis laporan fasilitas."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def evaluate(
        self,
        title: str,
        description: str,
        severity: str,
        category: str,
        simulate_failure_mode: str = "none",
        attempt: int = 1,
    ) -> GradingSummary:
        """Mengevaluasi laporan dan mengembalikan GradingSummary tervalidasi."""
        raise NotImplementedError


def _compute_keyword_score(title: str, description: str) -> float:
    text = f"{title} {description}".lower()
    keywords = [
        "rusak", "bocor", "mati", "panas", "listrik", "kabel", "ac", "proyektor",
        "lab", "komputer", "wifi", "jaringan", "toilet", "air", "kursi", "lampu",
        "pintu", "kaca", "korslet", "asap", "darurat", "lambat", "error", "patah",
    ]
    hits = sum(1 for kw in keywords if kw in text)
    length_bonus = min(len(description.strip()) / 200.0, 0.25)
    score = 0.35 + min(hits * 0.09, 0.45) + length_bonus
    return round(max(0.0, min(1.0, score)), 2)


def _grade_and_priority(score: float, severity: str) -> tuple[str, str]:
    severity_weights: Dict[str, float] = {
        "darurat": 0.20,
        "tinggi": 0.12,
        "sedang": 0.04,
        "rendah": 0.0,
    }
    adjusted = min(1.0, score + severity_weights.get(severity, 0.0))
    if adjusted >= 0.85 or severity == "darurat":
        return "A", "Kritis - Segera"
    if adjusted >= 0.70 or severity == "tinggi":
        return "B", "Tinggi - 24 Jam"
    if adjusted >= 0.50:
        return "C", "Sedang - 3 Hari"
    return "D", "Rendah - Terjadwal"


class MockAIEvaluator(IAIEvaluator):
    """Implementasi default simulasi AI evaluator terstruktur."""

    @property
    def provider_name(self) -> str:
        return "MockAIEvaluator"

    def evaluate(
        self,
        title: str,
        description: str,
        severity: str,
        category: str,
        simulate_failure_mode: str = "none",
        attempt: int = 1,
    ) -> GradingSummary:
        if simulate_failure_mode == "always_fail":
            raise RetryableServiceError("Simulasi layanan AI timeout (503 Service Unavailable).")
        if simulate_failure_mode == "transient" and attempt < 3:
            raise RetryableServiceError(
                f"Gangguan jaringan sementara ke layanan AI pada percobaan ke-{attempt}."
            )
        if not description or len(description.strip()) < 5:
            raise NonRetryableServiceError("Deskripsi laporan kosong atau tidak memenuhi syarat evaluasi.")

        score = _compute_keyword_score(title, description)
        grade, priority = _grade_and_priority(score, severity)
        notes = (
            f"[AI Mock Evaluation] Laporan kategori {category} dinilai memiliki kejelasan "
            f"deskripsi {(score * 100):.0f}% dengan tingkat urgensi '{priority}'. "
            f"Rekomendasi: jadwalkan inspeksi teknisi sesuai SLA grade {grade}."
        )
        return GradingSummary(
            grade=grade,  # type: ignore[arg-type]
            similarity_score=score,
            notes=notes,
            priority_label=priority,
            is_fallback=False,
            provider=self.provider_name,
            attempts=attempt,
        )


class RuleBasedAIEvaluator(IAIEvaluator):
    """Implementasi alternatif berbasis aturan deterministik (bukti DIP/LSP)."""

    @property
    def provider_name(self) -> str:
        return "RuleBasedAIEvaluator"

    def evaluate(
        self,
        title: str,
        description: str,
        severity: str,
        category: str,
        simulate_failure_mode: str = "none",
        attempt: int = 1,
    ) -> GradingSummary:
        if simulate_failure_mode == "always_fail":
            raise RetryableServiceError("Rule Engine external endpoint tidak merespons.")
        score = round(min(1.0, max(0.4, len(description.strip()) / 150.0)), 2)
        grade, priority = _grade_and_priority(score, severity)
        return GradingSummary(
            grade=grade,  # type: ignore[arg-type]
            similarity_score=score,
            notes=(
                f"[Rule-Based Evaluation] Evaluasi deterministik untuk kategori {category} "
                f"menghasilkan prioritas '{priority}' (skor kelengkapan {score:.2f})."
            ),
            priority_label=priority,
            is_fallback=False,
            provider=self.provider_name,
            attempts=attempt,
        )


class FallbackAIEvaluator(IAIEvaluator):
    """Layanan cadangan lokal saat evaluator utama gagal setelah semua retry habis."""

    @property
    def provider_name(self) -> str:
        return "LocalFallbackEvaluator"

    def evaluate(
        self,
        title: str,
        description: str,
        severity: str,
        category: str,
        simulate_failure_mode: str = "none",
        attempt: int = 1,
    ) -> GradingSummary:
        grade_map = {"darurat": "A", "tinggi": "B", "sedang": "C", "rendah": "D"}
        priority_map = {
            "darurat": "Kritis (Fallback)",
            "tinggi": "Tinggi (Fallback)",
            "sedang": "Sedang (Fallback)",
            "rendah": "Rendah (Fallback)",
        }
        grade = grade_map.get(severity, "C")
        return GradingSummary(
            grade=grade,  # type: ignore[arg-type]
            similarity_score=0.50,
            notes=(
                f"[FALLBACK AKTIF] Layanan AI utama sedang tidak tersedia. "
                f"Penilaian sementara kategori {category} dihasilkan oleh logika cadangan lokal."
            ),
            priority_label=priority_map.get(severity, "Sedang (Fallback)"),
            is_fallback=True,
            provider=self.provider_name,
            attempts=attempt,
        )


def get_evaluator_by_name(name: str) -> IAIEvaluator:
    """Factory sederhana untuk memilih implementasi IAIEvaluator."""
    if name == "rule_based":
        return RuleBasedAIEvaluator()
    return MockAIEvaluator()
