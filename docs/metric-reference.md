# Financial metric reference

**Status:** design contract for Phase 1; document reviewed before implementation.  
**Scope:** annual SEC Company Facts for US-GAAP filers, selected from an original 10-K as described in [analysis-spec.md](analysis-spec.md).

This file defines what each metric means, which facts may supply it, and when the engine must leave it unavailable. SEC tag presence in Company Facts is not proof that an exact fact is available for the selected 10-K, accession, unit, and period. Runtime selection must still match the filing and period rules.

## Common rules

- Monetary inputs must be in the same currency and unit. The current engine selects `USD`; unsupported or mixed units remain unavailable.
- Flow facts use a duration spanning 350–380 days, tagged `FY`, ending on the chosen filing's report date and belonging to that filing accession. Balance-sheet facts use an instant at that report date and accession.
- Use one fact per concept and never add alternate concepts as if they were separate items. A fallback is tried only if the preferred tag has no eligible fact; ambiguity in a preferred tag is a warning, not permission to use another tag.
- Derived ratios require all stated inputs. Missing inputs are not zero. A zero denominator produces a null metric and a warning.
- Keep the selected tag, unit, period, accession, and filing URL with each source fact. For derived values, retain source links for every operand.
- The formulas below are accounting-analysis definitions, not investment recommendations. Cross-industry comparisons need context.

## Metrics and concept maps

| Output | Definition | SEC concepts and period | Missing / edge rule |
| --- | --- | --- | --- |
| Revenue | Reported annual revenue | `RevenueFromContractWithCustomerExcludingAssessedTax`; fallback `Revenues` — duration | Existing policy: first eligible concept only. Do not add both. |
| Net income | Reported annual net income or loss | `NetIncomeLoss` — duration | Preserve negative values. |
| Operating cash flow (OCF) | Net cash provided by or used in operating activities | `NetCashProvidedByUsedInOperatingActivities` — duration | Preserve sign. |
| Gross profit | Reported annual gross profit | `GrossProfit` — duration | No derivation from cost of revenue in Phase 1; unavailable stays null. |
| Cost of revenue (validation input) | Reported annual cost of revenue, used only to cross-check gross profit | `CostOfRevenue`; fallback `CostOfGoodsAndServicesSold` — duration | Not a substitute gross-profit formula; optional when a compatible fact is available. Ambiguous facts are warned. |
| Total assets | Reported assets at fiscal year end | `Assets` — instant | Exact accession and end date required. |
| Total liabilities | Reported liabilities; fallback total assets minus total equity | `Liabilities`, `Assets`, and equity map below — instant | Fallback only when both operands match issuer, filing, unit, and date. |
| Total equity | Equity including noncontrolling interests; fallback `StockholdersEquity` | `StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest`; fallback `StockholdersEquity` — instant | For a multi-year return calculation, use the same equity concept at both endpoints. |
| Net profit margin | Net income / revenue | Annual duration facts | Null if revenue is zero or either input is missing. |
| Gross profit margin | Gross profit / revenue | Annual duration facts | Null if revenue is zero or gross profit is missing. |
| Operating profit margin | Operating income / revenue | `OperatingIncomeLoss` / revenue — duration | Name this *operating* margin; it is not EBITDA margin. Null on missing input or zero revenue. |
| OCF margin | OCF / revenue | Annual duration facts | Null on missing input or zero revenue. |
| Liabilities to assets | Total liabilities / total assets | Matching year-end instant facts | Broad leverage proxy; do not call it debt-to-assets. Null on missing input or zero assets. |
| Current ratio | Current assets / current liabilities | `AssetsCurrent` / `LiabilitiesCurrent` — instant | Null if an input is missing or current liabilities are zero. |
| Working capital | Current assets − current liabilities | `AssetsCurrent` − `LiabilitiesCurrent` — instant | USD amount; negative values are valid and must be retained. |
| Quick ratio | (cash and equivalents + current receivables + short-term investments) / current liabilities | `CashAndCashEquivalentsAtCarryingValue` + `AccountsReceivableNetCurrent` + `ShortTermInvestments`, divided by `LiabilitiesCurrent` — instant | Strict component definition: require every component and the denominator. Do not treat an unreported investment or receivable as zero. This is expected to have limited coverage until additional reviewed concepts are mapped. |
| Cash ratio | Cash and cash equivalents / current liabilities | `CashAndCashEquivalentsAtCarryingValue` / `LiabilitiesCurrent` — instant | Cash-only definition; does not add marketable securities. Null on missing input or zero liabilities. |
| Return on assets (ROA) | Net income / average beginning and ending total assets | `NetIncomeLoss` — duration; `Assets` — two instants | Require consecutive fiscal years and positive average assets. Null if either asset value is unavailable. |
| Return on equity (ROE) | Net income / average beginning and ending total equity | `NetIncomeLoss` — duration; equity map — two instants | Require the same equity concept at both endpoints and a positive average equity. Return null with a warning for zero or negative average equity. |
| Long-term debt to equity | Reported long-term debt / total equity | `LongTermDebt`; fallback sum of `LongTermDebtCurrent` and `LongTermDebtNoncurrent` only when both eligible facts exist and `LongTermDebt` does not — instant | This deliberately measures long-term debt, not all interest-bearing obligations. Do not add short-term borrowings or commercial paper to the aggregate. Null when equity is zero/nonpositive or a full long-term-debt amount cannot be established. |
| Operating-income-to-interest coverage | Operating income / absolute interest expense | `OperatingIncomeLoss` / `InterestExpenseNonoperating` — duration | This is a narrow operating-income coverage proxy, not a universal EBIT measure. Normalize interest expense with absolute value because expense presentation signs vary. Null if either fact is missing or interest expense is zero. |
| Capital expenditure (capex) | Cash paid to acquire PP&E | `PaymentsToAcquirePropertyPlantAndEquipment`; fallback `PaymentsToAcquireProductiveAssets` — duration | Use one eligible concept, never sum alternatives. Convert reported cash-outflow signs to a positive spend amount using absolute value; preserve raw fact and disclose normalization. Broader productive-asset purchases are not exactly the same as PP&E purchases. |
| Free cash flow (FCF) | OCF − positive capex | OCF and capex — duration | Excludes other investing flows such as acquisitions and some intangible purchases; label the definition. Null if either input is unavailable. |
| FCF margin | FCF / revenue | Annual duration facts | Null if revenue is zero or any input is unavailable. |
| OCF-to-net-income | OCF / net income | Annual duration facts | Null if net income is zero or an input is unavailable. Negative/near-zero earnings make this ratio hard to interpret; retain a warning. |
| Revenue growth | (current revenue − previous revenue) / previous revenue | Two adjacent annual duration facts | Require positive prior revenue and consecutive fiscal-year observations. Store both period ends. |
| Net-income growth | (current net income − prior net income) / prior net income | Two adjacent annual duration facts | Report only when prior net income is positive and years are consecutive. If prior is zero or negative, leave percent growth null; retain the absolute dollar change. |
| Asset growth | (current assets − prior assets) / prior assets | Two adjacent year-end instant facts | Require positive prior assets and consecutive fiscal-year observations. Store both period ends. |
| OCF growth | (current OCF − prior OCF) / prior OCF | Two adjacent annual duration facts | Require positive prior OCF and consecutive fiscal-year observations. If prior is zero/negative, percent growth is null. |
| Revenue, assets, and OCF CAGR (3y / 5y) | `(ending value / starting value)^(1 / elapsed fiscal years) − 1` | Annual series | Require a complete consecutive series of 4 / 6 fiscal-year observations and positive values at every point. Store both period ends. The default five-observation request can produce 3-year but not 5-year CAGR; request at least six years for 5-year CAGR. |

All ratio outputs are decimals; percentage formatting belongs to reports. Monetary outputs use USD when the selected fact is USD. Growth and CAGR outputs are decimal rates and carry their start/end period dates.

## Cached reference-set coverage check

The repository's six cached Company Facts responses were inspected on 2026-12-17. Counts below mean only that the standard tag occurs somewhere in that issuer's cached Company Facts response. They do **not** confirm that a fact matches the selected 10-K, accession, unit, or exact fiscal period.

| Concept(s) | Cached issuers with tag present | Note |
| --- | ---: | --- |
| `OperatingIncomeLoss` | 6/6 | Candidate coverage for operating margin; exact annual fact still must be selected. |
| `AssetsCurrent`, `LiabilitiesCurrent`, `InventoryNet` | 6/6 each | Supports current ratio and working capital concept selection. |
| `CashAndCashEquivalentsAtCarryingValue` | 6/6 | Candidate cash-ratio input. |
| `AccountsReceivableNetCurrent` | 4/6 | Constrains strict quick-ratio coverage. |
| `ShortTermInvestments` | 2/6 | Strict quick ratio requires this and receivables; only 1/6 cached issuers had all three quick-asset tags present. |
| `LongTermDebt`, `LongTermDebtCurrent`, `LongTermDebtNoncurrent` | 6/6 each | Prefer the aggregate `LongTermDebt`; use current plus noncurrent only as a complete fallback, never alongside the aggregate. |
| `InterestExpenseNonoperating` | 3/6 | Interest coverage will be unavailable for issuers without a compatible expense fact unless a new alternative is separately reviewed. |
| `PaymentsToAcquirePropertyPlantAndEquipment` | 5/6 | Candidate capex input. `PaymentsToAcquireProductiveAssets` occurs in 3/6; eligible overlap and sign must be checked per filing. |
| `NetCashProvidedByUsedInOperatingActivities` | 6/6 | Candidate OCF input. |

These are coverage observations for the current reference set, not promises about all issuers or future filings. Do not infer absence of an expense or asset from a missing Company Facts tag.

## Sources and review notes

### First implementation batch

Operating profit margin, working capital, and cash ratio are implemented with the definitions above. On 2026-12-17, the offline six-company/five-year cached run produced 30 rows; all three metrics were populated in all 30 rows, with zero validation findings. The offline suite passed, and generated CSV, JSON, comparison JSON, and Markdown outputs were checked for the new fields and units. Return on equity and the strict quick ratio were then implemented; the same 30-row run had zero validation findings, with ROE populated in 24 rows and strict quick ratio in 5. Long-term-debt-to-equity and operating-income-to-interest coverage were then implemented; the suite passed with 22 tests, and the 30-row run had zero validation findings, with debt-to-equity populated in 28 rows and interest coverage in 6. Capex, free cash flow, FCF margin, and OCF-to-net-income were then implemented; the 23-test suite passed, and the cached 30-row analysis had zero validation findings with all four measures populated for every row. Generated Markdown header/data rows had matching columns. This is evidence for the current cache and period selection only, not a coverage guarantee for other filings or issuers.

- SEC [EDGAR APIs](https://www.sec.gov/search-filings/edgar-application-programming-interfaces): Company Facts returns company concepts and facts by unit; SEC cautions that calendar frames approximate issuer fiscal periods. This project uses accession- and date-specific facts instead of frame aggregates.
- SEC [XBRL glossary](https://www.sec.gov/data-research/structured-data/inline-xbrl/xbrl-glossary-terms): period type distinguishes instant from duration facts.
- FASB [Consolidated and Nonconsolidated Entities implementation guide](https://xbrl.fasb.org/impguidance/CNE_TIG/consolidatedandnonconsolidatedentities_1.pdf): taxonomy concept labels and examples, including equity and interest-expense concepts.
- FASB [2024 taxonomy release notes](https://storage.fasb.org/2024%20GAAP%20Meta%20Model%20Relationships%20Taxonomy%20Release%20Notes.pdf): describes PP&E acquisition payments as cash outflows.
- FASB [reorganizations implementation guide](https://xbrl.fasb.org/impguidance/REO1_TIG/reorganizations.pdf): presents PP&E acquisition payments as a duration cash-flow concept.
- SEC [standard taxonomies](https://www.sec.gov/data-research/structured-data/taxonomies-schemas/standard-taxonomies/operating-companies): the taxonomy changes over time; review the applicable taxonomy and issuer filing when concepts change.

## Implementation decisions before coding

1. Implement short-term ratios with exact source trace and nulls when one required component is missing.
2. Label the debt measure `long_term_debt_to_equity`; the reference does not currently support a complete and comparable all-debt total for every issuer.
3. Label interest coverage `operating_income_to_interest_coverage` and do not describe `OperatingIncomeLoss` as full EBIT.
4. Normalize capex to positive spend for calculation, while keeping its raw reported value and selected concept in provenance.
5. Review eligible facts and actual period coverage in each selected filing before accepting the corresponding metric implementation.
