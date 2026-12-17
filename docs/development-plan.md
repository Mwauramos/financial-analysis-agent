# Financial Analysis Agent — Development Plan

**Purpose:** guide the existing repository from its current deterministic SEC analysis engine to a tested AI-assisted financial analysis product and, after its requirements are verified, a distributable Agensi-compatible skill.

**Plan status:** baseline assessed; Phase 1 complete. This plan is a living project record. A phase is marked complete only after its acceptance checks pass and its documentation is updated.

## Product outcome

A user can ask a financial question in ordinary language. The product resolves the companies and periods, retrieves traceable filing data, calculates and checks financial metrics, compares company histories, and produces a sourced report. The AI explains results from tool outputs; it does not calculate or invent financial facts itself.

## Current baseline

The original baseline was commit `a21da36`; the current implementation includes that baseline plus the Phase 1 additions marked complete below:

- SEC ticker, submissions, and Company Facts retrieval with a local response cache and a descriptive SEC user agent.
- Five-year annual 10-K selection, accession-specific fact selection, filing links, and missing/ambiguous fact warnings.
- Revenue, net income, operating income, operating cash flow, capex, free cash flow, gross profit, assets, liabilities, equity, net/gross/operating/operating-cash-flow/free-cash-flow margins, operating-cash-flow-to-net-income, liabilities-to-assets, current ratio, cash ratio, working capital, revenue/net-income/asset/OCF growth, three-/five-year revenue/asset/OCF CAGR where a complete positive series exists, and return on average assets/equity where available.
- Duplicate-period, provenance, balance-sheet, and ratio consistency checks.
- CSV, row-level JSON, Markdown, and versioned company comparison JSON outputs.
- Public Python functions `analyze_companies` and `write_analysis`.
- 25 offline tests. The suite and an offline cached SEC regression for six companies and 36 company-year rows pass; the latest run reported zero validation findings.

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

**Status: Partial.** The current API checks duplicate issuer-period rows, provenance, the balance-sheet identity when inputs exist, and ratio recalculation. Retrieval metadata, units, periods, restatements, and statement cross-checks need broader coverage.

### Work

- [x] Check required provenance fields and duplicate company-period rows.
- [x] Recalculate ratios from source values and check assets against liabilities plus equity within a documented rounding tolerance.
- [ ] Validate CIK/ticker identity, filing accession, report date, filing date, and selected fact accession/form against submissions.
- [ ] Validate monetary units and reporting currency. Never compare incompatible currencies or units without an explicit conversion policy.
- [ ] Detect incomplete annual periods, non-FY durations, and gaps between reported fiscal periods.
- [ ] Detect duplicate and conflicting facts with enough detail to identify the tag, accession, unit, and period.
- [ ] Cross-check gross profit against revenue minus cost of revenue when compatible facts exist.
- [ ] Validate free cash flow against operating cash flow and capital expenditure after the sign convention is established.
- [ ] Make amendment/restatement handling explicit: retain original values, identify later amendments, and warn when values could differ.
- [ ] Standardize validation finding codes, severity, row association, and summary counts.

### Acceptance gate

- Deliberately corrupted fixtures produce the expected structured finding and do not alter the source values.
- Compatible, rounded statements pass without false alarms.
- Warnings explain what failed and what evidence was unavailable.

## Phase 3 — Expand automated testing and regression controls

**Status: In progress.** There are 25 offline unit tests. Broad metric coverage, full-pipeline fixtures, dashboard regression fixtures, and continuous integration are outstanding.

### Work

- [ ] Map each metric and validator rule to at least one normal case and the relevant edge cases.
- [ ] Add edge cases for zero revenue, negative earnings, missing/negative equity, negative working capital, missing cash flow, 52/53-week years, incomplete periods, and differing fiscal year ends.
- [ ] Add integration tests for cached SEC data through calculations, validation, comparison outputs, and report generation.
- [ ] Add an independently reviewed, small six-company reference fixture from the existing Power BI dashboard, retaining metric definitions and period dates.
- [ ] Add tests for unavailable and conflicting XBRL facts, units, amendments, and archive submission histories.
- [ ] Add GitHub Actions to run supported Python versions and the offline test suite on pushes and pull requests.
- [ ] Document the exact test command and CI status in README.

### Acceptance gate

- All supported offline tests pass from a clean checkout without SEC network access or secrets.
- CI passes on the default branch.
- Reference differences are reviewed and explained; tests do not force unlike definitions to match.

## Phase 4 — Complete structured comparison and reporting outputs

**Status: In progress.** CSV, row-level JSON, Markdown, and comparison summary JSON exist. Excel, PDF, charts, and more complete output-contract checks remain.

### Work

- [x] Keep a stable company-year row structure with period, metric, validation, and SEC provenance fields.
- [x] Generate a versioned company comparison JSON with histories, first-to-last changes, latest-period metric leaders, coverage, and validation findings.
- [ ] Specify and test the output schema, including numeric units, decimal-ratio semantics, empty inputs, missing values, and backward-compatible schema changes.
- [ ] Add explicit time-series comparison output for all supported metrics and show the reference periods used for growth/CAGR.
- [ ] Add Excel export if it can preserve units, missing values, source links, and sheet definitions clearly.
- [ ] Add portable charts for revenue, profitability, leverage, and cash-flow trends with clear period labels.
- [ ] Add PDF reporting after the Markdown/report structure and charts are stable.
- [ ] Test every generated file for row counts, required columns/keys, escaping, links, and reproducibility.

### Acceptance gate

- A clean run produces the documented output set.
- The outputs can be consumed by Python without parsing Markdown.
- A reader can trace each displayed number to its company, fiscal period, unit, XBRL concept, accession, and filing URL.

## Phase 5 — Build the reusable analysis service interface

**Status: In progress.** `analyze_companies` and `write_analysis` are public Python functions; separate analytical operations, typed result objects, and an HTTP service remain.

### Work

- [x] Expose a high-level Python function that accepts tickers/CIKs, years, an as-of date, and an injectable SEC client.
- [x] Return metrics, sources, periods, and validation findings in deterministic row structures.
- [ ] Add focused reusable functions for company analysis, company comparison, profitability, liquidity, leverage, cash flow, growth, and report generation as the metric families stabilize.
- [ ] Define typed input and result models with consistent success, warnings, and error behavior.
- [ ] Add FastAPI only after the Python API is stable; validate inputs, set limits, document endpoints, and return structured errors.
- [ ] Add API tests for valid tickers, numeric CIKs, invalid input, missing data, timeouts, and output schemas.
- [ ] Add service security, rate limits, and deployment configuration before exposing it publicly.

### Acceptance gate

- CLI and Python callers use the same core analysis functions.
- An API caller receives predictable schemas, explicit warnings, and traceable values.
- Invalid input and SEC failures do not return partial results as if they were complete.

## Phase 6 — Integrate OpenAI and build the AI agent

**Status: Not started.** Begin only after the calculation engine, validation, output contract, and Python/API interface pass their phase gates.

### Work

- [ ] Confirm OpenAI account/API access and select an available model through configuration.
- [ ] Store credentials only in local environment variables or an ignored local `.env`; provide a safe `.env.example` without secrets.
- [ ] Define narrow tools for company analysis, comparison, metric families, and report generation using the Phase 5 schemas.
- [ ] Implement Responses API orchestration; let the model select tools and explain returned values without recalculating them.
- [ ] Require source citations and period labels in responses; state missing data and cross-company comparability caveats.
- [ ] Add conversational interface and clear failure handling for unsupported questions, invalid symbols, and incomplete data.
- [ ] Track request limits, token usage, latency, error rates, and cache behavior; configure budget limits.
- [ ] Test tool selection, argument validation, source attribution, grounding, prompt injection in retrieved text, and refusal to invent unsupported metrics.

### Acceptance gate

- Questions produce tool-grounded answers with filing references and periods.
- The model cannot override the deterministic calculations or silently fill missing values.
- No credential or sensitive cached SEC data is present in Git history or distributable artifacts.

## Phase 7 — Package and validate the Agensi-compatible skill

**Status: Not started.** Do not claim marketplace compatibility until current Agensi packaging, runtime, tool, and commercial requirements are verified from official materials.

### Work

- [ ] Verify the supported skill format, execution environment, permissions, dependencies, and submission rules.
- [ ] Create the skill package with `SKILL.md`, scripts, metric/source/methodology references, and worked examples.
- [ ] Keep orchestration separate from the Python engine; call the same public API/tool schemas.
- [ ] Test offline and in each supported agent environment with representative analysis and comparison requests.
- [ ] Prepare description, screenshots/examples, license, pricing and marketplace materials only after capability and commercial terms are verified.
- [ ] Audit credentials, private data, licensing, dependencies, financial claims, and package contents.

### Acceptance gate

- The packaged skill passes its own automated checks and manual examples in a supported environment.
- Installation instructions work from a clean environment.
- Its behavior, data limitations, and financial-analysis boundaries are clear.

## Milestone tracking

| Milestone | State | Current evidence / next gate |
| --- | --- | --- |
| Baseline SEC engine | Complete | Commit `95be2d6`; documented in README |
| Initial metric/validation/API expansion | Complete | Commit `a21da36`; 21 tests passed; six-company cached run produced 30 rows and zero validation findings |
| Phase 1 complete | Complete | Growth/CAGR added; 25 tests and six-company, six-year cached run passed with zero findings |
| Phase 2 complete | Partial | Finish retrieval, units, period, and restatement checks |
| Phase 3 complete | In progress | Broaden tests, add fixture-based integration/regression checks, and CI |
| Phase 4 complete | In progress | Finalize schema and add requested export/chart formats |
| Phase 5 complete | In progress | Stabilize public API; then decide and test FastAPI service |
| Phase 6 complete | Not started | Wait for Phases 1–5 gates |
| Phase 7 complete | Not started | Verify official Agensi requirements, then package and test |

## Immediate next actions

1. Extend validation and its structured finding contract.
2. Add integration/regression controls, then complete the output and service interfaces.
3. Build and test the grounded agent and packaging only after the preceding gates are stable.

## Development log and open issues

- **2026-12-17:** audited the current repository and wrote this staged plan. Confirmed 21 offline tests pass and a cached SEC run returns 30 company-year rows for six companies with zero validation findings.
- **2026-12-17:** documented Phase 1 formulas, concept maps, period types, missing-data rules, and observed cached-tag coverage in `docs/metric-reference.md`. No calculation code changed in this step.
- **2026-12-17:** implemented operating profit margin, working capital, and cash ratio with SEC fact provenance, output fields, comparison units, and validation checks. All 21 offline tests passed; an offline six-company run returned 30 rows with zero validation findings and all three new metrics populated in this cached reference set. Temporary CSV, JSON, comparison JSON, and Markdown outputs contained the expected 30 rows and new metric units/columns.
- **2026-12-17:** implemented return on equity and the strict quick ratio. ROE uses consecutive fiscal years and the same equity tag at both period ends; quick ratio requires cash, receivables, and short-term investments. All 21 offline tests passed; the 30-row cached analysis had zero validation findings, with ROE available for 24 rows and strict quick ratio for 5 rows. Temporary report outputs retained the new fields.
- **2026-12-17:** implemented long-term-debt-to-equity and operating-income-to-interest coverage, with a nonoverlapping aggregate/component debt selection rule and expense-sign normalization. All 22 offline tests passed; the 30-row cached analysis had zero validation findings, with debt-to-equity available for 28 rows and interest coverage for 6 rows. Temporary output included the new comparison units and report columns.
- **2026-12-17:** implemented positive-spend capex, free cash flow, FCF margin, and OCF-to-net-income with capex raw-value provenance. All 23 offline tests passed; the cached 30-row analysis had zero validation findings and populated all four metrics for all 30 rows. Generated comparison units were present, and Markdown header/data rows had matching column counts.
- **2026-12-17:** implemented asset and OCF growth plus three-/five-year CAGR for revenue, assets, and OCF. Rates require positive values and consecutive fiscal years; comparison outputs expose their reference periods. All 25 tests passed. A six-company, six-year cached run returned 36 rows with zero validation findings; growth and CAGR outputs were present and CSV/JSON/Markdown schemas were checked.
- **Open:** gross profit is unavailable for Amazon and Walmart in the cached Company Facts selection; check issuer filings and concept maps before treating the metric as generally supported.
- **Open:** no checked-in dashboard reference fixture or GitHub Actions workflow yet.
- **Open:** FastAPI, AI orchestration, conversational UI, charts/Excel/PDF, and Agensi packaging are not implemented.
