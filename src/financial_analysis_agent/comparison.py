"""Build structured cross-company summaries from company-year analysis rows."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any


COMPARISON_METRICS = (
    "revenue",
    "net_income",
    "cost_of_revenue",
    "total_assets",
    "total_liabilities",
    "total_equity",
    "assets_current",
    "liabilities_current",
    "cash_and_cash_equivalents",
    "accounts_receivable_current",
    "short_term_investments",
    "operating_cash_flow",
    "operating_income",
    "gross_profit",
    "net_profit_margin",
    "gross_profit_margin",
    "operating_cash_flow_margin",
    "operating_profit_margin",
    "liabilities_to_assets",
    "current_ratio",
    "working_capital",
    "cash_ratio",
    "quick_assets",
    "quick_ratio",
    "long_term_debt",
    "long_term_debt_to_equity",
    "interest_expense_nonoperating",
    "operating_income_to_interest_coverage",
    "capital_expenditure",
    "capital_expenditure_reported",
    "free_cash_flow",
    "free_cash_flow_margin",
    "operating_cash_flow_to_net_income",
    "revenue_growth",
    "net_income_growth",
    "net_income_change_usd",
    "asset_growth",
    "operating_cash_flow_growth",
    "revenue_cagr_3y",
    "revenue_cagr_5y",
    "total_assets_cagr_3y",
    "total_assets_cagr_5y",
    "operating_cash_flow_cagr_3y",
    "operating_cash_flow_cagr_5y",
    "return_on_assets",
    "return_on_equity",
)


def _period_key(row: dict[str, Any]) -> tuple[str, str, str, str]:
    """Order periods by report date, then fiscal-year label for deterministic output."""
    return (
        str(row.get("period_end") or ""),
        str(row.get("fiscal_year") or ""),
        str(row.get("filed_date") or ""),
        str(row.get("accession") or ""),
    )


def _metric_value(row: dict[str, Any], metric: str) -> float | None:
    value = row.get(metric)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _change(first: dict[str, Any], last: dict[str, Any], metric: str) -> dict[str, Any]:
    start = _metric_value(first, metric)
    end = _metric_value(last, metric)
    absolute = end - start
    percent = absolute / abs(start) if start != 0 else None
    return {
        "from_fiscal_year": first.get("fiscal_year"),
        "from_period_end": first.get("period_end"),
        "to_fiscal_year": last.get("fiscal_year"),
        "to_period_end": last.get("period_end"),
        "absolute_change": absolute,
        "percent_change": percent,
    }


def build_comparison_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize company histories and latest-period metric leaders.

    Each company's latest available filing is used for the leader tables. Since
    issuers have different fiscal calendars, these are latest-reported snapshots,
    not same-date or sector-adjusted comparisons.
    """
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        key = str(row.get("cik") or row.get("ticker") or row.get("company") or "")
        grouped[key].append(row)

    companies: list[dict[str, Any]] = []
    latest_rows: list[dict[str, Any]] = []
    for key in sorted(grouped):
        history = sorted(grouped[key], key=_period_key)
        latest = history[-1]
        latest_rows.append(latest)
        company_summary: dict[str, Any] = {
            "ticker": latest.get("ticker", ""),
            "company": latest.get("company", ""),
            "cik": latest.get("cik", ""),
            "observation_count": len(history),
            "latest_period": {
                "fiscal_year": latest.get("fiscal_year"),
                "period_end": latest.get("period_end"),
                "filed_date": latest.get("filed_date"),
                "form": latest.get("form"),
                "accession": latest.get("accession"),
                "filing_url": latest.get("filing_url"),
            },
            "latest_metrics": {metric: _metric_value(latest, metric) for metric in COMPARISON_METRICS},
            "history": [
                {
                    "fiscal_year": row.get("fiscal_year"),
                    "period_end": row.get("period_end"),
                    "filed_date": row.get("filed_date"),
                    "form": row.get("form"),
                    "accession": row.get("accession"),
                    "filing_url": row.get("filing_url"),
                    "fact_sources": dict(row.get("fact_sources") or {}),
                    "metrics": {metric: _metric_value(row, metric) for metric in COMPARISON_METRICS},
                    "growth_reference_period_end": {
                        "revenue_growth": row.get("revenue_growth_from_period_end"),
                        "net_income_growth": row.get("net_income_growth_from_period_end"),
                        "asset_growth": row.get("asset_growth_from_period_end"),
                        "operating_cash_flow_growth": row.get("operating_cash_flow_growth_from_period_end"),
                        "return_on_equity": row.get("return_on_equity_from_period_end"),
                        "return_on_assets": row.get("return_on_assets_from_period_end"),
                    },
                    "growth_reference_periods": {
                        metric: {
                            "from_period_end": row.get(f"{metric}_from_period_end"),
                            "to_period_end": row.get("period_end"),
                        }
                        for metric in (
                            "revenue_growth", "net_income_growth", "asset_growth",
                            "operating_cash_flow_growth", "return_on_equity",
                            "return_on_assets",
                        )
                    },
                    "cagr_reference_periods": {
                        metric: {
                            "from_period_end": row.get(f"{metric}_from_period_end"),
                            "to_period_end": row.get(f"{metric}_to_period_end"),
                        }
                        for metric in (
                            "revenue_cagr_3y", "revenue_cagr_5y", "total_assets_cagr_3y",
                            "total_assets_cagr_5y", "operating_cash_flow_cagr_3y",
                            "operating_cash_flow_cagr_5y",
                        )
                    },
                    "warnings": list(row.get("warnings") or []),
                }
                for row in history
            ],
            "changes": {},
        }
        for metric in COMPARISON_METRICS:
            available = [row for row in history if _metric_value(row, metric) is not None]
            if len(available) >= 2:
                company_summary["changes"][metric] = _change(available[0], available[-1], metric)
        companies.append(company_summary)

    leaders: dict[str, Any] = {}
    validation_findings = [finding for row in rows for finding in row.get("validation_findings", [])]
    findings_by_code = Counter(item.get("code", "unknown") for item in validation_findings)
    for metric in COMPARISON_METRICS:
        available = [
            {
                "ticker": row.get("ticker", ""),
                "company": row.get("company", ""),
                "cik": row.get("cik", ""),
                "fiscal_year": row.get("fiscal_year"),
                "period_end": row.get("period_end"),
                "filed_date": row.get("filed_date"),
                "form": row.get("form"),
                "accession": row.get("accession"),
                "value": _metric_value(row, metric),
                "filing_url": row.get("filing_url"),
            }
            for row in latest_rows
            if _metric_value(row, metric) is not None
        ]
        available.sort(key=lambda item: (item["value"], item["ticker"], item["cik"]))
        leaders[metric] = {
            "company_coverage": len(available),
            "highest": available[-1] if available else None,
            "lowest": available[0] if available else None,
        }

    return {
        "schema_version": 1,
        "company_count": len(companies),
        "period_basis": "Latest available filing per company; fiscal periods are not aligned across issuers.",
        "comparison_caveat": "Descriptive comparison only; no sector adjustment or causal interpretation is applied.",
        "metric_units": {
            "revenue": "USD",
            "net_income": "USD",
            "cost_of_revenue": "USD",
            "total_assets": "USD",
            "total_liabilities": "USD",
            "total_equity": "USD",
            "assets_current": "USD",
            "liabilities_current": "USD",
            "cash_and_cash_equivalents": "USD",
            "accounts_receivable_current": "USD",
            "short_term_investments": "USD",
            "operating_cash_flow": "USD",
            "operating_income": "USD",
            "gross_profit": "USD",
            "net_profit_margin": "decimal ratio",
            "gross_profit_margin": "decimal ratio",
            "operating_cash_flow_margin": "decimal ratio",
            "operating_profit_margin": "decimal ratio",
            "liabilities_to_assets": "decimal ratio",
            "current_ratio": "ratio",
            "working_capital": "USD",
            "cash_ratio": "ratio",
            "quick_assets": "USD",
            "quick_ratio": "ratio",
            "long_term_debt": "USD",
            "long_term_debt_to_equity": "ratio",
            "interest_expense_nonoperating": "USD",
            "operating_income_to_interest_coverage": "ratio",
            "capital_expenditure": "USD positive spend",
            "capital_expenditure_reported": "USD as reported by SEC XBRL",
            "free_cash_flow": "USD",
            "free_cash_flow_margin": "decimal ratio",
            "operating_cash_flow_to_net_income": "decimal ratio",
            "revenue_growth": "decimal ratio versus previous available filing",
            "net_income_growth": "decimal ratio versus previous available filing",
            "net_income_change_usd": "USD absolute change versus previous consecutive fiscal year",
            "asset_growth": "decimal ratio versus previous consecutive fiscal year",
            "operating_cash_flow_growth": "decimal ratio versus previous consecutive fiscal year",
            "revenue_cagr_3y": "annualized decimal ratio over three consecutive fiscal years",
            "revenue_cagr_5y": "annualized decimal ratio over five consecutive fiscal years",
            "total_assets_cagr_3y": "annualized decimal ratio over three consecutive fiscal years",
            "total_assets_cagr_5y": "annualized decimal ratio over five consecutive fiscal years",
            "operating_cash_flow_cagr_3y": "annualized decimal ratio over three consecutive fiscal years",
            "operating_cash_flow_cagr_5y": "annualized decimal ratio over five consecutive fiscal years",
            "return_on_assets": "decimal ratio using average assets",
            "return_on_equity": "decimal ratio using average equity",
        },
        "metric_leaders": leaders,
        "validation": {
            "finding_count": len(validation_findings),
            "error_count": sum(item.get("severity") == "error" for item in validation_findings),
            "warning_count": sum(item.get("severity") != "error" for item in validation_findings),
            "findings_by_code": dict(sorted(findings_by_code.items())),
            "findings": validation_findings,
        },
        "companies": companies,
    }
