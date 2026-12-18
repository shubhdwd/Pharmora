"""One-time-password issuance & verification with Resend email delivery.

Codes are random 6-digit numbers stored only as SHA-256 hashes with a TTL and an
attempt limit. When ``RESEND_API_KEY`` is configured and the destination is an
email address, the OTP is sent via Resend's HTTPS API. In demo mode
(``settings.demo_enabled``), the fixed code ``123456`` is also accepted as a
fallback for offline/unverified-recipient testing.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
import threading
import time
from dataclasses import dataclass

import httpx

from app.config import settings

logger = logging.getLogger("medisyn.otp")

DEMO_OTP = "123456"


@dataclass
class _OtpEntry:
    code_hash: str
    expires_at: float
    attempts: int = 0


class OtpDeliveryProvider:
    """Interface for delivering OTPs."""

    def send(self, destination: str, code: str) -> tuple[bool, str | None]:  # pragma: no cover
        return False, None


class ResendOtpDeliveryProvider(OtpDeliveryProvider):
    """Deliver 6-digit email OTPs via Resend (https://api.resend.com/emails)."""

    def send(self, destination: str, code: str) -> tuple[bool, str | None]:
        if not settings.resend_api_key or "@" not in destination:
            return False, None
        ttl_mins = max(1, settings.otp_ttl_seconds // 60)
        html = (
            "<div style=\"font-family:Inter,Arial,sans-serif;max-width:460px;margin:0 auto;padding:24px\">"
            "<h2 style=\"color:#0F766E;margin:0 0 8px\">Pharmora Verification Code</h2>"
            "<p style=\"color:#334155;font-size:15px\">Use the 6-digit code below to verify your email address:</p>"
            f"<div style=\"font-size:32px;font-weight:700;letter-spacing:8px;color:#0F172A;"
            f"background:#F1F5F9;padding:16px 20px;border-radius:12px;text-align:center;margin:16px 0\">{code}</div>"
            f"<p style=\"color:#64748B;font-size:13px\">This code expires in {ttl_mins} minutes. "
            "If you did not request this, you can safely ignore this email.</p>"
            "</div>"
        )
        try:
            resp = httpx.post(
                "https://api.resend.com/emails",
                headers={
                    "Authorization": f"Bearer {settings.resend_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "from": settings.resend_from_email,
                    "to": [destination.strip()],
                    "subject": f"{code} is your Pharmora verification code",
                    "html": html,
                },
                timeout=10.0,
            )
            if 200 <= resp.status_code < 300:
                logger.info("Sent OTP email via Resend to %s", destination)
                return True, None
            detail = resp.text[:200]
            logger.warning("Resend OTP delivery failed (%s): %s", resp.status_code, detail)
            return False, detail
        except Exception as exc:
            logger.warning("Resend OTP request error: %s", exc)
            return False, str(exc)


_store: dict[str, _OtpEntry] = {}
_lock = threading.Lock()
_provider: OtpDeliveryProvider = ResendOtpDeliveryProvider()


def _key(destination: str) -> str:
    return destination.strip().lower()


def _hash(code: str) -> str:
    return hashlib.sha256(f"{settings.secret_key}:{code}".encode()).hexdigest()


def issue_otp(destination: str) -> tuple[str, bool, str | None]:
    code = f"{secrets.randbelow(1_000_000):06d}"
    with _lock:
        _store[_key(destination)] = _OtpEntry(
            code_hash=_hash(code), expires_at=time.time() + settings.otp_ttl_seconds
        )
    sent, err = _provider.send(destination, code)
    return code, sent, err


def verify_otp_code(destination: str, code: str) -> bool:
    code = (code or "").strip()
    if settings.demo_enabled and code == DEMO_OTP:
        return True
    k = _key(destination)
    with _lock:
        entry = _store.get(k)
        if entry is None:
            return False
        if time.time() > entry.expires_at or entry.attempts >= settings.otp_max_attempts:
            _store.pop(k, None)
            return False
        entry.attempts += 1
        if hmac.compare_digest(entry.code_hash, _hash(code)):
            _store.pop(k, None)
            return True
        return False
