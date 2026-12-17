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
        submission_cik = submissions.get("cik")
        companyfacts_cik = companyfacts.get("cik")
        issuer["submission_cik"] = str(submission_cik).zfill(10) if submission_cik else None
        issuer["companyfacts_cik"] = str(companyfacts_cik).zfill(10) if companyfacts_cik else None
        issuer["submission_tickers"] = [str(value).upper() for value in (submissions.get("tickers") or [])]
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
    """Add adjacent-year changes, returns, and multi-year CAGRs."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        grouped.setdefault(str(row.get("cik") or row.get("ticker")), []).append(row)
    for history in grouped.values():
        history.sort(key=lambda row: row.get("period_end") or "")
        by_year: dict[int, list[dict[str, Any]]] = {}
        for item in history:
            try:
                by_year.setdefault(int(item["fiscal_year"]), []).append(item)
            except (KeyError, TypeError, ValueError):
                continue
        previous: dict[str, Any] | None = None
        for row in history:
            row["revenue_growth"] = None
            row["net_income_growth"] = None
            row["net_income_change_usd"] = None
            row["asset_growth"] = None
            row["operating_cash_flow_growth"] = None
            row["revenue_growth_from_period_end"] = None
            row["net_income_growth_from_period_end"] = None
            row["asset_growth_from_period_end"] = None
            row["operating_cash_flow_growth_from_period_end"] = None
            row["return_on_assets"] = None
            row["return_on_assets_from_period_end"] = None
            row["return_on_equity"] = None
            row["return_on_equity_from_period_end"] = None
            try:
                current_year = int(row["fiscal_year"])
            except (KeyError, TypeError, ValueError):
                current_year = None

            for metric in ("revenue", "total_assets", "operating_cash_flow"):
                for horizon in (3, 5):
                    cagr_name = f"{metric}_cagr_{horizon}y"
                    row[cagr_name] = None
                    row[f"{cagr_name}_from_period_end"] = None
                    row[f"{cagr_name}_to_period_end"] = None
            if current_year is not None:
                for metric in ("revenue", "total_assets", "operating_cash_flow"):
                    for horizon in (3, 5):
                        start_year = current_year - horizon
                        window_years = list(range(start_year, current_year + 1))
                        window = [item for year in window_years for item in by_year.get(year, [])]
                        cagr_name = f"{metric}_cagr_{horizon}y"
                        if len(window) != horizon + 1:
                            continue
                        values = [item.get(metric) for item in window]
                        if any(value is None or value <= 0 for value in values):
                            continue
                        row[cagr_name] = (values[-1] / values[0]) ** (1 / horizon) - 1
                        row[f"{cagr_name}_from_period_end"] = window[0].get("period_end")
                        row[f"{cagr_name}_to_period_end"] = window[-1].get("period_end")

            if previous is not None:
                try:
                    consecutive_years = current_year is not None and current_year - int(previous["fiscal_year"]) == 1
                except (KeyError, TypeError, ValueError):
                    consecutive_years = False
                if consecutive_years:
                    for metric in ("revenue", "net_income"):
                        old, current = previous.get(metric), row.get(metric)
                        if old is not None and current is not None:
                            if metric == "net_income":
                                row["net_income_change_usd"] = current - old
                                if old > 0:
                                    row["net_income_growth"] = (current - old) / old
                                    row["net_income_growth_from_period_end"] = previous.get("period_end")
                            elif old > 0:
                                row["revenue_growth"] = (current - old) / old
                                row["revenue_growth_from_period_end"] = previous.get("period_end")
                    for metric, output_metric in (
                        ("total_assets", "asset_growth"),
                        ("operating_cash_flow", "operating_cash_flow_growth"),
                    ):
                        old, current = previous.get(metric), row.get(metric)
                        if old is not None and current is not None and old > 0:
                            row[output_metric] = (current - old) / old
                            row[f"{output_metric}_from_period_end"] = previous.get("period_end")

                old_assets, current_assets = previous.get("total_assets"), row.get("total_assets")
                income = row.get("net_income")
                if consecutive_years and old_assets is not None and current_assets is not None and income is not None and (old_assets + current_assets) > 0:
                    average_assets = (old_assets + current_assets) / 2
                    row["return_on_assets"] = income / average_assets
                    row["return_on_assets_from_period_end"] = previous.get("period_end")
                    row.setdefault("fact_sources", {})["return_on_assets"] = {
                        "calculation": "net_income / average(beginning_assets, ending_assets)",
                        "beginning_assets": old_assets,
                        "beginning_period_end": previous.get("period_end"),
                        "beginning_accession": previous.get("accession"),
                        "beginning_filing_url": previous.get("filing_url"),
                        "ending_assets": current_assets,
                        "ending_period_end": row.get("period_end"),
                        "ending_accession": row.get("accession"),
                        "ending_filing_url": row.get("filing_url"),
                        "average_assets": average_assets,
                        "unit": "USD",
                    }
                prior_equity = previous.get("total_equity")
                current_equity = row.get("total_equity")
                prior_source = (previous.get("fact_sources") or {}).get("total_equity") or {}
                current_source = (row.get("fact_sources") or {}).get("total_equity") or {}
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
