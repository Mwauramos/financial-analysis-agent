import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.error import URLError

from src.financial_analysis_agent.sec import SECClient, resolve_issuer


class SECClientTests(unittest.TestCase):
    def test_requires_a_contact_email_in_the_user_agent(self):
        with patch.dict(os.environ, {"SEC_USER_AGENT": ""}):
            with self.assertRaisesRegex(ValueError, "contact email"):
                SECClient()

    def test_successful_response_is_cached_and_reused(self):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = b'{"ok": true}'
        with tempfile.TemporaryDirectory() as temp_dir:
            client = SECClient("Financial Analysis Agent analyst@example.com", Path(temp_dir))
            with patch("src.financial_analysis_agent.sec.urlopen", return_value=response) as urlopen:
                first = client.get_json("https://data.sec.gov/example.json")
                second = client.get_json("https://data.sec.gov/example.json")
            self.assertEqual(first, {"ok": True})
            self.assertEqual(second, first)
            urlopen.assert_called_once()

    def test_network_errors_are_reported_with_the_requested_url(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            client = SECClient("Financial Analysis Agent analyst@example.com", Path(temp_dir))
            with patch("src.financial_analysis_agent.sec.urlopen", side_effect=URLError("offline")):
                with self.assertRaisesRegex(RuntimeError, "https://data.sec.gov/example.json"):
                    client.get_json("https://data.sec.gov/example.json")

    def test_resolves_numeric_cik_and_rejects_unknown_tickers(self):
        self.assertEqual(resolve_issuer("21344", {})["cik"], "0000021344")
        with self.assertRaisesRegex(ValueError, "Ticker not found"):
            resolve_issuer("NOTREAL", {})


if __name__ == "__main__":
    unittest.main()
