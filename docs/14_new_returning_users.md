# Stage 14 | New vs Returning Users

Does the fall in conversion from November 2019 to February 2020 coincide with a change in the share of new and returning users, with weaker performance within those groups, or both? Stage 14 compares monthly acquisition, engagement, first purchases, repeat buying, funnel completion and return behavior.

## Run in PyCharm

Merge the included folders into the existing project. Use the Python environment from Stage 13 (DuckDB, pandas, NumPy and Matplotlib). The prepared Stage 03 dataset is the only required input.

1. Run `scripts/14_analyze_new_returning_users.py`.
2. Open `reports/tables/14_validation.csv` and confirm that every check is PASS.
3. Run `scripts/14_plot_new_returning_users.py`. Nine PNG figures are written to `assets/figures/`.
4. Run `tests/test_stage14.py` for an isolated synthetic test, if needed.

The analyzer reads `dataset/processed/events.parquet`. It requires `user_id`, `user_session`, `product_id`, `event_time`, `event_type`, `event_multiplicity`, `price`, `purchase_value_eligible`, `user_event_eligible` and `session_event_eligible`. DuckDB is configured for four threads and a 4 GB memory limit. Temporary partitioned Parquet files and a database are created beside the prepared data and removed on normal exit. Leave enough free disk space. Only aggregate CSVs are exported. The test uses a temporary directory and never modifies the real dataset.

**DuckDB compatibility:** The analyzer uses connection-based scalar queries (`execute().fetchone()`), including in the validation checks. The pipeline is tested with DuckDB 1.4.4 and 2.0.1. No downgrade is required.

## User definitions and observation limits

Use the distinct user and calendar month (UTC) as the primary grain. Include October 1, 2019 through February 29, 2020 inclusive, using eligible user activity.

| Group | Definition at month start or first observed activity |
|---|---|
| New | First observed activity occurs in the current month. The user remains in this group throughout that month. |
| Returning | First observed activity was in an earlier month. The user must have eligible activity in the current month. |
| Returning / no prior purchase | Returning user with no observed purchase earlier than the current month. |
| Returning / prior buyer | Returning user with at least one observed purchase earlier than the current month. |

October is the first observation month and everyone is classified as New in October. Earlier activity is unobservable, so New denotes first observed within the dataset, not verified first-time customers. The November–February decomposition begins after the initial month. A user can appear in more than one month. Summing monthly active users gives active user-months; the unique population is reported separately.

A user first observed with a purchase can be a New buyer even without a valid session. Buying during the current month does not reassign their history group. When comparing with Stage 13, February Returning users correspond to February-active historical profiles and February New users to the February-only group, provided the underlying snapshot and eligibility rules match.

## Metrics

| Metric | Calculation |
|---|---|
| Active users | Distinct eligible users in the month |
| User share | Group active users / all active users in the month |
| Engagement | Distinct active UTC dates, session labels, viewed products and raw event counts per active user |
| Buyer rate | Active users with at least one purchase event / active users in the group |
| First observed buyer rate | Users with their first observed purchase in the month / active users in the group |
| Purchase event share | Group purchase events / all purchase events in the month, using event multiplicity |
| Recorded purchase value | Sum of eligible finite purchase prices times event multiplicity |
| Value coverage | Eligible valued purchase events / all purchase events |
| View to cart | Viewed same-product units with a strictly later cart / viewed units |
| Strict conversion | Viewed same-product units with a strictly later cart and purchase / viewed units |
| Ordered cart to purchase | Completed ordered paths / viewed units with a strictly later cart |
| Cart non-completion | Carted units without a strictly later same-session purchase / all carted units |
| Next-month return | Base-month active users with any next-calendar-month activity / all eligible active users in base month |

Session-based metrics use valid session labels. The funnel unit is one (user, session, product, UTC month) combination. This clips a cross-month session at the month boundary. Views, carts and purchases must occur strictly in order within the same product, session and month. Identical timestamps do not establish order. A cart without a preceding view contributes to the cart non-completion denominator but not the ordered funnel. The former can include purchases that occur later outside the month, so interpret it as observed within-month non-completion.

All user-level purchase counts are independent of session eligibility. Purchase events can contain repeated records or several items from one transaction. Recorded purchase value is a proxy from event prices; returns, actual order totals, costs and margins are unavailable. Review value coverage before comparing groups. Blank rates indicate an absent denominator. February next-month follow-up is unavailable because March lies outside the dataset; it remains blank.

## Conversion change and user mix

Let w be the share of the relevant denominator for a user type and r its percentage rate. The overall rate is the weighted sum of the group rates. For each group, the midpoint decomposition is:

- Mix contribution = (w_end − w_start) × (r_start + r_end) / 2
- Within-group contribution = (r_end − r_start) × (w_start + w_end) / 2

The sum over the two user types equals the observed overall change in percentage points. We use active-user weights for the buyer rate and viewed session-product-month weights for strict conversion. Both groups must have nonzero denominators in both months. Otherwise the observed change is reported without decomposition. The output includes adjacent monthly comparisons and the November–February comparison.

Differences are observational. The decomposition describes the arithmetic association with user mix and within-group rates. It does not establish how much conversion could be improved by acquisition or retention campaigns.

## Outputs

All CSVs are generated under `reports/tables/`. The period population counts distinguish people from user-months, and the rates are expressed as percentages or percentage-point changes.

| CSV | Contents |
|---|---|
| 14_coverage.csv | Direct monthly source counts and date coverage |
| 14_population.csv | Unique users and buyers, active-user-months and buyer-months |
| 14_monthly_totals.csv | Monthly metrics pooled over both user types |
| 14_monthly_users.csv | Complete monthly group metrics and shares |
| 14_buyer_history.csv | Monthly new users and returning users by prior buyer status |
| 14_gaps.csv | Returning minus new rate gaps |
| 14_funnel.csv | Pooled strictly ordered view/cart/purchase paths |
| 14_cart.csv | Cart completion and non-completion |
| 14_retention.csv | Eligible users and following-month return |
| 14_decomposition.csv | Observed, mix and within-type changes in buyer and funnel rates |
| 14_validation.csv | Data coverage, key, reconciliation and arithmetic checks |

| Figure under assets/figures | Contents |
|---|---|
| 14_population.png | Active user count and share |
| 14_engagement.png | Active dates and sessions per active user |
| 14_purchases.png | Buyer rate and purchase event share |
| 14_value.png | Recorded value share and price coverage |
| 14_buyer_history.png | First observed purchases and prior buyer behavior |
| 14_funnel.png | View-to-cart and strict conversion |
| 14_cart.png | Incomplete cart units and rates |
| 14_retention.png | Following-month return counts and rates |
| 14_decomposition.png | November–February changes and contributions |

## Questions for the analysis

1. How did the new-user share change after October? Did returning users generate a disproportionate share of purchases?
2. Which stage of the funnel explains the largest difference between new and returning users?
3. How does the purchase rate of returning users with no previous purchase compare with that of new users and prior buyers?
4. Are cart non-completion rates or volumes concentrated among one group?
5. How often do users return in the following month, and how does this differ across user types?
6. Does the November–February conversion decline reflect changes in user mix or changes within the two groups?

The results need the actual prepared dataset. The included tests check temporal boundaries, tied timestamps, product matching, missing sessions, prior-buyer classification, eligibility, return censoring and reconciliation on synthetic data. They do not supply project findings.
