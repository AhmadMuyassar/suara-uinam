"""Materi 8 - Retry, Exponential Backoff, Fallback Service & Structured JSON Logging."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from ai_evaluator.evaluator import FallbackAIEvaluator, IAIEvaluator
from api.config import settings
from business_logic.exceptions import NonRetryableServiceError, RetryableServiceError
from schemas.schemas import GradingSummary


class ResilienceLogger:
    """Menulis log terstruktur berformat JSON Lines ke file logs/resilience_events.jsonl."""

    def __init__(self, log_file: Optional[Path] = None) -> None:
        self.log_file = log_file or settings.resilience_log_file
        self.log_file.parent.mkdir(parents=True, exist_ok=True)

    def write(
        self,
        service_name: str,
        attempt: int,
        status: str,
        error_info: Optional[str] = None,
        fallback_activated: bool = False,
        backoff_seconds: float = 0.0,
    ) -> dict[str, object]:
        record: dict[str, object] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "service_name": service_name,
            "attempt": attempt,
            "status": status,
            "error_info": error_info,
            "fallback_activated": fallback_activated,
            "backoff_seconds": round(backoff_seconds, 4),
        }
        with self.log_file.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        return record


class ResilientAIEvaluationRunner:
    """Menjalankan IAIEvaluator dengan Exponential Backoff (maks 3 retry) + Fallback."""

    def __init__(
        self,
        evaluator: IAIEvaluator,
        fallback: Optional[IAIEvaluator] = None,
        max_retries: int = 3,
        backoff_base_seconds: float = 0.25,
        logger: Optional[ResilienceLogger] = None,
    ) -> None:
        self.evaluator = evaluator
        self.fallback = fallback or FallbackAIEvaluator()
        self.max_retries = max_retries
        self.backoff_base_seconds = backoff_base_seconds
        self.logger = logger or ResilienceLogger()

    def execute(
        self,
        title: str,
        description: str,
        severity: str,
        category: str,
        simulate_failure_mode: str = "none",
    ) -> GradingSummary:
        total_allowed_attempts = 1 + self.max_retries
        last_error: Optional[str] = None

        for attempt in range(1, total_allowed_attempts + 1):
            try:
                result = self.evaluator.evaluate(
                    title=title,
                    description=description,
                    severity=severity,
                    category=category,
                    simulate_failure_mode=simulate_failure_mode,
                    attempt=attempt,
                )
                self.logger.write(
                    service_name=self.evaluator.provider_name,
                    attempt=attempt,
                    status="success",
                    error_info=None,
                    fallback_activated=False,
                )
                return result
            except RetryableServiceError as exc:
                last_error = str(exc)
                if attempt < total_allowed_attempts:
                    delay = self.backoff_base_seconds * (2 ** (attempt - 1))
                    self.logger.write(
                        service_name=self.evaluator.provider_name,
                        attempt=attempt,
                        status="retrying",
                        error_info=last_error,
                        fallback_activated=False,
                        backoff_seconds=delay,
                    )
                    if delay > 0:
                        time.sleep(delay)
                else:
                    self.logger.write(
                        service_name=self.evaluator.provider_name,
                        attempt=attempt,
                        status="exhausted",
                        error_info=last_error,
                        fallback_activated=True,
                    )
            except NonRetryableServiceError as exc:
                last_error = str(exc)
                self.logger.write(
                    service_name=self.evaluator.provider_name,
                    attempt=attempt,
                    status="non_retryable_error",
                    error_info=last_error,
                    fallback_activated=True,
                )
                break

        # Aktifkan layanan fallback agar aplikasi tetap berjalan
        fallback_result = self.fallback.evaluate(
            title=title,
            description=description,
            severity=severity,
            category=category,
            attempt=total_allowed_attempts,
        )
        self.logger.write(
            service_name=self.fallback.provider_name,
            attempt=total_allowed_attempts,
            status="fallback_success",
            error_info=last_error,
            fallback_activated=True,
        )
        return fallback_result
