# Output schema and compatibility

The CLI writes a row-level JSON array, CSV, Markdown report, structured comparison JSON, Excel workbook, PDF report, and four PNG trend charts. All values are calculated before presentation; exports do not recalculate metrics.

## Version 1 contracts

### `company_analysis.json`

The top-level value is a list of company-year objects. Each object has `schema_version: 1`, identity (`ticker`, `company`, `cik`), filing period and provenance (`fiscal_year`, `period_end`, `form`, `filed_date`, `accession`, `filing_url`), financial metrics, `fact_sources`, `warnings`, `validation_findings`, and `validation_warnings`. Optional metrics remain JSON `null`. Monetary values are USD; ratios and rates are decimal values (for example, `0.125` means 12.5%).

New row fields may be added without changing the top-level list shape. Existing names and meanings remain stable within version 1. A change to meanings, units, or the container shape requires a new major schema version.

### `comparison_summary.json`

The top-level object contains:

- `schema_version: 1`, `company_count`, `period_basis`, `comparison_caveat`, and `metric_units`.
- `metric_leaders`, one entry per metric with `company_coverage`, `highest`, and `lowest`. Ties are ordered deterministically by ticker and CIK.
- `validation`, with total/error/warning counts, `findings_by_code`, and finding records.
- `companies`, one per issuer, with latest filing metadata, `latest_metrics`, full sorted `history`, and first-to-last changes where at least two values exist.

Growth reference periods contain `from_period_end` and `to_period_end`. CAGR reference periods additionally retain the start and end periods for each horizon. Fiscal-year comparisons are issuer-specific; they are not a common-date panel.

### Finding record

Each validation finding has `severity` (`error` or `warning`), a stable `code`, issuer and period context (`ticker`, `company`, `fiscal_year`, `period_end`, `accession`), and a human-readable `message`. Findings never alter source values. `findings_by_code` is a summary, not a replacement for the detailed records.

### Other files

- `company_analysis.csv` contains the same row-level calculations, with nested facts serialized as JSON strings and lists joined or serialized in dedicated columns. Missing values are blank cells.
- `company_analysis.md` is a readable executive table; linked 10-K filings are the primary evidence.
- `company_analysis.xlsx` has `Latest metrics`, `Company-year history`, `Sources and checks`, and `Metric units` sheets. It retains filing links, fact provenance, warnings, finding detail, and an explicit unit for every comparison metric.
- `company_analysis.pdf` contains a concise snapshot and linked sources followed by the trend charts.
- `charts/*.png` contains Revenue, Net profit margin, Liabilities to assets, and Operating cash flow by issuer fiscal year. The chart subtitle notes that company fiscal years end on different dates.

## Units

The comparison summary's `metric_units` map is the authoritative unit list. Monetary metrics use USD (capex is positive spend); ratios, margins, growth, returns, and CAGR are decimal rates. Coverage ratios such as current ratio and debt-to-equity are unitless ratios. Raw reported capex retains its SEC sign separately from normalized positive capex.

## Empty and incomplete results

The Python API rejects an empty identifier list. A valid run may return no company-year rows if the requested issuers have no eligible 10-Ks by `as_of_date`; comparison output then contains zero companies, empty coverage, and null leaders. Missing facts remain null with warnings where relevant. No output substitutes zero for unavailable values.

## Verification

The offline test suite checks required output fields, units, JSON serializability, CSV row counts, workbook sheets, PDF creation, chart count, filing links, and structured validation counts. It also runs a synthetic end-to-end path from the Python API through all report files.
