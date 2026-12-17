# Financial Analysis Agent

A deterministic Python application for comparing public companies from annual SEC filings. It accepts tickers or CIKs, retrieves annual SEC facts, calculates financial metrics, and saves traceable CSV, JSON, Markdown, Excel, PDF, and chart outputs.

The project is separate from [`finance-bi-dashboard`](https://github.com/Mwauramos/finance-bi-dashboard). That dashboard remains the reference for the initial metric definitions and six-company comparison.

## License

The MIT license applies to the Python engine under `src/financial_analysis_agent/` and its automated tests. Agensi skill files and listing materials are excluded and are intended to be distributed under the Agensi listing terms.

See the [complete development plan](docs/development-plan.md) for current phase status, remaining work, acceptance checks, and milestone tracking.

See [product architecture](docs/architecture.md) for the separation between the deterministic engine, Agensi skill, and optional integrations.

The [financial metric reference](docs/metric-reference.md) documents formulas, SEC concept maps, period types, missing-data rules, and observed coverage in the six-company cached reference set. New metric calculations will follow this reference.

## Current scope

- The five most recent available annual 10-K filings per issuer, using each issuer’s fiscal calendar.
- Revenue, gross profit, net income, operating income, operating cash flow, capex, free cash flow, assets, liabilities, equity, gross, operating, net, operating-cash-flow, and free-cash-flow margins, operating-cash-flow-to-net-income, liabilities-to-assets, long-term-debt-to-equity, operating-income-to-interest coverage, current, cash, and strict quick ratios, working capital, revenue/net-income/asset/OCF growth, three- and five-year revenue/asset/OCF CAGR when a complete series is available, and returns on average assets and equity where facts are available.
- SEC filing links, selected XBRL tags, accession numbers, and warnings in the outputs.
- Explicit missing values rather than filling gaps with zero.

The SEC Company Facts API aggregates standard-taxonomy facts; company-specific custom tags may be unavailable. The engine reports missing or ambiguous facts so they can be reviewed. See [the analysis specification](docs/analysis-spec.md) for the period, metric, and source-selection rules.

## Run

Use Python 3.10 or newer. Set `SEC_USER_AGENT` to identify the tool and provide a contact email, then run from this folder:

```powershell
$env:SEC_USER_AGENT = "Financial Analysis Agent your.email@example.com"
python -m src.financial_analysis_agent MSFT AAPL AMZN --years 5
```

The first run downloads the SEC ticker list, submission histories, and company facts. JSON responses are cached under `data/cache/sec/`. The command writes CSV, row-level JSON, Markdown, structured comparison JSON, an Excel workbook, a PDF summary, and four PNG trend charts. The workbook preserves source links and validation details. Latest filings are not aligned to a common date, and every comparison output labels this caveat explicitly. See the [output contract](docs/output-schema.md).

The core install includes calculations, SEC retrieval, validation, and report generation only. It does not install or call the OpenAI SDK. The optional API service and OpenAI chat integration are separate install extras.

## Install and run the local API

```powershell
python -m pip install -e ".[api]"
$env:SEC_USER_AGENT = "Financial Analysis Agent your.email@example.com"
uvicorn financial_analysis_agent.service:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/docs` for the interactive API reference. Local mode binds to the machine and is intended for your own use. The Render setup uses authenticated production mode and request limits.

Run the offline calculation checks with:

```powershell
python -m unittest discover -s tests -v
```

GitHub Actions runs this offline suite on Python 3.10 through 3.14 for pushes to `main` and pull requests. It needs no SEC network access or API credentials.

The six-company regression baseline is in [`tests/fixtures/finance_bi_dashboard_reference.json`](tests/fixtures/finance_bi_dashboard_reference.json), transcribed from the separate dashboard PDF. A cache-backed test compares selected SEC periods and combined KPI values locally; it skips in clean CI because SEC cache files are deliberately not bundled.

## Reusable Python interface

Applications, notebooks, and agent tools can call the same analysis functions without invoking the command line or writing files:

```python
from datetime import date
from pathlib import Path
from src.financial_analysis_agent import analyze_companies, write_analysis

rows = analyze_companies(["MSFT", "AAPL"], years=5, as_of_date=date(2026, 12, 17))
write_analysis(rows, Path("output"))
```

`analyze_companies` returns company-year dictionaries with trend metrics and validation findings. It accepts an optional configured SEC client for reuse or test injection.

Three-year CAGR requires four consecutive fiscal-year observations; five-year CAGR requires six. The default five-year request therefore leaves five-year CAGR unavailable. Use `--years 6` or more when that metric is needed. Growth and CAGR stay null when their baseline or any required annual observation is missing or nonpositive.

## Grounded AI assistant

The optional conversational layer uses the OpenAI Responses API and the same deterministic Python engine. It is a separate extension: install it only if you want the OpenAI-powered chat, and only then does it need your API key. The model can request an analysis or a comparison; it cannot calculate or fill missing metrics itself. Install the extension with `python -m pip install -e ".[openai]"`, then set `OPENAI_API_KEY` and, if needed, `OPENAI_MODEL`:

```powershell
$env:OPENAI_API_KEY = "your-key"
$env:OPENAI_MODEL = "gpt-6.3-astra"
python -m src.financial_analysis_agent.agent "Compare revenue and margins for Microsoft and Apple over five years"
```

The assistant cites filing links and fiscal periods, discloses mismatched reporting dates and missing data, and is limited to four analysis tool calls per request. The live model call requires your own OpenAI API access; automated tests use a mock and never send SEC data to an external model.

## Local API

The FastAPI service exposes `GET /health`, `POST /analysis`, `POST /analysis/{family}`, and `POST /comparison`. Local use allows up to 20 identifiers and 10 years. When `APP_ENV=production`, the API fails closed unless `API_ACCESS_TOKEN` is set, requires bearer authentication on data routes, applies a 10-request-per-minute limit, and caps requests at five companies and five years. Keep local use bound to `127.0.0.1`.

## Public API deployment

A Render Blueprint is prepared in [`render.yaml`](render.yaml), with bearer-token authentication, request limits, health checks, and deployment only after GitHub checks pass. See the [deployment guide](docs/deployment-render.md) for setup and current cost details. It is not deployed yet; creating the service requires your Render account and approval of the displayed compute charges.

## Agensi skill package

The skill instructions, runner, metric notes, and listing draft are in [agensi/sec-company-analysis](agensi/sec-company-analysis/SKILL.md). Current package checks and the creator-account steps are in [docs/agensi-compatibility.md](docs/agensi-compatibility.md). The ZIP is built locally in `release/` and is not submitted to Agensi.

## Initial validation against the dashboard

A live SEC run on 2026-12-17 returned five annual filings for each of the six dashboard companies (30 company-year rows) with no unresolved-fact warnings. For the fiscal periods represented in the dashboard, the engine reproduced the company margins and liabilities-to-assets ratios to two decimal places. The combined revenue was $2.313T and net income was $366.67B.

See the compact [six-company snapshot example](examples/six_company_snapshot.md) for the latest filing per company, linked SEC sources, and a short readout. The full live output is generated locally and excluded from Git; it is reproducible by running the command above.

| Company | Fiscal year | Net profit margin | Liabilities / assets |
| --- | ---: | ---: | ---: |
| Apple | 2025 | 26.92% | 79.48% |
| Amazon | 2025 | 10.83% | 49.75% |
| Coca-Cola | 2025 | 27.34% | 67.30% |
| Microsoft | 2026 | 40.31% | 41.67% |
| PepsiCo | 2025 | 8.77% | 80.87% |
| Walmart | 2026 | 3.10% | 62.80% |

Fiscal years differ across companies; the aggregate above sums each company’s dashboard period, not one common calendar year. The generated output includes each period end and SEC filing link.

## Metric naming

The dashboard’s “Debt to Assets” calculation uses total liabilities divided by total assets. This prototype calls that **liabilities to assets** because it is a broad leverage proxy, not a debt-only ratio. Current ratio and cash ratio use current-period balance-sheet facts; working capital is current assets minus current liabilities. These metrics can be missing when required facts are unavailable in the selected filing.

## Source note

SEC XBRL data is extracted from issuer filings and should be checked against the linked filing for material conclusions. The engine records the facts and filing used so comparisons can be reviewed.
