# Metrics and limits

- Monetary facts use USD and are selected from the issuer's original 10-K filing accession, report date, unit, and annual period.
- Revenue selects `RevenueFromContractWithCustomerExcludingAssessedTax`, then `Revenues` as a fallback. It never adds both tags.
- Missing or ambiguous values remain null and carry warnings. Company Facts may not include issuer-specific custom taxonomy concepts.
- Net, gross, operating, operating-cash-flow, and free-cash-flow margins divide the corresponding value by revenue.
- Current ratio is current assets divided by current liabilities. Cash ratio uses cash and equivalents only. Strict quick ratio requires cash, current receivables, and short-term investments; it does not assume missing components equal zero.
- `liabilities_to_assets` uses total liabilities, not interest-bearing debt. `long_term_debt_to_equity` uses long-term debt over total equity.
- Free cash flow is operating cash flow minus positive normalized capex. It excludes other investing flows such as acquisitions and some intangible purchases.
- Growth rates require consecutive fiscal years and a positive baseline. CAGR requires every value in the complete annual series to be positive. Three-year CAGR needs four observations; five-year CAGR needs six.
- Return on assets and return on equity use average beginning and ending balances and require consecutive years; ROE also requires a consistent equity concept and positive average equity.
- Fiscal-year periods differ across issuers. Do not describe latest-reported snapshots as aligned calendar-year comparisons.
- Findings are warnings or errors about data quality; they do not modify reported SEC values.
