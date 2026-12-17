"""Command-line entry point for annual SEC company analysis."""

from __future__ import annotations

import argparse
import csv
import json
from datetime import date
from pathlib import Path
from typing import Any

from .api import analyze_companies
from .comparison import build_comparison_summary
from .reporting import write_charts, write_excel, write_pdf


def write_analysis(rows: list[dict[str, Any]], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "company_analysis.json"
    csv_path = output_dir / "company_analysis.csv"
    report_path = output_dir / "company_analysis.md"
    summary_path = output_dir / "comparison_summary.json"
    json_path.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    summary_path.write_text(json.dumps(build_comparison_summary(rows), indent=2), encoding="utf-8")

    columns = [
        "ticker", "company", "cik", "submission_cik", "companyfacts_cik", "submission_tickers",
        "fiscal_year", "period_end", "form", "filed_date", "amendment_available", "cost_of_revenue",
        "accession", "revenue", "net_income", "operating_cash_flow", "operating_income", "total_assets",
        "gross_profit", "total_liabilities", "total_equity", "net_profit_margin",
        "gross_profit_margin", "operating_cash_flow_margin", "operating_profit_margin", "liabilities_to_assets",
        "current_ratio", "working_capital", "cash_ratio", "quick_assets", "quick_ratio", "long_term_debt",
        "long_term_debt_to_equity", "interest_expense_nonoperating", "operating_income_to_interest_coverage",
        "capital_expenditure_reported", "capital_expenditure", "free_cash_flow", "free_cash_flow_margin",
        "operating_cash_flow_to_net_income",
        "revenue_growth", "revenue_growth_from_period_end", "net_income_change_usd",
        "net_income_growth", "net_income_growth_from_period_end", "asset_growth", "asset_growth_from_period_end",
        "operating_cash_flow_growth", "operating_cash_flow_growth_from_period_end",
        "revenue_cagr_3y", "revenue_cagr_3y_from_period_end", "revenue_cagr_3y_to_period_end",
        "revenue_cagr_5y", "revenue_cagr_5y_from_period_end", "revenue_cagr_5y_to_period_end",
        "total_assets_cagr_3y", "total_assets_cagr_3y_from_period_end", "total_assets_cagr_3y_to_period_end",
        "total_assets_cagr_5y", "total_assets_cagr_5y_from_period_end", "total_assets_cagr_5y_to_period_end",
        "operating_cash_flow_cagr_3y", "operating_cash_flow_cagr_3y_from_period_end", "operating_cash_flow_cagr_3y_to_period_end",
        "operating_cash_flow_cagr_5y", "operating_cash_flow_cagr_5y_from_period_end", "operating_cash_flow_cagr_5y_to_period_end",
        "return_on_assets", "return_on_equity",
        "return_on_equity_from_period_end", "assets_current", "liabilities_current", "cash_and_cash_equivalents",
        "accounts_receivable_current", "short_term_investments", "validation_warnings", "validation_findings",
        "filing_url", "fact_sources", "warnings",
    ]
    with csv_path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({
                **row,
                "fact_sources": json.dumps(row["fact_sources"], separators=(",", ":")),
                "submission_tickers": json.dumps(row.get("submission_tickers", []), separators=(",", ":")),
                "warnings": " | ".join(row["warnings"]),
                "validation_warnings": " | ".join(row.get("validation_warnings", [])),
                "validation_findings": json.dumps(row.get("validation_findings", []), separators=(",", ":")),
            })

    lines = [
        "# Public-company annual financial comparison",
        "",
        "Values are from SEC 10-K filings. Fiscal years follow each company’s own year-end.",
        "Liabilities to assets is a broad leverage proxy, not a debt-only ratio.",
        "",
        "| Company | FY | Period end | Revenue (USD) | Revenue growth vs prior available filing | Gross margin | Operating margin | Net margin | OCF margin | ROA | ROE | Liabilities / assets | Long-term debt / equity | Operating income / interest | Current ratio | Cash ratio | Quick ratio | Capex (USD) | FCF (USD) | FCF margin | OCF / net income | Working capital (USD) | Filing |",
        "| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for row in rows:
        fmt = lambda value, digits=2: "—" if value is None else f"{value:,.{digits}f}"
        pct = lambda value: "—" if value is None else f"{value * 100:.2f}%"
        lines.append(
            f"| {row['company']} ({row['ticker'] or row['cik']}) | {row['fiscal_year']} | "
            f"{row['period_end']} | {fmt(row.get('revenue'))} | {pct(row.get('revenue_growth'))} | "
            f"{pct(row.get('gross_profit_margin'))} | {pct(row.get('operating_profit_margin'))} | {pct(row.get('net_profit_margin'))} | "
            f"{pct(row.get('operating_cash_flow_margin'))} | {pct(row.get('return_on_assets'))} | "
            f"{pct(row.get('return_on_equity'))} | "
            f"{pct(row.get('liabilities_to_assets'))} | {fmt(row.get('long_term_debt_to_equity'))} | "
            f"{fmt(row.get('operating_income_to_interest_coverage'))} | "
            f"{fmt(row['current_ratio'])} | {fmt(row.get('cash_ratio'))} | {fmt(row.get('quick_ratio'))} | "
            f"{fmt(row.get('capital_expenditure'))} | {fmt(row.get('free_cash_flow'))} | "
            f"{pct(row.get('free_cash_flow_margin'))} | {fmt(row.get('operating_cash_flow_to_net_income'))} | "
            f"{fmt(row.get('working_capital'))} | [10-K]({row['filing_url']}) |"
        )
        if row["warnings"]:
            lines.append(f"\n**Data notes for {row['company']} FY{row['fiscal_year']}:** " + "; ".join(row["warnings"]))
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    chart_paths = write_charts(rows, output_dir / "charts")
    write_excel(rows, output_dir / "company_analysis.xlsx")
    write_pdf(rows, output_dir / "company_analysis.pdf", chart_paths)


_write_outputs = write_analysis


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Compare companies using annual SEC financial facts.")
    parser.add_argument("tickers", nargs="+", help="Ticker symbols or numeric SEC CIKs")
    parser.add_argument("--years", type=int, default=5, help="Most recent annual filings per company (default: 5)")
    parser.add_argument("--as-of-date", type=date.fromisoformat, default=None, help="Ignore filings after YYYY-MM-DD")
    parser.add_argument("--output-dir", type=Path, default=Path("output"), help="Output folder (default: ./output)")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    if args.years < 1:
        raise SystemExit("--years must be at least 1")
    try:
        rows = analyze_companies(args.tickers, years=args.years, as_of_date=args.as_of_date)
        write_analysis(rows, args.output_dir)
    except (OSError, RuntimeError, ValueError, KeyError) as exc:
        raise SystemExit(str(exc)) from exc

    print(f"Wrote {len(rows)} company-year rows and analysis reports to {args.output_dir.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
