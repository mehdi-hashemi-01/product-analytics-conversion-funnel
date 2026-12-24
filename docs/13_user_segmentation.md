# Stage 13 | User segmentation and behavioral analysis

## Run from PyCharm

Merge the included folders into the existing repository. Use the same interpreter as Stage 12 with DuckDB, pandas, NumPy and Matplotlib. The only required input is the prepared Stage 03 file `dataset/processed/events.parquet`. It must include user_id, user_session, product_id, event_time, event_type, event_multiplicity, price, purchase_value_eligible, user_event_eligible and session_event_eligible.

1. Run `scripts/13_analyze_user_segmentation.py`. DuckDB uses four threads and a 4 GB DuckDB memory limit. Keep space beside the prepared dataset for temporary user partitions and spill. The temporary directory is removed on normal exit.
2. Review `reports/tables/13_validation.csv`. After all checks pass, run `scripts/13_plot_user_segmentation.py`. Charts are saved in `assets/figures`.
3. Optional tests in `tests/test_stage13.py` run in a temporary directory on synthetic data.

## Who enters the analysis?

Each user with eligible activity from October 1, 2019 through January 31, 2020 UTC gets one historical profile. Segments freeze at February 1. Outcomes cover February 1–29, 2020 UTC. All profiles stay in the denominator even without a February return. Users first observed in February appear separately in the population audit. We check that each calendar date has events. That check cannot rule out partial logging outages or account for history before October.

User outcomes include eligible events without session labels. Historical engagement counts active dates, distinct valid sessions, products viewed and raw event multiplicity. A return means any February activity. A buyer has at least one February purchase event of any product. A first observed purchase can follow buying activity outside the dataset. Longer observed histories give more opportunities to qualify for high activity.

## Segment definitions

Use the first applicable row. High-value buyers can also have repeated purchases, so use the frequency report for totals across all buyers.

| Segment | Historical eligibility |
|---|---|
| High-value buyers | Complete positive recorded value at or above the buyer 90th percentile |
| Repeat buyers | Purchases on two or more UTC dates |
| Single-day buyers | Purchases on one UTC date |
| High-intent non-buyers | No purchase, at least two distinct cart dates and the most recent within 30 days |
| Recent single cart day | No purchase, exactly one cart date within the last 30 days and no other cart dates in history |
| Older cart activity | No purchase and last cart more than 30 days ago |
| Frequent visitors | No purchase or cart and at least three active days |
| Occasional visitors | Remaining users with one or two active days |

High intent is a behavioral proxy. Cart removal does not erase the earlier activity. Cart dates need not involve the same product. The intent table splits prior non-buyers by recency and number of cart days. Compare February purchase rates against users with a single cart day in the same recency range.

## RFM and value

Recency counts calendar days since the last purchase at February 1. Frequency counts purchase days because several purchase events can belong to one order. Monetary value sums eligible recorded price times event multiplicity. Repeated records can increase this measure. It is a proxy for recorded activity, with no adjustment for returns, costs or margins.

The RFM table cross-tabulates all three dimensions. The heatmaps pool counts over the omitted dimension. Value cutoffs are the discrete 50th and 90th percentiles among buyers with complete positive historical amounts. Ties stay together. The upper group can exceed 10%. Partial and zero values remain separate. Use the historical coverage columns before comparing shares. A missing rate means no eligible denominator.

## Funnel and opportunity

The February funnel requires strictly increasing view, cart and purchase timestamps for one user, session and product. Every event in a path must occur in February. A session crossing the cutoff contributes only its February events. Cart non-completion uses all February carted session-product units and asks whether the same product was purchased later in that session by month end. A cart without a preceding view still qualifies. Later recovery may occur beyond the window.

The opportunity matrix separates prior buyers and non-buyers. Horizontal position is historical audience size with a median split within buyer status. The vertical gap subtracts the February buyer rate of all other profiles with the same prior buyer status. At least 100 profiles must be present on each side. Smaller groups remain in the table as limited support. Scenario buyers equal the positive peer shortfall times segment size, measured in buyer units. Benchmarks differ by segment. Do not sum those scenarios or interpret them as treatment effects.

For high-intent non-buyers, consider randomizing eligible users to a reminder or a holdout after excluding already purchased or removed products. Measure incremental buyers per assigned user and monitor opt-outs. For prior buyers, evaluate repeat purchase separately.

## Outputs

| CSV under reports/tables | Purpose |
|---|---|
| 13_coverage | Monthly active users, dates and event counts |
| 13_population | Historical population and February-only users |
| 13_segments | All segment sizes, engagement and February outcomes |
| 13_engagement | Outcomes by historical active days |
| 13_frequency | Outcomes by historical purchase days |
| 13_intent | Prior non-buyers by cart recency and frequency |
| 13_value | Recorded value and future buying by value group |
| 13_value_thresholds | Historical median and 90th percentile |
| 13_rfm | Recency, frequency and monetary combinations |
| 13_funnel | Ordered February paths by historical segment |
| 13_cart | Carted, completed and incomplete units |
| 13_opportunity | Peer rates, gaps, scenario counts and priorities |
| 13_validation | Coverage, totals and funnel bounds |

The ten charts cover segments, engagement, active days, frequency, intent, value, RFM, funnel, cart outcomes and opportunity. No user identifiers appear in the exported tables. Review small groups before sharing externally.
