import unittest
from datetime import date

from src.financial_analysis_agent.analytics import analyze_filing, annual_filings, select_fact
from src.financial_analysis_agent.sec import SECClient


class AnnualFilingTests(unittest.TestCase):
    def test_selects_latest_original_annual_filings_and_respects_as_of_date(self):
        submissions = {
            "filings": {
                "recent": {
                    "form": ["10-K", "10-Q", "10-K/A", "10-K"],
                    "filingDate": ["2024-02-01", "2024-05-01", "2025-02-10", "2025-02-01"],
                    "reportDate": ["2023-12-31", "2024-03-31", "2024-12-31", "2024-12-31"],
                    "accessionNumber": ["a", "b", "c", "d"],
                    "primaryDocument": ["a.htm", "b.htm", "c.htm", "d.htm"],
                    "fy": [2023, 2024, 2024, 2024],
                    "fp": ["FY", "Q1", "FY", "FY"],
                }
            }
        }
        filings = annual_filings(submissions, 5, date(2025, 2, 5))
        self.assertEqual([item["accession"] for item in filings], ["d", "a"])
        self.assertFalse(filings[0]["amendment_available"])
        later_filings = annual_filings(submissions, 5, date(2025, 2, 12))
        self.assertTrue(later_filings[0]["amendment_available"])

    def test_sec_ticker_map_parses_current_positional_exchange_feed(self):
        client = object.__new__(SECClient)
        client.get_json = lambda _url: {"data": [[320193, "Apple Inc.", "AAPL", "Nasdaq"]]}
        self.assertEqual(client.ticker_map()["AAPL"], {"cik": "0000320193", "name": "Apple Inc."})

    def test_issuer_fetches_historical_submission_files_when_recent_history_is_short(self):
        client = object.__new__(SECClient)
        responses = {
            "https://data.sec.gov/submissions/CIK0000000001.json": {
                "filings": {
                    "recent": {
                        "form": ["10-K"], "filingDate": ["2025-02-01"], "reportDate": ["2024-12-31"],
                        "accessionNumber": ["recent"], "primaryDocument": ["recent.htm"],
                    },
                    "files": [{"name": "CIK0000000001-submissions-001.json"}],
                }
            },
            "https://data.sec.gov/submissions/CIK0000000001-submissions-001.json": {
                "form": ["10-K", "10-K"], "filingDate": ["2024-02-01", "2023-02-01"],
                "reportDate": ["2023-12-31", "2022-12-31"], "accessionNumber": ["old1", "old2"],
                "primaryDocument": ["old1.htm", "old2.htm"],
            },
            "https://data.sec.gov/api/xbrl/companyfacts/CIK0000000001.json": {"facts": {"us-gaap": {}}},
        }
        client.get_json = lambda url: responses[url]
        submissions, _ = client.issuer("0000000001", years=2, as_of_date="2025-12-31")
        filings = annual_filings(submissions, 2, date(2025, 12, 31))
        self.assertEqual([filing["accession"] for filing in filings], ["recent", "old1"])


class FactSelectionTests(unittest.TestCase):
    def test_annual_flow_fact_excludes_ytd_and_requires_filing_accession(self):
        filing = {"accession": "annual", "form": "10-K", "report_date": "2024-12-31"}
        facts = {
            "facts": {
                "us-gaap": {
                    "Revenues": {
                        "units": {
                            "USD": [
                                {"val": 50, "accn": "annual", "form": "10-K", "end": "2024-12-31", "start": "2024-01-01", "fp": "FY", "filed": "2025-02-01"},
                                {"val": 38, "accn": "annual", "form": "10-K", "end": "2024-12-31", "start": "2024-04-01", "fp": "FY", "filed": "2025-02-01"},
                                {"val": 999, "accn": "other", "form": "10-K", "end": "2024-12-31", "start": "2024-01-01", "fp": "FY", "filed": "2025-02-02"},
                            ]
                        }
                    }
                }
            }
        }
        fact, warning = select_fact(facts, ["Revenues"], filing, instant=False)
        self.assertIsNone(warning)
        self.assertEqual(fact["val"], 50)

    def test_conflicting_facts_are_reported_as_ambiguous(self):
        filing = {"accession": "annual", "form": "10-K", "report_date": "2024-12-31"}
        facts = {"facts": {"us-gaap": {"Assets": {"units": {"USD": [
            {"val": 100, "accn": "annual", "form": "10-K", "end": "2024-12-31", "filed": "2025-02-01"},
            {"val": 110, "accn": "annual", "form": "10-K", "end": "2024-12-31", "filed": "2025-02-01"},
        ]}}}}}
        fact, warning = select_fact(facts, ["Assets"], filing, instant=True)
        self.assertIsNone(fact)
        self.assertIn("Ambiguous", warning)
        self.assertIn("tag=Assets", warning)
        self.assertIn("accession=annual", warning)
        self.assertIn("unit=USD", warning)
        self.assertIn("instant..2024-12-31", warning)
        self.assertIn("values=100, 110", warning)

    def test_metrics_keep_ratio_names_and_sources_explicit(self):
        filing = {
            "accession": "annual", "form": "10-K", "report_date": "2024-12-31",
            "filed": "2025-02-01", "fiscal_year": 2024, "primary_document": "annual.htm",
        }
        companyfacts = {"facts": {"us-gaap": {}}}
        duration = {"start": "2024-01-01", "end": "2024-12-31", "accn": "annual", "form": "10-K", "fp": "FY", "filed": "2025-02-01"}
        instant = {"end": "2024-12-31", "accn": "annual", "form": "10-K", "filed": "2025-02-01"}
        values = {
            "RevenueFromContractWithCustomerExcludingAssessedTax": (200, duration),
            "NetIncomeLoss": (50, duration),
            "NetCashProvidedByUsedInOperatingActivities": (60, duration),
            "OperatingIncomeLoss": (70, duration),
            "InterestExpenseNonoperating": (-10, duration),
            "PaymentsToAcquirePropertyPlantAndEquipment": (-20, duration),
            "GrossProfit": (80, duration),
            "Assets": (300, instant),
            "Liabilities": (180, instant),
            "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest": (120, instant),
            "AssetsCurrent": (120, instant),
            "LiabilitiesCurrent": (80, instant),
            "CashAndCashEquivalentsAtCarryingValue": (40, instant),
            "AccountsReceivableNetCurrent": (25, instant),
            "ShortTermInvestments": (15, instant),
            "LongTermDebt": (60, instant),
            "LongTermDebtCurrent": (10, instant),
            "LongTermDebtNoncurrent": (40, instant),
        }
        for tag, (value, period) in values.items():
            companyfacts["facts"]["us-gaap"][tag] = {"units": {"USD": [{**period, "val": value}]}}

        row = analyze_filing(companyfacts, filing, {"ticker": "ABC", "name": "Example Co", "cik": "0000000001"})
        self.assertEqual(row["revenue"], 200)
        self.assertEqual(row["net_profit_margin"], 0.25)
        self.assertEqual(row["liabilities_to_assets"], 0.6)
        self.assertEqual(row["current_ratio"], 1.5)
        self.assertEqual(row["operating_profit_margin"], 0.35)
        self.assertEqual(row["working_capital"], 40)
        self.assertEqual(row["cash_ratio"], 0.5)
        self.assertEqual(row["quick_assets"], 80)
        self.assertEqual(row["quick_ratio"], 1.0)
        self.assertEqual(row["long_term_debt_to_equity"], 0.5)
        self.assertEqual(row["long_term_debt"], 60)
        self.assertEqual(row["operating_income_to_interest_coverage"], 7.0)
        self.assertEqual(row["capital_expenditure_reported"], -20)
        self.assertEqual(row["capital_expenditure"], 20)
        self.assertEqual(row["free_cash_flow"], 40)
        self.assertEqual(row["free_cash_flow_margin"], 0.2)
        self.assertEqual(row["operating_cash_flow_to_net_income"], 1.2)
        self.assertEqual(row["fact_sources"]["revenue"]["tag"], "RevenueFromContractWithCustomerExcludingAssessedTax")
        self.assertEqual(row["warnings"], [])

    def test_long_term_debt_uses_current_and_noncurrent_fallback_as_a_pair(self):
        filing = {
            "accession": "annual", "form": "10-K", "report_date": "2024-12-31",
            "filed": "2025-02-01", "fiscal_year": 2024, "primary_document": "annual.htm",
        }
        instant = {"end": "2024-12-31", "accn": "annual", "form": "10-K", "filed": "2025-02-01"}
        companyfacts = {"facts": {"us-gaap": {
            "LongTermDebtCurrent": {"units": {"USD": [{**instant, "val": 10}]}},
            "LongTermDebtNoncurrent": {"units": {"USD": [{**instant, "val": 40}]}},
            "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest": {
                "units": {"USD": [{**instant, "val": 100}]}
            },
        }}}

        row = analyze_filing(companyfacts, filing, {"ticker": "ABC", "name": "Example Co", "cik": "0000000001"})
        self.assertEqual(row["long_term_debt"], 50)
        self.assertEqual(row["long_term_debt_to_equity"], 0.5)
        self.assertEqual(row["fact_sources"]["long_term_debt"]["calculation"], "LongTermDebtCurrent + LongTermDebtNoncurrent")
        self.assertFalse(any("long_term_debt_to_equity:" in warning for warning in row["warnings"]))

    def test_capex_uses_productive_assets_fallback_and_normalizes_sign(self):
        filing = {
            "accession": "annual", "form": "10-K", "report_date": "2024-12-31",
            "filed": "2025-02-01", "fiscal_year": 2024, "primary_document": "annual.htm",
        }
        duration = {"start": "2024-01-01", "end": "2024-12-31", "accn": "annual", "form": "10-K", "fp": "FY", "filed": "2025-02-01"}
        companyfacts = {"facts": {"us-gaap": {
            "PaymentsToAcquireProductiveAssets": {"units": {"USD": [{**duration, "val": 12}]}}
        }}}

        row = analyze_filing(companyfacts, filing, {"ticker": "ABC", "name": "Example Co", "cik": "0000000001"})
        self.assertEqual(row["capital_expenditure_reported"], 12)
        self.assertEqual(row["capital_expenditure"], 12)
        self.assertEqual(row["fact_sources"]["capital_expenditure"]["tag"], "PaymentsToAcquireProductiveAssets")

    def test_liabilities_fallback_is_auditable_without_false_missing_tag_warning(self):
        filing = {
            "accession": "annual", "form": "10-K", "report_date": "2024-12-31",
            "filed": "2025-02-01", "fiscal_year": 2024, "primary_document": "annual.htm",
        }
        instant = {"end": "2024-12-31", "accn": "annual", "form": "10-K", "filed": "2025-02-01"}
        companyfacts = {"facts": {"us-gaap": {
            "Assets": {"units": {"USD": [{**instant, "val": 300}]}},
            "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest": {
                "units": {"USD": [{**instant, "val": 120}]}
            },
        }}}
        row = analyze_filing(companyfacts, filing, {"ticker": "ABC", "name": "Example Co", "cik": "0000000001"})
        self.assertEqual(row["total_liabilities"], 180)
        self.assertEqual(row["fact_sources"]["total_liabilities"]["equity_value"], 120)
        self.assertFalse(any("total_liabilities:" in warning for warning in row["warnings"]))

    def test_missing_flow_fact_is_null_and_has_a_specific_warning(self):
        filing = {"accession": "annual", "form": "10-K", "report_date": "2024-12-31"}
        fact, warning = select_fact({"facts": {"us-gaap": {}}}, ["Revenue"], filing, instant=False)
        self.assertIsNone(fact)
        self.assertIn("No matching annual fact", warning)


if __name__ == "__main__":
    unittest.main()
