"""Entry point FastAPI backend untuk SUARA UINAM.

Dokumentasi interaktif Swagger UI tersedia di: http://localhost:8000/docs
"""

from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager

from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from api.config import settings
from business_logic.exceptions import DomainError
from business_logic.service import SuaraUinamService
from data_access.database import SessionLocal, init_db
from presentation.handlers import domain_error_handler, unhandled_error_handler
from presentation.routes import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Coba buat tabel otomatis saat startup jika database tersedia
    try:
        init_db()
    except Exception:
        # Tidak memutus startup agar /health tetap dapat melaporkan status 503
        pass
    yield


app = FastAPI(
    title="SUARA UINAM API",
    description=(
        "REST API Sistem Pemantauan dan Pelaporan Fasilitas Kampus "
        "Universitas Islam Negeri Alauddin Makassar."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# CORS terkonfigurasi lewat .env
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Exception handlers (Materi 4)
app.add_exception_handler(DomainError, domain_error_handler)
app.add_exception_handler(Exception, unhandled_error_handler)


@app.middleware("http")
async def audit_and_correlation_middleware(request: Request, call_next):
    """Menambahkan correlation_id, header waktu eksekusi, dan mencatat Audit Log (Materi 1)."""
    correlation_id = request.headers.get("X-Correlation-ID", str(uuid.uuid4())[:12])
    request.state.correlation_id = correlation_id
    start = time.perf_counter()

    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    response.headers["X-Correlation-ID"] = correlation_id
    response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.2f}"

    # Catat ke MemoryLogTracker & DB audit_logs (kecuali static docs)
    path = request.url.path
    if not path.startswith(("/docs", "/redoc", "/openapi.json", "/favicon.ico")):
        ip_address = request.client.host if request.client else "unknown"
        db = SessionLocal()
        try:
            service = SuaraUinamService(db)
            service.record_audit(
                ip_address=ip_address,
                endpoint=path,
                method=request.method,
                status_code=response.status_code,
                correlation_id=correlation_id,
                action_note=f"{request.method} {path} ({elapsed_ms:.1f}ms)",
            )
        finally:
            db.close()

    return response


@app.get("/", tags=["Sistem"])
def root():
    return {
        "app": settings.app_name,
        "theme": "Sistem Pemantauan dan Pelaporan Fasilitas Kampus",
        "institution": "UIN Alauddin Makassar",
        "docs_url": "/docs",
        "health_url": "/health",
    }


app.include_router(router)

# Sajikan bukti foto laporan dari folder uploads/
UPLOADS_DIR = Path(__file__).resolve().parent / "uploads"
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")
