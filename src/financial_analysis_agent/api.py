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
    rows = _add_trend_metrics(rows)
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
    return rows


def _add_trend_metrics(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Add comparable trends and returns using prior fiscal-year observations."""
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
            row["return_on_equity"] = None
            row["return_on_equity_from_period_end"] = None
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
                prior_equity = previous.get("total_equity")
                current_equity = row.get("total_equity")
                prior_source = (previous.get("fact_sources") or {}).get("total_equity") or {}
                current_source = (row.get("fact_sources") or {}).get("total_equity") or {}
                try:
                    consecutive_years = int(row["fiscal_year"]) - int(previous["fiscal_year"]) == 1
                except (KeyError, TypeError, ValueError):
                    consecutive_years = False
                prior_tag = prior_source.get("tag")
                current_tag = current_source.get("tag")
                if not consecutive_years:
                    row["warnings"].append("return_on_equity: requires consecutive fiscal-year observations")
                elif prior_equity is not None and current_equity is not None and income is not None:
                    if not prior_tag or prior_tag != current_tag:
                        row["warnings"].append("return_on_equity: beginning and ending equity concepts do not match")
                    else:
                        average_equity = (prior_equity + current_equity) / 2
                        if average_equity > 0:
                            row["return_on_equity"] = income / average_equity
                            row["return_on_equity_from_period_end"] = previous.get("period_end")
                            row.setdefault("fact_sources", {})["return_on_equity"] = {
                                "calculation": "net_income / average(beginning_equity, ending_equity)",
                                "equity_tag": current_tag,
                                "beginning_equity": prior_equity,
                                "beginning_period_end": previous.get("period_end"),
                                "beginning_accession": previous.get("accession"),
                                "beginning_filing_url": previous.get("filing_url"),
                                "ending_equity": current_equity,
                                "ending_period_end": row.get("period_end"),
                                "ending_accession": row.get("accession"),
                                "ending_filing_url": row.get("filing_url"),
                                "average_equity": average_equity,
                                "unit": "USD",
                            }
                        else:
                            row["warnings"].append("return_on_equity: average equity is zero or negative")
            previous = row
    return rows
