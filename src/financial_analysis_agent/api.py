"""Reusable high-level API for scripts, notebooks, applications, and agent tools."""

from __future__ import annotations

from datetime import date
from typing import Any, Sequence

from .analytics import analyze_filing, annual_filings
from .sec import SECClient, resolve_issuer
from .validation import validate_analysis_rows


def analyze_companies(
    identifiers: Sequence[str],
    *,
    years: int = 5,
    as_of_date: date | None = None,
    client: SECClient | None = None,
) -> list[dict[str, Any]]:
    """Analyze one or more tickers/CIKs and return validated company-year rows.

    The optional client allows callers to reuse a configured/cached SEC client or
    inject a test double. This function performs no output-file writes.
    """
    if not identifiers:
        raise ValueError("Provide at least one ticker or CIK.")
    if years < 1:
        raise ValueError("years must be at least 1.")
    client = client or SECClient()
    as_of_date = as_of_date or date.today()
    ticker_map = client.ticker_map() if any(not item.strip().isdigit() for item in identifiers) else {}
    issuers = [resolve_issuer(item, ticker_map) for item in identifiers]
    rows: list[dict[str, Any]] = []
    for issuer in issuers:
        submissions, companyfacts = client.issuer(issuer["cik"], years, as_of_date.isoformat())
        issuer["name"] = submissions.get("name", issuer["name"])
        filings = annual_filings(submissions, years, as_of_date)
        issuer_rows = [analyze_filing(companyfacts, filing, issuer) for filing in filings]
        if len(filings) < years:
            note = f"Only {len(filings)} eligible annual filing(s) were available; {years} requested."
            for row in issuer_rows:
                row["warnings"].append(note)
        rows.extend(issuer_rows)
    rows.sort(key=lambda row: (row["ticker"] or row["cik"], row["period_end"]))
    findings = validate_analysis_rows(rows)
    by_period: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for finding in findings:
        key = (str(finding.get("ticker") or finding.get("company")), str(finding.get("period_end")))
        by_period.setdefault(key, []).append(finding)
    for row in rows:
        key = (str(row.get("ticker") or row.get("company")), str(row.get("period_end")))
        row["validation_findings"] = by_period.get(key, [])
        row["validation_warnings"] = [f"{item['code']}: {item['message']}" for item in row["validation_findings"]]
        row["warnings"].extend(row["validation_warnings"])
    return _add_trend_metrics(rows)


def _add_trend_metrics(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Add comparable previous-observation growth and average-assets ROA."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        grouped.setdefault(str(row.get("cik") or row.get("ticker")), []).append(row)
    for history in grouped.values():
        history.sort(key=lambda row: row.get("period_end") or "")
        previous: dict[str, Any] | None = None
        for row in history:
            row["revenue_growth"] = None
            row["net_income_growth"] = None
            row["revenue_growth_from_period_end"] = None
            row["net_income_growth_from_period_end"] = None
            row["return_on_assets"] = None
            if previous is not None:
                for metric in ("revenue", "net_income"):
                    old, current = previous.get(metric), row.get(metric)
                    if old not in (None, 0) and current is not None:
                        row[f"{metric}_growth"] = (current - old) / abs(old)
                        row[f"{metric}_growth_from_period_end"] = previous.get("period_end")
                old_assets, current_assets = previous.get("total_assets"), row.get("total_assets")
                income = row.get("net_income")
                if old_assets is not None and current_assets is not None and income is not None and (old_assets + current_assets) != 0:
                    row["return_on_assets"] = income / ((old_assets + current_assets) / 2)
            previous = row
    return rows
