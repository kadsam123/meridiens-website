"""SQLite schema, connection management, and idempotent historical continuum seed."""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional

from .security import compute_entry_seal, utc_now_iso

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "data" / "continuum.db"


def get_db_path() -> Path:
    env_path = os.environ.get("CONTINUUM_DB_PATH")
    return Path(env_path) if env_path else DEFAULT_DB_PATH


def get_connection(db_path: Optional[Path] = None) -> sqlite3.Connection:
    target = db_path or get_db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  identifier TEXT NOT NULL UNIQUE,
  display_name TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('L0','L1','L2','L3')),
  affiliation TEXT DEFAULT '',
  is_active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS access_tokens (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id),
  token_prefix TEXT NOT NULL,
  salt TEXT NOT NULL,
  token_hash TEXT NOT NULL,
  label TEXT DEFAULT '',
  revoked_at TEXT,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
  session_id TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id),
  token_id INTEGER NOT NULL REFERENCES access_tokens(id),
  expires_at TEXT NOT NULL,
  revoked_at TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS log_entries (
  entry_id TEXT PRIMARY KEY,
  stage_label TEXT NOT NULL,
  title TEXT NOT NULL,
  entry_date TEXT NOT NULL,
  parent_id TEXT,
  intuition TEXT NOT NULL,
  falsification_audit TEXT NOT NULL,
  invariant_locked TEXT NOT NULL,
  governance_status TEXT NOT NULL CHECK (governance_status IN ('PENDING_HUMAN_VALIDATION','VALIDATED_BY_ISSAM')),
  visibility TEXT NOT NULL CHECK (visibility IN ('L0_ONLY','L1_COLLAB','L2_PARTNER','L3_CURATED')),
  commit_refs TEXT NOT NULL DEFAULT '[]',
  rfc_questions TEXT NOT NULL DEFAULT '[]',
  validated_by TEXT,
  validated_at TEXT,
  validation_seal_sha256 TEXT,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS peer_annotations (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  entry_id TEXT NOT NULL REFERENCES log_entries(entry_id),
  author_identifier TEXT NOT NULL,
  author_name TEXT NOT NULL,
  author_role TEXT NOT NULL,
  category TEXT NOT NULL CHECK (category IN ('RFC_RESPONSE','AUDIT_NOTE','EDGE_CASE','DESIGN_NOTE')),
  body TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  actor TEXT NOT NULL,
  action TEXT NOT NULL,
  target_id TEXT NOT NULL,
  detail_json TEXT NOT NULL,
  created_at TEXT NOT NULL
);
"""


SEED_ENTRIES: List[Dict] = [
    {
        "entry_id": "LOG-2026-V0-FIELD",
        "stage_label": "V0",
        "title": "Corridor DZ -> SN Discovery & EPC Hold-Point Discipline",
        "entry_date": "2026-07-20",
        "parent_id": None,
        "intuition": (
            "Emerging cross-border trade corridors such as Algiers -> Dakar (dzair_teranga_app) fail primarily "
            "at documentary clearance gates—not market demand. Applying physical EPC mega-project hold-point "
            "discipline (explicit document states, version immutability, mandatory pre-departure sign-off) "
            "provides a concrete operational floor before introducing any automated reasoning."
        ),
        "falsification_audit": (
            "Field walkthroughs against live bilateral export dossiers revealed that informal messaging and "
            "unversioned spreadsheet checklists silently drop prerequisite certificates (origin, phytosanitary, "
            "customs release), causing multi-day port demurrage when a single dependency is missing."
        ),
        "invariant_locked": (
            "INV-V0-01: No shipment or regulatory dossier transitions to RELEASED while any mandatory prerequisite "
            "document remains in DRAFT or UNVERIFIED state; every state change requires an explicit hold-point record."
        ),
        "governance_status": "VALIDATED_BY_ISSAM",
        "visibility": "L3_CURATED",
        "commit_refs": [
            {"repo": "dzair_teranga_app", "ref": "v0-pilot", "note": "DZ -> SN document clearance prototype"}
        ],
        "rfc_questions": [],
        "validated_by": "Issam Kadri",
        "validated_at": "2026-07-25T16:00:00Z",
        "created_by": "issam@meridiens.co",
    },
    {
        "entry_id": "LOG-2026-V1-PLAUSIBILITY",
        "stage_label": "V1",
        "title": "Generative Plausibility Trap & Frontiers 2025 Theoretical Grounding",
        "entry_date": "2026-08-29",
        "parent_id": "LOG-2026-V0-FIELD",
        "intuition": (
            "Early multi-agent trade prototypes (atlas_corr, meridian-tariff-shield) demonstrated rapid parsing "
            "of HS classifications and Section 232/338 tariff conflicts, but exposed a structural failure mode: "
            "fluent LLM narratives mask missing statutory backing behind scalar confidence scores P(valid|x)."
        ),
        "falsification_audit": (
            "Cross-examination against Abdelaali Mahrouk's peer-reviewed Frontiers 2025 papers "
            "(doi:10.3389/frobt.2025.1656642; doi:10.3389/frai.2025.1677528) confirmed that post-hoc local "
            "interpretability cannot audit self-modulating cognitive architectures, and scalar confidence conflates "
            "absence of evidence with statutory contradiction."
        ),
        "invariant_locked": (
            "INV-V1-01: Plausibility is not admissibility. Every AI-assisted compliance output must be decoupled from "
            "binding determination and evaluated against explicit provenance, applicable rule versions, and conflict state."
        ),
        "governance_status": "VALIDATED_BY_ISSAM",
        "visibility": "L3_CURATED",
        "commit_refs": [
            {"repo": "atlascorr-ai", "ref": "v1-portal", "note": "Trade corridor & MCP agent connector"},
            {"repo": "meridian-tariff-shield", "ref": "064dc90", "note": "Section 232/338 tariff shield"},
            {"repo": "Frontiers", "ref": "10.3389/frobt.2025.1656642", "note": "Symbolic fault anticipation (2025)"},
            {"repo": "Frontiers", "ref": "10.3389/frai.2025.1677528", "note": "Limits of local interpretability (2025)"},
        ],
        "rfc_questions": [],
        "validated_by": "Issam Kadri",
        "validated_at": "2026-09-05T18:00:00Z",
        "created_by": "issam@meridiens.co",
    },
    {
        "entry_id": "LOG-2026-V2-SPLITBRAIN",
        "stage_label": "V2",
        "title": "Six-Stage Deterministic Separation, 4-State Epistemic Algebra & 351-Cell Dissociation Harness",
        "entry_date": "2026-09-22",
        "parent_id": "LOG-2026-V1-PLAUSIBILITY",
        "intuition": (
            "Separating ingestion, evidence qualification, rule applicability, contradiction detection, epistemic "
            "decision gating, and audit sealing into a deterministic six-stage architecture prevents generative "
            "framing shifts from corrupting binding regulatory verdicts."
        ),
        "falsification_audit": (
            "Executed the 351-cell cross-frame epistemic dissociation campaign (dual-reality-engine) testing "
            "identical claims across neutral, regulatory-conflict, and adversarial frames with independent judge "
            "logging and SHA-256 manifest verification. Ungated scalar baselines drifted across frames; deterministic "
            "four-state gating (ADMISSIBLE / CONTESTED / EPISTEMIC_SILENCE / OBSOLETE) suppressed unverified emission."
        ),
        "invariant_locked": (
            "INV-V2-01: Four-state regulatory decision algebra is enforced at the deterministic boundary. Unresolved "
            "statutory tension transitions deterministically to CONTESTED; absent evidence transitions to EPISTEMIC_SILENCE "
            "and triggers structured human specialist escalation rather than speculative synthesis."
        ),
        "governance_status": "VALIDATED_BY_ISSAM",
        "visibility": "L2_PARTNER",
        "commit_refs": [
            {"repo": "dual-reality-engine", "ref": "v2-pilot", "note": "351-cell cross-frame dissociation suite"},
            {"repo": "epistemic-engine", "ref": "v1.0.0", "note": "Zero-dependency epistemic validation core"},
        ],
        "rfc_questions": [],
        "validated_by": "Issam Kadri",
        "validated_at": "2026-10-15T14:30:00Z",
        "created_by": "issam@meridiens.co",
    },
    {
        "entry_id": "LOG-2026-12-08-V111",
        "stage_label": "V3 / v1.1.1",
        "title": "Abdelaali Cross-Audit, Surgical v1.0.0 -> v1.1.0 -> v1.1.1 Consolidation & Fouaz Architecture RFC",
        "entry_date": "2026-12-08",
        "parent_id": "LOG-2026-V2-SPLITBRAIN",
        "intuition": (
            "To stand up to Mozilla Fellowship, academic, and independent regulatory scrutiny, Open Trade Commons "
            "must operate as a clean, self-verifying public standard—completely decoupled from commercial platforms—"
            "with bit-exact schema/validator alignment, strict LF checksum provenance, and transparent adapter honesty."
        ),
        "falsification_audit": (
            "Joint cross-audit with Abdelaali Mahrouk caught schema-validator drift, CRLF checksum instability on "
            "Windows, and overstated adapter claims in v1.0.0 (80c0f40). Surgical consolidation through v1.1.0 "
            "(7e5901f) to v1.1.1 (f1f6f08) locked 29/29 passing contract & guardrail tests, 28/28 verified LF SHA-256 "
            "checksums, 50/50 verified documentation links, and COMPONENT_INVENTORY.md. Five architectural RFC questions "
            "remain open for collaborative review with Fouaz Ayachi prior to v1.2.0."
        ),
        "invariant_locked": (
            "INV-V3-01: Every OTC release must pass 100% JSON Schema 2020-12 contract tests, enforce .gitattributes "
            "eol=lf across all hashed text artifacts, refresh SHA256SUMS.txt deterministically, and preserve "
            "immutability of prior release tags (v1.0.0, v1.1.0, v1.1.1)."
        ),
        "governance_status": "PENDING_HUMAN_VALIDATION",
        "visibility": "L1_COLLAB",
        "commit_refs": [
            {"repo": "open-trade-commons", "ref": "v1.0.0 (80c0f40)", "note": "Baseline Technical Contracts v1.0"},
            {"repo": "open-trade-commons", "ref": "v1.1.0 (7e5901f)", "note": "Surgical schema-validator & guardrail consolidation"},
            {"repo": "open-trade-commons", "ref": "v1.1.1 (f1f6f08)", "note": "29/29 tests, 28/28 LF SHA-256, 50/50 links"},
        ],
        "rfc_questions": [
            "RFC-01: Should OTVB (Open Trade Verification Benchmark) live as a versioned sub-package inside open-trade-commons or as an independent benchmark repository pinning OTC schemas?",
            "RFC-02: What is the minimal canonical JSON-LD / cryptographic signature envelope needed for cross-border customs authorities to verify a Decision record offline?",
            "RFC-03: How should Justification Gap metrics weight missing primary evidence versus conflicting secondary interpretations under four-state logic?",
            "RFC-04: What adapter boundary contract best enforces zero hidden LLM leakage when third-party commercial engines (Meridian Flow, AtlasCorr) consume OTC?",
            "RFC-05: Should RBAC Continuum logbook sign-offs (VALIDATED_BY_ISSAM) emit detached SHA-256 provenance receipts mirrored directly into OTC releases?",
        ],
        "validated_by": None,
        "validated_at": None,
        "created_by": "issam@meridiens.co",
    },
]


def init_db(db_path: Optional[Path] = None) -> Path:
    """Initialize SQLite schema and idempotently seed the 4 historical continuum entries."""
    target = db_path or get_db_path()
    conn = get_connection(target)
    try:
        conn.executescript(SCHEMA_SQL)
        now = utc_now_iso()
        for entry in SEED_ENTRIES:
            existing = conn.execute(
                "SELECT entry_id FROM log_entries WHERE entry_id = ?",
                (entry["entry_id"],),
            ).fetchone()
            if existing:
                continue

            seal = None
            if entry["governance_status"] == "VALIDATED_BY_ISSAM" and entry["validated_by"]:
                seal = compute_entry_seal(
                    entry_id=entry["entry_id"],
                    title=entry["title"],
                    intuition=entry["intuition"],
                    falsification_audit=entry["falsification_audit"],
                    invariant_locked=entry["invariant_locked"],
                    commit_refs=entry["commit_refs"],
                    validated_by=entry["validated_by"],
                    validated_at=entry["validated_at"],
                )

            conn.execute(
                """
                INSERT INTO log_entries (
                  entry_id, stage_label, title, entry_date, parent_id,
                  intuition, falsification_audit, invariant_locked,
                  governance_status, visibility, commit_refs, rfc_questions,
                  validated_by, validated_at, validation_seal_sha256,
                  created_by, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry["entry_id"],
                    entry["stage_label"],
                    entry["title"],
                    entry["entry_date"],
                    entry["parent_id"],
                    entry["intuition"],
                    entry["falsification_audit"],
                    entry["invariant_locked"],
                    entry["governance_status"],
                    entry["visibility"],
                    json.dumps(entry["commit_refs"], ensure_ascii=False),
                    json.dumps(entry["rfc_questions"], ensure_ascii=False),
                    entry["validated_by"],
                    entry["validated_at"],
                    seal,
                    entry["created_by"],
                    now,
                ),
            )
        conn.commit()
    finally:
        conn.close()
    return target
