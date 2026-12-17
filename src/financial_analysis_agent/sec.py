"""Small, cached client for SEC public company and XBRL fact APIs."""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


SEC_TICKERS_URL = "https://www.sec.gov/files/company_tickers_exchange.json"
SEC_SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"
SEC_COMPANYFACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"


class SECClient:
    """Fetch SEC JSON with a descriptive User-Agent and a local response cache."""

    def __init__(self, user_agent: str | None = None, cache_dir: Path | None = None) -> None:
        self.user_agent = user_agent or os.environ.get("SEC_USER_AGENT", "")
        if not self.user_agent.strip() or "@" not in self.user_agent:
            raise ValueError(
                "Set SEC_USER_AGENT to a descriptive value containing a contact email, "
                'for example: "Financial Analysis Agent contact@example.com".'
            )
        self.cache_dir = cache_dir or Path("data/cache/sec")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._last_request = 0.0

    def get_json(self, url: str) -> dict[str, Any]:
        cache_key = re.sub(r"[^A-Za-z0-9._-]", "_", url.removeprefix("https://"))
        cache_path = self.cache_dir / f"{cache_key}.json"
        if cache_path.exists():
            with cache_path.open("r", encoding="utf-8") as stream:
                return json.load(stream)

        # Keep automated traffic comfortably below the SEC's fair-access ceiling.
        wait = 0.2 - (time.monotonic() - self._last_request)
        if wait > 0:
            time.sleep(wait)
        request = Request(
            url,
            headers={"User-Agent": self.user_agent},
        )
        try:
            with urlopen(request, timeout=30) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError) as exc:
            raise RuntimeError(f"SEC request failed for {url}: {exc}") from exc
        self._last_request = time.monotonic()
        with cache_path.open("w", encoding="utf-8") as stream:
            json.dump(payload, stream)
        return payload

    def ticker_map(self) -> dict[str, dict[str, str]]:
        payload = self.get_json(SEC_TICKERS_URL)
        if isinstance(payload.get("data"), list):
            # The current exchange file returns positional rows without field names.
            fields = payload.get("fields") or ["cik", "name", "ticker", "exchange"]
            rows = [dict(zip(fields, row)) for row in payload["data"]]
        elif isinstance(payload, dict) and all(isinstance(row, dict) for row in payload.values()):
            rows = list(payload.values())
        else:
            raise ValueError("Unexpected SEC ticker-list response format.")

        result: dict[str, dict[str, str]] = {}
        for row in rows:
            ticker = str(row.get("ticker", "")).upper()
            cik = row.get("cik") or row.get("cik_str")
            name = row.get("name") or row.get("title") or ""
            if ticker and cik is not None:
                result[ticker] = {"cik": str(cik).zfill(10), "name": str(name)}
        return result

    def issuer(
        self,
        cik: str,
        years: int = 5,
        as_of_date: str | None = None,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        normalized = str(int(cik)).zfill(10)
        submissions = self.get_json(SEC_SUBMISSIONS_URL.format(cik=normalized))
        recent = submissions.get("filings", {}).get("recent", {})
        recent_count = len(recent.get("form", []))
        cutoff = as_of_date or "9999-12-31"
        annual_count = sum(
            form == "10-K" and filing_date <= cutoff
            for form, filing_date in zip(recent.get("form", []), recent.get("filingDate", []))
        )
        keys = ("form", "filingDate", "reportDate", "accessionNumber", "primaryDocument", "fy", "fp")
        for archive in submissions.get("filings", {}).get("files", []):
            if annual_count >= years:
                break
            archived = self.get_json(f"https://data.sec.gov/submissions/{archive['name']}")
            archive_count = len(archived.get("form", []))
            for key in keys:
                if key not in recent:
                    recent[key] = [None] * recent_count
                recent[key].extend(archived.get(key, [None] * archive_count))
            annual_count += sum(
                form == "10-K" and filing_date <= cutoff
                for form, filing_date in zip(archived.get("form", []), archived.get("filingDate", []))
            )
        companyfacts = self.get_json(SEC_COMPANYFACTS_URL.format(cik=normalized))
        return submissions, companyfacts


def resolve_issuer(value: str, ticker_map: dict[str, dict[str, str]]) -> dict[str, str]:
    """Resolve a ticker or numeric CIK to the SEC's zero-padded CIK."""
    cleaned = value.strip()
    if cleaned.isdigit():
        return {"cik": str(int(cleaned)).zfill(10), "ticker": "", "name": ""}
    issuer = ticker_map.get(cleaned.upper())
    if issuer is None:
        raise ValueError(f"Ticker not found in the SEC ticker list: {value}")
    return {"cik": issuer["cik"], "ticker": cleaned.upper(), "name": issuer["name"]}
