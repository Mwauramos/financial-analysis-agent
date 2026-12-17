"""Cross-check company-year output rows for provenance and accounting consistency."""

from __future__ import annotations

from collections import Counter
from typing import Any


def validate_analysis_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return actionable validation findings without changing source values."""
    period_counts = Counter((str(row.get("cik") or row.get("ticker")), row.get("period_end")) for row in rows)
    findings: list[dict[str, Any]] = []

    def add(row: dict[str, Any], code: str, message: str, severity: str = "warning") -> None:
        findings.append({
            "severity": severity,
            "code": code,
            "ticker": row.get("ticker", ""),
            "company": row.get("company", ""),
            "period_end": row.get("period_end"),
            "message": message,
        })

    for row in rows:
        identity = str(row.get("cik") or row.get("ticker"))
        if period_counts[(identity, row.get("period_end"))] > 1:
            add(row, "duplicate_company_period", "More than one row exists for this issuer and period end.", "error")

        for field in ("cik", "period_end", "accession", "filing_url"):
            if not row.get(field):
                add(row, "missing_provenance", f"Required filing provenance is missing: {field}.")

        assets = row.get("total_assets")
        liabilities = row.get("total_liabilities")
        equity = row.get("total_equity")
        if all(isinstance(value, (int, float)) for value in (assets, liabilities, equity)):
            residual = assets - liabilities - equity
            tolerance = max(1.0, abs(assets) * 0.005)
            if abs(residual) > tolerance:
                add(row, "balance_sheet_not_balanced", f"Assets minus liabilities and equity differs by {residual:,.2f} USD.")
        else:
            add(row, "balance_sheet_check_unavailable", "Assets, liabilities, or equity is missing; the balance-sheet equation could not be checked.")

        expected_ratios = (
            ("net_profit_margin", row.get("net_income"), row.get("revenue")),
            ("gross_profit_margin", row.get("gross_profit"), row.get("revenue")),
            ("operating_cash_flow_margin", row.get("operating_cash_flow"), row.get("revenue")),
            ("operating_profit_margin", row.get("operating_income"), row.get("revenue")),
            ("liabilities_to_assets", liabilities, assets),
            ("current_ratio", row.get("assets_current"), row.get("liabilities_current")),
            ("cash_ratio", row.get("cash_and_cash_equivalents"), row.get("liabilities_current")),
            ("quick_ratio", row.get("quick_assets"), row.get("liabilities_current")),
            ("long_term_debt_to_equity", row.get("long_term_debt"), row.get("total_equity")),
            ("free_cash_flow_margin", row.get("free_cash_flow"), row.get("revenue")),
            ("operating_cash_flow_to_net_income", row.get("operating_cash_flow"), row.get("net_income")),
        )
        for metric, numerator, denominator in expected_ratios:
            actual = row.get(metric)
            if denominator == 0 and actual is not None:
                add(row, "ratio_has_zero_denominator", f"{metric} has a value despite a zero denominator.", "error")
                continue
            if numerator is not None and denominator not in (None, 0) and actual is None:
                add(row, "ratio_missing_with_source_values", f"{metric} is missing although both source values are available.")
                continue
            if numerator is None or denominator is None or actual is None:
                continue
            expected = numerator / denominator
            if abs(actual - expected) > max(1e-9, abs(expected) * 1e-6):
                add(row, "ratio_recalculation_mismatch", f"{metric} does not match its source values.", "error")

        coverage = row.get("operating_income_to_interest_coverage")
        operating_income = row.get("operating_income")
        interest_expense = row.get("interest_expense_nonoperating")
        if interest_expense == 0 and coverage is not None:
            add(row, "coverage_has_zero_denominator", "operating_income_to_interest_coverage has a value despite zero interest expense.", "error")
        elif operating_income is not None and interest_expense not in (None, 0) and coverage is not None:
            expected_coverage = operating_income / abs(interest_expense)
            if abs(coverage - expected_coverage) > max(1e-9, abs(expected_coverage) * 1e-6):
                add(row, "coverage_recalculation_mismatch", "operating_income_to_interest_coverage does not match operating income divided by absolute interest expense.", "error")

        free_cash_flow = row.get("free_cash_flow")
        operating_cash_flow = row.get("operating_cash_flow")
        capital_expenditure = row.get("capital_expenditure")
        if operating_cash_flow is not None and capital_expenditure is not None and free_cash_flow is not None:
            expected_free_cash_flow = operating_cash_flow - capital_expenditure
            if abs(free_cash_flow - expected_free_cash_flow) > max(1e-9, abs(expected_free_cash_flow) * 1e-6):
                add(row, "free_cash_flow_recalculation_mismatch", "free_cash_flow does not equal operating cash flow minus positive capex.", "error")

        reported_capex = row.get("capital_expenditure_reported")
        if reported_capex is not None and capital_expenditure is not None and capital_expenditure != abs(reported_capex):
            add(row, "capital_expenditure_sign_normalization_mismatch", "capital_expenditure does not equal the absolute reported capex value.", "error")

        working_capital = row.get("working_capital")
        current_assets = row.get("assets_current")
        current_liabilities = row.get("liabilities_current")
        if current_assets is not None and current_liabilities is not None and working_capital is not None:
            expected_working_capital = current_assets - current_liabilities
            if abs(working_capital - expected_working_capital) > max(1e-9, abs(expected_working_capital) * 1e-6):
                add(row, "working_capital_recalculation_mismatch", "working_capital does not match current assets minus current liabilities.", "error")

        equity_return = row.get("return_on_equity")
        equity_return_source = (row.get("fact_sources") or {}).get("return_on_equity") or {}
        average_equity = equity_return_source.get("average_equity")
        income = row.get("net_income")
        if equity_return is not None and isinstance(average_equity, (int, float)):
            if average_equity <= 0:
                add(row, "return_on_equity_nonpositive_average_equity", "return_on_equity has a value despite zero or negative average equity.", "error")
            elif income is not None and abs(equity_return - income / average_equity) > max(1e-9, abs(income / average_equity) * 1e-6):
                add(row, "return_on_equity_recalculation_mismatch", "return_on_equity does not match net income divided by average equity.", "error")

        if assets is not None and assets <= 0:
            add(row, "nonpositive_assets", "Total assets is not positive; asset-based ratios should be reviewed.")

    return findings
