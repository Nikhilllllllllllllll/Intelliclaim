"""
IntelliClaim - Authentication, Password Hashing, Revocation & RBAC
===================================================================
Zero-dependency offline cryptographic auth using Python stdlib `hashlib.scrypt`,
RFC 7519 HMAC-SHA256 JWT (`jti` revocation denylist in SQLite), per-email/IP
brute-force lockout, and fail-closed production secret enforcement.
"""

import os
import uuid
import json
import hmac
import time
import base64
import hashlib
import ipaddress
import threading
from collections import defaultdict
from typing import Dict, Any, Optional, List
from fastapi import Depends, HTTPException, Request, UploadFile, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from backend.app.services.hcx.claim_db import claim_db

MAX_UPLOAD_BYTES = 20 * 1024 * 1024  # 20 MB hard cap per uploaded file
_DEFAULT_DEV_SECRET = "intelliclaim-dev-secret-change-in-prod"
SESSION_COOKIE_NAME = "intelliclaim_session"
TOKEN_TTL_SECONDS = 8 * 3600  # 8 hours

LOGIN_MAX_ATTEMPTS = 5
LOGIN_IP_MAX_ATTEMPTS = 15
LOGIN_WINDOW_SECONDS = 300  # 5 minutes

IDENTITY_MAX_FAILURES = 10
IDENTITY_WINDOW_SECONDS = 300  # 5 minutes

_login_failures_lock = threading.RLock()
_login_failures: Dict[str, List[float]] = defaultdict(list)

_identity_failures_lock = threading.RLock()
_identity_failures: Dict[str, List[float]] = defaultdict(list)

_DUMMY_SCRYPT_HASH = "0" * 32 + "$" + "0" * 64
_bearer_scheme = HTTPBearer(auto_error=False)


def is_production_env() -> bool:
    """Returns True when running with APP_ENV=production or ENVIRONMENT=production."""
    env = os.getenv("APP_ENV", os.getenv("ENVIRONMENT", "development")).strip().lower()
    return env in ("prod", "production")


def get_auth_secret_key() -> str:
    """
    Returns JWT signing key dynamically from environment.
    Fails closed in production if left unset, weak (<32 chars), or matching the dev fallback.
    """
    secret = os.getenv("AUTH_SECRET_KEY", "").strip()
    if is_production_env():
        if not secret or secret == _DEFAULT_DEV_SECRET or len(secret) < 32:
            raise RuntimeError(
                "CRITICAL SECURITY CONFIG ERROR: AUTH_SECRET_KEY must be set to a strong "
                "(>=32 chars) unique secret when APP_ENV=production."
            )
    return secret or _DEFAULT_DEV_SECRET


def is_secure_cookie_enabled() -> bool:
    """Enables HttpOnly+Secure cookie attribute automatically in production or when SECURE_COOKIES=true."""
    val = os.getenv("SECURE_COOKIES", "").strip().lower()
    if val in ("true", "1", "yes"):
        return True
    if val in ("false", "0", "no"):
        return False
    return is_production_env()


def get_cookie_samesite() -> str:
    """Uses Strict SameSite in production unless explicitly overridden, Lax in local dev."""
    val = os.getenv("COOKIE_SAMESITE", "strict" if is_production_env() else "lax").strip().lower()
    return val if val in ("lax", "strict", "none") else "lax"


def is_trusted_proxy_ip(host: str) -> bool:
    """Only trust X-Forwarded-For from explicit TRUST_PROXY_HEADERS=true or private/loopback proxy peers."""
    if os.getenv("TRUST_PROXY_HEADERS", "").strip().lower() == "true":
        return True
    if not host or host in ("testclient", "localhost"):
        return False
    try:
        ip_obj = ipaddress.ip_address(host)
        return ip_obj.is_loopback or ip_obj.is_private
    except ValueError:
        return False


def get_client_ip(request: Request) -> str:
    """Extracts client IP consistently, trusting X-Forwarded-For only from trusted reverse proxies."""
    peer_host = request.client.host if request.client else "unknown"
    if is_trusted_proxy_ip(peer_host):
        forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
        if forwarded:
            return forwarded
    return peer_host


async def read_upload_bounded(file: UploadFile, max_bytes: int = MAX_UPLOAD_BYTES) -> bytes:
    """Streams an UploadFile in 64 KB chunks and rejects oversized payloads with HTTP 413."""
    chunks = []
    total = 0
    while True:
        chunk = await file.read(65536)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=getattr(status, "HTTP_413_CONTENT_TOO_LARGE", 413),
                detail=f"Uploaded file exceeds maximum allowed size ({max_bytes // (1024 * 1024)} MB).",
            )
        chunks.append(chunk)
    return b"".join(chunks)


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def hash_password(password: str, salt: Optional[bytes] = None) -> str:
    """Hashes a plaintext password with a 16-byte salt using scrypt."""
    use_salt = salt if salt is not None else os.urandom(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=use_salt, n=2**14, r=8, p=1, dklen=32)
    return f"{use_salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Constant-time password verification against scrypt salt$digest."""
    try:
        salt_hex, expected_hex = stored_hash.split("$", 1)
        salt = bytes.fromhex(salt_hex)
        computed = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32)
        return hmac.compare_digest(computed.hex(), expected_hex)
    except Exception:
        return False


# All portal users are stored in SQLite `users` table with unique random-salted scrypt hashes.
# Zero plaintext credentials are stored in source code.


def _prune_failure_store(store: Dict[str, List[float]], cutoff: float) -> None:
    """Removes expired timestamps and empty keys so in-memory rate-limit maps remain bounded."""
    stale_keys = []
    for k, timestamps in store.items():
        fresh = [ts for ts in timestamps if ts > cutoff]
        if fresh:
            store[k] = fresh
        else:
            stale_keys.append(k)
    for k in stale_keys:
        store.pop(k, None)


def clear_login_failures(email: Optional[str] = None, client_ip: Optional[str] = None) -> None:
    """Clears failed login attempts (called after successful auth or in test setup)."""
    with _login_failures_lock:
        if email is None and client_ip is None:
            _login_failures.clear()
            return
        norm_email = email.strip().lower() if email else None
        if norm_email and client_ip:
            _login_failures.pop(f"pair:{norm_email}|{client_ip}", None)
            _login_failures.pop(f"ip:{client_ip}", None)
        elif norm_email:
            prefix = f"pair:{norm_email}|"
            for k in [key for key in _login_failures if key.startswith(prefix)]:
                _login_failures.pop(k, None)
        elif client_ip:
            _login_failures.pop(f"ip:{client_ip}", None)
            suffix = f"|{client_ip}"
            for k in [key for key in _login_failures if key.startswith("pair:") and key.endswith(suffix)]:
                _login_failures.pop(k, None)


def check_login_rate_limit(email: str, client_ip: str) -> None:
    """
    Enforces brute-force lockout keyed on (email, client_ip) plus a per-IP sliding cap
    so foreign-IP attackers cannot lock out legitimate users elsewhere.
    """
    now = time.time()
    cutoff = now - LOGIN_WINDOW_SECONDS
    norm_email = email.strip().lower()
    pair_key = f"pair:{norm_email}|{client_ip}"
    ip_key = f"ip:{client_ip}"
    with _login_failures_lock:
        if len(_login_failures) > 500:
            _prune_failure_store(_login_failures, cutoff)
        pair_recent = [ts for ts in _login_failures.get(pair_key, []) if ts > cutoff]
        if pair_recent:
            _login_failures[pair_key] = pair_recent
        else:
            _login_failures.pop(pair_key, None)
        ip_recent = [ts for ts in _login_failures.get(ip_key, []) if ts > cutoff]
        if ip_recent:
            _login_failures[ip_key] = ip_recent
        else:
            _login_failures.pop(ip_key, None)
        if len(pair_recent) >= LOGIN_MAX_ATTEMPTS or len(ip_recent) >= LOGIN_IP_MAX_ATTEMPTS:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many failed login attempts. Account temporarily locked for 5 minutes.",
                headers={"Retry-After": str(LOGIN_WINDOW_SECONDS)},
            )


def record_login_failure(email: str, client_ip: str) -> None:
    """Records a failed authentication attempt for (email, client_ip) and client IP."""
    now = time.time()
    cutoff = now - LOGIN_WINDOW_SECONDS
    norm_email = email.strip().lower()
    pair_key = f"pair:{norm_email}|{client_ip}"
    ip_key = f"ip:{client_ip}"
    with _login_failures_lock:
        if len(_login_failures) > 500:
            _prune_failure_store(_login_failures, cutoff)
        for key in (pair_key, ip_key):
            recent = [ts for ts in _login_failures.get(key, []) if ts > cutoff]
            recent.append(now)
            _login_failures[key] = recent


def check_identity_rate_limit(actor_key: str) -> None:
    """Throttles repeated patient identity mismatches per hospital account to prevent policy-name enumeration."""
    now = time.time()
    cutoff = now - IDENTITY_WINDOW_SECONDS
    key = f"id:{actor_key}"
    with _identity_failures_lock:
        if len(_identity_failures) > 500:
            _prune_failure_store(_identity_failures, cutoff)
        recent = [ts for ts in _identity_failures.get(key, []) if ts > cutoff]
        if recent:
            _identity_failures[key] = recent
        else:
            _identity_failures.pop(key, None)
        if len(recent) >= IDENTITY_MAX_FAILURES:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many unverified claim submissions. Please wait 5 minutes before retrying.",
                headers={"Retry-After": str(IDENTITY_WINDOW_SECONDS)},
            )


def record_identity_failure(actor_key: str) -> None:
    now = time.time()
    cutoff = now - IDENTITY_WINDOW_SECONDS
    key = f"id:{actor_key}"
    with _identity_failures_lock:
        if len(_identity_failures) > 500:
            _prune_failure_store(_identity_failures, cutoff)
        recent = [ts for ts in _identity_failures.get(key, []) if ts > cutoff]
        recent.append(now)
        _identity_failures[key] = recent


def clear_identity_failures(actor_key: Optional[str] = None) -> None:
    with _identity_failures_lock:
        if actor_key is None:
            _identity_failures.clear()
        else:
            _identity_failures.pop(f"id:{actor_key}", None)


def build_unified_user_profile(record: Dict[str, Any]) -> Dict[str, Any]:
    """Builds consistent user response containing canonical keys and JWT compatibility aliases."""
    title = record.get("persona_title", "") or ""
    return {
        "user_id": record["user_id"],
        "uid": record["user_id"],
        "email": record["email"],
        "sub": record["email"],
        "role": record["role"],
        "persona_name": record["persona_name"],
        "name": record["persona_name"],
        "persona_title": title,
        "title": title,
        "designation": title,
        "rohini_code": record.get("rohini_code"),
    }


def authenticate_user(email: str, password: str) -> Optional[Dict[str, Any]]:
    """Verifies email + password against SQLite `users` store and returns unified profile."""
    if not email or not password:
        return None
    record = claim_db.get_user_by_email(email.strip().lower())
    if not record or not record.get("is_active", True):
        # Run a dummy password hash check to equalize response timing and reduce email enumeration
        verify_password(password, _DUMMY_SCRYPT_HASH)
        return None
    if not verify_password(password, record["password_hash"]):
        return None
    profile = build_unified_user_profile(record)
    profile["token_version"] = int(record.get("token_version") or 1)
    return profile


def create_access_token(user: Dict[str, Any], ttl_seconds: int = TOKEN_TTL_SECONDS) -> str:
    """Signs an HS256 JWT access token with unique jti and live token_version for instant revocation."""
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "jti": uuid.uuid4().hex,
        "sub": user["email"],
        "uid": user["user_id"],
        "role": user["role"],
        "name": user["persona_name"],
        "title": user.get("persona_title", ""),
        "rohini_code": user.get("rohini_code"),
        "tv": int(user.get("token_version") or 1),
        "iat": now,
        "exp": now + ttl_seconds,
    }
    signing_input = f"{_b64url_encode(json.dumps(header, separators=(',', ':')).encode())}.{_b64url_encode(json.dumps(payload, separators=(',', ':')).encode())}"
    secret = get_auth_secret_key()
    sig = hmac.new(secret.encode("utf-8"), signing_input.encode("ascii"), hashlib.sha256).digest()
    return f"{signing_input}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> Dict[str, Any]:
    """Verifies HS256 signature, forbids alg=none, checks expiry & revocation denylist, returns claims."""
    if not token or not isinstance(token, str):
        raise ValueError("Missing session token")
    parts = token.strip().split(".")
    if len(parts) != 3:
        raise ValueError("Malformed JWT format")
    hdr_b64, pay_b64, sig_b64 = parts
    try:
        header = json.loads(_b64url_decode(hdr_b64).decode("utf-8"))
        payload = json.loads(_b64url_decode(pay_b64).decode("utf-8"))
    except Exception as exc:
        raise ValueError(f"Invalid JWT encoding: {exc}")

    if not isinstance(header, dict) or header.get("alg") != "HS256":
        raise ValueError("Unsupported or insecure JWT algorithm")

    signing_input = f"{hdr_b64}.{pay_b64}".encode("ascii")
    secret = get_auth_secret_key()
    expected_sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    try:
        actual_sig = _b64url_decode(sig_b64)
    except Exception:
        raise ValueError("Invalid JWT signature encoding")

    if not hmac.compare_digest(expected_sig, actual_sig):
        raise ValueError("Invalid JWT signature")

    exp = payload.get("exp")
    if not isinstance(exp, (int, float)) or exp <= time.time():
        raise ValueError("Session token has expired")

    jti = payload.get("jti")
    if jti and claim_db.is_token_revoked(str(jti)):
        raise ValueError("Session token has been revoked")

    return payload


def revoke_access_token(token: Optional[str]) -> None:
    """Marks a verified token's jti as revoked in SQLite until expiry."""
    if not token:
        return
    try:
        claims = decode_access_token(token)
        jti = claims.get("jti")
        exp = int(claims.get("exp", time.time() + TOKEN_TTL_SECONDS))
        if jti:
            claim_db.revoke_token(str(jti), exp)
    except Exception:
        pass


def extract_token_from_request(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = None,
) -> Optional[str]:
    if credentials and credentials.credentials:
        return credentials.credentials
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header.split(" ", 1)[1].strip()
    cookie_tok = request.cookies.get(SESSION_COOKIE_NAME)
    if cookie_tok:
        return cookie_tok.strip()
    return None


async def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
) -> Dict[str, Any]:
    """FastAPI dependency requiring valid Bearer JWT or HttpOnly session cookie."""
    token = extract_token_from_request(request, credentials)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please log in via /api/v1/auth/login.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        claims = decode_access_token(token)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Verify live account state so suspended, deleted, password-reset, or role-changed users lose access immediately
    live_user = claim_db.get_user_by_id(str(claims.get("uid") or ""))
    if not live_user or not live_user.get("is_active", 0):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is deactivated or no longer exists.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token_tv = int(claims.get("tv") or 1)
    live_tv = int(live_user.get("token_version") or 1)
    if token_tv != live_tv:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session invalidated due to password reset or security change. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Return unified key parity matching both /auth/login and /auth/me consumers
    return {
        **claims,
        **build_unified_user_profile(live_user),
    }


def require_roles(*allowed_roles: str):
    """Strict Role-Based Access Control FastAPI dependency factory (no blanket role bypass)."""
    allowed = {str(r).strip().lower() for r in allowed_roles}

    async def _role_guard(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
        role = str(user.get("role", "")).lower()
        if role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{role}' is not authorized for this operation.",
            )
        return user

    return _role_guard
