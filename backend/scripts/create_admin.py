#!/usr/bin/env python3
"""Owner-controlled local CLI for provisioning Eventis's single Admin account.

Usage examples (from repository root):
  backend/venv/bin/python backend/scripts/create_admin.py
  backend/venv/bin/python backend/scripts/create_admin.py --promote
  backend/venv/bin/python backend/scripts/create_admin.py --reset-password
"""

from __future__ import annotations

import argparse
import getpass
import os
from pathlib import Path
import sys
from typing import Optional, Sequence

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy.orm import Session

from app.database.session import SessionLocal
from app.repositories import user_repository
from app.repositories.user_repository import SingleAdminViolationError
from app.services.auth_service import (
    DEFAULT_ADMIN_NAME,
    MAIN_ADMIN_EMAIL,
    AdminPromotionRequiredError,
    AdminProvisioningError,
    provision_single_admin,
)


def _read_env_file_value(env_path: Path, key: str) -> Optional[str]:
    """Read a single key from a local .env file without extra dependencies."""
    if not env_path.is_file():
        return None
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        if k.strip() != key:
            continue
        cleaned = v.strip()
        if (
            len(cleaned) >= 2
            and cleaned[0] == cleaned[-1]
            and cleaned[0] in ("'", '"')
        ):
            cleaned = cleaned[1:-1]
        return cleaned or None
    return None


def _resolve_password(
    explicit_password: Optional[str],
    *,
    require_input: bool,
) -> Optional[str]:
    """Resolve Admin password from CLI arg, env, local .env, or secure terminal prompt."""
    if explicit_password:
        return explicit_password

    env_password = os.getenv("EVENTIS_ADMIN_PASSWORD") or _read_env_file_value(
        BACKEND_DIR / ".env", "EVENTIS_ADMIN_PASSWORD"
    )
    if env_password:
        return env_password

    if not require_input:
        return None

    if not sys.stdin.isatty():
        raise AdminProvisioningError(
            "Admin password required: set EVENTIS_ADMIN_PASSWORD in backend/.env or pass --password."
        )

    first = getpass.getpass(f"Enter password for {MAIN_ADMIN_EMAIL}: ")
    confirm = getpass.getpass(f"Confirm password for {MAIN_ADMIN_EMAIL}: ")
    if first != confirm:
        raise AdminProvisioningError("Entered passwords do not match.")
    return first


def run_cli(
    argv: Optional[Sequence[str]] = None,
    *,
    db: Optional[Session] = None,
) -> int:
    """Execute the owner-controlled single-Admin provisioning workflow."""
    parser = argparse.ArgumentParser(
        description="Provision or promote the single Eventis Admin account (admin@gmail.com)."
    )
    parser.add_argument(
        "--name",
        default=DEFAULT_ADMIN_NAME,
        help="Display name if creating the Admin account for the first time.",
    )
    parser.add_argument(
        "--password",
        default=None,
        help="Admin password (only used when creating or when --reset-password is set).",
    )
    parser.add_argument(
        "--promote",
        action="store_true",
        help="Promote an existing User account for admin@gmail.com to Admin while preserving its password.",
    )
    parser.add_argument(
        "--reset-password",
        action="store_true",
        help="Explicitly update the Admin password.",
    )
    args = parser.parse_args(argv)

    owns_session = db is None
    session = db if db is not None else SessionLocal()
    try:
        existing_user = user_repository.get_user_by_email(session, MAIN_ADMIN_EMAIL)
        needs_password = existing_user is None or args.reset_password
        resolved_password = _resolve_password(
            args.password,
            require_input=needs_password,
        )
        result = provision_single_admin(
            session,
            email=MAIN_ADMIN_EMAIL,
            password=resolved_password,
            name=args.name,
            promote_existing=args.promote,
            reset_password=args.reset_password,
        )
        print(f"Admin account '{result.user.email}' status: {result.status} (role={result.user.role.value}).")
        return 0
    except (
        AdminPromotionRequiredError,
        AdminProvisioningError,
        SingleAdminViolationError,
    ) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    finally:
        if owns_session:
            session.close()


if __name__ == "__main__":
    raise SystemExit(run_cli())
