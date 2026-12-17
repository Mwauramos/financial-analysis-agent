import unittest
from datetime import date

from src.financial_analysis_agent.api import analyze_companies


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

    def test_empty_identifiers_and_invalid_year_count_fail_early(self):
        with self.assertRaisesRegex(ValueError, "at least one"):
            analyze_companies([])
        with self.assertRaisesRegex(ValueError, "at least 1"):
            analyze_companies(["ABC"], years=0)


if __name__ == "__main__":
    unittest.main()
