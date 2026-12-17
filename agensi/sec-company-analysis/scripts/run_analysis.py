"""Standalone Agensi entry point; financial-analysis-agent must be installed."""

from __future__ import annotations

import argparse
import json
import os
from datetime import date
from pathlib import Path

from financial_analysis_agent import analyze_companies, write_analysis
from financial_analysis_agent.comparison import build_comparison_summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate sourced SEC annual financial analysis reports.")
    parser.add_argument("--tickers", nargs="+", required=True, help="Company tickers or SEC CIKs")
    parser.add_argument("--years", type=int, default=5, choices=range(1, 11))
    parser.add_argument("--as-of-date", type=date.fromisoformat)
    parser.add_argument("--output-dir", type=Path, default=Path("financial-analysis-output"))
    args = parser.parse_args()
    if not os.environ.get("SEC_USER_AGENT") or "@" not in os.environ["SEC_USER_AGENT"]:
        parser.error("Set SEC_USER_AGENT to a descriptive value containing a contact email.")

    rows = analyze_companies(args.tickers, years=args.years, as_of_date=args.as_of_date)
    write_analysis(rows, args.output_dir)
    print(json.dumps({
        "row_count": len(rows),
        "companies": build_comparison_summary(rows)["companies"],
        "output_directory": str(args.output_dir.resolve()),
    }, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
