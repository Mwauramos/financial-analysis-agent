"""Annual filing selection and financial metric calculations."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any


FLOW_TAGS = {
    "revenue": [
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Revenues",
    ],
    "net_income": ["NetIncomeLoss"],
    "operating_cash_flow": ["NetCashProvidedByUsedInOperatingActivities"],
    "operating_income": ["OperatingIncomeLoss"],
}
INSTANT_TAGS = {
    "total_assets": ["Assets"],
    "total_liabilities": ["Liabilities"],
    "assets_current": ["AssetsCurrent"],
    "liabilities_current": ["LiabilitiesCurrent"],
    "cash_and_cash_equivalents": ["CashAndCashEquivalentsAtCarryingValue"],
}
EQUITY_TAGS = [
    "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
    "StockholdersEquity",
]
FLOW_TAGS["gross_profit"] = ["GrossProfit"]
INSTANT_TAGS["total_equity"] = EQUITY_TAGS
QUICK_ASSET_TAGS = {
    "accounts_receivable_current": ["AccountsReceivableNetCurrent"],
    "short_term_investments": ["ShortTermInvestments"],
}


def annual_filings(submissions: dict[str, Any], years: int, as_of_date: date) -> list[dict[str, Any]]:
    """Return up to `years` latest original 10-Ks, one per report-period end."""
    recent = submissions.get("filings", {}).get("recent", {})
    filings: dict[str, dict[str, Any]] = {}
    amended_periods: set[str] = set()
    count = len(recent.get("form", []))
    for i in range(count):
        form = recent["form"][i]
        filed = recent["filingDate"][i]
        report_date = recent.get("reportDate", [""] * count)[i]
        if form not in ("10-K", "10-K/A") or not report_date or filed > as_of_date.isoformat():
            continue
        if form == "10-K/A":
            amended_periods.add(report_date)
            continue
        row = {
            "form": form,
            "filed": filed,
            "report_date": report_date,
            "accession": recent["accessionNumber"][i],
            "primary_document": recent.get("primaryDocument", [""] * count)[i],
            "fiscal_year": recent.get("fy", [None] * count)[i],
            "fiscal_period": recent.get("fp", [""] * count)[i],
        }
        if row["fiscal_period"] not in ("FY", "", None):
            continue
        previous = filings.get(report_date)
        if previous is None or row["filed"] > previous["filed"]:
            filings[report_date] = row
    for report_date, filing in filings.items():
        filing["amendment_available"] = report_date in amended_periods
    return sorted(filings.values(), key=lambda item: item["report_date"], reverse=True)[:years]


def _facts_for_tag(companyfacts: dict[str, Any], tag: str) -> dict[str, Any] | None:
    return companyfacts.get("facts", {}).get("us-gaap", {}).get(tag)


def select_fact(
    companyfacts: dict[str, Any],
    tags: list[str],
    filing: dict[str, Any],
    *,
    instant: bool,
) -> tuple[dict[str, Any] | None, str | None]:
    """Select a unique USD fact from the chosen 10-K and exact period end.

    Ambiguous values are surfaced as warnings rather than silently summed.
    """
    for tag in tags:
        concept = _facts_for_tag(companyfacts, tag)
        if concept is None:
            continue
        candidates: list[dict[str, Any]] = []
        for unit, rows in concept.get("units", {}).items():
            if unit != "USD":
                continue
            for fact in rows:
                if fact.get("accn") != filing["accession"]:
                    continue
                if fact.get("form") != filing["form"] or fact.get("end") != filing["report_date"]:
                    continue
                if instant:
                    if fact.get("start"):
                        continue
                else:
                    start = fact.get("start")
                    if not start or fact.get("fp") != "FY":
                        continue
                    duration = (
                        datetime.fromisoformat(fact["end"]).date()
                        - datetime.fromisoformat(start).date()
                    ).days
                    if not 350 <= duration <= 380:
                        continue
                candidates.append({**fact, "tag": tag, "unit": unit})
        if not candidates:
            continue

        unique_values = {candidate["val"] for candidate in candidates}
        if len(unique_values) > 1:
            return None, f"Ambiguous values for {tag} in filing {filing['accession']}"
        candidates.sort(key=lambda row: row.get("filed", ""), reverse=True)
        return candidates[0], None
    return None, f"No matching annual fact for any of: {', '.join(tags)}"


def analyze_filing(
    companyfacts: dict[str, Any],
    filing: dict[str, Any],
    issuer: dict[str, str],
) -> dict[str, Any]:
    warnings: list[str] = []
    if filing.get("amendment_available"):
        warnings.append("A later 10-K/A exists for this period; amendment values are not applied in the MVP")
    sources: dict[str, dict[str, Any]] = {}
    values: dict[str, float | None] = {}

    for metric, tags in FLOW_TAGS.items():
        fact, warning = select_fact(companyfacts, tags, filing, instant=False)
        values[metric] = float(fact["val"]) if fact else None
        if fact:
            sources[metric] = {key: fact.get(key) for key in ("tag", "unit", "start", "end", "accn", "filed")}
        if warning:
            warnings.append(f"{metric}: {warning}")

    liabilities_warning: str | None = None
    for metric, tags in INSTANT_TAGS.items():
        fact, warning = select_fact(companyfacts, tags, filing, instant=True)
        values[metric] = float(fact["val"]) if fact else None
        if fact:
            sources[metric] = {key: fact.get(key) for key in ("tag", "unit", "start", "end", "accn", "filed")}
        if metric == "total_liabilities":
            liabilities_warning = warning
        if warning and metric != "total_liabilities":
            warnings.append(f"{metric}: {warning}")

    optional_fact_warnings: dict[str, str | None] = {}
    for metric, tags in QUICK_ASSET_TAGS.items():
        fact, warning = select_fact(companyfacts, tags, filing, instant=True)
        values[metric] = float(fact["val"]) if fact else None
        optional_fact_warnings[metric] = warning
        if fact:
            sources[metric] = {key: fact.get(key) for key in ("tag", "unit", "start", "end", "accn", "filed")}

    if values["total_liabilities"] is None:
        if liabilities_warning and "Ambiguous" in liabilities_warning:
            warnings.append(f"total_liabilities: {liabilities_warning}")
        else:
            equity, equity_warning = select_fact(companyfacts, EQUITY_TAGS, filing, instant=True)
            if equity and values["total_assets"] is not None:
                values["total_liabilities"] = values["total_assets"] - float(equity["val"])
                sources["total_liabilities"] = {
                    "calculation": "total_assets - equity",
                    "equity_tag": equity["tag"],
                    "equity_value": float(equity["val"]),
                    "unit": equity["unit"],
                    "end": equity.get("end"),
                    "accn": equity.get("accn"),
                }
            else:
                detail = f"; {equity_warning}" if equity_warning else ""
                warnings.append(f"total_liabilities: direct liabilities and usable equity fallback unavailable{detail}")

    revenue = values["revenue"]
    net_income = values["net_income"]
    assets = values["total_assets"]
    liabilities = values["total_liabilities"]
    current_assets = values["assets_current"]
    current_liabilities = values["liabilities_current"]
    cash = values["cash_and_cash_equivalents"]
    operating_income = values["operating_income"]
    receivables = values["accounts_receivable_current"]
    short_term_investments = values["short_term_investments"]
    values["net_profit_margin"] = net_income / revenue if revenue not in (None, 0) and net_income is not None else None
    values["gross_profit_margin"] = values["gross_profit"] / revenue if revenue not in (None, 0) and values["gross_profit"] is not None else None
    values["operating_cash_flow_margin"] = values["operating_cash_flow"] / revenue if revenue not in (None, 0) and values["operating_cash_flow"] is not None else None
    values["operating_profit_margin"] = operating_income / revenue if revenue not in (None, 0) and operating_income is not None else None
    values["liabilities_to_assets"] = liabilities / assets if assets not in (None, 0) and liabilities is not None else None
    values["current_ratio"] = current_assets / current_liabilities if current_liabilities not in (None, 0) and current_assets is not None else None
    values["working_capital"] = current_assets - current_liabilities if current_assets is not None and current_liabilities is not None else None
    values["cash_ratio"] = cash / current_liabilities if cash is not None and current_liabilities not in (None, 0) else None
    quick_asset_values = (cash, receivables, short_term_investments)
    values["quick_assets"] = sum(quick_asset_values) if all(value is not None for value in quick_asset_values) else None
    values["quick_ratio"] = (
        values["quick_assets"] / current_liabilities
        if values["quick_assets"] is not None and current_liabilities not in (None, 0)
        else None
    )

    if values["working_capital"] is not None:
        sources["working_capital"] = {
            "calculation": "assets_current - liabilities_current",
            "inputs": ["assets_current", "liabilities_current"],
            "unit": "USD",
            "end": filing["report_date"],
            "accn": filing["accession"],
        }
    if values["quick_assets"] is not None:
        sources["quick_assets"] = {
            "calculation": "cash_and_cash_equivalents + accounts_receivable_current + short_term_investments",
            "inputs": ["cash_and_cash_equivalents", "accounts_receivable_current", "short_term_investments"],
            "unit": "USD",
            "end": filing["report_date"],
            "accn": filing["accession"],
        }

    if values["current_ratio"] is None:
        warnings.append("current_ratio: current assets or current liabilities unavailable")
    if values["cash_ratio"] is None:
        warnings.append("cash_ratio: cash and cash equivalents or nonzero current liabilities unavailable")
    if values["quick_ratio"] is None:
        missing_inputs = [
            metric for metric in ("cash_and_cash_equivalents", "accounts_receivable_current", "short_term_investments")
            if values[metric] is None
        ]
        reason = "zero current liabilities" if current_liabilities == 0 else f"missing required inputs: {', '.join(missing_inputs)}"
        ambiguity = [
            optional_fact_warnings[metric]
            for metric in QUICK_ASSET_TAGS
            if optional_fact_warnings.get(metric) and "Ambiguous" in optional_fact_warnings[metric]
        ]
        if ambiguity:
            reason += "; " + "; ".join(ambiguity)
        warnings.append(f"quick_ratio: {reason}")

    accession_compact = filing["accession"].replace("-", "")
    cik_compact = str(int(issuer["cik"]))
    filing_url = (
        f"https://www.sec.gov/Archives/edgar/data/{cik_compact}/"
        f"{accession_compact}/{filing['primary_document']}"
    )
    return {
        "ticker": issuer.get("ticker", ""),
        "company": issuer.get("name", ""),
        "cik": issuer["cik"],
        "fiscal_year": filing.get("fiscal_year") or filing["report_date"][:4],
        "period_end": filing["report_date"],
        "form": filing["form"],
        "filed_date": filing["filed"],
        "accession": filing["accession"],
        "filing_url": filing_url,
        **values,
        "fact_sources": sources,
        "warnings": warnings,
    }
