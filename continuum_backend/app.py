"""FastAPI RBAC backend for MERIDIENS // CONTINUUM.

Serves:
  - /api/health
  - /api/auth/login, /api/auth/me, /api/auth/logout
  - /api/entries (role-filtered), POST /api/entries (L0), POST /api/entries/{id}/validate (L0)
  - POST /api/entries/{id}/annotations (L0, L1)
  - GET/POST /api/tokens, DELETE /api/tokens/{id} (L0)
  - Static meridiens-website files (mounted last for zero-Docker single-command preview)
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .db import get_connection, init_db
from .security import (
    compute_entry_seal,
    create_signed_session_token,
    generate_access_token,
    utc_now_iso,
    verify_access_token,
    verify_signed_session_token,
)

SITE_ROOT = Path(__file__).resolve().parent.parent
OTC_LOGBOOK_PATH = SITE_ROOT.parent / "open-trade-commons" / "docs" / "INSTITUTIONAL_LOGBOOK.md"

ROLE_LABELS = {
    "L0": "ARCHITECT",
    "L1": "COLLABORATOR",
    "L2": "INSTITUTIONAL PARTNER",
    "L3": "CURATED READER",
}

ROLE_CAPABILITIES = {
    "L0": ["read_all", "validate_lock", "create_entry", "annotate", "manage_tokens"],
    "L1": ["read_technical", "read_rfc", "annotate"],
    "L2": ["read_validated_partner"],
    "L3": ["read_curated"],
}


class LoginRequest(BaseModel):
    identifier: str = Field(..., min_length=2, max_length=160)
    access_token: str = Field(..., min_length=8, max_length=256)


class CommitRef(BaseModel):
    repo: str = Field(..., min_length=1, max_length=120)
    ref: str = Field(..., min_length=1, max_length=120)
    note: str = Field("", max_length=240)


class CreateEntryRequest(BaseModel):
    entry_id: str = Field(..., pattern=r"^LOG-[A-Z0-9-]+$", max_length=64)
    stage_label: str = Field(..., min_length=1, max_length=32)
    title: str = Field(..., min_length=4, max_length=200)
    entry_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    parent_id: Optional[str] = Field(None, max_length=64)
    intuition: str = Field(..., min_length=10)
    falsification_audit: str = Field(..., min_length=10)
    invariant_locked: str = Field(..., min_length=10)
    visibility: Literal["L0_ONLY", "L1_COLLAB", "L2_PARTNER", "L3_CURATED"] = "L1_COLLAB"
    commit_refs: List[CommitRef] = Field(default_factory=list)
    rfc_questions: List[str] = Field(default_factory=list)


class ValidateEntryRequest(BaseModel):
    validator_note: Optional[str] = Field(None, max_length=400)
    promote_visibility: Optional[Literal["L0_ONLY", "L1_COLLAB", "L2_PARTNER", "L3_CURATED"]] = None


class CreateAnnotationRequest(BaseModel):
    category: Literal["RFC_RESPONSE", "AUDIT_NOTE", "EDGE_CASE", "DESIGN_NOTE"] = "RFC_RESPONSE"
    body: str = Field(..., min_length=4, max_length=2000)


class IssueTokenRequest(BaseModel):
    identifier: str = Field(..., min_length=2, max_length=160)
    display_name: str = Field(..., min_length=2, max_length=120)
    role: Literal["L1", "L2", "L3"]
    affiliation: str = Field("", max_length=160)
    label: str = Field("", max_length=120)


def _log_audit(conn, actor: str, action: str, target_id: str, detail: Dict[str, Any]) -> None:
    conn.execute(
        "INSERT INTO audit_events (actor, action, target_id, detail_json, created_at) VALUES (?, ?, ?, ?, ?)",
        (actor, action, target_id, json.dumps(detail, ensure_ascii=False), utc_now_iso()),
    )


def _otc_logbook_sha256() -> Optional[str]:
    if not OTC_LOGBOOK_PATH.exists():
        return None
    return hashlib.sha256(OTC_LOGBOOK_PATH.read_bytes()).hexdigest()


def get_current_user(authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer session token")
    bearer = authorization.split(" ", 1)[1].strip()
    verified = verify_signed_session_token(bearer)
    if not verified:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session token")

    session_id, user_id, role, _expires = verified
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT s.session_id, s.revoked_at AS session_revoked,
                   t.revoked_at AS token_revoked,
                   u.id AS user_id, u.identifier, u.display_name, u.role, u.affiliation, u.is_active
            FROM sessions s
            JOIN access_tokens t ON t.id = s.token_id
            JOIN users u ON u.id = s.user_id
            WHERE s.session_id = ? AND u.id = ?
            """,
            (session_id, user_id),
        ).fetchone()
        if (
            not row
            or row["session_revoked"] is not None
            or row["token_revoked"] is not None
            or row["is_active"] != 1
            or row["role"] != role
        ):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session revoked or inactive")
        return {
            "session_id": row["session_id"],
            "user_id": row["user_id"],
            "identifier": row["identifier"],
            "display_name": row["display_name"],
            "role": row["role"],
            "role_label": ROLE_LABELS[row["role"]],
            "affiliation": row["affiliation"],
            "capabilities": ROLE_CAPABILITIES[row["role"]],
        }
    finally:
        conn.close()


def require_roles(*allowed_roles: str):
    def _checker(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
        if user["role"] not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role {user['role']} is not permitted for this operation",
            )
        return user

    return _checker


def _can_view_entry(role: str, governance_status: str, visibility: str) -> bool:
    if role == "L0":
        return True
    if role == "L1":
        return visibility in ("L1_COLLAB", "L2_PARTNER", "L3_CURATED")
    if role == "L2":
        return governance_status == "VALIDATED_BY_ISSAM" and visibility in ("L2_PARTNER", "L3_CURATED")
    if role == "L3":
        return governance_status == "VALIDATED_BY_ISSAM" and visibility == "L3_CURATED"
    return False


def _serialize_entry(row, role: str, annotations: List[Dict[str, Any]]) -> Dict[str, Any]:
    include_internal_collab = role in ("L0", "L1")
    return {
        "entry_id": row["entry_id"],
        "stage_label": row["stage_label"],
        "title": row["title"],
        "entry_date": row["entry_date"],
        "parent_id": row["parent_id"],
        "intuition": row["intuition"],
        "falsification_audit": row["falsification_audit"],
        "invariant_locked": row["invariant_locked"],
        "governance_status": row["governance_status"],
        "visibility": row["visibility"],
        "commit_refs": json.loads(row["commit_refs"]),
        "rfc_questions": json.loads(row["rfc_questions"]) if include_internal_collab else [],
        "validated_by": row["validated_by"],
        "validated_at": row["validated_at"],
        "validation_seal_sha256": row["validation_seal_sha256"],
        "peer_annotations": annotations if include_internal_collab else [],
    }


def create_app(mount_static: bool = True) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        init_db()
        yield

    app = FastAPI(
        title="MERIDIENS // CONTINUUM RBAC API",
        version="1.0.0",
        docs_url="/api/docs",
        redoc_url=None,
        lifespan=lifespan,
    )

    allowed_origins = [
        "https://www.meridiens.co",
        "https://meridiens.co",
        "http://127.0.0.1:8787",
        "http://localhost:8787",
        "http://127.0.0.1:8080",
        "http://localhost:8080",
    ]
    extra_origin = os.environ.get("CONTINUUM_EXTRA_CORS_ORIGIN")
    if extra_origin:
        allowed_origins.append(extra_origin.strip())

    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.get("/api/health")
    def health() -> Dict[str, Any]:
        return {
            "status": "ok",
            "service": "meridiens-continuum-rbac",
            "otc_target": "v1.1.1 (f1f6f08)",
            "otc_logbook_synced": OTC_LOGBOOK_PATH.exists(),
            "otc_logbook_sha256": _otc_logbook_sha256(),
        }

    @app.post("/api/auth/login")
    def login(payload: LoginRequest) -> Dict[str, Any]:
        identifier = payload.identifier.strip().lower()
        conn = get_connection()
        try:
            user = conn.execute(
                "SELECT id, identifier, display_name, role, affiliation, is_active FROM users WHERE lower(identifier) = ?",
                (identifier,),
            ).fetchone()
            if not user or user["is_active"] != 1:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

            tokens = conn.execute(
                "SELECT id, salt, token_hash FROM access_tokens WHERE user_id = ? AND revoked_at IS NULL",
                (user["id"],),
            ).fetchall()

            matched_token_id = None
            for tok in tokens:
                if verify_access_token(payload.access_token.strip(), tok["salt"], tok["token_hash"]):
                    matched_token_id = tok["id"]
                    break

            if matched_token_id is None:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

            session_id = secrets.token_hex(16)
            bearer, expires_at = create_signed_session_token(session_id, user["id"], user["role"])
            now = utc_now_iso()
            conn.execute(
                "INSERT INTO sessions (session_id, user_id, token_id, expires_at, created_at) VALUES (?, ?, ?, ?, ?)",
                (session_id, user["id"], matched_token_id, expires_at, now),
            )
            _log_audit(conn, user["identifier"], "AUTH_LOGIN", session_id, {"role": user["role"]})
            conn.commit()

            return {
                "session_token": bearer,
                "expires_at": expires_at,
                "user": {
                    "identifier": user["identifier"],
                    "display_name": user["display_name"],
                    "role": user["role"],
                    "role_label": ROLE_LABELS[user["role"]],
                    "affiliation": user["affiliation"],
                    "capabilities": ROLE_CAPABILITIES[user["role"]],
                },
            }
        finally:
            conn.close()

    @app.get("/api/auth/me")
    def auth_me(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
        return {"user": user}

    @app.post("/api/auth/logout")
    def logout(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
        conn = get_connection()
        try:
            conn.execute(
                "UPDATE sessions SET revoked_at = ? WHERE session_id = ?",
                (utc_now_iso(), user["session_id"]),
            )
            _log_audit(conn, user["identifier"], "AUTH_LOGOUT", user["session_id"], {})
            conn.commit()
            return {"status": "revoked"}
        finally:
            conn.close()

    @app.get("/api/entries")
    def list_entries(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
        role = user["role"]
        conn = get_connection()
        try:
            rows = conn.execute(
                "SELECT * FROM log_entries ORDER BY entry_date ASC, rowid ASC"
            ).fetchall()

            ann_by_entry: Dict[str, List[Dict[str, Any]]] = {}
            if role in ("L0", "L1"):
                ann_rows = conn.execute(
                    "SELECT * FROM peer_annotations ORDER BY created_at ASC, id ASC"
                ).fetchall()
                for a in ann_rows:
                    ann_by_entry.setdefault(a["entry_id"], []).append(
                        {
                            "id": a["id"],
                            "author_identifier": a["author_identifier"],
                            "author_name": a["author_name"],
                            "author_role": a["author_role"],
                            "category": a["category"],
                            "body": a["body"],
                            "created_at": a["created_at"],
                        }
                    )

            visible = []
            for row in rows:
                if _can_view_entry(role, row["governance_status"], row["visibility"]):
                    visible.append(_serialize_entry(row, role, ann_by_entry.get(row["entry_id"], [])))

            return {
                "role": role,
                "role_label": user["role_label"],
                "total_visible": len(visible),
                "entries": visible,
            }
        finally:
            conn.close()

    @app.post("/api/entries", status_code=status.HTTP_201_CREATED)
    def create_entry(
        payload: CreateEntryRequest,
        user: Dict[str, Any] = Depends(require_roles("L0")),
    ) -> Dict[str, Any]:
        conn = get_connection()
        try:
            existing = conn.execute(
                "SELECT entry_id FROM log_entries WHERE entry_id = ?", (payload.entry_id,)
            ).fetchone()
            if existing:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Entry ID already exists")

            now = utc_now_iso()
            commit_refs_list = [c.model_dump() for c in payload.commit_refs]
            conn.execute(
                """
                INSERT INTO log_entries (
                  entry_id, stage_label, title, entry_date, parent_id,
                  intuition, falsification_audit, invariant_locked,
                  governance_status, visibility, commit_refs, rfc_questions,
                  validated_by, validated_at, validation_seal_sha256,
                  created_by, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'PENDING_HUMAN_VALIDATION', ?, ?, ?, NULL, NULL, NULL, ?, ?)
                """,
                (
                    payload.entry_id,
                    payload.stage_label,
                    payload.title,
                    payload.entry_date,
                    payload.parent_id,
                    payload.intuition,
                    payload.falsification_audit,
                    payload.invariant_locked,
                    payload.visibility,
                    json.dumps(commit_refs_list, ensure_ascii=False),
                    json.dumps(payload.rfc_questions, ensure_ascii=False),
                    user["identifier"],
                    now,
                ),
            )
            _log_audit(conn, user["identifier"], "ENTRY_CREATED", payload.entry_id, {"visibility": payload.visibility})
            conn.commit()
            row = conn.execute("SELECT * FROM log_entries WHERE entry_id = ?", (payload.entry_id,)).fetchone()
            return {"entry": _serialize_entry(row, user["role"], [])}
        finally:
            conn.close()

    @app.post("/api/entries/{entry_id}/validate")
    def validate_entry(
        entry_id: str,
        payload: ValidateEntryRequest,
        user: Dict[str, Any] = Depends(require_roles("L0")),
    ) -> Dict[str, Any]:
        conn = get_connection()
        try:
            row = conn.execute("SELECT * FROM log_entries WHERE entry_id = ?", (entry_id,)).fetchone()
            if not row:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Entry not found")

            validated_at = utc_now_iso()
            validator_sig = f"{user['display_name']} ({user['identifier']})"
            new_visibility = payload.promote_visibility or row["visibility"]
            commit_refs = json.loads(row["commit_refs"])
            seal = compute_entry_seal(
                entry_id=row["entry_id"],
                title=row["title"],
                intuition=row["intuition"],
                falsification_audit=row["falsification_audit"],
                invariant_locked=row["invariant_locked"],
                commit_refs=commit_refs,
                validated_by=validator_sig,
                validated_at=validated_at,
            )

            conn.execute(
                """
                UPDATE log_entries
                SET governance_status = 'VALIDATED_BY_ISSAM',
                    visibility = ?,
                    validated_by = ?,
                    validated_at = ?,
                    validation_seal_sha256 = ?
                WHERE entry_id = ?
                """,
                (new_visibility, validator_sig, validated_at, seal, entry_id),
            )
            _log_audit(
                conn,
                user["identifier"],
                "ENTRY_VALIDATED_AND_LOCKED",
                entry_id,
                {
                    "visibility": new_visibility,
                    "seal_sha256": seal,
                    "validator_note": payload.validator_note or "",
                },
            )
            conn.commit()
            updated = conn.execute("SELECT * FROM log_entries WHERE entry_id = ?", (entry_id,)).fetchone()
            ann_rows = conn.execute(
                "SELECT * FROM peer_annotations WHERE entry_id = ? ORDER BY created_at ASC, id ASC",
                (entry_id,),
            ).fetchall()
            anns = [dict(a) for a in ann_rows]
            return {"entry": _serialize_entry(updated, user["role"], anns)}
        finally:
            conn.close()

    @app.post("/api/entries/{entry_id}/annotations", status_code=status.HTTP_201_CREATED)
    def add_annotation(
        entry_id: str,
        payload: CreateAnnotationRequest,
        user: Dict[str, Any] = Depends(require_roles("L0", "L1")),
    ) -> Dict[str, Any]:
        conn = get_connection()
        try:
            row = conn.execute("SELECT * FROM log_entries WHERE entry_id = ?", (entry_id,)).fetchone()
            if not row or not _can_view_entry(user["role"], row["governance_status"], row["visibility"]):
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Entry not found or inaccessible")

            now = utc_now_iso()
            cur = conn.execute(
                """
                INSERT INTO peer_annotations (
                  entry_id, author_identifier, author_name, author_role, category, body, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (entry_id, user["identifier"], user["display_name"], user["role"], payload.category, payload.body.strip(), now),
            )
            _log_audit(conn, user["identifier"], "PEER_ANNOTATION_ADDED", entry_id, {"category": payload.category})
            conn.commit()
            return {
                "annotation": {
                    "id": cur.lastrowid,
                    "entry_id": entry_id,
                    "author_identifier": user["identifier"],
                    "author_name": user["display_name"],
                    "author_role": user["role"],
                    "category": payload.category,
                    "body": payload.body.strip(),
                    "created_at": now,
                }
            }
        finally:
            conn.close()

    @app.get("/api/tokens")
    def list_tokens(user: Dict[str, Any] = Depends(require_roles("L0"))) -> Dict[str, Any]:
        conn = get_connection()
        try:
            rows = conn.execute(
                """
                SELECT t.id, t.token_prefix, t.label, t.revoked_at, t.created_by, t.created_at,
                       u.identifier, u.display_name, u.role, u.affiliation
                FROM access_tokens t
                JOIN users u ON u.id = t.user_id
                ORDER BY t.id DESC
                """
            ).fetchall()
            return {"tokens": [dict(r) for r in rows]}
        finally:
            conn.close()

    @app.post("/api/tokens", status_code=status.HTTP_201_CREATED)
    def issue_token(
        payload: IssueTokenRequest,
        user: Dict[str, Any] = Depends(require_roles("L0")),
    ) -> Dict[str, Any]:
        identifier = payload.identifier.strip().lower()
        conn = get_connection()
        try:
            now = utc_now_iso()
            existing_user = conn.execute(
                "SELECT id, role FROM users WHERE lower(identifier) = ?", (identifier,)
            ).fetchone()
            if existing_user:
                if existing_user["role"] == "L0":
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Use CLI bootstrap to manage L0 architect keys",
                    )
                user_id = existing_user["id"]
                conn.execute(
                    "UPDATE users SET display_name = ?, role = ?, affiliation = ?, is_active = 1 WHERE id = ?",
                    (payload.display_name.strip(), payload.role, payload.affiliation.strip(), user_id),
                )
            else:
                cur_u = conn.execute(
                    "INSERT INTO users (identifier, display_name, role, affiliation, created_at) VALUES (?, ?, ?, ?, ?)",
                    (identifier, payload.display_name.strip(), payload.role, payload.affiliation.strip(), now),
                )
                user_id = cur_u.lastrowid

            raw_token, prefix, salt, digest = generate_access_token(payload.role)
            cur_t = conn.execute(
                """
                INSERT INTO access_tokens (user_id, token_prefix, salt, token_hash, label, created_by, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, prefix, salt, digest, payload.label.strip(), user["identifier"], now),
            )
            _log_audit(conn, user["identifier"], "TOKEN_ISSUED", str(cur_t.lastrowid), {"for": identifier, "role": payload.role})
            conn.commit()
            return {
                "token_id": cur_t.lastrowid,
                "identifier": identifier,
                "display_name": payload.display_name.strip(),
                "role": payload.role,
                "token_prefix": prefix,
                "access_token": raw_token,
                "notice": "Displayed once. Store securely; only its salted PBKDF2 hash is retained.",
            }
        finally:
            conn.close()

    @app.delete("/api/tokens/{token_id}")
    def revoke_token(
        token_id: int,
        user: Dict[str, Any] = Depends(require_roles("L0")),
    ) -> Dict[str, Any]:
        conn = get_connection()
        try:
            row = conn.execute(
                """
                SELECT t.id, u.identifier, u.role
                FROM access_tokens t JOIN users u ON u.id = t.user_id
                WHERE t.id = ?
                """,
                (token_id,),
            ).fetchone()
            if not row:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Token not found")
            if row["role"] == "L0":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Cannot revoke L0 architect keys via web console; use CLI",
                )
            now = utc_now_iso()
            conn.execute("UPDATE access_tokens SET revoked_at = ? WHERE id = ?", (now, token_id))
            conn.execute("UPDATE sessions SET revoked_at = ? WHERE token_id = ? AND revoked_at IS NULL", (now, token_id))
            _log_audit(conn, user["identifier"], "TOKEN_REVOKED", str(token_id), {"for": row["identifier"]})
            conn.commit()
            return {"status": "revoked", "token_id": token_id}
        finally:
            conn.close()

    if mount_static and SITE_ROOT.exists():
        app.mount("/", StaticFiles(directory=str(SITE_ROOT), html=True), name="meridiens-static")

    return app


app = create_app(mount_static=True)
