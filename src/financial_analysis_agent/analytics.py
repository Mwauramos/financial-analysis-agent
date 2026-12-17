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
LONG_TERM_DEBT_FALLBACK_TAGS = ("LongTermDebtCurrent", "LongTermDebtNoncurrent")
CAPEX_TAGS = ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"]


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
            periods = sorted(
                {
                    f"{candidate.get('start', 'instant')}..{candidate.get('end', 'unknown')}"
                    for candidate in candidates
                }
            )
            values = ", ".join(str(value) for value in sorted(unique_values))
            return None, (
                f"Ambiguous facts: tag={tag}; accession={filing['accession']}; "
                f"unit=USD; periods={', '.join(periods)}; values={values}"
            )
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
            sources[metric] = {key: fact.get(key) for key in ("tag", "unit", "start", "end", "accn", "filed", "form", "fp")}
        if warning:
            warnings.append(f"{metric}: {warning}")

    cost_of_revenue_fact, cost_of_revenue_warning = select_fact(
        companyfacts, ["CostOfRevenue", "CostOfGoodsAndServicesSold"], filing, instant=False
    )
    if cost_of_revenue_warning and "Ambiguous" in cost_of_revenue_warning:
        warnings.append(f"cost_of_revenue: {cost_of_revenue_warning}")
    values["cost_of_revenue"] = float(cost_of_revenue_fact["val"]) if cost_of_revenue_fact else None
    if cost_of_revenue_fact:
        sources["cost_of_revenue"] = {
            key: cost_of_revenue_fact.get(key)
            for key in ("tag", "unit", "start", "end", "accn", "filed", "form", "fp")
        }

    capex_fact, capex_warning = select_fact(companyfacts, CAPEX_TAGS, filing, instant=False)
    values["capital_expenditure_reported"] = float(capex_fact["val"]) if capex_fact else None
    values["capital_expenditure"] = abs(values["capital_expenditure_reported"]) if capex_fact else None
    if capex_fact:
        sources["capital_expenditure_reported"] = {
            key: capex_fact.get(key) for key in ("tag", "unit", "start", "end", "accn", "filed", "form", "fp")
        }
        sources["capital_expenditure"] = {
            "calculation": "abs(capital_expenditure_reported)",
            "reported_value": values["capital_expenditure_reported"],
            "tag": capex_fact["tag"],
            "unit": capex_fact["unit"],
            "start": capex_fact.get("start"),
            "end": capex_fact.get("end"),
            "accn": capex_fact.get("accn"),
        }
    else:
        warnings.append(f"capital_expenditure: {capex_warning}")

    liabilities_warning: str | None = None
    for metric, tags in INSTANT_TAGS.items():
        fact, warning = select_fact(companyfacts, tags, filing, instant=True)
        values[metric] = float(fact["val"]) if fact else None
        if fact:
            sources[metric] = {key: fact.get(key) for key in ("tag", "unit", "start", "end", "accn", "filed", "form")}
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

    interest_expense_fact, interest_expense_warning = select_fact(
        companyfacts, ["InterestExpenseNonoperating"], filing, instant=False
    )
    values["interest_expense_nonoperating"] = (
        float(interest_expense_fact["val"]) if interest_expense_fact else None
    )
    if interest_expense_fact:
        sources["interest_expense_nonoperating"] = {
            key: interest_expense_fact.get(key)
            for key in ("tag", "unit", "start", "end", "accn", "filed", "form", "fp")
        }

    long_term_debt_fact, long_term_debt_warning = select_fact(
        companyfacts, ["LongTermDebt"], filing, instant=True
    )
    values["long_term_debt"] = None
    if long_term_debt_fact:
        values["long_term_debt"] = float(long_term_debt_fact["val"])
        sources["long_term_debt"] = {
            key: long_term_debt_fact.get(key)
            for key in ("tag", "unit", "end", "accn", "filed", "form")
        }
    elif not (long_term_debt_warning and "Ambiguous" in long_term_debt_warning):
        debt_components: dict[str, dict[str, Any] | None] = {}
        component_warnings: dict[str, str | None] = {}
        for tag in LONG_TERM_DEBT_FALLBACK_TAGS:
            fact, warning = select_fact(companyfacts, [tag], filing, instant=True)
            debt_components[tag] = fact
            component_warnings[tag] = warning
        if all(debt_components.values()):
            values["long_term_debt"] = sum(float(debt_components[tag]["val"]) for tag in LONG_TERM_DEBT_FALLBACK_TAGS)
            sources["long_term_debt"] = {
                "calculation": "LongTermDebtCurrent + LongTermDebtNoncurrent",
                "inputs": list(LONG_TERM_DEBT_FALLBACK_TAGS),
                "component_sources": {
                    tag: {
                        key: debt_components[tag].get(key)
                        for key in ("tag", "unit", "end", "accn", "filed", "form")
                    }
                    for tag in LONG_TERM_DEBT_FALLBACK_TAGS
                },
                "unit": "USD",
                "end": filing["report_date"],
                "accn": filing["accession"],
            }
        else:
            missing_components = [tag for tag in LONG_TERM_DEBT_FALLBACK_TAGS if debt_components[tag] is None]
            long_term_debt_warning = f"No complete aggregate or current/noncurrent debt pair; missing or invalid: {', '.join(missing_components)}"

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
    long_term_debt = values["long_term_debt"]
    interest_expense = values["interest_expense_nonoperating"]
    total_equity = values["total_equity"]
    operating_cash_flow = values["operating_cash_flow"]
    capital_expenditure = values["capital_expenditure"]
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
    values["long_term_debt_to_equity"] = (
        long_term_debt / total_equity
        if long_term_debt is not None and total_equity is not None and total_equity > 0
        else None
    )
    values["operating_income_to_interest_coverage"] = (
        operating_income / abs(interest_expense)
        if operating_income is not None and interest_expense not in (None, 0)
        else None
    )
    values["free_cash_flow"] = (
        operating_cash_flow - capital_expenditure
        if operating_cash_flow is not None and capital_expenditure is not None
        else None
    )
    values["free_cash_flow_margin"] = (
        values["free_cash_flow"] / revenue
        if values["free_cash_flow"] is not None and revenue not in (None, 0)
        else None
    )
    values["operating_cash_flow_to_net_income"] = (
        operating_cash_flow / net_income
        if operating_cash_flow is not None and net_income not in (None, 0)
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
    if values["long_term_debt_to_equity"] is not None:
        sources["long_term_debt_to_equity"] = {
            "calculation": "long_term_debt / total_equity",
            "inputs": ["long_term_debt", "total_equity"],
            "unit": "ratio",
            "end": filing["report_date"],
            "accn": filing["accession"],
        }
    if values["operating_income_to_interest_coverage"] is not None:
        income_source = sources.get("operating_income", {})
        expense_source = sources.get("interest_expense_nonoperating", {})
        sources["operating_income_to_interest_coverage"] = {
            "calculation": "operating_income / abs(interest_expense_nonoperating)",
            "inputs": ["operating_income", "interest_expense_nonoperating"],
            "input_periods": {
                "operating_income": {key: income_source.get(key) for key in ("start", "end", "accn")},
                "interest_expense_nonoperating": {key: expense_source.get(key) for key in ("start", "end", "accn")},
            },
            "unit": "ratio",
            "accn": filing["accession"],
        }
    if values["free_cash_flow"] is not None:
        sources["free_cash_flow"] = {
            "calculation": "operating_cash_flow - capital_expenditure",
            "inputs": ["operating_cash_flow", "capital_expenditure"],
            "input_periods": {
                metric: {key: (sources.get(metric) or {}).get(key) for key in ("start", "end", "accn", "tag")}
                for metric in ("operating_cash_flow", "capital_expenditure")
            },
            "unit": "USD",
        }
    if values["free_cash_flow_margin"] is not None:
        sources["free_cash_flow_margin"] = {
            "calculation": "free_cash_flow / revenue",
            "inputs": ["free_cash_flow", "revenue"],
            "unit": "ratio",
            "end": filing["report_date"],
            "accn": filing["accession"],
        }
    if values["operating_cash_flow_to_net_income"] is not None:
        sources["operating_cash_flow_to_net_income"] = {
            "calculation": "operating_cash_flow / net_income",
            "inputs": ["operating_cash_flow", "net_income"],
            "unit": "ratio",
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
    if values["long_term_debt_to_equity"] is None:
        if total_equity is None:
            reason = "total equity unavailable"
        elif total_equity <= 0:
            reason = "total equity is zero or negative"
        else:
            reason = long_term_debt_warning or "long-term debt unavailable"
        warnings.append(f"long_term_debt_to_equity: {reason}")
    if values["operating_income_to_interest_coverage"] is None:
        if operating_income is None:
            reason = "operating income unavailable"
        elif interest_expense is None:
            reason = interest_expense_warning or "interest expense unavailable"
        else:
            reason = "interest expense is zero"
        warnings.append(f"operating_income_to_interest_coverage: {reason}")
    if values["free_cash_flow"] is None:
        warnings.append("free_cash_flow: operating cash flow or capital expenditure unavailable")
    if values["free_cash_flow_margin"] is None and revenue == 0:
        warnings.append("free_cash_flow_margin: revenue is zero")
    if values["operating_cash_flow_to_net_income"] is None and net_income == 0:
        warnings.append("operating_cash_flow_to_net_income: net income is zero")
    elif values["operating_cash_flow_to_net_income"] is not None and net_income < 0:
        warnings.append("operating_cash_flow_to_net_income: net income is negative; interpret the ratio cautiously")

    accession_compact = filing["accession"].replace("-", "")
    cik_compact = str(int(issuer["cik"]))
    filing_url = (
        f"https://www.sec.gov/Archives/edgar/data/{cik_compact}/"
        f"{accession_compact}/{filing['primary_document']}"
    )
    return {
        "schema_version": 1,
        "ticker": issuer.get("ticker", ""),
        "company": issuer.get("name", ""),
        "cik": issuer["cik"],
        "fiscal_year": filing.get("fiscal_year") or filing["report_date"][:4],
        "period_end": filing["report_date"],
        "form": filing["form"],
        "filed_date": filing["filed"],
        "accession": filing["accession"],
        "filing_url": filing_url,
        "amendment_available": bool(filing.get("amendment_available")),
        "submission_cik": issuer.get("submission_cik"),
        "companyfacts_cik": issuer.get("companyfacts_cik"),
        "submission_tickers": issuer.get("submission_tickers", []),
        **values,
        "fact_sources": sources,
        "warnings": warnings,
    }
