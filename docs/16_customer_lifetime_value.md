# Stage 16 — Customer Lifetime Value (CLV) Analysis

## Objective

Use the validated October 2019–February 2020 event history to describe customer value concentration, repeat-purchase frequency and possible retention/second-purchase opportunities. Keep observed historical amounts separate from a finite-horizon, empirical estimate of future recorded purchase-event value.

The source is an event log, not an order or financial ledger. It lacks margin, refunds, verified quantities, unique order IDs, acquisition costs and long-term follow-up. Accordingly, the model does **not** estimate monetary lifetime profit, true net revenue, average order value (AOV), or an indefinitely extrapolated CLV. All monetary values retain source price units.

## Run locally (PyCharm)

1. Extract the ZIP into the existing repository. The numbered files are additions, not replacements of Stage 03 through 15 scripts.
2. Use the existing Anaconda environment (e.g. `dl`) with DuckDB, pandas, NumPy and Matplotlib installed. A suitable environment has Python 3.10+ and DuckDB 1.4.4 or 2.0.1. PyArrow is used only by the synthetic test to write a Parquet fixture. If necessary: `python -m pip install duckdb pandas numpy matplotlib pyarrow`.
3. Ensure `dataset/processed/events.parquet` exists and Stage 03 validation passed. The runner checks the 152 distinct expected UTC dates, eligible fields and the expected Stage 06/15 user and event populations from this project's earlier results. An input differing from this known dataset should be investigated, not silently accepted.
4. Run `scripts/16_analyze_customer_lifetime_value.py` from PyCharm (no CLI arguments). It uses paths relative to its own file, 4 DuckDB worker threads and a 4 GB memory limit. The purchase-day table and snapshots live in a temporary on-disk database under `dataset/processed/`; keep disk space available for spills. No individual-level customer file is exported.
5. Check every row in `reports/tables/16_validation.csv` is PASS. The runner blocks plotting on failure and does not publish new aggregate results after failed numerical checks.
6. Run `scripts/16_plot_customer_lifetime_value.py`. Nine PNG figures appear under `assets/figures/`.
7. Run `python -m unittest discover -s tests -p test_stage16.py -v` for the self-contained synthetic fixture (not the real dataset).

## Seven analytical components

| Component | Method / key denominator |
|---|---|
| Historical customer value | Sum eligible recorded purchase-event prices × original event multiplicity per observed buyer. Also report distinct-record value, coverage, value per buyer, median, per purchase day and per active user. |
| Purchase frequency | Count distinct UTC purchase dates per observed buyer; report 1, 2, 3–4, 5–9 and 10+ days and recorded event counts. Days and events are not orders. |
| Average recorded purchase value | Recorded value / weighted eligible priced purchase events. Monthly value per buyer and coverage are separate measures. |
| Customer value segmentation | Among buyers with complete eligible positive value, calculate P50 and P90 thresholds. High ≥ P90; middle ≥ P50 and below P90; lower below P50; ties kept together with high priority. Zero value, partially priced and no eligible value stay separate. |
| Customer value concentration | Rank all observed buyers by recorded value, including partial/zero values. Compute cumulative shares for top 1–100%, using ceiling counts; export actual population fractions. Do not equate recorded-value concentration with revenue concentration. |
| Estimated future customer value | Empirical group means over 28 future UTC calendar days, including zero-value outcomes, estimated using pre-cutoff 60-day buyer histories. Report expected recorded value, probability of any later purchase, holdout accuracy and baseline comparison. |
| CLV opportunity | Rank the audience-level illustrative value of an additional one percentage point of buyer probability, capped at 100%, with fixed conditional recorded value; segment suggestions are hypotheses for controlled tests. |

## Temporal design and eligibility

| Cutoff (UTC, exclusive end of features) | Role | 60-day lookback inclusive start | 28-day outcome (inclusive) |
|---|---|---|---|
| 2019-12-01 | Training | 2019-10-02 | 2019-12-01 to 2019-12-28 |
| 2020-01-01 | Training | 2019-11-02 | 2020-01-01 to 2020-01-28 |
| 2020-02-01 | Untouched chronological holdout | 2019-12-03 | 2020-02-01 to 2020-02-28 |
| 2020-03-01 | Score | 2020-01-01 | 2020-03-01 to 2020-03-28 (unobserved) |

Only users with at least one eligible purchase in the 60-day lookback enter each snapshot. Buyers with older history remain in the full historical reports and are counted as outside forecast scope. Users with no observed purchase are included in active-user denominators but not scored. A user with later observed purchases can occur in multiple training snapshots; training counts are snapshot observations, not independent samples. Training outcome periods are disjoint. The same user can appear in the holdout; this checks future performance on known or newly eligible customers, not unseen-person generalization. The fixed-date windows are intentional: February 29 contributes to the March profile but not to February's 28-day outcome.

The recency groups are days 1–14, 15–30 and 31–60 since the last recorded purchase date, relative to the cutoff. The frequency groups are 1, 2 and 3+ distinct purchase days. Monetary groups use P50 and P90 computed **only on training features** (complete positive 60-day value); historical full-period thresholds are different. The same fixed training cutoffs are applied to holdout and scoring. No outcome is used to assign a feature.

For each training cell, estimate:

- `P(buy within 28 days) = future buyers / all training observations`
- `E(recorded value within 28 days) = sum(future recorded purchase-event value) / all training observations`
- `E(recorded value | buyer) = sum(future recorded purchase-event value) / future buyers` (undefined if no future buyers)
- Observed future recorded value coverage = eligible priced purchase-event count / all future purchase-event count.

The first two estimates include non-buying observations with zero value. An observed purchase without eligible price still counts as a buyer; zero recorded value is an observed recorded sum, not an assumption of true free purchases. Missing monetary information can understate actual value. Missing score outcomes remain unavailable, never zero.

Use the most specific training cell with at least 100 snapshot observations: RFM → RF → recency → global. Global is the fallback even when training is small. Store training observation counts and unique users in the group report. The global model predicts the same training mean and buyer probability for each holdout user.

Holdout evaluation reports MAE, RMSE, signed average bias (prediction minus actual), aggregate predicted vs actual recorded value, Brier score and buyer-rate calibration. The segment model is not guaranteed to beat the global baseline. The March estimates use the frozen December/January model, regardless of holdout performance, and should be treated as exploratory if the segment model does not improve on the baseline. February 29 and March outcomes are not used in training. Real performance can drift due to seasonality, composition, price and tracking changes.

## Opportunity calculation

For each scoring observation, let p be its estimated buyer probability and v the training conditional mean recorded value among future buyers:

```text
extra buyer probability = min(0.01, 1 - p)
illustrative additional recorded value = extra buyer probability × v
```

Sum over each segment. If v is unavailable and the hypothetical increase is positive, the scenario is unavailable. The score group report provides baseline expected value, expected buyers, support level and suggested focus. A high ranked scenario is not a prediction of campaign uplift, profitability, optimal discount, or budget return: no intervention assignment, marginal cost or causal effect is observed. Use randomized holdouts and compare support and price coverage before prioritizing action.

## Output tables

All CSVs are under `reports/tables/`.

| File | Contents |
|---|---|
| 16_coverage.csv | Daily eligible raw/distinct events and purchase-value coverage counts |
| 16_historical_summary.csv | Population, purchase frequency/value KPIs, full-period thresholds and score eligibility |
| 16_monthly_value.csv | Monthly buyer counts, recorded and distinct value, average event value and coverage |
| 16_purchase_frequency.csv | Distinct purchase-day bands and historical value |
| 16_value_segments.csv | Historical value groups, sizes and shares |
| 16_value_concentration.csv | Cumulative top-buyer shares (1–100%) |
| 16_snapshot_support.csv | Cutoffs, lookback, horizon, observed outcomes and model thresholds |
| 16_model_groups.csv | Hierarchical training cell counts, probabilities and expected values |
| 16_forecast_validation.csv | Segment model and global-baseline metrics on February holdout |
| 16_holdout_groups.csv | Group-level actual vs predicted February outcomes |
| 16_future_value.csv | March expected recorded value by eligible RFM group; no actual March labels |
| 16_opportunity.csv | Scenario ranking, support and suggested actions |
| 16_validation.csv | Coverage, key, eligibility, numeric and aggregate reconciliation checks |

## PNG figures

| Figure | Purpose |
|---|---|
| 16_historical_value.png | Monthly historical value and value per buyer |
| 16_purchase_frequency.png | Buyers and value by distinct purchase days |
| 16_average_value.png | Average eligible event price and coverage |
| 16_value_segments.png | Historical population and recorded value contribution |
| 16_value_concentration.png | Cumulative concentration and selected top groups |
| 16_forecast_validation.png | Holdout actual and predicted value, and MAE versus baseline |
| 16_holdout_calibration.png | Holdout group values, actual and predicted |
| 16_future_value.png | Forecasted buyer rate/value by recency group |
| 16_opportunity.png | Baseline and illustrative +1 pp buyer-rate scenario |

## Limitations and completion

The initial recorded purchase may not be the first ever purchase. The five-month dataset cannot establish lifetime duration or permanent churn. Missing prices and repeated events limit actual monetary interpretation. Daily date availability is not proof of complete underlying tracking. Stage 16 checks technical consistency and forecast chronology; real-world validity requires holdout performance review.

The package passed all 12 synthetic tests on DuckDB 1.4.4 and 2.0.1; the synthetic end-to-end run produced 53 passing checks, thirteen CSVs and nine PNGs. The real-dataset run adds four population reconciliation checks. Synthetic validation does not establish real-data results.

The README retains Step_15_Completed until real Stage 16 outputs are reviewed. No real-data findings or synthetic numbers are presented as actual results.
