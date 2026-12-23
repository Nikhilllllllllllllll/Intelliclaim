"""
IntelliClaim - Core FastAPI Backend Microservice
================================================
Entry point for the AI Claims Copilot REST API.
"""

import os
import time
import logging
import importlib
from collections import defaultdict
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.middleware.gzip import GZipMiddleware

from backend.app.core.logger import app_logger
from backend.app.core.security import (
    decode_access_token,
    SESSION_COOKIE_NAME,
    get_auth_secret_key,
    is_production_env,
    is_trusted_proxy_ip,
    get_client_ip,
)
from backend.app.api.v1 import forensics, claims, hcx, auth, admin

# Fail-closed startup guard when APP_ENV=production uses default/weak signing key
get_auth_secret_key()

_IS_PROD = is_production_env()

app = FastAPI(
    title="IntelliClaim AI Copilot API",
    description="Multi-Modal Document Forensics & Claims Adjudication Copilot for Indian Health Insurance & TPAs",
    version="1.0.0",
    docs_url=None if _IS_PROD else "/docs",
    redoc_url=None if _IS_PROD else "/redoc",
    openapi_url=None if _IS_PROD else "/openapi.json",
)

_is_trusted_proxy_ip = is_trusted_proxy_ip

# ── In-memory sliding-window rate limiter (keyed by verified user or trusted IP) ──
_rate_limit_store: dict = defaultdict(list)
RATE_LIMIT_MAX = 180   # requests (accommodates multi-fetch workbench bursts safely)
RATE_LIMIT_WINDOW = 60  # seconds


# Middleware registration order in Starlette is LIFO (first registered = innermost; last = outermost).
# Placing rate_limit_middleware INNERMOST ensures 429 responses still receive security headers, CORS, and logging.
@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    if request.url.path in ("/", "/health") or request.method == "OPTIONS":
        return await call_next(request)

    rate_key = f"ip:{get_client_ip(request)}"

    # Prefer per-user key when cryptographically authenticated
    auth_hdr = request.headers.get("Authorization", "")
    tok = auth_hdr.split(" ", 1)[1].strip() if auth_hdr.lower().startswith("bearer ") else request.cookies.get(SESSION_COOKIE_NAME)
    if tok:
        try:
            claims_tok = decode_access_token(tok)
            if claims_tok.get("sub"):
                rate_key = f"user:{claims_tok['sub']}"
        except Exception:
            pass

    now = time.time()
    window_start = now - RATE_LIMIT_WINDOW
    # Prune inactive keys periodically so memory never grows unbounded
    if len(_rate_limit_store) > 2000:
        stale = [k for k, v in _rate_limit_store.items() if not v or v[-1] <= window_start]
        for k in stale:
            _rate_limit_store.pop(k, None)
    _rate_limit_store[rate_key] = [
        ts for ts in _rate_limit_store[rate_key] if ts > window_start
    ]
    if len(_rate_limit_store[rate_key]) >= RATE_LIMIT_MAX:
        return JSONResponse(
            status_code=429,
            headers={"Retry-After": str(RATE_LIMIT_WINDOW)},
            content={
                "error": "Rate limit exceeded",
                "detail": f"Maximum {RATE_LIMIT_MAX} requests per {RATE_LIMIT_WINDOW}s window."
            }
        )
    _rate_limit_store[rate_key].append(now)
    return await call_next(request)


# ── GZip compression for large base64 heatmap payloads ──
app.add_middleware(GZipMiddleware, minimum_size=1000)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    if is_production_env():
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


# ── CORS for local React/Vite & configured origins (wraps rate-limit & security headers) ──
_default_origins = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173"
_cors_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", _default_origins).split(",") if o.strip() and o.strip() != "*"]
if not _cors_origins:
    _cors_origins = _default_origins.split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-HCX-Signature"],
)


@app.middleware("http")
async def structured_logging_middleware(request: Request, call_next):
    start_time = time.time()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        duration_ms = round((time.time() - start_time) * 1000, 2)
        log_record = logging.LogRecord(
            name="intelliclaim.access",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg=f"{request.method} {request.url.path} -> {status_code} ({duration_ms}ms)",
            args=(),
            exc_info=None,
        )
        log_record.extra_fields = {
            "method": request.method,
            "path": request.url.path,
            "status_code": status_code,
            "duration_ms": duration_ms,
            "client_ip": get_client_ip(request),
        }
        app_logger.handle(log_record)


# Include API Routers
app.include_router(auth.router, prefix="/api/v1/auth", tags=["Authentication"])
app.include_router(forensics.router, prefix="/api/v1/forensics", tags=["Forensics"])
app.include_router(claims.router, prefix="/api/v1/claims", tags=["Claims"])
app.include_router(hcx.router, prefix="/api/v1/hcx", tags=["HCX"])
app.include_router(admin.router, prefix="/api/v1/admin", tags=["Admin"])


@app.get("/")
async def root():
    return {
        "system": "IntelliClaim AI Copilot API",
        "status": "ONLINE",
        "version": "1.0.0",
        "regulatory_alignment": ["IRDAI 2024 Master Circular", "Insurance Act 1938 Section 45", "DPDP Act 2023"],
        "docs_url": None if is_production_env() else "/docs"
    }


@app.get("/health")
async def health_check():
    """
    Real health check: probes all critical engine dependencies, SQLite DB connectivity,
    and verifies that sample bill assets exist on disk.
    """
    engine_status = {}
    overall_healthy = True

    # 1. Probe Python dependency imports
    deps = {
        "ela_vectorized": ("backend.app.services.forensics.ela_analyzer", "ELAAnalyzer"),
        "noise_sensor_shield": ("backend.app.services.forensics.noise_analyzer", "NoiseInconsistencyAnalyzer"),
        "metadata_inspector": ("backend.app.services.forensics.metadata_inspector", "MetadataInspector"),
        "structural_masker": ("backend.app.services.forensics.structural_masker", "StructuralMasker"),
        "forensics_multi_modal": ("backend.app.services.forensics.multi_modal_engine", "MultiModalForensicEngine"),
        "cghs_adjudication": ("backend.app.services.adjudication.cghs_rates", "CGHSTariffReconciler"),
        "statutory_rules": ("backend.app.services.adjudication.statutory_rules", "StatutoryAdjudicationEngine"),
        "clinical_categorizer": ("backend.app.services.ocr.clinical_categorizer", "ClinicalCategorizer"),
        "table_extractor": ("backend.app.services.ocr.table_extractor", "TableExtractor"),
        "offline_ocr_engine": ("backend.app.services.ocr.ocr_engine", "LocalOCREngine"),
        "pdf_processor": ("backend.app.services.ocr.pdf_processor", "MultiPagePDFProcessor"),
        "clinical_correlator": ("backend.app.services.adjudication.clinical_correlator", "ClinicalCorrelationEngine"),
    }
    for engine_key, (module_path, class_name) in deps.items():
        try:
            mod = importlib.import_module(module_path)
            assert hasattr(mod, class_name), f"{class_name} not found in {module_path}"
            engine_status[engine_key] = "OPERATIONAL"
        except Exception:
            engine_status[engine_key] = "DEGRADED"
            overall_healthy = False

    # 2. Check sample bills exist on disk
    sample_bills_dir = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", "tests", "sample_bills")
    )
    required_bills = [
        "apollo_bill_genuine.jpg",
        "apollo_bill_tampered.jpg",
        "apollo_bill_flattened.jpg"
    ]
    missing_bills = [
        f for f in required_bills
        if not os.path.exists(os.path.join(sample_bills_dir, f))
    ]
    asset_status = "PRESENT" if not missing_bills else f"MISSING: {missing_bills}"
    if missing_bills:
        overall_healthy = False

    # 3. External library probes
    lib_status = {}
    for lib in ["PIL", "numpy", "cv2"]:
        try:
            importlib.import_module(lib)
            lib_status[lib] = "OK"
        except ImportError:
            lib_status[lib] = "NOT_INSTALLED"
            overall_healthy = False

    # 4. SQLite database connectivity probe
    db_status = "OPERATIONAL"
    try:
        from backend.app.services.hcx.claim_db import claim_db
        with claim_db._get_connection() as conn:
            conn.execute("SELECT 1").fetchone()
    except Exception:
        db_status = "DEGRADED"
        overall_healthy = False

    payload = {
        "status": "HEALTHY" if overall_healthy else "DEGRADED",
        "database": db_status,
        "engines": engine_status,
        "sample_bill_assets": asset_status,
        "python_libraries": lib_status
    }
    if not overall_healthy:
        return JSONResponse(status_code=503, content=payload)
    return payload


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.app.main:app", host="0.0.0.0", port=8000, reload=not is_production_env())
