# Financial Analysis Agent: analysis specification

**Status:** initial MVP specification  
**Purpose:** define comparable, traceable annual company analysis before implementing the Python engine.

## Product scope

The MVP accepts one or more public-company tickers or CIKs and compares their five most recent available annual filings. It uses the existing six-company finance dashboard as a reference set, but does not hard-code those companies as the only supported issuers.

The first deliverable is a deterministic Python engine with a command-line interface. It retrieves facts, calculates metrics, reports missing or ambiguous data, and produces a machine-readable comparison plus a short Markdown report. A natural-language agent and marketplace packaging come after the engine has been validated. Agensi-specific packaging and commercial terms remain to be checked against its current requirements.

## Source and filing policy

- **Primary source:** SEC EDGAR Submissions and Company Facts APIs, resolved by CIK. Use submissions for filing metadata and accession numbers; use Company Facts for standard XBRL concepts.
- **Reference source:** the six companies, Power BI measures, and known values from `finance-bi-dashboard`. Local SEC Financial Statement Data Sets may be used for reproducibility checks; they are not the new product’s only input.
- **Filings:** include original annual `10-K` filings. Exclude `10-Q` values from annual metrics. `10-K/A` amendments are not applied automatically in the MVP; flag their existence for review. Retain filing form, accession number, filed date, report date, and source URL for each company-year.
- **Periods:** select the five most recent fiscal years with an eligible 10-K available by the run’s `as_of_date`. Fiscal years follow each issuer’s own fiscal calendar; do not align them to calendar years. Keep fiscal year label and period-end date visible in outputs.
- **Annual fact selection:** for flow measures, require an annual fact (`fp = FY`) whose start and end span a full fiscal year and whose end matches the filing’s report date. For balance-sheet measures, use an instant fact whose end matches that report date. Do not treat quarterly or year-to-date values as annual values.
- **Amendments and restatements:** use the latest original `10-K` for each fiscal period as of the run date. Do not silently mix amendment values into the original filing. Later amendments and restated values are a future explicit selection option.
- **Coverage:** Company Facts aggregates standard-taxonomy facts applicable to the filing entity; it does not include company-specific custom taxonomy facts. If a required concept is unavailable, return a missing value with a reason. Do not silently substitute an unreviewed custom tag.
- **Access:** use a descriptive SEC-compliant `User-Agent`, cache responses, and follow SEC fair-access guidance.

## Inputs

- Required: one or more ticker symbols or CIKs.
- Optional: fiscal-year range, `as_of_date`, and requested metrics.
- Default period: five most recent eligible annual filings per company.
- Default units: USD for monetary facts; preserve the source unit and report non-USD or incompatible units explicitly.
- Never assume that the same fiscal-year label means the same period-end date across different companies.

## Initial metrics

Metric selection is issuer- and period-specific. Select one fact for a concept; never add alternative tags together. Keep the selected tag, unit, period, and source accession in the output.

| Output name | Initial SEC concept(s) | Calculation and rule |
| --- | --- | --- |
| Revenue | `RevenueFromContractWithCustomerExcludingAssessedTax`; fallback `Revenues` | Use the first available concept in that order for that company-year. This preserves the dashboard’s known tag handling and prevents double counting when both are present. If neither is available, return missing and flag for concept-map review. |
| Net income | `NetIncomeLoss` | Annual reported net income. |
| Operating cash flow | `NetCashProvidedByUsedInOperatingActivities` | Annual net cash provided by / used in operating activities. |
| Gross profit | `GrossProfit` | Annual gross profit; missing when the issuer does not report this standard concept. |
| Total assets | `Assets` | Instant value at fiscal year end. |
| Total liabilities | `Liabilities`; fallback `Assets - equity` | For fallback, use equity including noncontrolling interest when present, otherwise `StockholdersEquity`. Both operands must be for the same issuer, accession, unit, and period end. |
| Total equity | `StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest`; fallback `StockholdersEquity` | Instant value at fiscal year end, retained for balance-sheet checks. |
| Net profit margin | Revenue and net income | `Net income / Revenue`. Return missing if revenue is zero or unavailable. |
| Gross profit margin | Revenue and gross profit | `Gross profit / Revenue`. |
| Operating profit margin | `OperatingIncomeLoss` and revenue | `Operating income / Revenue`. This is not EBITDA margin. |
| Operating cash flow margin | Revenue and operating cash flow | `Operating cash flow / Revenue`. |
| Capital expenditure | `PaymentsToAcquirePropertyPlantAndEquipment`; fallback `PaymentsToAcquireProductiveAssets` | Use the first eligible tag only. Store its raw value and use the absolute value as positive cash spend. |
| Free cash flow | Operating cash flow and capex | `Operating cash flow - positive capex`. Excludes other investing activity. |
| Free cash flow margin | Free cash flow and revenue | `Free cash flow / Revenue`. |
| Operating-cash-flow-to-net-income | Operating cash flow and net income | `Operating cash flow / Net income`. Missing when net income is zero; warn when net income is negative. |
| Liabilities to assets | Total liabilities and total assets | `Total liabilities / Total assets`. This is a broad balance-sheet leverage proxy, not a debt-only ratio. Do not label it “Debt to Assets.” |
| Current ratio | `AssetsCurrent` and `LiabilitiesCurrent` | `Current assets / Current liabilities`. This is a new metric beyond the existing dashboard; include only when both annual facts are available and comparable. |
| Working capital | `AssetsCurrent` and `LiabilitiesCurrent` | `Current assets - Current liabilities`. Negative values are valid. |
| Cash ratio | `CashAndCashEquivalentsAtCarryingValue` and `LiabilitiesCurrent` | `Cash and cash equivalents / Current liabilities`. This cash-only definition does not add marketable securities. |
| Quick ratio | `CashAndCashEquivalentsAtCarryingValue`, `AccountsReceivableNetCurrent`, `ShortTermInvestments`, and `LiabilitiesCurrent` | `(Cash and equivalents + current receivables + short-term investments) / Current liabilities`. Require all three numerator facts; do not treat missing components as zero. |
| Revenue growth | Revenue in consecutive fiscal-year rows | `(Current revenue - previous revenue) / previous revenue`; require positive prior revenue and retain both period ends. |
| Net income growth | Net income in consecutive fiscal-year rows | `(Current net income - previous net income) / previous net income`; report only for a positive prior value. Retain absolute dollar change when percent growth is not meaningful. |
| Asset growth | Total assets in consecutive fiscal-year rows | `(Current assets - previous assets) / previous assets`; require positive prior assets and retain both period ends. |
| Operating cash flow growth | OCF in consecutive fiscal-year rows | `(Current OCF - previous OCF) / previous OCF`; require positive prior OCF and retain both period ends. |
| Revenue, assets, and OCF CAGR | Complete annual metric series | `(ending / starting)^(1 / elapsed years) - 1`; require 4 or 6 consecutive annual observations and every value positive. Three-year CAGR needs 4 years; five-year CAGR needs 6. |
| Return on assets | Net income and consecutive total assets | `Net income / average(current and previous period-end assets)`. Require consecutive fiscal years and positive average assets. |
| Return on equity | Net income and current/prior total equity | `Net income / average(current and previous period-end equity)`. Require consecutive fiscal years, a consistent equity concept, and positive average equity. |
| Long-term debt to equity | `LongTermDebt`; fallback `LongTermDebtCurrent` plus `LongTermDebtNoncurrent`; and total equity | `Long-term debt / total equity`. Use the aggregate or the complete current/noncurrent pair, never both. This is not total debt-to-equity. |
| Operating-income-to-interest coverage | `OperatingIncomeLoss` and `InterestExpenseNonoperating` | `Operating income / abs(interest expense)`. This is a narrow coverage proxy, not a universal EBIT measure. |

Ratios are returned as decimals and formatted as percentages only for presentation. Monetary values are returned in the source unit with an explicit unit label. Missing facts remain null; they are never converted to zero.

## Comparison and interpretation

- Compare each metric by company and fiscal year, showing the period-end date.
- Show company leaders metric by metric. Do not declare one universal “strongest” company unless the user selects the metrics and weights used to define that ranking.
- Provide a five-year trend only when enough annual observations are available. Mark partial histories instead of filling gaps.
- Flag cross-sector comparisons. The six-company reference set spans technology, retail, beverages, and food; margins and balance-sheet structure are not directly interchangeable across industries.
- Any generated explanation must point to the underlying company-year values and filings. It must distinguish association and description from causal claims or investment advice.

## Output and audit trail

For each company-year, preserve:

- ticker, company name, and CIK;
- fiscal year and report-period end date;
- filing form, accession, filed date, and filing link;
- each selected SEC concept, value, unit, and fact period;
- calculated metrics and explicit data-quality warnings.

The first version produces a CSV/JSON comparison table and a Markdown summary. Charts and conversational responses consume these engine outputs; they do not recalculate financial facts independently.

The Python API exposes the same analysis as the CLI through `analyze_companies` and `write_analysis`. Cross-row validation checks duplicate issuer-period rows, required provenance, balance-sheet identity when equity is available, and ratio calculations. Findings are returned as structured data and do not silently alter SEC values.

## Validation basis and known limits

Use the six companies in `finance-bi-dashboard` as a regression reference for overlapping fiscal periods. Recalculate the source measures in Python and compare company-level values before comparing combined totals. Preserve the dashboard’s revenue fallback and liabilities derivation rules, while correcting the ratio label to “Liabilities to Assets.” The dashboard contains one latest filing per company, so it cannot by itself validate a complete five-year history.

The SEC states that its financial statement data is derived from issuer-filed XBRL and may contain extraction errors; material values should retain links to the underlying filings for review. Company Facts coverage is limited to standard taxonomies, so the MVP must expose unsupported concepts rather than imply complete coverage.

## Official references

- [SEC EDGAR APIs](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)
- [SEC Financial Statement Data Sets and limitations](https://www.sec.gov/dera/data/financial-statement-data-sets.html)
- [SEC access to EDGAR data](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data)
