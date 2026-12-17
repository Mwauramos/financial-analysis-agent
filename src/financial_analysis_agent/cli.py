"""Command-line entry point for annual SEC company analysis."""

from __future__ import annotations

import argparse
import csv
import json
from datetime import date
from pathlib import Path
from typing import Any

from .analytics import analyze_filing, annual_filings
from .sec import SECClient, resolve_issuer


def _write_outputs(rows: list[dict[str, Any]], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "company_analysis.json"
    csv_path = output_dir / "company_analysis.csv"
    report_path = output_dir / "company_analysis.md"
    json_path.write_text(json.dumps(rows, indent=2), encoding="utf-8")

    columns = [
        "ticker", "company", "cik", "fiscal_year", "period_end", "form", "filed_date",
        "accession", "revenue", "net_income", "operating_cash_flow", "total_assets",
        "total_liabilities", "net_profit_margin", "liabilities_to_assets", "current_ratio",
        "filing_url", "fact_sources", "warnings",
    ]
    with csv_path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({
                **row,
                "fact_sources": json.dumps(row["fact_sources"], separators=(",", ":")),
                "warnings": " | ".join(row["warnings"]),
            })

    lines = [
        "# Public-company annual financial comparison",
        "",
        "Values are from SEC 10-K filings. Fiscal years follow each company’s own year-end.",
        "Liabilities to assets is a broad leverage proxy, not a debt-only ratio.",
        "",
        "| Company | FY | Period end | Revenue (USD) | Net margin | Liabilities / assets | Current ratio | Filing |",
        "| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |",
    ]
    for row in rows:
        fmt = lambda value, digits=2: "—" if value is None else f"{value:,.{digits}f}"
        lines.append(
            f"| {row['company']} ({row['ticker'] or row['cik']}) | {row['fiscal_year']} | "
            f"{row['period_end']} | {fmt(row['revenue'])} | "
            f"{fmt(row['net_profit_margin'] * 100 if row['net_profit_margin'] is not None else None)}% | "
            f"{fmt(row['liabilities_to_assets'] * 100 if row['liabilities_to_assets'] is not None else None)}% | "
            f"{fmt(row['current_ratio'])} | [10-K]({row['filing_url']}) |"
        )
        if row["warnings"]:
            lines.append(f"\n**Data notes for {row['company']} FY{row['fiscal_year']}:** " + "; ".join(row["warnings"]))
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Compare companies using annual SEC financial facts.")
    parser.add_argument("tickers", nargs="+", help="Ticker symbols or numeric SEC CIKs")
    parser.add_argument("--years", type=int, default=5, help="Most recent annual filings per company (default: 5)")
    parser.add_argument("--as-of-date", type=date.fromisoformat, default=date.today(), help="Ignore filings after YYYY-MM-DD")
    parser.add_argument("--output-dir", type=Path, default=Path("output"), help="Output folder (default: ./output)")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    if args.years < 1:
        raise SystemExit("--years must be at least 1")
    try:
        client = SECClient()
        ticker_map = client.ticker_map() if any(not item.isdigit() for item in args.tickers) else {}
        issuers = [resolve_issuer(item, ticker_map) for item in args.tickers]
        rows: list[dict[str, Any]] = []
        for issuer in issuers:
            submissions, companyfacts = client.issuer(issuer["cik"], args.years, args.as_of_date.isoformat())
            issuer["name"] = submissions.get("name", issuer["name"])
            filings = annual_filings(submissions, args.years, args.as_of_date)
            if len(filings) < args.years:
                print(f"Warning: {issuer['name']} has only {len(filings)} eligible 10-K filing(s) in the SEC submission history.")
            rows.extend(analyze_filing(companyfacts, filing, issuer) for filing in filings)
        rows.sort(key=lambda row: (row["ticker"] or row["cik"], row["period_end"]))
        _write_outputs(rows, args.output_dir)
    except (OSError, RuntimeError, ValueError, KeyError) as exc:
        raise SystemExit(str(exc)) from exc

    print(f"Wrote {len(rows)} company-year rows to {args.output_dir.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
