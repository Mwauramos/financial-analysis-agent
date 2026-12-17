"""Cross-check company-year output rows for provenance and accounting consistency."""

from __future__ import annotations

from collections import Counter
from datetime import date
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
            "fiscal_year": row.get("fiscal_year"),
            "accession": row.get("accession"),
            "message": message,
        })

    for row in rows:
        identity = str(row.get("cik") or row.get("ticker"))
        if period_counts[(identity, row.get("period_end"))] > 1:
            add(row, "duplicate_company_period", "More than one row exists for this issuer and period end.", "error")

        for field in ("cik", "period_end", "accession", "filing_url"):
            if not row.get(field):
                add(row, "missing_provenance", f"Required filing provenance is missing: {field}.")

        expected_cik = str(row.get("cik") or "").lstrip("0")
        for identity_field in ("submission_cik", "companyfacts_cik"):
            observed_cik = row.get(identity_field)
            if observed_cik and str(observed_cik).lstrip("0") != expected_cik:
                add(row, "cik_identity_mismatch", f"{identity_field} does not match the requested issuer CIK.", "error")
        submission_tickers = [str(value).upper() for value in row.get("submission_tickers", [])]
        ticker = str(row.get("ticker") or "").upper()
        if ticker and submission_tickers and ticker not in submission_tickers:
            add(row, "ticker_identity_mismatch", "The requested ticker is not listed in SEC submissions for this CIK.", "error")
        if row.get("amendment_available"):
            add(row, "later_amendment_available", "A later 10-K/A exists for this period; the original 10-K values are retained for review.")

        if row.get("form") != "10-K":
            add(row, "unexpected_filing_form", "Annual analysis row was selected from a filing form other than 10-K.", "error")
        try:
            filed_date = date.fromisoformat(str(row.get("filed_date")))
            report_date = date.fromisoformat(str(row.get("period_end")))
            if filed_date < report_date:
                add(row, "filing_date_before_period_end", "Filing date precedes the report-period end.", "error")
        except (TypeError, ValueError):
            if row.get("filed_date"):
                add(row, "invalid_filing_date", "Filing or report date is not a valid ISO calendar date.", "error")

        fact_sources = row.get("fact_sources") or {}
        for metric, source in fact_sources.items():
            if not isinstance(source, dict) or not source.get("tag") or source.get("calculation"):
                continue
            source_accession = source.get("accn")
            if source_accession and source_accession != row.get("accession"):
                add(row, "fact_accession_mismatch", f"Selected {metric} fact does not use the row's filing accession.", "error")
            source_end = source.get("end")
            if source_end and source_end != row.get("period_end"):
                add(row, "fact_period_end_mismatch", f"Selected {metric} fact does not end on the filing report date.", "error")
            source_form = source.get("form")
            if source_form and source_form != row.get("form"):
                add(row, "fact_filing_form_mismatch", f"Selected {metric} fact form differs from the filing form.", "error")
            if source.get("unit") != "USD":
                add(row, "unsupported_monetary_unit", f"Selected {metric} source is not in USD; conversion is not implemented.", "error")
            if source.get("start"):
                try:
                    duration = (date.fromisoformat(source_end) - date.fromisoformat(source["start"])).days
                except (TypeError, ValueError):
                    duration = None
                if source.get("fp") != "FY" or duration is None or not 350 <= duration <= 380:
                    add(row, "incomplete_annual_duration", f"Selected {metric} fact is not a complete FY duration.", "error")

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

        asset_return = row.get("return_on_assets")
        asset_return_source = (row.get("fact_sources") or {}).get("return_on_assets") or {}
        average_assets = asset_return_source.get("average_assets")
        if asset_return is not None and isinstance(average_assets, (int, float)):
            if average_assets <= 0:
                add(row, "return_on_assets_nonpositive_average_assets", "return_on_assets has a value despite nonpositive average assets.", "error")
            elif income is not None and abs(asset_return - income / average_assets) > max(1e-9, abs(income / average_assets) * 1e-6):
                add(row, "return_on_assets_recalculation_mismatch", "return_on_assets does not match net income divided by average assets.", "error")

        if assets is not None and assets <= 0:
            add(row, "nonpositive_assets", "Total assets is not positive; asset-based ratios should be reviewed.")

        gross_profit = row.get("gross_profit")
        cost_of_revenue = row.get("cost_of_revenue")
        revenue = row.get("revenue")
        if all(isinstance(value, (int, float)) for value in (gross_profit, cost_of_revenue, revenue)):
            expected_gross_profit = revenue - cost_of_revenue
            tolerance = max(1.0, abs(revenue) * 0.005)
            if abs(gross_profit - expected_gross_profit) > tolerance:
                add(row, "gross_profit_statement_mismatch", "Reported gross profit differs from revenue minus cost of revenue beyond the 0.5% revenue tolerance.")

    histories: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        histories.setdefault(str(row.get("cik") or row.get("ticker")), []).append(row)
    for history in histories.values():
        history.sort(key=lambda item: str(item.get("period_end") or ""))
        for previous, current in zip(history, history[1:]):
            try:
                year_gap = int(current["fiscal_year"]) - int(previous["fiscal_year"])
            except (KeyError, TypeError, ValueError):
                continue
            if year_gap > 1:
                add(current, "fiscal_year_gap", f"Fiscal-year history skips {year_gap - 1} year(s) after FY{previous['fiscal_year']}; growth and CAGR omit the gap.")

    return findings
