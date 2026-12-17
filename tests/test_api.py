import unittest
import json
import tempfile
from datetime import date
from pathlib import Path

from src.financial_analysis_agent.api import _add_trend_metrics, analyze_companies
from src.financial_analysis_agent.cli import write_analysis


class FakeSECClient:
    def __init__(self, submissions, companyfacts):
        self.submissions = submissions
        self.companyfacts = companyfacts

    def ticker_map(self):
        return {"ABC": {"cik": "0000000001", "name": "Example Co"}}

    def issuer(self, cik, years, as_of_date):
        return self.submissions, self.companyfacts


def filing_fact(value, accession, end, start=None):
    row = {"val": value, "accn": accession, "form": "10-K", "end": end, "filed": f"{int(end[:4]) + 1}-02-01"}
    if start:
        row.update({"start": start, "fp": "FY"})
    return row


class ReusableAnalysisAPITests(unittest.TestCase):
    def test_high_level_api_returns_metrics_growth_and_validation(self):
        submissions = {
            "name": "Example Co",
            "filings": {"recent": {
                "form": ["10-K", "10-K"],
                "filingDate": ["2024-02-01", "2025-02-01"],
                "reportDate": ["2023-12-31", "2024-12-31"],
                "accessionNumber": ["a1", "a2"],
                "primaryDocument": ["a1.htm", "a2.htm"],
                "fy": [2023, 2024],
                "fp": ["FY", "FY"],
            }},
        }
        facts = {"facts": {"us-gaap": {}}}
        durations = {
            "RevenueFromContractWithCustomerExcludingAssessedTax": (100, 120),
            "NetIncomeLoss": (10, 15),
            "NetCashProvidedByUsedInOperatingActivities": (20, 24),
            "OperatingIncomeLoss": (30, 36),
            "InterestExpenseNonoperating": (-3, -4),
            "PaymentsToAcquirePropertyPlantAndEquipment": (-5, -6),
            "GrossProfit": (40, 48),
        }
        instants = {
            "Assets": (100, 120),
            "Liabilities": (60, 70),
            "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest": (40, 50),
            "AssetsCurrent": (50, 60),
            "LiabilitiesCurrent": (25, 30),
            "CashAndCashEquivalentsAtCarryingValue": (10, 12),
            "AccountsReceivableNetCurrent": (5, 7),
            "ShortTermInvestments": (2, 3),
            "LongTermDebt": (20, 24),
        }
        for tag, values in durations.items():
            facts["facts"]["us-gaap"][tag] = {"units": {"USD": [
                filing_fact(values[0], "a1", "2023-12-31", "2023-01-01"),
                filing_fact(values[1], "a2", "2024-12-31", "2024-01-01"),
            ]}}
        for tag, values in instants.items():
            facts["facts"]["us-gaap"][tag] = {"units": {"USD": [
                filing_fact(values[0], "a1", "2023-12-31"),
                filing_fact(values[1], "a2", "2024-12-31"),
            ]}}

        rows = analyze_companies(
            ["ABC"], years=2, as_of_date=date(2025, 12, 31),
            client=FakeSECClient(submissions, facts),
        )

        self.assertEqual(len(rows), 2)
        latest = rows[-1]
        self.assertAlmostEqual(latest["revenue_growth"], 0.2)
        self.assertEqual(latest["revenue_growth_from_period_end"], "2023-12-31")
        self.assertAlmostEqual(latest["net_income_growth"], 0.5)
        self.assertAlmostEqual(latest["return_on_assets"], 15 / 110)
        self.assertAlmostEqual(latest["gross_profit_margin"], 0.4)
        self.assertAlmostEqual(latest["operating_profit_margin"], 0.3)
        self.assertEqual(latest["working_capital"], 30)
        self.assertAlmostEqual(latest["cash_ratio"], 0.4)
        self.assertEqual(latest["quick_assets"], 22)
        self.assertAlmostEqual(latest["quick_ratio"], 22 / 30)
        self.assertAlmostEqual(latest["return_on_equity"], 15 / 45)
        self.assertEqual(latest["return_on_equity_from_period_end"], "2023-12-31")
        self.assertAlmostEqual(latest["long_term_debt_to_equity"], 24 / 50)
        self.assertAlmostEqual(latest["operating_income_to_interest_coverage"], 36 / 4)
        self.assertEqual(latest["capital_expenditure"], 6)
        self.assertEqual(latest["free_cash_flow"], 18)
        self.assertAlmostEqual(latest["free_cash_flow_margin"], 18 / 120)
        self.assertAlmostEqual(latest["operating_cash_flow_to_net_income"], 24 / 15)
        self.assertEqual(latest["validation_warnings"], [])
        with tempfile.TemporaryDirectory() as temp_dir:
            output_dir = Path(temp_dir)
            write_analysis(rows, output_dir)
            summary = json.loads((output_dir / "comparison_summary.json").read_text(encoding="utf-8"))
            exported_rows = json.loads((output_dir / "company_analysis.json").read_text(encoding="utf-8"))
            self.assertEqual(len(exported_rows), 2)
            self.assertEqual(summary["companies"][0]["history"][-1]["metrics"]["revenue_growth"], 0.2)
            self.assertEqual(
                summary["companies"][0]["history"][-1]["growth_reference_periods"]["revenue_growth"]["from_period_end"],
                "2023-12-31",
            )

    def test_empty_identifiers_and_invalid_year_count_fail_early(self):
        with self.assertRaisesRegex(ValueError, "at least one"):
            analyze_companies([])
        with self.assertRaisesRegex(ValueError, "at least 1"):
            analyze_companies(["ABC"], years=0)

    def test_growth_and_cagr_use_consecutive_fiscal_years_and_positive_baselines(self):
        rows = []
        revenue_values = [100, 110, 125, 150, 175, 200]
        asset_values = [200, 220, 240, 260, 280, 300]
        ocf_values = [20, 22, 24, 26, 28, 30]
        for offset, year in enumerate(range(2020, 2026)):
            rows.append({
                "ticker": "ABC", "cik": "0000000001", "fiscal_year": year,
                "period_end": f"{year}-12-31", "accession": f"a{year}",
                "revenue": revenue_values[offset], "net_income": 10 + offset,
                "total_assets": asset_values[offset], "operating_cash_flow": ocf_values[offset],
                "total_equity": 100 + 10 * offset,
                "fact_sources": {"total_equity": {"tag": "StockholdersEquity"}},
                "warnings": [],
            })

        result = _add_trend_metrics(rows)
        latest = result[-1]
        self.assertAlmostEqual(latest["revenue_growth"], 25 / 175)
        self.assertAlmostEqual(latest["asset_growth"], 20 / 280)
        self.assertAlmostEqual(latest["operating_cash_flow_growth"], 2 / 28)
        self.assertAlmostEqual(latest["revenue_cagr_3y"], (200 / 125) ** (1 / 3) - 1)
        self.assertAlmostEqual(latest["revenue_cagr_5y"], 2 ** (1 / 5) - 1)
        self.assertEqual(latest["revenue_cagr_5y_from_period_end"], "2020-12-31")
        self.assertEqual(latest["revenue_cagr_5y_to_period_end"], "2025-12-31")

    def test_growth_is_null_for_nonpositive_baseline_and_skipped_year(self):
        rows = [
            {"ticker": "ABC", "cik": "1", "fiscal_year": 2020, "period_end": "2020-12-31", "revenue": 100, "net_income": -5, "total_assets": 100, "operating_cash_flow": -10, "warnings": [], "fact_sources": {}},
            {"ticker": "ABC", "cik": "1", "fiscal_year": 2021, "period_end": "2021-12-31", "revenue": 120, "net_income": 5, "total_assets": 0, "operating_cash_flow": 0, "warnings": [], "fact_sources": {}},
            {"ticker": "ABC", "cik": "1", "fiscal_year": 2023, "period_end": "2023-12-31", "revenue": 150, "net_income": 10, "total_assets": 130, "operating_cash_flow": 20, "warnings": [], "fact_sources": {}},
        ]

        result = _add_trend_metrics(rows)
        self.assertEqual(result[1]["net_income_growth"], None)
        self.assertEqual(result[1]["net_income_change_usd"], 10)
        self.assertEqual(result[2]["revenue_growth"], None)
        self.assertEqual(result[2]["asset_growth"], None)
        self.assertEqual(result[2]["operating_cash_flow_growth"], None)
        self.assertEqual(result[2]["revenue_cagr_3y"], None)


if __name__ == "__main__":
    unittest.main()
