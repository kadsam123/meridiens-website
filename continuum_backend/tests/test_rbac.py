"""Automated verification suite for MERIDIENS // CONTINUUM 4-tier RBAC & Hold-Point Sign-Off.

Uses Python stdlib unittest so it runs with zero extra test dependencies:
  python -m unittest continuum_backend/tests/test_rbac.py -v
"""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from continuum_backend.app import create_app
from continuum_backend.db import get_connection, init_db
from continuum_backend.security import generate_access_token, utc_now_iso


class ContinuumRBACTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_file = Path(self._tmp.name) / "continuum_test.db"
        os.environ["CONTINUUM_DB_PATH"] = str(self.db_file)
        os.environ["CONTINUUM_SESSION_SECRET"] = "test-ephemeral-secret-for-unit-suite-only-32bytes"

        init_db(self.db_file)
        conn = get_connection(self.db_file)
        now = utc_now_iso()

        users = [
            ("issam@meridiens.co", "Issam Kadri", "L0", "Meridiens"),
            ("fouaz@meridiens.co", "Fouaz Ayachi", "L1", "Collaborator"),
            ("partner@meridiens.co", "Mozilla Jury", "L2", "Institutional"),
            ("reader@meridiens.co", "Curated Reader", "L3", "Curated"),
        ]
        self.raw_keys = {}
        for ident, name, role, aff in users:
            cur = conn.execute(
                "INSERT INTO users (identifier, display_name, role, affiliation, created_at) VALUES (?, ?, ?, ?, ?)",
                (ident, name, role, aff, now),
            )
            raw, prefix, salt, digest = generate_access_token(role)
            conn.execute(
                "INSERT INTO access_tokens (user_id, token_prefix, salt, token_hash, label, created_by, created_at) "
                "VALUES (?, ?, ?, ?, 'test', 'unittest', ?)",
                (cur.lastrowid, prefix, salt, digest, now),
            )
            self.raw_keys[role] = (ident, raw)
        conn.commit()
        conn.close()

        self.app = create_app(mount_static=True)
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self.client.close()
        os.environ.pop("CONTINUUM_DB_PATH", None)
        os.environ.pop("CONTINUUM_SESSION_SECRET", None)
        self._tmp.cleanup()

    def login_as(self, role: str) -> str:
        ident, key = self.raw_keys[role]
        res = self.client.post("/api/auth/login", json={"identifier": ident, "access_token": key})
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()["session_token"]

    def test_unauthenticated_blocked_and_static_pages_serve(self) -> None:
        self.assertEqual(self.client.get("/api/entries").status_code, 401)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)
        self.assertEqual(self.client.get("/api/tokens").status_code, 401)

        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertTrue(health.json()["otc_logbook_synced"])

        for page in ["/research.html", "/continuum.html", "/index.html", "/products.html", "/about.html", "/contact.html"]:
            resp = self.client.get(page)
            self.assertEqual(resp.status_code, 200, f"Failed to serve {page}")

    def test_role_visibility_isolation(self) -> None:
        # L0 sees all 4 seeded entries including PENDING_HUMAN_VALIDATION + 5 RFCs
        t0 = self.login_as("L0")
        r0 = self.client.get("/api/entries", headers={"Authorization": f"Bearer {t0}"}).json()
        ids0 = [e["entry_id"] for e in r0["entries"]]
        self.assertEqual(
            ids0,
            [
                "LOG-2026-V0-FIELD",
                "LOG-2026-V1-PLAUSIBILITY",
                "LOG-2026-V2-SPLITBRAIN",
                "LOG-2026-12-08-V111",
            ],
        )
        v111 = next(e for e in r0["entries"] if e["entry_id"] == "LOG-2026-12-08-V111")
        self.assertEqual(v111["governance_status"], "PENDING_HUMAN_VALIDATION")
        self.assertEqual(len(v111["rfc_questions"]), 5)

        # L1 sees L1_COLLAB + L2_PARTNER + L3_CURATED including RFC questions
        t1 = self.login_as("L1")
        r1 = self.client.get("/api/entries", headers={"Authorization": f"Bearer {t1}"}).json()
        ids1 = [e["entry_id"] for e in r1["entries"]]
        self.assertIn("LOG-2026-12-08-V111", ids1)
        self.assertEqual(len(ids1), 4)

        # L2 sees ONLY validated L2_PARTNER + L3_CURATED (hides PENDING V111 draft & hides RFCs)
        t2 = self.login_as("L2")
        r2 = self.client.get("/api/entries", headers={"Authorization": f"Bearer {t2}"}).json()
        ids2 = [e["entry_id"] for e in r2["entries"]]
        self.assertEqual(
            ids2,
            ["LOG-2026-V0-FIELD", "LOG-2026-V1-PLAUSIBILITY", "LOG-2026-V2-SPLITBRAIN"],
        )
        for e in r2["entries"]:
            self.assertEqual(e["governance_status"], "VALIDATED_BY_ISSAM")
            self.assertEqual(e["rfc_questions"], [])
            self.assertEqual(e["peer_annotations"], [])

        # L3 sees ONLY validated L3_CURATED (V0 + V1)
        t3 = self.login_as("L3")
        r3 = self.client.get("/api/entries", headers={"Authorization": f"Bearer {t3}"}).json()
        ids3 = [e["entry_id"] for e in r3["entries"]]
        self.assertEqual(ids3, ["LOG-2026-V0-FIELD", "LOG-2026-V1-PLAUSIBILITY"])

    def test_l1_annotation_and_l0_validate_lock_workflow(self) -> None:
        t0 = self.login_as("L0")
        t1 = self.login_as("L1")
        t2 = self.login_as("L2")

        # L1 can submit PEER_ANNOTATION
        ann_res = self.client.post(
            "/api/entries/LOG-2026-12-08-V111/annotations",
            headers={"Authorization": f"Bearer {t1}"},
            json={"category": "RFC_RESPONSE", "body": "RFC-01: Recommend pinning OTVB against OTC schema hashes."},
        )
        self.assertEqual(ann_res.status_code, 201)
        self.assertEqual(ann_res.json()["annotation"]["author_role"], "L1")

        # L1 cannot validate/lock; L2 cannot annotate
        self.assertEqual(
            self.client.post(
                "/api/entries/LOG-2026-12-08-V111/validate",
                headers={"Authorization": f"Bearer {t1}"},
                json={},
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                "/api/entries/LOG-2026-12-08-V111/annotations",
                headers={"Authorization": f"Bearer {t2}"},
                json={"category": "AUDIT_NOTE", "body": "Partner should not annotate"},
            ).status_code,
            403,
        )

        # L0 executes [ VALIDATE & LOCK ENTRY ] and promotes to L2_PARTNER
        val_res = self.client.post(
            "/api/entries/LOG-2026-12-08-V111/validate",
            headers={"Authorization": f"Bearer {t0}"},
            json={"promote_visibility": "L2_PARTNER", "validator_note": "Cross-audit verified"},
        )
        self.assertEqual(val_res.status_code, 200)
        sealed = val_res.json()["entry"]
        self.assertEqual(sealed["governance_status"], "VALIDATED_BY_ISSAM")
        self.assertEqual(sealed["visibility"], "L2_PARTNER")
        self.assertTrue(sealed["validated_by"].startswith("Issam Kadri"))
        self.assertEqual(len(sealed["validation_seal_sha256"]), 64)

        # L2 now sees LOG-2026-12-08-V111 (still without internal peer annotations or RFCs)
        r2_after = self.client.get("/api/entries", headers={"Authorization": f"Bearer {t2}"}).json()
        ids2_after = [e["entry_id"] for e in r2_after["entries"]]
        self.assertIn("LOG-2026-12-08-V111", ids2_after)
        v111_l2 = next(e for e in r2_after["entries"] if e["entry_id"] == "LOG-2026-12-08-V111")
        self.assertEqual(v111_l2["peer_annotations"], [])
        self.assertEqual(v111_l2["rfc_questions"], [])

    def test_l0_create_entry_and_token_issuance_revocation(self) -> None:
        t0 = self.login_as("L0")

        # L0 appends a new L0_ONLY draft
        new_res = self.client.post(
            "/api/entries",
            headers={"Authorization": f"Bearer {t0}"},
            json={
                "entry_id": "LOG-2026-12-09-DRAFT",
                "stage_label": "V3.1",
                "title": "Internal OTVB Calibration Draft",
                "entry_date": "2026-12-09",
                "parent_id": "LOG-2026-12-08-V111",
                "intuition": "Draft intuition for internal architect discussion.",
                "falsification_audit": "Pending empirical run against v1.1.1 schemas.",
                "invariant_locked": "Draft invariant awaiting hold-point validation.",
                "visibility": "L0_ONLY",
                "commit_refs": [],
                "rfc_questions": [],
            },
        )
        self.assertEqual(new_res.status_code, 201)

        # L1 must NOT see L0_ONLY draft
        t1 = self.login_as("L1")
        r1 = self.client.get("/api/entries", headers={"Authorization": f"Bearer {t1}"}).json()
        self.assertTrue(all(e["entry_id"] != "LOG-2026-12-09-DRAFT" for e in r1["entries"]))

        # L0 issues a new L3 token, user logs in, then L0 revokes it -> immediate 401
        iss = self.client.post(
            "/api/tokens",
            headers={"Authorization": f"Bearer {t0}"},
            json={
                "identifier": "guest@example.org",
                "display_name": "Guest Reader",
                "role": "L3",
                "affiliation": "External",
                "label": "Temp invite",
            },
        )
        self.assertEqual(iss.status_code, 201)
        tok_id = iss.json()["token_id"]
        raw_guest_key = iss.json()["access_token"]

        guest_login = self.client.post(
            "/api/auth/login",
            json={"identifier": "guest@example.org", "access_token": raw_guest_key},
        )
        self.assertEqual(guest_login.status_code, 200)
        guest_bearer = guest_login.json()["session_token"]
        self.assertEqual(
            self.client.get("/api/entries", headers={"Authorization": f"Bearer {guest_bearer}"}).status_code,
            200,
        )

        # Revoke token -> session immediately invalidated
        rev = self.client.delete(f"/api/tokens/{tok_id}", headers={"Authorization": f"Bearer {t0}"})
        self.assertEqual(rev.status_code, 200)
        self.assertEqual(
            self.client.get("/api/entries", headers={"Authorization": f"Bearer {guest_bearer}"}).status_code,
            401,
        )


if __name__ == "__main__":
    unittest.main()
