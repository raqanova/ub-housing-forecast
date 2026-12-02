# Splice of the quarterly price per m2 series (2021Q4 to 2022Q1)

- Old series (`regime=old`): NSO DT_NSO_0300_00V3, quarterly 2007Q4-2021Q4, thousand MNT/m2, all apartments.
- New series (`regime=new`): NSO DT_NSO_0300_00V4, monthly from 2022-02, million MNT/m2, new and existing flats separately. Converted to thousand MNT; all apartments = simple mean of new and existing, since no combined level is published. Quarters are means of their months. 2022Q1 uses Feb and Mar only (Jan is not published) and an incomplete latest quarter is dropped.
- Bridge: NSO y/y change of the total housing price (DT_NSO_0300_00V1), average of 2022-01..03 = 16.33%. Each district's old series is multiplied by k so that new(2022Q1) / (k * old(2021Q1)) = 1 + g. The same city-wide g is used for every district because no district y/y is published.

| district | old 2021Q1 | old 2021Q4 | new 2022Q1 | k | implied 2021Q4 to 2022Q1 |
|---|---|---|---|---|---|
| UB_total | 1800.0 | 1847.7 | 3047.5 | 1.455 | +13.3% |
| Bayangol | 1706.9 | 1749.1 | 2710.0 | 1.365 | +13.5% |
| Bayanzurkh | 1748.7 | 1782.0 | 2710.0 | 1.332 | +14.2% |
| Chingeltei | 2074.1 | 2159.0 | 3132.5 | 1.298 | +11.8% |
| Khan-Uul | 1904.8 | 1954.4 | 3362.5 | 1.517 | +13.4% |
| Songinokhairkhan | 1341.6 | 1379.4 | 2300.0 | 1.474 | +13.1% |
| Sukhbaatar | 2149.9 | 2193.6 | 3410.0 | 1.363 | +14.0% |

Without the splice the city average jumps +65% from 2021Q4 to 2022Q1. That is the change of method, not a price move.

Caveats: only the level of the old series is rescaled, its growth rates are untouched. The splice trusts the new method's own 2022 y/y. The district factors differ a lot, so the two methods also disagree on how districts compare.

`price_index_chained` in `ub_monthly.csv` is the 2022.I=1 index chained onto the 2023.I=1* (updated regression model) index at 2023-01, so 2023-01 = 1.0. `price_yoy_total_pct` uses the original-method y/y while it is published and the updated (*) method after that.
