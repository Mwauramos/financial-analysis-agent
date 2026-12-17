"""Local HTTP service for the deterministic analysis API."""

from __future__ import annotations

import hashlib
import hmac
import os
import threading
import time
from collections import deque
from datetime import date
from typing import Any, Callable

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .api import analyze_companies
from .comparison import build_comparison_summary
from .families import metric_family


class AnalysisRequest(BaseModel):
    identifiers: list[str] = Field(min_length=1, max_length=20)
    years: int = Field(default=5, ge=1, le=10)
    as_of_date: date | None = None

    @field_validator("identifiers")
    @classmethod
    def validate_identifiers(cls, values: list[str]) -> list[str]:
        cleaned = [value.strip() for value in values]
        if any(not value for value in cleaned):
            raise ValueError("Identifiers must not be blank.")
        return cleaned


def create_app(
    analyzer: Callable[..., list[dict[str, Any]]] = analyze_companies,
    *,
    access_token: str | None = None,
    require_auth: bool | None = None,
    rate_limit: int = 10,
    rate_window_seconds: int = 60,
    max_public_identifiers: int = 5,
    max_public_years: int = 5,
) -> FastAPI:
    if rate_limit < 1 or rate_window_seconds < 1:
        raise ValueError("Rate limit and time window must be positive.")
    if max_public_identifiers < 1 or max_public_years < 1:
        raise ValueError("Public request limits must be positive.")

    token = access_token if access_token is not None else os.getenv("API_ACCESS_TOKEN")
    production_mode = (
        os.getenv("APP_ENV", "").casefold() == "production"
        if require_auth is None
        else require_auth
    )
    if production_mode and not (token and token.strip()):
        raise RuntimeError("API_ACCESS_TOKEN is required when public API authentication is enabled.")
    auth_enabled = production_mode
    requests_by_token: dict[bytes, deque[float]] = {}
    rate_lock = threading.Lock()
    bearer_scheme = HTTPBearer(auto_error=False)

    app = FastAPI(
        title="Financial Analysis Agent API",
        version="1.0.0",
        description="Deterministic SEC 10-K analysis with source facts and validation findings.",
    )

    def run(request: AnalysisRequest) -> list[dict[str, Any]]:
        if auth_enabled and len(request.identifiers) > max_public_identifiers:
            raise HTTPException(
                status_code=422,
                detail=f"Public requests are limited to {max_public_identifiers} companies.",
            )
        if auth_enabled and request.years > max_public_years:
            raise HTTPException(
                status_code=422,
                detail=f"Public requests are limited to {max_public_years} fiscal years.",
            )
        try:
            return analyzer(
                request.identifiers,
                years=request.years,
                as_of_date=request.as_of_date,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=502, detail=f"SEC data retrieval failed: {exc}") from exc

    def authorize(
        credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    ) -> None:
        if not auth_enabled:
            return
        if (
            credentials is None
            or credentials.scheme.casefold() != "bearer"
            or not hmac.compare_digest(credentials.credentials, token or "")
        ):
            raise HTTPException(
                status_code=401,
                detail="A valid bearer token is required.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        now = time.monotonic()
        token_fingerprint = hashlib.sha256(credentials.credentials.encode("utf-8")).digest()
        with rate_lock:
            bucket = requests_by_token.setdefault(token_fingerprint, deque())
            while bucket and now - bucket[0] >= rate_window_seconds:
                bucket.popleft()
            if len(bucket) >= rate_limit:
                retry_after = max(1, int(rate_window_seconds - (now - bucket[0])))
                raise HTTPException(
                    status_code=429,
                    detail="Request limit reached. Try again shortly.",
                    headers={"Retry-After": str(retry_after)},
                )
            bucket.append(now)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "financial-analysis-agent"}

    @app.post("/analysis")
    def analysis(request: AnalysisRequest, _auth: None = Depends(authorize)) -> dict[str, Any]:
        rows = run(request)
        return {"schema_version": 1, "row_count": len(rows), "rows": rows}

    @app.post("/comparison")
    def comparison(request: AnalysisRequest, _auth: None = Depends(authorize)) -> dict[str, Any]:
        rows = run(request)
        return build_comparison_summary(rows)

    @app.post("/analysis/{family}")
    def analysis_family(
        family: str,
        request: AnalysisRequest,
        _auth: None = Depends(authorize),
    ) -> dict[str, Any]:
        rows = run(request)
        try:
            projected = metric_family(rows, family)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return {"schema_version": 1, "family": family, "row_count": len(projected), "rows": projected}

    return app


app = create_app()
