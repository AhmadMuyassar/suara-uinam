"""Custom Domain Exceptions (Materi 4: Layered Architecture & Error Handling)."""

from __future__ import annotations


class DomainError(Exception):
    """Base exception untuk seluruh kesalahan aturan bisnis domain."""

    def __init__(self, message: str, error_code: str = "DOMAIN_ERROR", status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.status_code = status_code


class EntityNotFoundError(DomainError):
    """Data gedung, fasilitas, atau laporan tidak ditemukan."""

    def __init__(self, entity: str, identifier: object) -> None:
        super().__init__(
            message=f"{entity} dengan ID/kode '{identifier}' tidak ditemukan.",
            error_code="NOT_FOUND",
            status_code=404,
        )


class DuplicateEntityError(DomainError):
    """Kode fasilitas, kode gedung, atau email sudah terdaftar."""

    def __init__(self, message: str) -> None:
        super().__init__(message=message, error_code="DUPLICATE_ENTITY", status_code=409)


class InvalidStatusTransitionError(DomainError):
    """Perubahan status laporan melanggar alur kerja kampus."""

    def __init__(self, current_status: str, target_status: str) -> None:
        super().__init__(
            message=(
                f"Transisi status laporan dari '{current_status}' ke '{target_status}' "
                "tidak diizinkan oleh aturan bisnis SUARA UINAM."
            ),
            error_code="INVALID_STATUS_TRANSITION",
            status_code=422,
        )


class BusinessRuleViolationError(DomainError):
    """Pelanggaran aturan bisnis umum (misal deskripsi terlalu pendek / kredensial salah)."""

    def __init__(self, message: str, status_code: int = 422) -> None:
        super().__init__(
            message=message,
            error_code="BUSINESS_RULE_VIOLATION",
            status_code=status_code,
        )


class RetryableServiceError(Exception):
    """Kesalahan sementara dari layanan AI yang aman untuk di-retry."""


class NonRetryableServiceError(Exception):
    """Kesalahan permanen dari layanan AI yang tidak perlu di-retry."""
