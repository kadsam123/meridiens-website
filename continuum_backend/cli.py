"""CLI utility to bootstrap local RBAC roles & issue/revoke access tokens without hardcoded secrets.

Usage:
  python -m continuum_backend.cli bootstrap
  python -m continuum_backend.cli issue-token --identifier fouaz@partner.org --name "Fouaz Ayachi" --role L1 --label "RFC review"
  python -m continuum_backend.cli revoke-token --token-id 3
"""

from __future__ import annotations

import argparse
import os
import sys
from typing import List, Tuple

from .db import get_connection, init_db
from .security import generate_access_token, hash_access_token, utc_now_iso

DEFAULT_BOOTSTRAP_ACCOUNTS: List[Tuple[str, str, str, str, str]] = [
    ("issam@meridiens.co", "Issam Kadri", "L0", "Meridiens Systems Engineering", "CONTINUUM_BOOTSTRAP_L0_ISSAM"),
    ("abdelaali@meridiens.co", "Abdelaali Mahrouk", "L0", "Meridiens Research Lab", "CONTINUUM_BOOTSTRAP_L0_ABDELAALI"),
    ("fouaz@meridiens.co", "Fouaz Ayachi", "L1", "Invited Systems Collaborator", "CONTINUUM_BOOTSTRAP_L1_FOUAZ"),
    ("partner@meridiens.co", "Institutional Reviewer", "L2", "Mozilla / DEC / Pilot Jury", "CONTINUUM_BOOTSTRAP_L2_PARTNER"),
    ("reader@meridiens.co", "Curated Reader", "L3", "Meridiens Curated Circle", "CONTINUUM_BOOTSTRAP_L3_READER"),
]


def cmd_bootstrap(reset_tokens: bool = False) -> None:
    db_path = init_db()
    conn = get_connection(db_path)
    now = utc_now_iso()
    issued_lines: List[str] = []

    try:
        for identifier, display_name, role, affiliation, env_var in DEFAULT_BOOTSTRAP_ACCOUNTS:
            row = conn.execute("SELECT id FROM users WHERE lower(identifier) = ?", (identifier.lower(),)).fetchone()
            if row:
                user_id = row["id"]
            else:
                cur = conn.execute(
                    "INSERT INTO users (identifier, display_name, role, affiliation, created_at) VALUES (?, ?, ?, ?, ?)",
                    (identifier, display_name, role, affiliation, now),
                )
                user_id = cur.lastrowid

            active_tok = conn.execute(
                "SELECT id FROM access_tokens WHERE user_id = ? AND revoked_at IS NULL",
                (user_id,),
            ).fetchone()

            if active_tok and not reset_tokens:
                continue

            if active_tok and reset_tokens:
                conn.execute("UPDATE access_tokens SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL", (now, user_id))
                conn.execute("UPDATE sessions SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL", (now, user_id))

            env_override = os.environ.get(env_var)
            if env_override:
                raw_token = env_override.strip()
                prefix = raw_token[:12]
                salt = os.urandom(16).hex()
                digest = hash_access_token(raw_token, salt)
                source_note = f"from ${env_var}"
            else:
                raw_token, prefix, salt, digest = generate_access_token(role)
                source_note = "generated CSPRNG"

            conn.execute(
                """
                INSERT INTO access_tokens (user_id, token_prefix, salt, token_hash, label, created_by, created_at)
                VALUES (?, ?, ?, ?, ?, 'cli-bootstrap', ?)
                """,
                (user_id, prefix, salt, digest, f"bootstrap ({source_note})", now),
            )
            issued_lines.append(f"  [{role}] {identifier:<24} | {display_name:<22} | KEY: {raw_token}")

        conn.commit()
    finally:
        conn.close()

    print(f"Continuum SQLite initialized at: {db_path}")
    if issued_lines:
        print("\nOne-time access keys issued (stored ONLY as salted PBKDF2-HMAC-SHA256 hashes):")
        for line in issued_lines:
            print(line)
        print("\nSave these keys securely; they cannot be recovered from the database.")
    else:
        print("All default role accounts already have active tokens. Pass --reset-tokens to rotate.")


def cmd_issue_token(identifier: str, name: str, role: str, affiliation: str, label: str) -> None:
    db_path = init_db()
    conn = get_connection(db_path)
    now = utc_now_iso()
    ident = identifier.strip().lower()
    try:
        row = conn.execute("SELECT id FROM users WHERE lower(identifier) = ?", (ident,)).fetchone()
        if row:
            user_id = row["id"]
            conn.execute(
                "UPDATE users SET display_name = ?, role = ?, affiliation = ?, is_active = 1 WHERE id = ?",
                (name.strip(), role, affiliation.strip(), user_id),
            )
        else:
            cur = conn.execute(
                "INSERT INTO users (identifier, display_name, role, affiliation, created_at) VALUES (?, ?, ?, ?, ?)",
                (ident, name.strip(), role, affiliation.strip(), now),
            )
            user_id = cur.lastrowid

        raw_token, prefix, salt, digest = generate_access_token(role)
        cur_t = conn.execute(
            """
            INSERT INTO access_tokens (user_id, token_prefix, salt, token_hash, label, created_by, created_at)
            VALUES (?, ?, ?, ?, ?, 'cli', ?)
            """,
            (user_id, prefix, salt, digest, label.strip(), now),
        )
        conn.commit()
        print(f"Issued token #{cur_t.lastrowid} [{role}] for {ident}:")
        print(f"  KEY: {raw_token}")
    finally:
        conn.close()


def cmd_revoke_token(token_id: int) -> None:
    db_path = init_db()
    conn = get_connection(db_path)
    now = utc_now_iso()
    try:
        cur = conn.execute("UPDATE access_tokens SET revoked_at = ? WHERE id = ?", (now, token_id))
        conn.execute("UPDATE sessions SET revoked_at = ? WHERE token_id = ? AND revoked_at IS NULL", (now, token_id))
        conn.commit()
        if cur.rowcount == 0:
            print(f"No token found with id={token_id}", file=sys.stderr)
            sys.exit(1)
        print(f"Revoked token #{token_id} and invalidated active sessions.")
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="MERIDIENS // CONTINUUM RBAC CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_boot = sub.add_parser("bootstrap", help="Initialize DB and issue initial L0-L3 access keys")
    p_boot.add_argument("--reset-tokens", action="store_true", help="Revoke and rotate existing default tokens")

    p_issue = sub.add_parser("issue-token", help="Issue an access token for a user")
    p_issue.add_argument("--identifier", required=True)
    p_issue.add_argument("--name", required=True)
    p_issue.add_argument("--role", choices=["L0", "L1", "L2", "L3"], required=True)
    p_issue.add_argument("--affiliation", default="")
    p_issue.add_argument("--label", default="")

    p_rev = sub.add_parser("revoke-token", help="Revoke an access token by ID")
    p_rev.add_argument("--token-id", type=int, required=True)

    args = parser.parse_args()
    if args.command == "bootstrap":
        cmd_bootstrap(reset_tokens=args.reset_tokens)
    elif args.command == "issue-token":
        cmd_issue_token(args.identifier, args.name, args.role, args.affiliation, args.label)
    elif args.command == "revoke-token":
        cmd_revoke_token(args.token_id)


if __name__ == "__main__":
    main()
