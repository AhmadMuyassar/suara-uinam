"""Autentikasi & Otorisasi aman berbasis PBKDF2 + HMAC-SHA256 Token.

Tidak menggunakan plaintext password maupun menyimpan token di log.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Optional

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from api.config import settings
from data_access.database import get_db
from models.models import User


def hash_password(password: str, salt: Optional[str] = None) -> str:
    """Hash password dengan PBKDF2-HMAC-SHA256 dan random salt."""
    if salt is None:
        salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations=120_000,
    )
    return f"pbkdf2_sha256${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verifikasi password terhadap hash PBKDF2 menggunakan compare_digest."""
    try:
        algo, salt, expected_hex = stored_hash.split("$", 2)
        if algo != "pbkdf2_sha256":
            return False
        candidate = hash_password(password, salt=salt).split("$", 2)[2]
        return hmac.compare_digest(candidate, expected_hex)
    except ValueError:
        return False


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def create_access_token(user_id: int, email: str, role: str) -> str:
    """Membuat token autentikasi bertanda tangan HMAC-SHA256 (format JWT-like)."""
    header = {"alg": "HS256", "typ": "JWT"}
    now = int(time.time())
    payload = {
        "sub": str(user_id),
        "email": email,
        "role": role,
        "iat": now,
        "exp": now + (settings.jwt_expire_minutes * 60),
    }
    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode())
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode())
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    sig = hmac.new(
        settings.secret_token.encode("utf-8"),
        signing_input,
        hashlib.sha256,
    ).digest()
    return f"{header_b64}.{payload_b64}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> dict:
    """Memverifikasi tanda tangan dan masa berlaku token."""
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Format token tidak valid.")
    header_b64, payload_b64, sig_b64 = parts
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(
        settings.secret_token.encode("utf-8"),
        signing_input,
        hashlib.sha256,
    ).digest()
    actual_sig = _b64url_decode(sig_b64)
    if not hmac.compare_digest(expected_sig, actual_sig):
        raise ValueError("Tanda tangan token tidak valid.")
    payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    if payload.get("exp", 0) < int(time.time()):
        raise ValueError("Token sudah kedaluwarsa.")
    return payload


def create_ws_ticket(user_id: int, role: str) -> dict[str, object]:
    """One-Time Ticket sederhana untuk autentikasi handshake WebSocket."""
    ticket = secrets.token_urlsafe(24)
    expires_at = int(time.time()) + 60
    return {
        "ticket": ticket,
        "user_id": user_id,
        "role": role,
        "expires_at": expires_at,
    }


def get_current_user_optional(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> Optional[User]:
    """Ambil pengguna aktif jika header Authorization Bearer valid."""
    if not authorization or not authorization.startswith("Bearer "):
        return None
    token = authorization.split(" ", 1)[1].strip()
    try:
        payload = decode_access_token(token)
        user_id = int(payload["sub"])
        return db.query(User).filter(User.id == user_id).first()
    except Exception:
        return None


def require_user(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    """Wajibkan token autentikasi valid."""
    user = get_current_user_optional(authorization=authorization, db=db)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autentikasi diperlukan. Silakan login terlebih dahulu.",
        )
    return user


def require_admin(user: User = Depends(require_user)) -> User:
    """Wajibkan hak akses khusus admin."""
    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Akses ditolak. Fitur ini khusus Administrator.",
        )
    return user


def require_staff(user: User = Depends(require_user)) -> User:
    """Wajibkan hak akses admin atau teknisi untuk tindak lanjut laporan."""
    if user.role not in ("admin", "teknisi"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Akses ditolak. Fitur ini khusus Admin atau Teknisi.",
        )
    return user
