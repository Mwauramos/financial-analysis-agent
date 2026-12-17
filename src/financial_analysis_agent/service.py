"""Local HTTP service for the deterministic analysis API."""

from __future__ import annotations

from datetime import date
from typing import Any, Callable

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator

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


def create_app(analyzer: Callable[..., list[dict[str, Any]]] = analyze_companies) -> FastAPI:
    app = FastAPI(
        title="Financial Analysis Agent API",
        version="1.0.0",
        description="Deterministic SEC 10-K analysis with source facts and validation findings.",
    )

    def run(request: AnalysisRequest) -> list[dict[str, Any]]:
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

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "financial-analysis-agent"}

    @app.post("/analysis")
    def analysis(request: AnalysisRequest) -> dict[str, Any]:
        rows = run(request)
        return {"schema_version": 1, "row_count": len(rows), "rows": rows}

    @app.post("/comparison")
    def comparison(request: AnalysisRequest) -> dict[str, Any]:
        rows = run(request)
        return build_comparison_summary(rows)

    @app.post("/analysis/{family}")
    def analysis_family(family: str, request: AnalysisRequest) -> dict[str, Any]:
        rows = run(request)
        try:
            projected = metric_family(rows, family)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return {"schema_version": 1, "family": family, "row_count": len(projected), "rows": projected}

    return app


app = create_app()
