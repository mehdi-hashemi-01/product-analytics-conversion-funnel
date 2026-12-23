# Stage 11 | Category & Brand Performance Analysis

Extract the folders into the repository root alongside Stage 10. Run in PyCharm or from the project root using the Stage 10 environment (DuckDB, pandas, NumPy and Matplotlib).

```bash
python scripts/11_analyze_category_brand.py
python scripts/11_plot_category_brand.py
```

Optional synthetic checks run with `python tests/test_stage11.py`. The two main scripts require the following files from the same data snapshot.

- `dataset/processed/events.parquet` with product_id, category_id, brand, event_multiplicity and session_event_eligible
- `reports/tables/10_product_performance.csv`
- `reports/tables/10_monthly_product_performance.csv`
- `reports/tables/10_validation.csv` with passing checks

## Reading the results

Start with `reports/tables/11_validation.csv`. Use the outputs only after all checks pass. The plotting script writes ten PNGs to `assets/figures`. Treat identifiers as text when importing CSVs into spreadsheets to preserve long category IDs and leading zeros.

### Why did conversion change?

Read `11_mix_summary.csv` first. Compare the signed contributions in percentage points. A negative value pulls conversion down. Positive values offset the decline. Use unrounded counts to reconcile the change. The displayed November and February rates in Stage 10 were rounded.

For each product, w is its share of viewed session-product units and r is its conversion in percent. A and B are November 2019 and February 2020. Shared products contribute through two terms.

- **mix_pp** equals (wB − wA) × (rA + rB) / 2.
- **within_pp** equals (rB − rA) × (wA + wB) / 2.
- **entry_pp** adds wB × rB for products viewed only in B.
- **exit_pp** subtracts wA × rA for products viewed only in A.

The four terms sum to change_pp. Entry and exit describe observed traffic. They cannot establish launches or delistings. For a broader composition measure add mix_pp, entry_pp and exit_pp. Compare that sum with within_pp. Report opposing signs explicitly. The decomposition is descriptive and cannot identify causes such as stockouts or campaign changes.

Inspect `11_product_mix.csv`, `11_category_contributions.csv` and `11_brand_contributions.csv` to locate the largest negative contributions. Each grouping sums to the same global change. Adding the two groupings together would double count it.

### Where should we investigate first?

Sort `11_category_opportunity.csv` by additional_paths and inspect coverage_pct and `11_category_peer_bands.csv`. For each Stage 10 price band, pool paths and views across other known categories with views. Require at least three other categories and 500 peer views. Keep categories with at least 1,000 supported views. Zero and unknown price bands stay separate. These are configurable screening thresholds.

Expected paths sum the focal category's supported views in each band times that band's peer conversion as a fraction. The opportunity is the positive part of expected minus actual paths across supported bands. The matrix splits traffic at the 75th percentile and conversion at a zero gap. Underperformance can reflect product differences even within a price band. Check category coverage, stock and traffic sources before testing a change. The estimate assumes fixed traffic and does not forecast incremental orders or revenue.

### What do the other reports measure?

- `11_product_mapping.csv` uses one static label per product across eligible events. A single observed category ID or normalized brand fills gaps for that product. Multiple distinct labels become [conflict]. Missing labels become [missing]. Brand normalization trims whitespace, lowercases text and treats unknown as missing.
- `11_category_performance.csv`, `11_brand_performance.csv`, `11_monthly_category.csv` and `11_monthly_brand.csv` pool Stage 10 counts before computing rates. Each viewed session-product counts once per product. The strict path requires view, cart and purchase in increasing time order within that unit. Month follows the first eligible event. Blank rates indicate zero denominators.
- Cart non-completion uses all carted units, including those without a prior view. Recovery requires full seven-day coverage and a later same-user, same-product purchase after session end. Several carts can match one purchase.
- `11_brand_in_category.csv` reports purchase event shares within each category including unresolved brands. These shares describe this dataset only. Events can repeat and cannot identify distinct orders.
- `11_category_pareto.csv` and `11_brand_pareto.csv` include zero-purchase known groups. known_share_pct uses known events only. purchase_share_pct retains the full denominator. first_80 includes the crossing group.
- `11_brand_sensitivity.csv` compares all products, products with one known brand, the fully labeled subset, missing and conflicting labels. These rows overlap. Differences indicate sensitivity to coverage.

## Suggested commit

`feat(analytics): add category and brand funnels, peer benchmarks and product mix decomposition`
