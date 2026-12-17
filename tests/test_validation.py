import unittest

from src.financial_analysis_agent.validation import validate_analysis_rows


def balanced_row(**changes):
    row = {
        "ticker": "ABC", "company": "Example Co", "cik": "0000000001",
        "period_end": "2025-12-31", "accession": "acc", "filing_url": "https://sec.gov/filing",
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


if __name__ == "__main__":
    unittest.main()
