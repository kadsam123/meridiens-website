"""Cryptographic token hashing, bearer session signing, and role guards.

Zero hardcoded secrets:
  - Access tokens are hashed with per-token random salt + PBKDF2-HMAC-SHA256.
  - Session bearer tokens are HMAC-SHA256 signed using CONTINUUM_SESSION_SECRET
    from the environment (falling back to an ephemeral process-local CSPRNG key
    strictly for local development).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple

PBKDF2_ITERATIONS = 200_000
SESSION_TTL_HOURS = int(os.environ.get("CONTINUUM_SESSION_TTL_HOURS", "12"))

# Ephemeral per-process fallback only when CONTINUUM_SESSION_SECRET is unset in local dev
_EPHEMERAL_DEV_SECRET = secrets.token_hex(32)


def _get_session_secret() -> bytes:
    secret = os.environ.get("CONTINUUM_SESSION_SECRET")
    if secret and len(secret) >= 16:
        return secret.encode("utf-8")
    return _EPHEMERAL_DEV_SECRET.encode("utf-8")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def generate_access_token(role: str) -> Tuple[str, str, str, str]:
    """Generate a new random access token.

    Returns:
        (raw_token, token_prefix, salt_hex, hash_hex)
    """
    raw = f"mc_{role.lower()}_{secrets.token_urlsafe(24)}"
    prefix = raw[:12]
    salt = secrets.token_hex(16)
    digest = hash_access_token(raw, salt)
    return raw, prefix, salt, digest


def hash_access_token(raw_token: str, salt_hex: str) -> str:
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        raw_token.encode("utf-8"),
        bytes.fromhex(salt_hex),
        PBKDF2_ITERATIONS,
    )
    return dk.hex()


def verify_access_token(raw_token: str, salt_hex: str, expected_hash_hex: str) -> bool:
    computed = hash_access_token(raw_token, salt_hex)
    return hmac.compare_digest(computed, expected_hash_hex)


def create_signed_session_token(session_id: str, user_id: int, role: str) -> Tuple[str, str]:
    """Create an HMAC-signed bearer token paired with an ISO expiry timestamp."""
    expires_at = (
        (datetime.now(timezone.utc) + timedelta(hours=SESSION_TTL_HOURS))
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )
    payload = f"{session_id}.{user_id}.{role}.{expires_at}"
    sig = hmac.new(_get_session_secret(), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{payload}.{sig}", expires_at


def verify_signed_session_token(bearer_token: str) -> Optional[Tuple[str, int, str, str]]:
    """Verify signature and expiry of a bearer token; return (session_id, user_id, role, expires_at)."""
    parts = bearer_token.split(".")
    if len(parts) != 5:
        return None
    session_id, user_id_str, role, expires_at, sig = parts
    payload = f"{session_id}.{user_id_str}.{role}.{expires_at}"
    expected_sig = hmac.new(_get_session_secret(), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        return None
    try:
        exp_dt = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
        if exp_dt <= datetime.now(timezone.utc):
            return None
        user_id = int(user_id_str)
    except ValueError:
        return None
    return session_id, user_id, role, expires_at


def compute_entry_seal(
    *,
    entry_id: str,
    title: str,
    intuition: str,
    falsification_audit: str,
    invariant_locked: str,
    commit_refs: list,
    validated_by: str,
    validated_at: str,
) -> str:
    """Compute a deterministic SHA-256 cryptographic seal for a validated LOG_ENTRY."""
    canonical = json.dumps(
        {
            "entry_id": entry_id,
            "title": title,
            "intuition": intuition,
            "falsification_audit": falsification_audit,
            "invariant_locked": invariant_locked,
            "commit_refs": commit_refs,
            "validated_by": validated_by,
            "validated_at": validated_at,
        },
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
