"""Materi 1 - Python Immutable Data Structure & Audit Log.

Implementasi:
- LogEntry menggunakan collections.namedtuple (immutable)
- ILogTracker menggunakan abc.ABC
- MemoryLogTracker menggunakan Counter, defaultdict(list), dan set
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import Counter, defaultdict, namedtuple
from threading import Lock
from typing import Dict, List, Set

# 1. Tipe data immutable LogEntry sesuai instruksi Materi 1
LogEntry = namedtuple("LogEntry", ["ip_address", "endpoint", "status_code"])


class ILogTracker(ABC):
    """2. Abstract interface untuk pelacak audit log."""

    @abstractmethod
    def record_log(self, entry: LogEntry) -> None:
        """Mencatat satu entri audit log immutable."""
        raise NotImplementedError

    @abstractmethod
    def get_frequency_by_status(self) -> Dict[int, int]:
        """Mengembalikan frekuensi request berdasarkan status code."""
        raise NotImplementedError


class MemoryLogTracker(ILogTracker):
    """3. Implementasi tracker di memori menggunakan Counter, defaultdict(list), set."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._status_counter: Counter[int] = Counter({200: 0, 404: 0, 500: 0})
        self._endpoints_by_status: Dict[int, List[str]] = defaultdict(list)
        self._unique_ips: Set[str] = set()
        self._entries: List[LogEntry] = []

    def record_log(self, entry: LogEntry) -> None:
        if not isinstance(entry, LogEntry):
            raise TypeError("entry harus berupa instance LogEntry (namedtuple).")
        status_code = int(entry.status_code)
        with self._lock:
            self._entries.append(entry)
            self._status_counter[status_code] += 1
            self._endpoints_by_status[status_code].append(entry.endpoint)
            self._unique_ips.add(entry.ip_address)

    def get_frequency_by_status(self) -> Dict[int, int]:
        with self._lock:
            return dict(sorted(self._status_counter.items()))

    def get_endpoints_by_status(self) -> Dict[int, List[str]]:
        with self._lock:
            return {
                code: list(endpoints)
                for code, endpoints in sorted(self._endpoints_by_status.items())
            }

    def get_unique_ips(self) -> List[str]:
        with self._lock:
            return sorted(self._unique_ips)

    def get_total_requests(self) -> int:
        with self._lock:
            return len(self._entries)

    def get_summary(self) -> dict[str, object]:
        return {
            "total_requests": self.get_total_requests(),
            "frequency_by_status": self.get_frequency_by_status(),
            "endpoints_by_status": self.get_endpoints_by_status(),
            "unique_ip_count": len(self._unique_ips),
            "unique_ips": self.get_unique_ips(),
        }

    def reset(self) -> None:
        with self._lock:
            self._status_counter = Counter({200: 0, 404: 0, 500: 0})
            self._endpoints_by_status = defaultdict(list)
            self._unique_ips = set()
            self._entries = []


# Singleton global tracker in-memory (komplementer dengan tabel audit_logs MySQL)
memory_log_tracker = MemoryLogTracker()
