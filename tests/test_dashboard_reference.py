import json
import re
import unittest
from datetime import date
from pathlib import Path

from src.financial_analysis_agent.api import analyze_companies
from src.financial_analysis_agent.comparison import build_comparison_summary
from src.financial_analysis_agent.sec import SECClient
from src.financial_analysis_agent.validation import validate_analysis_rows


REFERENCE = Path(__file__).parent / "fixtures" / "finance_bi_dashboard_reference.json"
SEC_CACHE = Path(__file__).resolve().parents[1] / "data" / "cache" / "sec"
HAS_LOCAL_SEC_CACHE = (SEC_CACHE / "www.sec.gov_files_company_tickers_exchange.json.json").exists()


class DashboardRegressionTests(unittest.TestCase):
    def test_dashboard_company_values_and_combined_cards(self):
        reference = json.loads(REFERENCE.read_text(encoding="utf-8"))
        rows = []
        for item in reference["companies"]:
            revenue = item["revenue_usd_billions"] * 1_000_000_000
            net_income = item["net_income_usd_billions"] * 1_000_000_000
            assets = item["total_assets_usd_billions"] * 1_000_000_000
            liabilities = item["total_liabilities_usd_billions"] * 1_000_000_000
            operating_cash_flow = item["operating_cash_flow_usd_billions"] * 1_000_000_000
            rows.append({
                "schema_version": 1,
                "company": item["company"], "ticker": item["ticker"], "cik": item["cik"],
                "fiscal_year": item["fiscal_year"], "period_end": item["period_end"],
                "form": "10-K", "filed_date": item["filed_date"],
                "accession": item["accession"], "filing_url": item["filing_url"],
                "revenue": revenue, "net_income": net_income,
                "operating_cash_flow": operating_cash_flow,
                "total_assets": assets, "total_liabilities": liabilities,
                "total_equity": assets - liabilities,
                "net_profit_margin": net_income / revenue,
                "operating_cash_flow_margin": operating_cash_flow / revenue,
                "operating_cash_flow_to_net_income": operating_cash_flow / net_income,
                "liabilities_to_assets": liabilities / assets,
                "fact_sources": {}, "warnings": [], "validation_findings": [],
            })

        self.assertEqual(validate_analysis_rows(rows), [])
        summary = build_comparison_summary(rows)
        self.assertEqual(summary["company_count"], 6)
        total_revenue_billions = sum(row["revenue"] for row in rows) / 1_000_000_000
        total_income_billions = sum(row["net_income"] for row in rows) / 1_000_000_000
        total_assets = sum(row["total_assets"] for row in rows)
        total_liabilities = sum(row["total_liabilities"] for row in rows)
        total_margin_pct = 100 * sum(row["net_income"] for row in rows) / sum(row["revenue"] for row in rows)
        total_leverage_pct = 100 * total_liabilities / total_assets

        self.assertEqual(f"{total_revenue_billions / 1000:.2f}T", "2.31T")
        self.assertLessEqual(abs(total_income_billions - reference["dashboard_totals"]["net_income_usd_billions"]), 0.3)
        self.assertAlmostEqual(total_margin_pct, reference["dashboard_totals"]["net_profit_margin_pct"], delta=0.05)
        self.assertAlmostEqual(total_leverage_pct, reference["dashboard_totals"]["liabilities_to_assets_pct"], delta=0.05)
        self.assertEqual(summary["metric_leaders"]["revenue"]["highest"]["ticker"], "AMZN")
        self.assertEqual(summary["metric_leaders"]["net_profit_margin"]["highest"]["ticker"], "MSFT")
        self.assertEqual(summary["metric_leaders"]["liabilities_to_assets"]["lowest"]["ticker"], "MSFT")

        for item in reference["companies"]:
            row = next(candidate for candidate in rows if candidate["ticker"] == item["ticker"])
            self.assertAlmostEqual(row["net_profit_margin"] * 100, item["net_profit_margin_pct"], delta=0.05)
            self.assertAlmostEqual(row["liabilities_to_assets"] * 100, item["liabilities_to_assets_pct"], delta=0.05)

    @unittest.skipUnless(HAS_LOCAL_SEC_CACHE, "SEC cache is not checked in; live SEC access is intentionally avoided in CI.")
    def test_local_sec_cache_matches_dashboard_periods_and_displayed_values(self):
        reference = json.loads(REFERENCE.read_text(encoding="utf-8"))

        class OfflineSECClient(SECClient):
            def get_json(self, url):
                key = re.sub(r"[^A-Za-z0-9._-]", "_", url.removeprefix("https://"))
                path = self.cache_dir / f"{key}.json"
                if not path.exists():
                    raise RuntimeError(f"Missing SEC cache entry: {path.name}")
                return json.loads(path.read_text(encoding="utf-8"))

        rows = analyze_companies(
            [item["ticker"] for item in reference["companies"]],
            years=6,
            as_of_date=date(2026, 12, 17),
            client=OfflineSECClient("Offline dashboard-reference check contact@example.invalid"),
        )
        target_periods = {(item["ticker"], item["fiscal_year"]): item for item in reference["companies"]}
        selected = [row for row in rows if (row["ticker"], row["fiscal_year"]) in target_periods]
        self.assertEqual(len(selected), len(reference["companies"]))
        self.assertEqual(sum(len(row["validation_findings"]) for row in selected), 0)
        for row in selected:
            expected = target_periods[(row["ticker"], row["fiscal_year"])]
            self.assertEqual(row["period_end"], expected["period_end"])
            self.assertEqual(row["filing_url"], expected["filing_url"])
            for metric in ("revenue", "net_income", "operating_cash_flow", "total_assets", "total_liabilities"):
                expected_billions = expected[f"{metric}_usd_billions"]
                self.assertAlmostEqual(row[metric] / 1_000_000_000, expected_billions, delta=0.05)
            self.assertAlmostEqual(row["net_profit_margin"] * 100, expected["net_profit_margin_pct"], delta=0.05)
            self.assertAlmostEqual(row["liabilities_to_assets"] * 100, expected["liabilities_to_assets_pct"], delta=0.05)

        selected_summary = build_comparison_summary(selected)
        actual_revenue_t = sum(row["revenue"] for row in selected) / 1_000_000_000_000
        actual_net_income_b = sum(row["net_income"] for row in selected) / 1_000_000_000
        actual_margin = 100 * sum(row["net_income"] for row in selected) / sum(row["revenue"] for row in selected)
        actual_leverage = 100 * sum(row["total_liabilities"] for row in selected) / sum(row["total_assets"] for row in selected)
        self.assertEqual(f"{actual_revenue_t:.2f}T", "2.31T")
        self.assertAlmostEqual(actual_net_income_b, reference["dashboard_totals"]["net_income_usd_billions"], delta=0.06)
        self.assertAlmostEqual(actual_margin, reference["dashboard_totals"]["net_profit_margin_pct"], delta=0.05)
        self.assertAlmostEqual(actual_leverage, reference["dashboard_totals"]["liabilities_to_assets_pct"], delta=0.05)
        self.assertEqual(selected_summary["company_count"], 6)


if __name__ == "__main__":
    unittest.main()
