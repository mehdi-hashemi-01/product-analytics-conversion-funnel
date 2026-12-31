# Stage 15 | Customer Retention & Cohort Analysis

This stage extends the monthly new/returning analysis into cohort-based retention, reactivation, first observed buying, and repeat purchasing. It addresses whether users acquired in different observed months remain active, become buyers, or buy again at the same cohort age. It does not estimate causal effects, permanent churn, or customer lifetime value.

## Run locally

Merge the package into the existing Product Analytics & Conversion Funnel repository. Keep the existing README and prior stages. Only the prepared Stage 03 dataset is required.

1. In PyCharm, with the existing Anaconda environment (DuckDB, pandas, NumPy, Matplotlib), run `scripts/15_analyze_customer_retention.py`.
2. Verify that every row in `reports/tables/15_validation.csv` is PASS.
3. Run `scripts/15_plot_customer_retention.py`. Nine PNG figures appear under `assets/figures/`.
4. Optionally run `tests/test_stage15.py` for the separate synthetic fixture.

The source is `dataset/processed/events.parquet`, using these columns: `user_id`, `event_time`, `event_type`, `event_multiplicity`, `price`, `user_event_eligible`, and `purchase_value_eligible`. The stage counts eligible user activity even when the session is missing. Raw event counts retain the original multiplicity. Cohort and day outcomes count distinct people and dates, not event multiplicities. UTC calendar dates from October 1, 2019 to February 29, 2020 are included.

The analyzer partitions observations into 16 user buckets so each person's observed history stays together. DuckDB uses four threads and a 4 GB memory limit. Temporary Parquet partitions and a spill-capable DuckDB database are created beside the prepared input and removed at exit. Allow sufficient free disk space. Only aggregate CSVs are exported; user IDs are not exported. The validation file is removed at the start of a rerun, so plotting requires a fresh successful analysis. The synthetic test uses a separate temporary directory and never touches the real dataset.

## Definitions

| Metric or group | Definition |
|:--|:--|
| Acquisition cohort | Calendar month of a user's first eligible observed activity. |
| Purchase cohort | Calendar month of a user's first observed purchase, independent of eligible sessions. |
| Calendar cohort age M0, M1, ... | Number of calendar-month boundaries since the anchor month. M1 is the next calendar month, not a 30-day window. |
| Monthly activity retention | Users in an acquisition cohort active during a specified month / original cohort size. |
| Monthly acquisition buyer rate | Users in that acquisition cohort with any purchase during the specified month / original cohort size. |
| Active buyer rate | Buyers / active users within a given cohort and month. |
| Cumulative first observed buyer rate | Distinct original acquisition cohort users whose first purchase occurred by that age / original cohort size. |
| Monthly purchase retention | Users in the first-purchase cohort with at least one purchase at that age / original purchase cohort size. M0 is 100% by definition. |
| Cumulative repeat purchase | Distinct first-purchase cohort users with a purchase in a later calendar month by the specified age / original purchase cohort size. M0 is 0% by definition. |
| D1/D7/D30 exact activity | Users who are active exactly 1, 7 or 30 UTC dates after first observed activity / users with full follow-up for that horizon. |
| D1/D7/D30 within-window activity | Users active on any later UTC date from day 1 through the horizon, inclusive / users with full follow-up. |
| Fixed-day repeat purchasing | Same exact-day and within-window definitions, anchored to first purchase date and requiring a purchase on the later UTC date. Same-date purchase events do not establish another purchase occasion. |
| New users | Active users first observed in the current calendar month. |
| Consecutive users | Active users also active in the preceding calendar month. |
| Reactivated users | Active users observed earlier, but not active in the immediately preceding month. |
| Previous-month return rate | Current consecutive users / all users active in the preceding month. |
| Previous-month not returned | Previous-month users not active in the current month; not necessarily permanent churn. |
| Next-month return by buyer status | Users active in the following calendar month / all active base-month users, separated by whether a purchase was recorded in the base month. |
| Recorded purchase value | Sum of eligible finite purchase prices multiplied by event multiplicity. |
| Value per original cohort user | Recorded value divided by the original cohort size, including users inactive in the specified month. |

Acquisition and purchase cohorts are distinct populations. For example, a user first seen in October who makes the first recorded purchase in December belongs to the October activity cohort and the December purchase cohort. The same user can be inactive in November, then reactivate in December. Discrete-month retention is not survival: returning after a gap is permitted, so an individual cohort's monthly retention curve can rise.

The later-calendar-month purchase definition intentionally excludes additional purchase days within the first purchase month. Fixed-day repeat purchase metrics detect purchases on distinct dates even within the same calendar month. The monthly lifecycle report also gives buyers with two or more distinct purchase dates in a month; this is not a verified number of orders.

## Exposure and censoring

- All users present in October are first-observed new users by construction. True acquisition and buying dates prior to the dataset are not known. Avoid comparing October as though it represents a clean acquisition cohort.
- Monthly matrices contain only observed calendar ages. February cohorts have M0 only. Unobserved cells are grey and blank, not zero. An observed cell with a nonempty cohort and no return is zero.
- For D1/D7/D30, include users only if the entire requested window ends on or before February 29. This eligibility requirement applies equally to exact-day and within-window outcomes, even if a return was already observed early. Later-February cohorts may contain only a subset of the original cohort for shorter windows, and have no D30 follow-up. Each panel displays eligible sample sizes. The eligible set changes across horizons; within-window rates need not be nondecreasing across horizons if the denominator changes.
- A calendar-date window differs from a rolling elapsed-time window (e.g., crossing midnight can satisfy D1). No March or subsequent behavior is available.
- Weighted age-level rates pool the counts of all cohorts with observed support at that age. The set of cohorts changes at every age, so these points are not a fixed-population survival curve. Read the support chart and cohort-specific matrices alongside the pooled rates.
- Buyer-status retention is descriptive: the groups may differ in purchase history, user tenure, exposure, and intent. Comparing the groups does not identify a causal effect of a purchase.
- Recorded purchase prices may include repeated event records or multiple products per transaction. They are in source price units, not verified net revenue, order value, profit, or lifetime value. Coverage is available in CSVs for each applicable cohort and month.

## Cross-checks against Stage 14

With the same prepared data snapshot and eligibility criteria, compare the stage 15 `15_monthly_lifecycle.csv` with the stage 14 `14_monthly_totals.csv` and `14_monthly_users.csv`:

- Monthly active users, buyers, weighted purchase events and recorded value should reconcile.
- Stage 14's New user count equals Stage 15's New count.
- Stage 14's Returning user count equals Stage 15's Consecutive plus Reactivated counts.
- Stage 14's next-month returned users, summed over New and Returning for a base month, equals Stage 15's Consecutive users in the following month.

These are useful external checks but Stage 15 does not require the Stage 14 CSVs. Stage 15 independently reconciles directly to the Stage 03 source.

## Generated reports

| CSV under reports/tables | Contents |
|:--|:--|
| 15_coverage.csv | Monthly source dates, active users, buyers, weighted event and recorded value totals |
| 15_acquisition_cohorts.csv | M0–M4 acquisition cohort sizes, active users, buyer rates, cumulative first purchase and value |
| 15_purchase_cohorts.csv | First-purchase cohorts, activity, monthly purchase rates, cumulative later-month repeat purchase and value |
| 15_daily_retention.csv | Activity and purchase D1/D7/D30 exact-day and within-window rates, denominators, incomplete follow-up counts |
| 15_monthly_lifecycle.csv | New, consecutive and reactivated users, inactive prior history, buyers and prior-month return |
| 15_retention_by_buyer_status.csv | Base-month buyers and non-buyers, following-month eligible and returned users |
| 15_age_summary.csv | Weighted retention and cumulative outcome by cohort age, supported cohort counts and original users |
| 15_validation.csv | Independent source, uniqueness, cohort bounds, count/value reconciliation, censoring and lifecycle checks |

Rates in the CSVs are percentages, not proportions. A blank rate means no eligible denominator. There are 15 observed cohort-month cells in each calendar-month cohort table, and 30 daily horizon rows across the two anchor types. Recorded value is exported only as eligible event value; it is not substituted with a modeled revenue amount.

| PNG under assets/figures | Main comparison |
|:--|:--|
| 15_activity_cohorts.png | Acquisition-cohort activity retention and monthly buyer rates |
| 15_purchase_cohorts.png | First-purchase cohort monthly buying and cumulative repeat buying |
| 15_first_purchase.png | Cumulative first observed purchase from acquisition |
| 15_daily_activity.png | D1/D7/D30 exact-day and within-window return with sample sizes |
| 15_daily_purchase.png | D1/D7/D30 exact-day and within-window repeat purchase with sample sizes |
| 15_lifecycle.png | New, consecutive and reactivated users and monthly return rates |
| 15_buyer_status.png | Next-month activity by base-month purchase status |
| 15_age_summary.png | Weighted cohort-age retention and changing support |
| 15_cohort_value.png | Cumulative recorded purchase value per original cohort user |

## Questions to answer using the real results

1. Which acquisition cohorts retain the largest share at the same observable age (M1 or M2)?
2. How quickly do newly observed users make their first recorded purchase?
3. How do calendar-month purchase retention and cumulative repeat buying differ?
4. Which groups return or purchase within 1, 7 and 30 UTC days, and how much follow-up supports the rates?
5. Does the returning-user population grow through consecutive activity, reactivation, or both?
6. Do prior-month buyers return more often than non-buyers, and how much traffic does each group represent?
7. How do cumulative recorded purchase value and cohort size relate at matched ages?
8. Which observed engagement or retention gaps suggest controlled tests of activation, replenishment, or reactivation?

## Validation and status

The supplied synthetic fixture exercises gaps in activity, later-month buying, same-day event multiplicity, purchase value coverage, invalid-user exclusions, a leap-year D30 boundary, no March follow-up, and an isolated disk-backed run. The test verifies both the CSV and PNG pipelines and the 32 report validations. The synthetic end-to-end pipeline was tested with DuckDB 1.4.4 and 2.0.1. Scalar validation queries use the connection API instead of Relation.fetchone(). The real prepared dataset was not available for execution during package creation; no numerical project findings are included. Run the analyzer and review the real-data validation report before changing the project README to `Step_15_Completed`.
