# Stage 12 | Price sensitivity and conversion

Extract into the existing repository. Use PyCharm with the Stage 10 interpreter (DuckDB, pandas, NumPy, Matplotlib). The analysis reads these files from a single snapshot.

- dataset/processed/events.parquet
- reports/tables/10_monthly_product_performance.csv
- reports/tables/10_validation.csv

Run `scripts/12_analyze_price_sensitivity.py`, check `reports/tables/12_validation.csv`, then run `scripts/12_plot_price_sensitivity.py`. The scripts locate the project from their own paths. Allow free space for temporary partitions and spill under dataset/processed. DuckDB uses four threads and a 4 GB limit. Python also needs memory. Optional synthetic tests run directly from `tests/test_stage12.py`.

## Measurement

Each user, session and product with a view contributes one unit. Month follows the first eligible event in UTC, including events preceding the view. The exposure price is the price at the first view. Multiple prices at that timestamp are ambiguous. Missing, ineligible or nonfinite prices are invalid, and eligible zeros are reported separately. Later prices never replace an unusable first price. Stage 10 assigned a fixed median band to each product. Here the same product can enter several bands across sessions.

Carts require a strictly later addition. Purchases require a purchase strictly after such an addition. Repeated events do not multiply paths. Conversion divides purchases by views, cart rate divides carts by views, and completion divides purchases by carts. Blank rates indicate insufficient observations. Prices are in source units. All differences labeled pp are percentage points.

## Reading the 13 CSV reports

1. **12_validation** reconciles all viewed units, ordered carts and completed paths with Stage 10 for each product and month before price exclusions. The number of checks depends on available comparisons. Stop on failure. PASS verifies arithmetic and alignment. Inspect support separately.
2. **12_price_quality** shows coverage and funnel rates by status. With zero positive views, interpret only the quality and validation reports.
3. **12_price_bands** and **12_monthly_bands** pool positive first-view exposures. Compare the raw gaps with the decomposition.
4. **12_band_decomposition** compares every populated pair of bands, higher minus lower. For each shared product, let w be its share of viewed units within a band and r its conversion in percent. Within equals the sum of (rH − rL) × (wH + wL) / 2. Shared mix equals the sum of (wH − wL) × (rH + rL) / 2. Composition adds high-only wH × rH and subtracts low-only wL × rL from shared mix. Gap equals within plus composition. Inspect both overlap percentages. With no shared products, within is zero by construction and a within-product comparison is unavailable. Low overlap limits inference even if the arithmetic reconciles.
5. **12_product_month** contains the lower weighted median of first-view prices, one vote per valid unit. **12_price_changes**, **12_change_summary** and **12_monthly_changes** compare consecutive calendar months with at least 100 priced views in each. An increase or decrease requires at least 5% change. Stable includes smaller movements. Monthly rates cover all valid exposures, including prices away from the median. Products can contribute multiple transitions.
6. **12_matched_prices** and **12_matched_summary** compare the two most frequent supported prices in the same product-month. Each price needs 30 views. Ties favor lower prices. Keep the pair only when the higher price is at least 5% above the lower. Positive delta means higher observed conversion at the higher price. Both comparison designs weight each difference by the smaller view count. The median difference is unweighted.
7. **12_support_sensitivity** repeats matching with 10, 30, 50 and 100 minimum views per price. Compare the direction and size alongside product counts. A stricter rule can change the sample.
8. **12_nov_feb_bridge** directly connects to Stage 11. Sum contribution_pp to recover the full November 2019 to February 2020 change, approximately −0.3563 pp in the original charts. Sum within_pp to compare with −0.3826 pp. Product classifications use positive prices. The contributions retain all views, including unresolved exposures. Limited data covers shared products below the monthly minimum. Entry and exit are based on observed views only. The table is empty if either month is absent.

Nine figures go to assets/figures. The overlap figure hides unsupported within-product comparisons. Empty panels are intentional when thresholds leave no observations.

## Decision rule

Review overlap and matched sample size before drawing conclusions. Check both the cart and full conversion columns. If higher observed prices coincide with lower conversion across several support thresholds, inspect promotions, product availability, channel mix and timing. A product-month comparison can still compare different audiences and different days. These results describe associations. They do not measure causal price elasticity, margin impact or an optimal selling price.

Suggested commit

`feat(analytics): compare same-product prices and decompose conversion gaps by product mix`
