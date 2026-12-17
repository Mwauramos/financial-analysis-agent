# Financial Analysis Agent — Development Plan

**Purpose:** guide the existing repository from its current deterministic SEC analysis engine to a tested AI-assisted financial analysis product and, after its requirements are verified, a distributable Agensi-compatible skill.

**Plan status:** the deterministic engine and Agensi skill are the primary deliverables; OpenAI chat is an optional extension. The engine and tests are MIT-licensed; the Agensi skill files are excluded from that grant and the listing is prepared as free. The dashboard fixture is checked in, production API preparation is complete, and 42 local tests pass. Hosted CI last passed on Python 3.10–3.14 without installing the OpenAI extra; it must rerun after this license change. Agensi account submission and optional public API deployment remain owner-controlled release actions.

## Product outcome

A user can ask a financial question in ordinary language. The product resolves the companies and periods, retrieves traceable filing data, calculates and checks financial metrics, compares company histories, and produces a sourced report. The AI explains results from tool outputs; it does not calculate or invent financial facts itself.

## Current baseline

The original baseline was commit `a21da36`; the current implementation includes that baseline plus the Phase 1 additions marked complete below:

- SEC ticker, submissions, and Company Facts retrieval with a local response cache and a descriptive SEC user agent.
- Five-year annual 10-K selection, accession-specific fact selection, filing links, and missing/ambiguous fact warnings.
- Revenue, net income, operating income, operating cash flow, capex, free cash flow, gross profit, assets, liabilities, equity, net/gross/operating/operating-cash-flow/free-cash-flow margins, operating-cash-flow-to-net-income, liabilities-to-assets, current ratio, cash ratio, working capital, revenue/net-income/asset/OCF growth, three-/five-year revenue/asset/OCF CAGR where a complete positive series exists, and return on average assets/equity where available.
- Duplicate-period, identity, provenance, period/unit, amendment, balance-sheet, metric and ratio consistency checks.
- CSV, row-level JSON, Markdown, versioned comparison JSON, Excel, PDF, and trend-chart outputs.
- Public Python engine, company-family projections, and a local FastAPI service.
- A Responses API agent with company, comparison, metric-family, and report tools, installed only through an optional dependency extra.
- 42 offline tests. The suite and offline cached SEC regression for six companies and 36 company-year rows pass; the latest run reported zero validation findings.

The six-company run is a useful regression check, but it does not replace a checked-in, independently reviewed reference fixture. Gross profit was unavailable for two companies in that cached run; those missing facts must stay explicit rather than being guessed.

## Development rules

1. Extend the current code in small, reviewable changes; avoid rewrites unless evidence shows they are necessary.
2. Record formulas, SEC concepts, units, periods, and missing-data behavior before adding a metric.
3. Keep company fiscal years distinct. Label comparisons whose reporting dates do not align.
4. Preserve source accession, filing URL, fact tag, unit, and fact period for every reported value.
5. Do not convert missing values to zero or combine alternate XBRL concepts.
6. Keep calculations deterministic and separate from AI language generation.
7. Run the focused checks and full test suite for each implementation milestone; record results.
8. Keep API keys in local environment configuration. Never place keys in source, examples, test fixtures, commits, or uploaded project archives.
9. Commit and push only completed milestones; update this plan, the specification, and README with each milestone.
10. Verify Agensi requirements from its current official materials before promising compatibility or marketplace submission.

## Phase 1 — Expand the financial analysis engine

**Status: Complete.** Profitability, returns, liquidity, leverage, cash-flow measures, growth, and multi-year CAGR are implemented and documented.

### Work

- [x] Audit current metric selection, formulas, fiscal periods, and source capture.
- [x] Add gross profit margin, operating cash flow margin, revenue growth, net income growth, and return on average assets where inputs exist.
- [x] Implement operating profit margin using the documented `OperatingIncomeLoss` map.
- [x] Implement return on equity using average equity and the documented zero/negative-equity rule.
- [x] Implement working capital using matching current-assets and current-liabilities facts.
- [x] Implement strict quick ratio using the documented components and missing-input rule.
- [x] Implement cash ratio only where cash and current-liability facts are comparable.
- [x] Implement long-term debt-to-equity, keeping interest-bearing debt distinct from total liabilities.
- [x] Implement operating-income-to-interest coverage only where both annual facts match the selected filing.
- [x] Implement free cash flow, free-cash-flow margin, operating-cash-flow-to-net-income, and capex analysis with the documented sign rule.
- [x] Implement asset and operating-cash-flow growth only for consecutive years and positive baselines.
- [x] Implement three-year and five-year CAGR only with a complete positive consecutive series and record both endpoints.
- [x] Create the metric reference with formulas, input concepts/tags, units, instant or duration periods, missing-data rules, sources, and known limitations.

### Acceptance gate

- Each metric has a definition and unit in the reference and output schema.
- Tests cover ordinary, missing, zero-denominator, negative-value, and period-edge cases relevant to the formula.
- The six-company cached regression run completes; differences from the dashboard are explained by concepts, fiscal periods, or source selection rather than hidden by overrides.
- Unsupported or ambiguous facts stay null and include useful warnings.

**Gate evidence (2026-12-17):** 25 offline tests pass. A six-company cached run requesting six years returned 36 rows with zero validation findings; growth, three-year CAGR, and five-year CAGR were present for 30, 18, and 6 rows respectively for each supported series. CSV and comparison JSON contained the trend metrics, units, and endpoint references. This validates only the cached issuers and periods.

## Phase 2 — Strengthen financial statement and SEC data validation

**Status: Complete for current standard Company Facts inputs.** Validation now checks duplicate rows, issuer identifiers, filing metadata, direct fact accession/form/period/unit, conflicting fact detail, annual duration completeness, amendments, balance-sheet and ratio consistency, fiscal-year gaps, gross profit, and free cash flow.

### Work

- [x] Check required provenance fields and duplicate company-period rows.
- [x] Recalculate ratios from source values and check assets against liabilities plus equity within a documented rounding tolerance.
- [x] Validate CIK/ticker identity, filing accession, report date, filing date, and selected fact accession/form against submissions.
- [x] Validate monetary units and reporting currency. Never compare incompatible currencies or units without an explicit conversion policy.
- [x] Detect incomplete annual periods, non-FY durations, and gaps between reported fiscal periods.
- [x] Detect conflicting facts and include the tag, accession, USD unit, period, and candidate values in the warning.
- [x] Cross-check gross profit against revenue minus cost of revenue when compatible facts exist.
- [x] Validate free cash flow against operating cash flow and capital expenditure after the sign convention is established.
- [x] Make amendment/restatement handling explicit: retain original values, identify later amendments, and warn when values could differ.
- [x] Standardize validation finding codes, severity, row association, and summary counts.

### Acceptance gate

- Deliberately corrupted fixtures produce the expected structured finding and do not alter the source values.
- Compatible, rounded statements pass without false alarms.
- Warnings explain what failed and what evidence was unavailable.

**Gate evidence (2026-12-17):** 27 offline tests pass, including deliberate mismatches for issuer identity, form, accession, report date, unit, duration, amendments, gross profit, and fiscal-year gaps. The six-company six-year cached analysis returned 36 rows and zero validation findings.

## Phase 3 — Expand automated testing and regression controls

**Status: Complete.** 42 local tests cover the API-to-report path, authenticated public service mode, agent tool loop, validation edge cases, and deterministic SEC fact selection. An independent regression fixture is extracted from the separate dashboard PDF. The hosted CI matrix passed on Python 3.10–3.14 before the most recent license-only changes.

### Work

- [x] Cover deterministic fact selection, conflicting/missing facts, ratio edge cases, CAGR/growth, identity/units/durations, amendments, and report export.
- [x] Add end-to-end tests from API analysis through comparison/report files, and service/agent tests with injected clients.
- [x] Add an independently reviewed six-company reference fixture from the dashboard PDF, retaining fiscal periods, units, values, and source filing links.
- [x] Compare local cached SEC engine results with dashboard row values and combined KPI cards to the PDF's displayed rounding precision.
- [x] Add tests for unavailable and conflicting XBRL facts, units, amendments, and archive submission histories.
- [x] Add GitHub Actions to run supported Python versions and the offline test suite on pushes and pull requests.
- [x] Document the exact test command and CI matrix in README.

### Acceptance gate

- All supported offline tests pass from a clean checkout without SEC network access or secrets.
- CI passes on the default branch.
- Reference differences are reviewed and explained; tests do not force unlike definitions to match. The cache-backed dashboard match test skips in clean CI because SEC responses are not bundled.

## Phase 4 — Complete structured comparison and reporting outputs

**Status: Complete.** A versioned row contract and comparison summary, CSV/JSON/Markdown, a linked Excel workbook, PDF report, and four trend charts are implemented and tested.

### Work

- [x] Keep a stable company-year row structure with period, metric, validation, and SEC provenance fields.
- [x] Generate a versioned company comparison JSON with histories, first-to-last changes, latest-period metric leaders, coverage, and validation findings.
- [x] Specify and test the output schema, numeric units, decimal-ratio semantics, empty inputs, missing values, and additive version 1 fields.
- [x] Add company-year histories and endpoint references for growth and CAGR.
- [x] Add Excel export with metric, source, and validation sheets.
- [x] Add revenue, profitability, leverage, and cash-flow trend charts with issuer fiscal year labels.
- [x] Add the PDF report and test generated workbook, charts, and report files.
- [x] Check row counts, output units, JSON keys, CSV headers, and source links in deterministic tests.

### Acceptance gate

- A clean run produces the documented output set.
- The outputs can be consumed by Python without parsing Markdown.
- A reader can trace each displayed number to its company, fiscal period, unit, XBRL concept, accession, and filing URL.

## Phase 5 — Build the reusable analysis service interface

**Status: Local service complete; public deployment prepared but not created.** Shared Python functions expose analysis and metric families. Production mode now requires bearer authentication, applies per-token rate limits and smaller request caps, and has a Render Blueprint and deployment guide.

### Work

- [x] Expose a high-level Python function that accepts tickers/CIKs, years, an as-of date, and an injectable SEC client.
- [x] Return metrics, sources, periods, and validation findings in deterministic row structures.
- [x] Add reusable functions for company analysis, comparison, and profitability, liquidity, leverage, cash-flow, growth, and return projections.
- [x] Define validated typed request models and stable success/result shapes; row output follows schema version 1.
- [x] Add FastAPI endpoints, input limits, OpenAPI docs, and explicit 422/502 errors.
- [x] Add service tests for valid requests, invalid input, limits, and SEC failures; SEC client tests cover timeout/network failures.
- [x] Require a generated bearer token in production and fail closed if it is missing.
- [x] Add a synchronized in-memory request limiter and stricter public request caps for the single-instance deployment.
- [x] Prepare a Render Blueprint, health check, CI-gated auto-deploy, secret configuration, and deployment guide. No paid service has been created.

### Acceptance gate

- CLI and Python callers use the same core analysis functions.
- An API caller receives predictable schemas, explicit warnings, and traceable values.
- Invalid input and SEC failures do not return partial results as if they were complete.

## Phase 6 — Integrate OpenAI and build the AI agent

**Status: Implemented; live API connectivity verified.** The Responses API tool loop, CLI, four deterministic tools, citation fallback, and mocked tool-flow tests are present. A short live request using the user's key received the expected response. The live check did not request SEC analysis or invoke an analysis tool.

This layer is optional. The core engine and Agensi skill install without the OpenAI SDK or API key; the chat extension is installed separately with the `openai` extra. Current tests mock model calls and CI does not install the OpenAI extra, so routine verification consumes no OpenAI credits.

### Work

- [x] Verify the user-provided API key and configured model with one short live Responses API call after the user approved possible usage charges.
- [x] Read credentials from environment variables and provide a safe `.env.example`; `.env` is ignored by Git.
- [x] Define analysis, comparison, metric-family, and report-generation tools with strict argument schemas and request limits.
- [x] Implement Responses API orchestration; calculations remain deterministic Python outputs.
- [x] Require period-aware SEC citations by attaching filing links to the final response; disclose missing data and fiscal-period caveats in instructions.
- [x] Add a one-question command-line interface and errors for invalid input, SEC failures, and incomplete model output.
- [x] Track request/tool counts, tokens, latency, and errors in process memory; cap calls, output tokens, input size, and request timeout.
- [x] Test tool selection, argument validation, source attachment, deterministic output grounding, and prompt-injection boundaries with a mocked model.

### Acceptance gate

- Questions produce tool-grounded answers with filing references and periods.
- The model cannot override the deterministic calculations or silently fill missing values.
- No credential or sensitive cached SEC data is present in Git history or distributable artifacts.

## Phase 7 — Package and validate the Agensi-compatible skill

**Status: Package prepared; not submitted.** The current Agensi ZIP and skill format were checked against official creator documentation. A skill, self-contained runner, metric reference, and listing draft are prepared. Marketplace approval and creator-account actions remain with the account owner.

### Work

- [x] Verify the supported skill format, execution environment, permissions, dependencies, and submission rules against Agensi's current docs.
- [x] Create the skill ZIP with `SKILL.md`, runner script, metric/source/methodology reference, and worked examples.
- [x] Keep skill instructions and Python engine separate; the runner calls the shared public API.
- [x] Test package layout, runner CLI, size, file types, and security contents locally.
- [x] Prepare listing text, examples, compatibility, and limitations. Pricing, creator identity, and screenshots remain owner choices.
- [x] Audit the ZIP for credentials, cached data, binary/dependency bundles, and prohibited server dependencies.

### Acceptance gate

- The packaged skill passes its own automated checks and manual examples in a supported environment.
- Installation instructions work from a clean environment.
- Its behavior, data limitations, and financial-analysis boundaries are clear.

## Milestone tracking

| Milestone | State | Current evidence / next gate |
| --- | --- | --- |
| Baseline SEC engine | Complete | Commit `95be2d6`; documented in README |
| Initial metric/validation/API expansion | Complete | Commit `a21da36`; 21 tests passed; six-company cached run produced 30 rows and zero validation findings |
| Phase 1 complete | Complete | Growth/CAGR added; six-company, six-year cached run passed with zero findings |
| Phase 2 complete | Complete | Identity, source, units, periods, amendments, and statement validation tested |
| Phase 3 complete | Complete | 42 local tests; hosted run is pending after license and listing updates |
| Phase 4 complete | Complete | Versioned schema, XLSX, PDF, and four charts; synthetic API-to-export test passes |
| Phase 5 complete | Public deployment prepared; not deployed | Production auth/rate limits tested; Render Blueprint targets Singapore and a paid $7/month instance |
| Phase 6 complete | Complete for API connectivity; finance tool flow mocked | Live Responses call succeeded; analysis and comparison tool paths are covered by mocked tests |
| Phase 7 complete | Package ready; not submitted | ZIP and listing draft are prepared; creator account, submission, and human approval are external |

## Immediate next actions

1. Sign in to Agensi, review the prepared free listing and ZIP, and submit it for platform approval.
2. Create the Render service only if you later decide you need a hosted API; the prepared always-on plan costs about $7/month.

## Development log and open issues

- **2026-12-17:** audited the current repository and wrote this staged plan. Confirmed 21 offline tests pass and a cached SEC run returns 30 company-year rows for six companies with zero validation findings.
- **2026-12-17:** documented Phase 1 formulas, concept maps, period types, missing-data rules, and observed cached-tag coverage in `docs/metric-reference.md`. No calculation code changed in this step.
- **2026-12-17:** implemented operating profit margin, working capital, and cash ratio with SEC fact provenance, output fields, comparison units, and validation checks. All 21 offline tests passed; an offline six-company run returned 30 rows with zero validation findings and all three new metrics populated in this cached reference set. Temporary CSV, JSON, comparison JSON, and Markdown outputs contained the expected 30 rows and new metric units/columns.
- **2026-12-17:** implemented return on equity and the strict quick ratio. ROE uses consecutive fiscal years and the same equity tag at both period ends; quick ratio requires cash, receivables, and short-term investments. All 21 offline tests passed; the 30-row cached analysis had zero validation findings, with ROE available for 24 rows and strict quick ratio for 5 rows. Temporary report outputs retained the new fields.
- **2026-12-17:** implemented long-term-debt-to-equity and operating-income-to-interest coverage, with a nonoverlapping aggregate/component debt selection rule and expense-sign normalization. All 22 offline tests passed; the 30-row cached analysis had zero validation findings, with debt-to-equity available for 28 rows and interest coverage for 6 rows. Temporary output included the new comparison units and report columns.
- **2026-12-17:** implemented positive-spend capex, free cash flow, FCF margin, and OCF-to-net-income with capex raw-value provenance. All 23 offline tests passed; the cached 30-row analysis had zero validation findings and populated all four metrics for all 30 rows. Generated comparison units were present, and Markdown header/data rows had matching column counts.
- **2026-12-17:** implemented asset and OCF growth plus three-/five-year CAGR for revenue, assets, and OCF. Rates require positive values and consecutive fiscal years; comparison outputs expose their reference periods. All 25 tests passed. A six-company, six-year cached run returned 36 rows with zero validation findings; growth and CAGR outputs were present and CSV/JSON/Markdown schemas were checked.
- **2026-12-17:** expanded validation to issuer/filing identity, direct fact provenance, units, annual durations, year gaps, amendment notices, gross-profit reconciliation, and structured finding context. All 27 offline tests passed; the cached 36-row six-company run reported zero validation findings. Dashboard-exact fixture remains open because the original report file is not in this repository.
- **2026-12-17:** added versioned output documentation, Excel workbook, PDF report, and four PNG trend charts. An offline 36-row cached regression generated every output; 31 automated tests passed.
- **2026-12-17:** added reusable metric-family projections and a local FastAPI service with input limits and structured failure statuses. Service endpoint tests passed.
- **2026-12-17:** added an OpenAI Responses API agent with strict company-analysis, comparison, metric-family, and report-generation tools; response citations are appended from filing provenance. Mock tests passed; no live API call was made.
- **2026-12-17:** checked Agensi's current skill packaging rules and prepared the `SKILL.md`, runner, reference, listing draft, and 3.8 KB ZIP. The local skill runner was exercised with six cached issuers and generated all expected report formats. The ZIP has not been submitted.
- **2026-12-17:** added an independently sourced regression fixture from the Finance BI Dashboard PDF. The six-company local SEC cache matches each chosen fiscal period, revenue, net income, operating cash flow, assets, liabilities, margins, leverage, and combined cards within the PDF's displayed rounding. The clean-CI fixture test uses the normalized PDF values without requiring network access.
- **2026-12-17:** final local verification passed 37 tests, including the cache-backed dashboard match, a 36-row analysis with zero validation findings, the package wheel build, and the skill runner. GitHub Actions passed on Python 3.10–3.14 for commit `351f042`.
- **2026-12-17:** expanded ambiguous-fact warnings to report tag, accession, unit, period, and conflicting candidate values; added assertions for those details.
- **Open:** gross profit is unavailable for Amazon and Walmart in the cached Company Facts selection; check issuer filings and concept maps before treating the metric as generally supported.
- **2026-12-17:** verified the detailed ambiguous-fact warning locally with all 37 tests passing; GitHub Actions passed on Python 3.10–3.14 for commit `8619215`.
- **2026-12-17:** user approved one short live AI check; the Responses API call succeeded using the key from the Desktop `zenik-keys.txt`. The key was loaded into a temporary process environment and not written to the repository. The live check tested model connectivity only; mock tests cover financial tool calls.
- **2026-12-17:** prepared production API controls: required bearer token, per-token request throttling, five-company/five-year cap, and fail-closed production configuration. Added a Render Blueprint and deployment guide; no cloud service was created and no hosting charges were incurred.
- **2026-12-17:** added bearer-authentication, fail-closed configuration, request-cap, and rate-limit tests. All 39 local tests passed; GitHub Actions passed on Python 3.10–3.14 for commit `738fe0b`.
- **2026-12-17:** separated core dependencies from the FastAPI and OpenAI extras. The SEC engine and Agensi skill can be installed without the OpenAI SDK or API key; the OpenAI extra has a clear opt-in install path. CI does not install the OpenAI extra or make model requests.
- **2026-12-17:** verified the separation by building the package wheel and checking its metadata: OpenAI appears only under the `openai` extra, and FastAPI/uvicorn only under `api`. All 41 local tests passed; the Agensi ZIP was refreshed without bundling service or AI dependencies.
- **2026-12-17:** the clean no-OpenAI CI environment exposed that current Starlette's test client needs `httpx2`. Added it as a test-only extra; a fresh environment installed `.[api,test]` without OpenAI and passed all 41 tests.
- **2026-12-17:** GitHub Actions passed all 41 tests on Python 3.10–3.14 for commit `3f1aa77`, with the OpenAI extension excluded from CI dependencies.
- **2026-12-17:** applied MIT to the Python engine and test suite; Agensi skill files are expressly excluded and remain intended for the platform's buyer license. The Agensi listing is prepared as free. The ZIP is refreshed and ready for owner review.
- **2026-12-17:** all 42 local tests pass. The distributable wheel includes the scoped MIT license file; the Agensi ZIP remains limited to its skill instructions, runner, and metric reference.
- **Open:** Agensi publication requires creator sign-in, user review, submission, and platform approval.
- **Open:** deploy the Render Blueprint only after the owner reviews the $7/month compute plan and supplies the SEC contact value in Render.
