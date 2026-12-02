# Raw data sources

Downloaded on 2026-12-02 with `scripts/fetch_data.py`. Row counts per table are in `_fetch_log.csv`.

NSO tables come from the PXWeb API at `https://data.1212.mn/api/v1/en/NSO/<folder>/<table>.px`; the browsable version is `https://data.1212.mn/pxweb/en/NSO/`. (`opendata.1212.mn` did not resolve.)

For each NSO key, `nso_<key>.csv` is a long table with one column per dimension (English labels), a `value` column and a normalised `period` column (`YYYY-MM`, `YYYY-Qn` or `YYYY`). The source labels are inconsistent, for example `2025-3` next to `2025-03`, and one month is labelled `22026-08`. The raw JSON-stat2 responses (`nso_<key>.json`, `nso_<key>_meta.json`) are not committed; `fetch_data.py` downloads them again.

Money and finance tables are Bank of Mongolia data republished by NSO.
`scripts/crawl_pxweb.py` lists every NSO table (1,481 at the time) if a table id needs to be looked up again.

Row counts are the cells in the long CSV. In multi-base tables (CPI) many cells are empty because each base year covers only part of the time span. "Non-null" is the number of cells with data.

## Housing (Ulaanbaatar)
| file key | NSO table | content | unit | freq | range | rows (non-null) |
|---|---|---|---|---|---|---|
| housing_price_index | DT_NSO_0300_071V0 | Housing price index. Three bases: 2022.I=1, 2023.I=1, and 2023.I=1 with an updated regression model (`*`) | index | M | 2022-01 – 2026-10 | 174 (111) |
| housing_price_change | DT_NSO_0300_00V1 | Annual % change: total, new and existing ("old") apartments. Old and new (`*`) methods | % y/y | M | 2022-01 – 2026-10 | 348 (252) |
| apt_price_m2_district_monthly | DT_NSO_0300_00V4 | Average price per m² of new and old apartments. Six central UB districts plus the average | million MNT/m² | M | 2022-02 – 2026-10 | 798 |
| apt_price_m2_district_quarterly | DT_NSO_0300_00V3 | Average price per m², six central districts plus the average. All apartments, no new/old split. Old methodology (2018) | thousand MNT/m² | Q | 2007-Q4 – 2021-Q4 | 399 |
| housing_stock | DT_NSO_1700_001V1 | National housing stock and living area | thousand m² | A | 1989 – 2025 | 74 |
| commissioned_dwellings | DT_NSO_1700_005V1 | Commissioned dwellings, total and living area, public and private | thousand m² | A | 1989 – 2025 | 222 |

The two m² price tables use different units and methodologies, and there is a break between 2021-Q4 and 2022-02. Only the monthly table from 2022 has the new/existing split.

## CPI
| key | table | content | unit | freq | range (non-null) | rows (non-null) |
|---|---|---|---|---|---|---|
| cpi_national_index | DT_NSO_0600_001V3 | National CPI level by 13 COICOP groups. Bases 2015, 2020 and 2023 =100 | index | M | 2006-01 – 2026-10 | 10500 (8003) |
| cpi_national_yoy | DT_NSO_0600_010V1 | National CPI by group | % y/y | M | 1993-01 – 2026-10 | 17052 (5603) |
| cpi_national_mom | DT_NSO_0600_009V1 | National CPI by group | % m/m | M | 1991-10 – 2026-10 | 17682 (5904) |
| cpi_ub_yoy | DT_NSO_0600_012V1 | Ulaanbaatar CPI by group | % y/y | M | 2010-01 – 2026-10 | 8484 (3309) |
| cpi_ub_mom | DT_NSO_0600_003V4 | Ulaanbaatar CPI by group | % m/m | M | 2001-01 – 2026-10 | 13020 (4765) |

## Money, credit, rates, FX
| key | source | content | unit | freq | range | rows (non-null) |
|---|---|---|---|---|---|---|
| mongolbank_policy_rate | `POST https://www.mongolbank.mn/mn/policy-interest-rate/data?startDate=…&endDate=…` (the endpoint behind https://www.mongolbank.mn/mn/policy-interest-rate) | Policy rate and corridor: repo, overnight deposit, overnight repo, overnight, emergency lending. One row per decision date | % p.a. | event | 2007-07-09 – 2026-11-03 | 63 |
| loan_rates | DT_NSO_0700_018V1 | Weighted average loan rates. MNT and FX by borrower (incl. individuals), by industry (incl. Construction, Real estate), consumer loan types, and a policy rate column. No separate mortgage rate | % | M | 2004-01 – 2026-09 | 13377 (6210) |
| mortgage_outstanding | DT_NSO_0700_027V1 | Outstanding mortgage loans to individuals (banks plus MIK), and number of mortgage borrowers | bn MNT; thousand persons | M | 2008-01 – 2026-09 | 450 |
| loans_individuals | DT_NSO_0700_031V1 | Outstanding loans to individuals by type (consumer, salary, pension, car, etc.) | bn MNT | M | 2016-03 – 2026-09 | 1397 |
| money_supply | DT_NSO_0700_001V2 | M2, M1, quasi-money and their components, currency in circulation | bn MNT | M | 1990-12 – 2026-10 | 3285 (3283) |
| exchange_rates | DT_NSO_0700_008V1 | Official MNT rate for USD, EUR, RUB, CNY, KRW, JPY and GBP. period average and end of period | MNT per unit | M | 1980-01 – 2026-10 | 8032 (3671) |
| reer_neer | DT_NSO_0700_030V1 | Real and nominal effective exchange rate | index | M | 2000-01 – 2026-08 | 640 |

## Construction (optional extras)
| key | table | content | unit | freq | range | rows (non-null) |
|---|---|---|---|---|---|---|
| construction_by_type_q | DT_NSO_0902_002V1 | Construction and capital repair output by type (incl. residential buildings) and region (incl. Ulaanbaatar). cumulative year to date | mn MNT | Q | 1989-Q4 – 2026-Q3 | 48832 (23069) |
| commissioned_construction_region | DT_NSO_0902_009V1 | Commissioned construction by type (incl. residential) and region | mn MNT | A | 1989 – 2025 | 8288 (2784) |
| construction_cost_index | DT_NSO_1100_015V2 | Construction cost index: overall, residential, non-residential, civil engineering. 2015=100 plus % changes | index / % | Q | 2016-Q1 – 2025-Q4 | 640 (604) |
| construction_cost_index_change | DT_NSO_1100_015V3 | Same index on the new 2024=100 base | index / % | Q | 2025-Q1 – 2026-Q2 | 112 |

## Not downloaded: needs a manual download
- New mortgage issuance (monthly flow) and the average mortgage interest rate. These are not on NSO PXWeb. Bank of Mongolia publishes them on its statistics portal, https://stat.mongolbank.mn, under the loan and mortgage reports, and in the monthly mortgage press releases on https://www.mongolbank.mn. The portal is a JavaScript app. Its API (`stat.mongolbank.mn/api/report/...`) returned HTTP 500 to plain requests. To get these series, open the portal in a browser and export them to Excel by hand. A rough substitute in the meantime: the monthly change in `mortgage_outstanding`. Note that the state 6% programme rate is fixed by policy.
- District-level breakdown of new vs existing prices before 2022. NSO only publishes the all-apartment average per m² for 2007–2021.
