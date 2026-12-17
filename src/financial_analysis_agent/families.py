"""Stable metric-family projections for applications and agent tools."""

from __future__ import annotations

from typing import Any

from .api import analyze_companies
from .comparison import build_comparison_summary


FAMILY_METRICS = {
    "profitability": ("revenue", "net_income", "gross_profit", "operating_income", "net_profit_margin", "gross_profit_margin", "operating_profit_margin"),
    "liquidity": ("assets_current", "liabilities_current", "cash_and_cash_equivalents", "working_capital", "current_ratio", "cash_ratio", "quick_assets", "quick_ratio"),
    "leverage": ("total_assets", "total_liabilities", "total_equity", "long_term_debt", "liabilities_to_assets", "long_term_debt_to_equity", "operating_income_to_interest_coverage"),
    "cash_flow": ("operating_cash_flow", "capital_expenditure", "free_cash_flow", "operating_cash_flow_margin", "free_cash_flow_margin", "operating_cash_flow_to_net_income"),
    "growth": ("revenue_growth", "net_income_growth", "net_income_change_usd", "asset_growth", "operating_cash_flow_growth", "revenue_cagr_3y", "revenue_cagr_5y", "total_assets_cagr_3y", "total_assets_cagr_5y", "operating_cash_flow_cagr_3y", "operating_cash_flow_cagr_5y"),
    "returns": ("return_on_assets", "return_on_equity"),
}


def metric_family(rows: list[dict[str, Any]], family: str) -> list[dict[str, Any]]:
    """Project validated rows to one documented metric family without recalculation."""
    if family not in FAMILY_METRICS:
        raise ValueError(f"Unknown metric family {family!r}; choose from {', '.join(FAMILY_METRICS)}.")
    metrics = FAMILY_METRICS[family]
    result = []
    for row in rows:
        result.append({
            key: row.get(key)
            for key in (
                "schema_version", "ticker", "company", "cik", "fiscal_year", "period_end",
                "form", "filed_date", "accession", "filing_url",
            )
        } | {
            "family": family,
            "metrics": {metric: row.get(metric) for metric in metrics},
            "metric_reference_periods": {
                metric: {
                    "from_period_end": row.get(f"{metric}_from_period_end"),
                    "to_period_end": row.get(f"{metric}_to_period_end") or row.get("period_end"),
                }
                for metric in metrics
                if row.get(f"{metric}_from_period_end") or row.get(f"{metric}_to_period_end")
            },
            "fact_sources": {metric: source for metric, source in (row.get("fact_sources") or {}).items() if metric in metrics},
            "warnings": list(row.get("warnings") or []),
            "validation_findings": list(row.get("validation_findings") or []),
        })
    return result


def analyze_company(identifier: str, *, years: int = 5, **kwargs: Any) -> list[dict[str, Any]]:
    """Analyze one ticker or CIK using the shared engine."""
    return analyze_companies([identifier], years=years, **kwargs)


def analyze_metric_family(identifiers: list[str], family: str, *, years: int = 5, **kwargs: Any) -> list[dict[str, Any]]:
    """Run the shared engine and return only one requested family projection."""
    return metric_family(analyze_companies(identifiers, years=years, **kwargs), family)


def compare_companies(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Build the structured comparison summary from already analyzed rows."""
    return build_comparison_summary(rows)
