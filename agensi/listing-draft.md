# Agensi listing draft

## Price

Free

## Name

SEC Company Financial Analysis

## Summary

Compare US public companies using annual SEC filings, traceable accounting metrics, growth trends, data-quality checks, and ready-to-share reports.

## What it does

- Retrieves original annual 10-K filing facts for the companies you choose
- Calculates profitability, liquidity, leverage, cash-flow, return, and growth measures
- Compares company histories while showing each issuer's fiscal period
- Flags missing, ambiguous, inconsistent, or amended filing data
- Creates source-linked CSV, JSON, Markdown, Excel, PDF, and trend-chart outputs

## Who it's for

- Analysts who need a repeatable first-pass comparison across public companies
- Students who want to inspect how SEC filing data supports financial ratios
- Business teams preparing a traceable annual financial review

## Description

### The problem it solves

Comparing annual financial statements by hand takes time, and a ratio without its source period is hard to check. This skill turns selected annual SEC facts into a consistent, source-linked comparison.

### How it works

The skill calls a deterministic Python analysis engine. The engine selects facts from each company's original 10-K, calculates metrics, checks data consistency, and writes a report. The AI explains the returned values and cites the SEC filing; it does not calculate or invent financial facts.

### Frameworks and tools

Python, SEC EDGAR Company Facts and Submissions data, Excel and PDF reporting, and an AI agent that can run local Python scripts.

### Why this beats prompting it yourself

The calculations, fact selection, period rules, missing-value behavior, and source capture are explicit and repeatable. An ordinary prompt can describe a ratio; this workflow checks the underlying accession, fiscal period, units, and input facts before returning the result.

### Use cases

- Compare profitability, cash flow, leverage, and liquidity across selected issuers.
- Review revenue, asset, or operating cash-flow growth over consecutive fiscal years.
- Create a workbook or PDF whose values link back to SEC filings.

### Known limitations

The analysis covers US GAAP standard facts in original annual 10-K filings. Company-specific taxonomy facts may be absent. Fiscal year ends differ between issuers. This is descriptive analysis, not investment advice or a forecast. Users need Python 3.10+, Git, internet access to SEC EDGAR, and a `SEC_USER_AGENT` contact email.

## See it in action

**Request:** “Compare Microsoft and Apple in their latest available annual filings. Show revenue, net profit margin, liabilities to assets, operating cash flow, and filing dates.”

**Example response:**

Microsoft's FY2026 10-K, for the year ended 30 June 2026, reported revenue of about $331.84 billion. Net profit margin was 40.31%, liabilities to assets was 41.67%, and operating cash flow was about $182.94 billion. The SEC filing used for that row is `https://www.sec.gov/Archives/edgar/data/789019/000119312526323660/msft-20260630.htm`.

Apple's FY2026 10-K, for the year ended 26 September 2026, reported revenue of about $478.83 billion and net profit margin of 27.60%. Its fiscal year ends nearly three months after Microsoft's, so these latest-reported snapshots are not same-date observations. The source filing is `https://www.sec.gov/Archives/edgar/data/320193/000032019326000026/aapl-20260926.htm`.

These figures describe reported filings. The comparison does not adjust for industry differences, estimate missing facts, predict future results, or decide which company is a better investment.

## Compatibility

Requires Python 3.10 or newer, Git, internet access to SEC EDGAR, and a descriptive SEC_USER_AGENT that contains a contact email.

## FAQ

**Does it need an OpenAI API key?** No. The skill runs the deterministic analysis engine in the user's environment and does not make model API calls. An Agensi-compatible agent can use its own model to interpret the results; any agent or data-tool usage fees are separate from this skill.

**Does it treat fiscal years as common calendar years?** No. It reports each company's own fiscal year and period end.

**Does it replace missing facts with zero?** No. Missing or ambiguous facts remain unavailable and are reported with warnings.
