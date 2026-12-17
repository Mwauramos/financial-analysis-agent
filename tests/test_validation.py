import unittest

from src.financial_analysis_agent.validation import validate_analysis_rows


def balanced_row(**changes):
    row = {
        "ticker": "ABC", "company": "Example Co", "cik": "0000000001",
        "fiscal_year": 2025, "period_end": "2025-12-31", "form": "10-K",
        "filed_date": "2026-02-01", "accession": "acc", "filing_url": "https://sec.gov/filing",
        "revenue": 100.0, "net_income": 10.0, "gross_profit": 40.0,
        "operating_cash_flow": 20.0, "total_assets": 100.0,
        "capital_expenditure": 5.0, "capital_expenditure_reported": -5.0,
        "free_cash_flow": 15.0, "free_cash_flow_margin": 0.15,
        "operating_cash_flow_to_net_income": 2.0,
        "total_liabilities": 60.0, "total_equity": 40.0,
        "assets_current": 50.0, "liabilities_current": 25.0,
        "net_profit_margin": 0.1, "gross_profit_margin": 0.4,
        "operating_cash_flow_margin": 0.2, "liabilities_to_assets": 0.6,
        "current_ratio": 2.0,
    }
    row.update(changes)
    return row


class FinancialValidationTests(unittest.TestCase):
    def test_consistent_statement_and_ratios_have_no_findings(self):
        self.assertEqual(validate_analysis_rows([balanced_row()]), [])

    def test_reports_duplicate_period_and_balance_sheet_mismatch(self):
        row = balanced_row(total_equity=20.0)
        findings = validate_analysis_rows([row, balanced_row()])
        codes = {finding["code"] for finding in findings}
        self.assertIn("duplicate_company_period", codes)
        self.assertIn("balance_sheet_not_balanced", codes)

    def test_reports_ratio_mismatch_and_missing_provenance(self):
        findings = validate_analysis_rows([balanced_row(net_profit_margin=0.2, filing_url="")])
        codes = {finding["code"] for finding in findings}
        self.assertIn("ratio_recalculation_mismatch", codes)
        self.assertIn("missing_provenance", codes)

    def test_checks_identity_fact_period_units_amendments_and_statements(self):
        row = balanced_row(
            submission_cik="0000000002", companyfacts_cik="0000000001",
            submission_tickers=["XYZ"], form="10-Q", amendment_available=True,
            fact_sources={"revenue": {
                "tag": "Revenues", "unit": "EUR", "accn": "wrong", "end": "2024-12-31",
                "form": "10-K", "start": "2024-07-01", "fp": "Q3",
            }},
            cost_of_revenue=50.0,
        )
        findings = validate_analysis_rows([row])
        codes = {finding["code"] for finding in findings}
        self.assertTrue({
            "cik_identity_mismatch", "ticker_identity_mismatch", "unexpected_filing_form",
            "later_amendment_available", "fact_accession_mismatch", "fact_period_end_mismatch",
            "fact_filing_form_mismatch", "unsupported_monetary_unit", "incomplete_annual_duration",
            "gross_profit_statement_mismatch",
        }.issubset(codes))
        self.assertTrue(all({"severity", "ticker", "period_end", "accession", "code", "message"}.issubset(item) for item in findings))

    def test_reports_fiscal_year_gap(self):
        findings = validate_analysis_rows([
            balanced_row(fiscal_year=2022, period_end="2022-12-31"),
            balanced_row(fiscal_year=2024, period_end="2024-12-31"),
        ])
        gap = next(item for item in findings if item["code"] == "fiscal_year_gap")
        self.assertIn("skips 1 year", gap["message"])


if __name__ == "__main__":
    unittest.main()
