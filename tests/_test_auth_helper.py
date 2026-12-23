"""
Isolated Test Authentication Helper
===================================
Creates runtime-only ephemeral test accounts (`USR-PYTEST-*`) with random passwords
so test suites exercise real `/api/v1/auth/login`, `scrypt` verification, JWT signing,
lockouts, and RBAC without storing any live user passwords inside test code.
"""

import atexit
import secrets
from typing import Dict, Tuple
from fastapi.testclient import TestClient

from backend.app.core.security import clear_login_failures, hash_password
from backend.app.services.hcx.claim_db import claim_db

_TEST_USERS: Dict[str, Dict[str, str]] = {
    "officer": {
        "user_id": "USR-PYTEST-OFF",
        "email": "pytest.officer@test.local",
        "role": "officer",
        "persona_name": "Test Adjudicator",
        "persona_title": "Pytest Claims Adjudicator",
        "rohini_code": None,
        "password": secrets.token_urlsafe(18),
    },
    "siu": {
        "user_id": "USR-PYTEST-SIU",
        "email": "pytest.siu@test.local",
        "role": "siu",
        "persona_name": "Test SIU",
        "persona_title": "Pytest SIU Officer",
        "rohini_code": None,
        "password": secrets.token_urlsafe(18),
    },
    "hospital": {
        "user_id": "USR-PYTEST-HSP",
        "email": "pytest.hospital@test.local",
        "role": "hospital",
        "persona_name": "Test Apollo Desk",
        "persona_title": "Pytest Hospital Coordinator",
        "rohini_code": "8900012345678",
        "password": secrets.token_urlsafe(18),
    },
    "admin": {
        "user_id": "USR-PYTEST-ADM",
        "email": "pytest.admin@test.local",
        "role": "admin",
        "persona_name": "Test Admin",
        "persona_title": "Pytest Operations Admin",
        "rohini_code": None,
        "password": secrets.token_urlsafe(18),
    },
}


def ensure_test_users() -> None:
    """Registers runtime ephemeral test users in SQLite."""
    for cfg in _TEST_USERS.values():
        claim_db.upsert_user({
            "user_id": cfg["user_id"],
            "email": cfg["email"],
            "role": cfg["role"],
            "persona_name": cfg["persona_name"],
            "persona_title": cfg["persona_title"],
            "rohini_code": cfg["rohini_code"],
            "password_hash": hash_password(cfg["password"]),
            "is_active": 1,
        })


def get_test_credentials(role: str = "officer") -> Tuple[str, str]:
    ensure_test_users()
    cfg = _TEST_USERS[role]
    return cfg["email"], cfg["password"]


def login_test_headers(client: TestClient, role: str = "officer") -> Dict[str, str]:
    from backend.app.main import _rate_limit_store
    _rate_limit_store.clear()
    clear_login_failures()
    email, pw = get_test_credentials(role)
    res = client.post("/api/v1/auth/login", json={"email": email, "password": pw})
    assert res.status_code == 200, f"Test login failed for {email}: {res.text}"
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def cleanup_pytest_users() -> None:
    try:
        claim_db.delete_test_users()
    except Exception:
        pass


atexit.register(cleanup_pytest_users)
