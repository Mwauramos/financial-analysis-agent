import json
import tempfile
import unittest
from openpyxl import load_workbook
from pathlib import Path

from src.financial_analysis_agent.cli import _write_outputs
from src.financial_analysis_agent.comparison import build_comparison_summary


def row(ticker, cik, fiscal_year, period_end, **metrics):
    return {
        "schema_version": 1,
        "ticker": ticker, "company": f"{ticker} Corporation", "cik": cik,
        "fiscal_year": fiscal_year, "period_end": period_end,
        "filed_date": f"{int(fiscal_year) + 1}-02-01", "form": "10-K",
        "accession": f"acc-{ticker}-{fiscal_year}",
        "filing_url": f"https://www.sec.gov/{ticker}/{fiscal_year}",
        "revenue": metrics.get("revenue"), "net_income": metrics.get("net_income"),
        "operating_cash_flow": metrics.get("operating_cash_flow"),
        "total_assets": metrics.get("total_assets"), "total_liabilities": metrics.get("total_liabilities"),
        "net_profit_margin": metrics.get("net_profit_margin"),
        "liabilities_to_assets": metrics.get("liabilities_to_assets"),
        "current_ratio": metrics.get("current_ratio"), "fact_sources": {},
        "warnings": metrics.get("warnings", []),
    }


class ComparisonSummaryTests(unittest.TestCase):
    def test_builds_ordered_company_histories_and_metric_changes(self):
        rows = [
            row("ABC", "1", 2025, "2025-12-31", revenue=150, net_profit_margin=0.15),
            row("XYZ", "2", 2025, "2025-09-30", revenue=200, net_profit_margin=0.10),
            row("ABC", "1", 2023, "2023-12-31", revenue=100, net_profit_margin=0.12),
        ]
        summary = build_comparison_summary(rows)
        self.assertEqual(summary["schema_version"], 1)
        self.assertEqual(summary["company_count"], 2)
        self.assertEqual(summary["metric_units"]["revenue"], "USD")
        abc = next(company for company in summary["companies"] if company["ticker"] == "ABC")
        self.assertEqual([period["fiscal_year"] for period in abc["history"]], [2023, 2025])
        self.assertEqual(abc["latest_metrics"]["revenue"], 150)
        self.assertEqual(abc["changes"]["revenue"]["absolute_change"], 50)
        self.assertEqual(abc["changes"]["revenue"]["percent_change"], 0.5)
        self.assertEqual(abc["changes"]["revenue"]["from_fiscal_year"], 2023)
        self.assertIn("not aligned", summary["period_basis"])

    def test_leaders_use_latest_company_period_and_ignore_missing_metrics(self):
        rows = [
            row("ABC", "1", 2024, "2024-12-31", revenue=100),
            row("ABC", "1", 2025, "2025-12-31", revenue=None),
            row("XYZ", "2", 2025, "2025-06-30", revenue=125, current_ratio=1.4),
        ]
        summary = build_comparison_summary(rows)
        self.assertEqual(summary["metric_leaders"]["revenue"]["company_coverage"], 1)
        self.assertEqual(summary["metric_leaders"]["revenue"]["highest"]["ticker"], "XYZ")
        self.assertEqual(summary["metric_leaders"]["current_ratio"]["lowest"]["ticker"], "XYZ")
        self.assertEqual(summary["metric_leaders"]["current_ratio"]["highest"]["value"], 1.4)

    def test_zero_baseline_has_no_percent_change_and_empty_input_is_valid(self):
        summary = build_comparison_summary([
            row("ABC", "1", 2024, "2024-12-31", revenue=0),
            row("ABC", "1", 2025, "2025-12-31", revenue=25),
        ])
        change = summary["companies"][0]["changes"]["revenue"]
        self.assertEqual(change["absolute_change"], 25)
        self.assertIsNone(change["percent_change"])
        empty = build_comparison_summary([])
        self.assertEqual(empty["company_count"], 0)
        self.assertIsNone(empty["metric_leaders"]["revenue"]["highest"])
        self.assertEqual(empty["metric_leaders"]["revenue"]["company_coverage"], 0)


class StructuredOutputTests(unittest.TestCase):
    def test_writes_row_level_and_comparison_summary_outputs(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output_dir = Path(temp_dir)
            rows = [row("ABC", "1", 2024, "2024-12-31", revenue=100, net_profit_margin=0.2)]
            _write_outputs(rows, output_dir)
            row_json = json.loads((output_dir / "company_analysis.json").read_text(encoding="utf-8"))
            summary = json.loads((output_dir / "comparison_summary.json").read_text(encoding="utf-8"))
            csv_text = (output_dir / "company_analysis.csv").read_text(encoding="utf-8-sig")
            report_text = (output_dir / "company_analysis.md").read_text(encoding="utf-8")
            self.assertEqual(len(row_json), 1)
            self.assertEqual(summary["metric_leaders"]["revenue"]["highest"]["ticker"], "ABC")
            self.assertIn("revenue", csv_text)
            self.assertIn("ABC Corporation", report_text)
            self.assertEqual(row_json[0]["schema_version"], 1)
            self.assertIn("total_assets", summary["metric_units"])
            self.assertEqual(summary["validation"]["error_count"], 0)
            self.assertEqual(summary["validation"]["findings_by_code"], {})
            workbook = load_workbook(output_dir / "company_analysis.xlsx", read_only=True)
            self.assertEqual(workbook.sheetnames, ["Latest metrics", "Company-year history", "Sources and checks", "Metric units"])
            workbook.close()
            self.assertTrue((output_dir / "company_analysis.pdf").stat().st_size > 0)
            self.assertEqual(len(list((output_dir / "charts").glob("*.png"))), 4)


if __name__ == "__main__":
    unittest.main()
