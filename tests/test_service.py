import unittest
import warnings

from starlette.exceptions import StarletteDeprecationWarning

warnings.filterwarnings(
    "ignore",
    message="Using `httpx` with `starlette.testclient` is deprecated.*",
    category=StarletteDeprecationWarning,
)
from fastapi.testclient import TestClient

from src.financial_analysis_agent.service import create_app


class LocalServiceTests(unittest.TestCase):
    def test_health_analysis_and_comparison_use_shared_engine(self):
        calls = []

        def analyzer(identifiers, *, years, as_of_date):
            calls.append((identifiers, years, as_of_date))
            return [{
                "schema_version": 1, "ticker": "ABC", "company": "Example Co", "cik": "1",
                "fiscal_year": 2025, "period_end": "2025-12-31", "form": "10-K",
                "filed_date": "2026-02-01", "accession": "acc", "filing_url": "https://www.sec.gov/example",
                "revenue": 100.0, "net_income": 10.0, "fact_sources": {}, "warnings": [],
                "validation_findings": [],
            }]

        client = TestClient(create_app(analyzer))
        self.assertEqual(client.get("/health").json()["status"], "ok")
        analysis = client.post("/analysis", json={"identifiers": ["ABC"], "years": 2}).json()
        self.assertEqual((analysis["schema_version"], analysis["row_count"]), (1, 1))
        comparison = client.post("/comparison", json={"identifiers": ["ABC"]}).json()
        self.assertEqual(comparison["company_count"], 1)
        family = client.post("/analysis/profitability", json={"identifiers": ["ABC"]}).json()
        self.assertEqual(family["family"], "profitability")
        self.assertIn("revenue", family["rows"][0]["metrics"])
        self.assertEqual(client.post("/analysis/not-a-family", json={"identifiers": ["ABC"]}).status_code, 404)
        self.assertEqual(len(calls), 4)

    def test_limits_invalid_symbols_and_sec_errors_are_structured(self):
        client = TestClient(create_app(lambda *_args, **_kwargs: (_ for _ in ()).throw(ValueError("Ticker not found"))))
        self.assertEqual(client.post("/analysis", json={"identifiers": ["BAD"]}).status_code, 422)
        self.assertEqual(client.post("/analysis", json={"identifiers": ["  "]}).status_code, 422)
        self.assertEqual(client.post("/analysis", json={"identifiers": [], "years": 99}).status_code, 422)
        upstream = TestClient(create_app(lambda *_args, **_kwargs: (_ for _ in ()).throw(RuntimeError("SEC timed out"))))
        response = upstream.post("/comparison", json={"identifiers": ["ABC"]})
        self.assertEqual(response.status_code, 502)
        self.assertIn("SEC data retrieval failed", response.json()["detail"])

    def test_public_mode_requires_bearer_auth_limits_requests_and_caps_work(self):
        calls = []

        def analyzer(identifiers, *, years, as_of_date):
            calls.append((identifiers, years))
            return []

        client = TestClient(
            create_app(
                analyzer,
                access_token="test-token",
                require_auth=True,
                rate_limit=3,
                max_public_identifiers=2,
                max_public_years=5,
            )
        )
        self.assertEqual(client.get("/health").status_code, 200)
        self.assertEqual(client.post("/analysis", json={"identifiers": ["ABC"]}).status_code, 401)
        headers = {"Authorization": "Bearer test-token"}
        too_many_companies = client.post(
            "/analysis", json={"identifiers": ["ABC", "DEF", "GHI"]}, headers=headers
        )
        self.assertEqual(too_many_companies.status_code, 422)
        too_many_years = client.post(
            "/analysis", json={"identifiers": ["ABC"], "years": 6}, headers=headers
        )
        self.assertEqual(too_many_years.status_code, 422)
        successful = client.post("/analysis", json={"identifiers": ["ABC"]}, headers=headers)
        self.assertEqual(successful.status_code, 200)
        limited = client.post("/analysis", json={"identifiers": ["ABC"]}, headers=headers)
        self.assertEqual(limited.status_code, 429)
        self.assertTrue(limited.headers.get("Retry-After"))
        self.assertEqual(calls, [(["ABC"], 5)])

    def test_public_mode_fails_closed_without_a_token(self):
        with self.assertRaisesRegex(RuntimeError, "API_ACCESS_TOKEN is required"):
            create_app(require_auth=True)


if __name__ == "__main__":
    unittest.main()
