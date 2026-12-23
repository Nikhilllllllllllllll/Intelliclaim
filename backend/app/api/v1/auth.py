"""
IntelliClaim - Authentication & Session Router
=============================================
Handles real user login with brute-force throttling, JWT HttpOnly/Secure
session issuance, session inspection, and server-side token revocation logout.
"""

from typing import Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel

from backend.app.core.security import (
    SESSION_COOKIE_NAME,
    TOKEN_TTL_SECONDS,
    authenticate_user,
    build_unified_user_profile,
    check_login_rate_limit,
    clear_login_failures,
    create_access_token,
    decode_access_token,
    get_client_ip,
    get_cookie_samesite,
    get_current_user,
    is_secure_cookie_enabled,
    record_login_failure,
    revoke_access_token,
)
from backend.app.services.hcx.claim_db import claim_db

router = APIRouter()


class LoginRequest(BaseModel):
    email: str
    password: str


@router.post("/login")
async def login(payload: LoginRequest, request: Request, response: Response) -> Dict[str, Any]:
    """Authenticates user credentials with brute-force throttling and returns Bearer + HttpOnly session cookie."""
    if len(payload.password or "") > 128 or len(payload.email or "") > 254:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email or password exceeds maximum allowed length.",
        )
    client_ip = get_client_ip(request)
    norm_email = (payload.email or "").strip().lower()
    try:
        check_login_rate_limit(norm_email, client_ip)
    except HTTPException as exc:
        if exc.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
            claim_db.log_system_event(
                event_type="AUTH_LOGIN_LOCKED",
                actor_email=norm_email,
                ip_address=client_ip,
                details="Login throttled due to repeated failed attempts.",
            )
        raise

    user = authenticate_user(norm_email, payload.password)
    if not user:
        record_login_failure(norm_email, client_ip)
        claim_db.log_system_event(
            event_type="AUTH_LOGIN_FAILED",
            actor_email=norm_email,
            ip_address=client_ip,
            details="Invalid credentials or inactive account.",
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    clear_login_failures(norm_email, client_ip)
    token = create_access_token(user)
    public_user = {k: v for k, v in user.items() if k != "token_version"}
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=is_secure_cookie_enabled(),
        samesite=get_cookie_samesite(),
        max_age=TOKEN_TTL_SECONDS,
        path="/",
    )
    claim_db.log_system_event(
        event_type="AUTH_LOGIN_SUCCESS",
        actor_id=public_user["user_id"],
        actor_email=public_user["email"],
        actor_role=public_user["role"],
        target_id=public_user["user_id"],
        ip_address=client_ip,
        details="User signed in cleanly.",
    )
    return {
        "status": "success",
        "access_token": token,
        "token_type": "bearer",
        "expires_in": TOKEN_TTL_SECONDS,
        "user": public_user,
    }


@router.post("/logout")
async def logout(request: Request, response: Response) -> Dict[str, Any]:
    """Revokes any supplied Bearer and/or session-cookie JWTs server-side and clears the HttpOnly cookie."""
    client_ip = get_client_ip(request)
    auth_hdr = request.headers.get("Authorization", "")
    bearer_tok = auth_hdr.split(" ", 1)[1].strip() if auth_hdr.lower().startswith("bearer ") else None
    cookie_tok = request.cookies.get(SESSION_COOKIE_NAME)

    actor_claims: Dict[str, Any] = {}
    for tok in (bearer_tok, cookie_tok):
        if tok and not actor_claims:
            try:
                actor_claims = decode_access_token(tok)
            except Exception:
                pass

    if bearer_tok:
        revoke_access_token(bearer_tok)
    if cookie_tok and cookie_tok != bearer_tok:
        revoke_access_token(cookie_tok)

    if actor_claims:
        claim_db.log_system_event(
            event_type="AUTH_LOGOUT",
            actor_id=actor_claims.get("uid"),
            actor_email=actor_claims.get("sub"),
            actor_role=actor_claims.get("role"),
            target_id=actor_claims.get("uid"),
            ip_address=client_ip,
            details="Session revoked and logged out.",
        )

    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=is_secure_cookie_enabled(),
        samesite=get_cookie_samesite(),
    )
    return {"status": "success", "message": "Logged out and token revoked"}


@router.get("/me")
async def me(current_user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    """Returns verified session identity claims with unified /auth/login key parity."""
    return {"status": "success", "user": build_unified_user_profile(current_user)}
