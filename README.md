<div align="center">

# Product Analytics & Conversion Funnel

**User behavior, purchase journeys, conversion, product performance and customer retention**

![Python](https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-Data_Analysis-150458?logo=pandas&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-SQL-FFF000?logo=duckdb&logoColor=black)
![Matplotlib](https://img.shields.io/badge/Matplotlib-Visualization-11557C)
[![Dataset](https://img.shields.io/badge/Dataset-REES46-087E8B)](https://rees46.com/en/datasets)
![Status](https://img.shields.io/badge/Analysis-Step_15_Completed-25665B)

[Overview](#overview) · [Results](#results) · [Cart recovery](#cart-abandonment-and-recovery) · [Product performance](#product-performance-and-conversion) · [Categories and brands](#category-and-brand-performance) · [Price sensitivity](#price-sensitivity-and-conversion) · [User segmentation](#user-segmentation-and-behavioral-analysis) · [New vs returning users](#new-vs-returning-users) · [Customer retention and cohorts](#customer-retention-and-cohort-analysis) · [Customer value](#customer-lifetime-value-analysis) · [Business questions](#business-questions) · [Definitions and limitations](#definitions-and-limitations) · [Dataset](#dataset) · [Script guide](#script-guide) · [Run locally](#run-locally)

</div>

## Overview

A store can attract a large number of visitors without converting many of them into buyers. Sales figures alone reveal little about the people who browse products, add items to their carts, change their minds or return on another day. I wanted to investigate the actions that take place before a purchase and understand where the shopping journey breaks down.

This project uses anonymized event data from an online cosmetics store, published by REES46. The dataset covers five months, from October 2019 through February 2020, and contains approximately 20 million recorded interactions. Unlike a conventional sales dataset, it includes product views, cart additions, cart removals and purchases, together with user and session identifiers.

Python and DuckDB are used to inspect and analyze the data, with numbered scripts and CSV reports that make the calculations reproducible. The analysis distinguishes between event activity, session-level purchase presence and individual user behavior, rather than treating every recorded interaction as a separate visitor.

The first four stages cover source inspection, data quality, event preparation and session feature engineering. The five monthly files contain **20,692,840 recorded events** and **4,536,272 valid user-session pairs**. Only 4,598 events (0.0222%) have a problem in one of the checked core fields, and all of those records lack a session identifier. The observed timestamps and event labels pass the corresponding consistency checks.

The quality assessment also identifies **1,109,098 extra identical records (5.36%)**, incomplete product attributes, 14,228 sessions spanning more than one monthly file, and groups of events with identical timestamps. These are important distinctions for conversion analysis: an identical record is not necessarily a logging error, a missing brand is not a missing event, and a session identifier alone is not always unique to a user.

Event preparation produces a compressed Parquet dataset with **19,583,742 distinct source records and 47 fields**, while preserving all **20,692,840 raw events** through an explicit multiplicity column. Of the original events, **20,688,242 (99.98%)** are eligible for session-level analysis. All **161 preparation validation checks** pass, including reconciliation against the stage 02 quality reports.

Session feature engineering brings the eligible events together into **4,536,272 sessions** belonging to **1,639,151 users**. Of these sessions, 155,617 contain a recorded purchase, giving an overall session purchase rate of **3.43%**. The highest monthly rate is 3.86% in November, whereas January has the most sessions. In total, 75.66% of sessions contain only product-view events. The session dataset has 44 fields and passes all 156 validation checks.

The event-behavior analysis extends this work to the entire user-eligible population: **1,639,358 active users**, of whom **110,518 (6.74%)** have a recorded purchase. Activity is highest in November, drops sharply in December and recovers in January and February without returning to November's purchase-event intensity. Views and cart activity peak at 19:00 UTC, whereas purchase-event activity peaks at 11:00 UTC. Purchase sessions contain substantially more recorded activity, and 62.42% also contain a cart removal.

The conversion funnel adds a comparison across three analytical grains: user, session and session-product. Of the 4,281,001 sessions with a product view, **788,439** also contain a cart addition and **106,517** contain all three funnel event types, giving a **2.49% session-level presence-based conversion rate**. The equivalent rates are 6.56% at user grain and 2.22% at session-product grain. November has the highest monthly overall funnel conversion at all three grains. A particularly important finding is that 85.49% of purchasing session-product units lack at least one of the other two funnel event types within the same unit.

Stage 08 adds chronological ordering to the same three funnel populations. Strict overall conversion is **6.36% at user grain, 2.36% at session grain and 1.70% at session-product grain**. The strongest reduction occurs at session-product grain, where 43,697 complete presence-based units do not qualify under strict chronology (23.60%). Only 210 of those units qualify when equal timestamps are allowed. At user-product grain, 175,096 of the 315,318 strictly completed journeys require more than one observed session (55.53%).

[Stage 09](#cart-abandonment-and-recovery) follows products beyond the session in which they entered the cart. Of 4,838,868 carted session-product units, **12.95%** had a later purchase of that product in the same session. Among the remaining units with a full week of follow-up, **12.29%** had a matching purchase within seven days. This rate was **3.75%** after an explicit removal and **14.82%** when no such removal was recorded.

[Stage 10](#product-performance-and-conversion) compares traffic, conversion and later purchases by product. **16.8% of the observed catalog accounts for 80% of purchase events**. Among 3,927 high-traffic products with a qualifying benchmark, **2,083 (53.0%)** converted below their peers. Product 5808664 had the largest estimated gap in completed paths at its existing traffic level.

[Stage 11](#category-and-brand-performance) traces the November to February decline to **lower conversion within products viewed in both months**. Their rate changes contributed −0.3826 percentage points to a net decline of 0.3563 points. Two categories accounted for about 24% of the net decline and ranked among the three largest opportunities at peer rates.

[Stage 12](#price-sensitivity-and-conversion) compares two prices for the same product in the same month. Across **2,768 pairs**, conversion averaged **0.5319 percentage points lower** at the higher price. Products with a measurable price increase contributed just 0.0167 points of the 0.3563-point November–February decline. The largest declines came from products with stable median prices or too few priced views to classify.

[Stage 13](#user-segmentation-and-behavioral-analysis) follows **1,341,499 historical users** into February. **46.72%** of high-intent non-buyers returned, yet **95.08%** of their February carted products had no later purchase in the same session. This group is a candidate for a controlled reminder test.

[Stage 14](#new-vs-returning-users) compares new and returning users. Returning users represented roughly 24% of February active users, but generated about 61% of purchase events. From November to February, the active-user buyer rate fell from **8.561% to 6.587%**; user-type mix contributed **+1.1211 percentage points**, while changes within types contributed **−3.0950 points**. The increase in returning-user share partly offset, rather than explained, the decline.

[Stage 15](#customer-retention-and-cohort-analysis) follows **1,639,358 first-observed users** and **110,518 first-observed buyers** in monthly cohorts. Weighted M1 activity retention was approximately **11.18%**, and M1 monthly purchase retention approximately **11.74%** among observable cohorts. At matched M2, cumulative repeat buying fell from 16.8% for November to 12.9% for December. First-week activation and second-purchase conversion are priorities for controlled tests.

The results draw on the stage 02, 03, 04, 06, 07 and 08 exports and the figures from stages 09, 10, 11, 12, 13, 14 and 15. Calculations from those figures use the displayed precision. The stage 09, 10, 11, 12, 13, 14 and 15 validation counts are omitted because the reports were unavailable for review. All **142 stage 06 checks**, **179 stage 07 checks** and **437 stage 08 checks** pass with exact count reconciliation. Stage 07 also supplies monthly active-user counts and monthly user purchase rates; the dedicated stage 05 exports were not available, so DAU, stickiness and its validation results are not reproduced. Presence, strict chronology and inclusive sensitivity are reported separately.

## Results

The quality assessment, event preparation, session feature engineering, event-behavior analysis, conversion funnels, cart recovery, product, category, brand, price, user segmentation, new-versus-returning and customer retention analyses cover all five monthly source files. The table summarizes the observed data, validated analytical datasets and the main behavioral and conversion findings. Raw activity and distinct prepared records are reported separately throughout.

| Business question | Result | Detail |
|:--|:--|:--|
| How much activity is recorded? | **20,692,840 events** across five monthly files. | [Quality summary](reports/tables/02_quality_summary.csv) |
| How consistent are the essential event fields? | **99.97778%** of raw rows have no flagged core-field issue; the remaining 4,598 rows lack a session identifier. | [Quality summary](reports/tables/02_quality_summary.csv) · [Quality checks](reports/tables/02_quality_checks.csv) |
| How many distinct sessions are represented by valid user-session pairs? | **4,536,272 pairs** and 4,535,941 distinct session labels. | [Session checks](reports/tables/02_session_checks.csv) |
| Do timestamp and event-type checks reveal problems? | **No invalid or missing timestamps, unexpected or missing event types, or timestamps outside the corresponding file month.** | [Quality checks](reports/tables/02_quality_checks.csv) |
| How complete are product attributes? | Category code is missing in **98.29%** of events and brand in **42.32%**; category ID and product ID are complete. | [Missing values](reports/tables/02_missing_values.csv) |
| How common are identical records? | **1,045,762 groups**, containing 2,154,860 rows and 1,109,098 extra copies (5.36% of raw rows). | [Duplicate summary](reports/tables/02_duplicate_summary.csv) |
| Do identical records occur across monthly files? | **No cross-file identical-record groups** were found using the nine source fields. | [Duplicate summary](reports/tables/02_duplicate_summary.csv) |
| How many sessions appear in more than one file? | **14,228 valid user-session pairs (0.31%)** span multiple source files. | [Session checks](reports/tables/02_session_checks.csv) |
| Is the session label unique to a single user? | **272 session labels** are associated with more than one user. | [Session checks](reports/tables/02_session_checks.csv) |
| Can all events in a session be ordered unambiguously? | **1,263,603 same-timestamp groups**, including 12,757 groups containing different event types. | [Session checks](reports/tables/02_session_checks.csv) |
| Are recorded prices usable for subsequent analysis? | No missing or nonnumeric/non-finite prices; **131 negative prices** and **104,157 zero prices** require separate treatment. | [Quality checks](reports/tables/02_quality_checks.csv) |
| Is the zero-price pattern consistent across months? | February accounts for **71,254 zero-price events (68.41% of all zero-price events)**, with a monthly rate of 1.71%. | [Quality checks](reports/tables/02_quality_checks.csv) |
| What is the size of the prepared dataset? | **19,583,742 distinct records**, with all 20,692,840 raw events recoverable using event weights. | [Preparation summary](reports/tables/03_preparation_summary.csv) |
| How much activity is eligible for session analysis? | **20,688,242 raw events (99.98%)** and 19,579,657 distinct prepared records. | [Preparation summary](reports/tables/03_preparation_summary.csv) |
| Which event type is most affected by identical copies? | **24.92%** of raw cart-removal events are extra copies, accounting for 89.43% of all extra identical records. | [Event type counts](reports/tables/03_event_type_counts.csv) |
| Does the prepared dataset reconcile with the source checks? | **161 of 161 checks passed**, with zero reported differences. | [Validation](reports/tables/03_validation.csv) |
| How many users and sessions are represented in the session dataset? | **1,639,151 users** with 4,536,272 eligible sessions. | [Session summary](reports/tables/04_session_summary.csv) |
| How often does a session contain a recorded purchase? | **155,617 sessions (3.43%)**; November has the highest monthly rate at 3.86%. | [Session summary](reports/tables/04_session_summary.csv) · [Monthly sessions](reports/tables/04_monthly_sessions.csv) |
| What does typical session engagement look like? | **64.15%** have zero observed duration; 63.65% contain one raw event. | [Duration](reports/tables/04_session_duration.csv) · [Activity](reports/tables/04_session_activity.csv) |
| How often do sessions contain cart additions but no purchase? | **859,529 of 985,813 cart sessions (87.19%)** have no purchase recorded in the same session. | [Event presence](reports/tables/04_session_event_presence.csv) |
| Does the session dataset reconcile with eligible prepared events? | **156 of 156 validation checks passed**; count checks reconcile exactly. | [Session validation](reports/tables/04_validation.csv) |
| How many active users have a recorded purchase? | **110,518 of 1,639,358 active users (6.74%)** across the observation period. | [Event summary](reports/tables/06_event_summary.csv) |
| When is purchase-event activity strongest? | **November 2019**, with 322,417 purchase events and 10,747 per calendar day. | [Monthly events](reports/tables/06_monthly_events.csv) |
| When are users most active? | Overall activity peaks at **19:00 UTC**; purchase events peak at **11:00 UTC**. | [Hourly events](reports/tables/06_hourly_events.csv) |
| How does activity differ in purchase sessions? | **27.70 raw events per session** versus 3.74 in sessions without a recorded purchase. | [Session behavior](reports/tables/06_session_behavior.csv) |
| Is cart removal necessarily associated with no purchase? | **62.42%** of purchase sessions contain a removal, versus 8.84% of non-purchase sessions. | [Session behavior](reports/tables/06_session_behavior.csv) |
| Do the temporal and behavioral summaries reconcile? | **142 of 142 checks passed**, with zero reported differences. | [Event behavior validation](reports/tables/06_validation.csv) |
| How many session-product units are represented? | **13,844,437 distinct user-session-product triples** over the eligible session population. | [Funnel summary](reports/tables/07_funnel_summary.csv) |
| What is the overall presence-based conversion rate? | **6.56%** at user grain, **2.49%** at session grain and **2.22%** at session-product grain, relative to each view population. | [Funnel summary](reports/tables/07_funnel_summary.csv) · [Funnel steps](reports/tables/07_funnel_steps.csv) |
| Where does the session funnel lose the most units? | **3,492,562 viewed sessions** lack cart presence; 681,922 sessions with both view and cart lack purchase presence (86.49% of that stage). | [Funnel steps](reports/tables/07_funnel_steps.csv) |
| Which month has the strongest overall funnel conversion? | **November 2019**, with 8.30% user, 2.81% session and 2.51% session-product conversion. | [Monthly funnel](reports/tables/07_monthly_funnel.csv) |
| How many purchasing session-product units lie outside the full presence funnel? | **1,091,109 of 1,276,291 (85.49%)** lack view, cart or both in the same unit. | [Purchase paths](reports/tables/07_purchase_paths.csv) |
| How often does a carted product have no purchase recorded within the same session? | **4,211,289 of 4,838,868 carted session-product units (87.03%)**; not confirmed abandonment. | [Funnel summary](reports/tables/07_funnel_summary.csv) |
| Does the multi-grain funnel reconcile? | **179 of 179 checks passed**, with zero reported differences. | [Funnel validation](reports/tables/07_validation.csv) |
| How does strict chronology change overall conversion? | **6.36%** at user grain, **2.36%** at session grain and **1.70%** at session-product grain; 23.60% of complete session-product presence paths do not qualify strictly. | [Ordered funnel summary](reports/tables/08_ordered_funnel_summary.csv) |
| Do equal timestamps explain most of the difference? | Only **210 session-product units** qualify inclusively but not strictly; 43,487 complete presence-based units have no inclusive path. | [Purchase paths](reports/tables/08_purchase_paths.csv) |
| How many strict complete sessions also have a same-product path? | **74,988 of 100,909 (74.31%)**; 25,921 lack a same-product strict path. | [Same-product sessions](reports/tables/08_same_product_sessions.csv) |
| How common are strict multi-session product journeys? | **175,096 of 315,318 (55.53%)** strict complete user-product units require more than one observed session. | [Cross-session journeys](reports/tables/08_cross_session_journeys.csv) |
| Does observed session duration relate to ordered conversion? | Strict conversion is 0% for zero-duration sessions and 15.15% for sessions longer than 30 minutes. | [Duration conversion](reports/tables/08_session_duration.csv) |
| Does the ordered funnel reconcile with stage 07? | **437 of 437 checks passed**, with zero reported differences. | [Ordered validation](reports/tables/08_validation.csv) |
| How often does a carted product sell later in the same session? | **12.95%** of carted session-product units have a strictly later same-product purchase within the session. | [Cart outcomes](assets/figures/09_cart_recovery_outcomes.png) |
| How often does the same user buy the product after an incomplete session? | **7.99% within 24 hours**, **12.29% within seven days** and **15.38% within 30 days**, using complete follow-up for each window. | [Recovery windows](#how-much-follow-up-is-enough) |
| Does removing a product distinguish later purchase behavior? | Seven-day recovery was **3.75% with a removal** and **14.82% without one**, a gap of 11.07 percentage points. | [Removal analysis](#what-does-removing-a-product-tell-us) |
| How concentrated are purchase events? | **9,149 products** account for 80% of purchase events. The top 20% account for 83.5%. | [Pareto analysis](#how-concentrated-are-purchases) |
| Does the most viewed product convert best? | **5809910** has the most completed paths (1,058) and converts at 1.38%. **5686099** leads the rate ranking at 13.64% among products with at least 100 viewed sessions. | [Product funnels](#where-do-high-volume-products-lose-shoppers) |
| Which products merit a closer look? | **5808664** and **5649236** rank among the top three opportunities and the ten largest pre-cart losses. | [Opportunity matrix](#which-products-warrant-a-closer-look) |
| Which product has the highest seven-day recovery rate? | **5786840** at 33.71% among products with at least 100 eligible incomplete carts. | [Recovery by product](#what-happens-after-the-session-ends) |
| What explains the conversion decline? | Within-product changes contributed **−0.3826 percentage points**. The combined mix, entry and exit effects offset about 0.026 points. | [Conversion change](#what-explains-the-november-to-february-decline) |
| Where should the team start? | **38 of 85** high-traffic categories converted below their price-band benchmark. | [Category opportunities](#where-should-the-team-investigate-first) |
| How concentrated are known-brand purchases? | **28 of 273** known brands accounted for 80% of attributed purchase events. | [Category and brand concentration](#how-concentrated-are-purchases-across-categories-and-brands) |
| How does conversion compare at different prices for one product? | At the higher price, conversion was **0.5319 pp lower** across 2,768 matched product-month pairs. | [Matched prices](#how-does-conversion-differ-at-two-prices-for-the-same-product) |
| Did the largest declines occur among products with rising prices? | Products with limited data contributed **−0.2177 pp** and those with stable prices **−0.2007 pp**. Products with rising prices contributed **−0.0167 pp**. | [November to February](#how-much-of-the-november-to-february-decline-came-from-products-with-rising-prices) |
| Which prior non-buyers bought most often in February? | **13.42%** of users with multiple cart days and a cart addition in the last week bought in February, compared with **4.77%** for one cart day in that window. | [Cart history](#which-prior-non-buyers-made-a-first-observed-purchase) |
| Which group had the largest number of incomplete carted products? | Single-day buyers accounted for **103,863 units**. High-intent non-buyers had the highest incomplete share at **95.08%**. | [Segment funnel](#where-did-the-february-funnel-narrow) |
| How much do returning users contribute? | In February, roughly **24%** of active users produced **61%** of purchase events and **58%** of recorded purchase value. | [New vs returning users](#new-vs-returning-users) |
| Does user mix explain the November–February buyer-rate decline? | Mix contributed **+1.1211 pp**, within-type changes **−3.0950 pp**, totaling **−1.9739 pp**. | [User-type decomposition](#did-user-mix-explain-the-november-to-february-decline) |
| How does next-month return differ? | About **38%** of January returning users and **10%** of January new users returned in February. | [Next-month return](#who-returned-in-the-following-calendar-month) |
| How quickly do newly observed users return? | Weighted M1 activity retention was approximately **11.18%** among observable cohorts. | [Activity cohorts](#how-quickly-do-newly-observed-users-return) |
| How often do first-observed buyers buy again? | At matched M2, cumulative repeat buying was **16.8%** for November and **12.9%** for December. | [Purchase cohorts](#how-often-do-buyers-purchase-again) |
| Are buyers more likely to return? | January buyers returned in February at about **41.3%**, versus **13.7%** for active non-buyers. | [Buyer status](#are-active-buyers-more-likely-to-return-in-the-following-month) |
| Did returning-user composition and retention move together? | Returning share grew to about **23.8%** in February; previous-month return was about **15.6%**. | [Lifecycle and reactivation](#does-a-growing-returning-user-share-mean-stronger-retention) |

### Source coverage and initial inspection

The dataset is distributed as five monthly files, and the reported run used their extracted CSV versions. Each source row represents a recorded product-related event. All nine expected columns are present in the inspected source data.

| Source file | Expected period | Raw events | Core-field issues | Share of rows |
|:--|:--|--:|--:|--:|
| `2019-Oct.csv` | October 2019 | 4,102,283 | 637 | 0.01553% |
| `2019-Nov.csv` | November 2019 | 4,635,837 | 813 | 0.01754% |
| `2019-Dec.csv` | December 2019 | 3,533,286 | 779 | 0.02205% |
| `2020-Jan.csv` | January 2020 | 4,264,752 | 1,314 | 0.03081% |
| `2020-Feb.csv` | February 2020 | 4,156,682 | 1,055 | 0.02538% |
| | **Total** | **20,692,840** | **4,598** | **0.02222%** |

November contains the highest raw event count, while December contains the lowest. These are event-record counts, not counts of visitors, purchases or revenue. The original stage 01 exports were not included in the results reviewed for this version, so the exact source-level timestamp bounds and total distinct products are not reproduced here. Stage 06 establishes 1,639,358 distinct active users over the user-eligible population, while the stage 04 user count refers specifically to users with an eligible session.

The stage 01 Python script processes the available files one month at a time. Both inspection stages accept compressed and extracted CSV files; if both copies of a month are present, the compressed file takes precedence.

Identifier columns are preserved as strings. Timestamps are parsed in UTC, while prices are checked for numeric conversion failures, non-finite values and negative values. The checks are diagnostic and the source files remain unchanged.

Distinct counts from individual files cannot be added to obtain global totals, because a user, product or session may appear in multiple months. Stage 02 measures valid session pairs across the entire inspected population.

[Quality summary](reports/tables/02_quality_summary.csv) · [Quality checks](reports/tables/02_quality_checks.csv)

### Event distribution

| Event | Interpretation | Raw events | Share of raw events | Distinct records |
|:--|:--|--:|--:|--:|
| `view` | The user viewed a product | 9,657,821 | 46.67% | 9,656,790 |
| `cart` | The user added a product to the shopping cart | 5,768,333 | 27.88% | 5,652,991 |
| `remove_from_cart` | The user removed a product from the shopping cart | 3,979,679 | 19.23% | 2,987,859 |
| `purchase` | A product purchase event was recorded | 1,287,007 | 6.22% | 1,286,102 |
| **Total** | | **20,692,840** | **100.00%** | **19,583,742** |

All records contain one of the four recognized event labels. Product views account for 46.67% of raw activity; cart additions and removals together account for 47.11%. Purchases account for 6.22% of recorded events, but **this is an event share, not a conversion rate**. The stage 03 totals also show how raw frequencies change when extra identical copies are counted only once.

[Event type counts](reports/tables/03_event_type_counts.csv)

Raw event frequencies do not describe conversion on their own. A user can view the same product several times, add multiple products to a cart or generate several purchase events in one session. The conversion analysis therefore uses nested presence-based denominators at user, session and session-product grain, with chronological ordering handled separately in stage 08.

### Data quality assessment

Stage 02 runs 19 row-level checks per file and across all inspected files, together with identical-record and session-integrity analyses. The five monthly row counts reconcile exactly to the overall total. The individual check counts also reconcile across months, and the missing-value report agrees with the corresponding entries in the quality-check report.

| Check group | Checks | Result |
|:--|--:|:--|
| Missing fields | 9 | Three fields contain missing values: category code, brand and session ID |
| Field validity | 7 | No invalid timestamps, unexpected event labels, malformed numeric IDs, padded session identifiers or invalid prices |
| Date coverage | 1 | No parsed timestamps outside the respective source-file month |
| Price observations | 2 | 131 negative-price events and 104,157 zero-price events |
| **Total** | **19** | **Five checks flag rows; 14 report no occurrences** |

A row can be affected by more than one condition. Adding the counts across checks would therefore overstate the number of distinct problematic records. No source rows have been deleted, overwritten or filled in as part of this assessment.

[Quality checks](reports/tables/02_quality_checks.csv) · [Quality summary](reports/tables/02_quality_summary.csv) · [Diagnostic examples](reports/tables/02_issue_examples.csv)

### Missing values and product classification

| Field | Missing rows | Share | Treatment |
|:--|--:|--:|:--|
| `category_code` | 20,339,246 | 98.29% | Use category ID for the main category analysis; retain the missing label |
| `brand` | 8,757,117 | 42.32% | Preserve missing values in the source and use an explicit unknown group in reporting |
| `user_session` | 4,598 | 0.02222% | Retain eligible user-level events; exclude from session-based metrics |
| `category_id` | 0 | 0.00% | Retain as the primary category identifier |
| `product_id` | 0 | 0.00% | Retain as the product identifier |
| `user_id` | 0 | 0.00% | Retain as the user identifier |
| `event_time` | 0 | 0.00% | Retain and parse in UTC |
| `event_type` | 0 | 0.00% | Retain the recorded event type |
| `price` | 0 | 0.00% | Retain the recorded price; flag questionable values separately |

![Missing values by field](assets/figures/02_missing_values.png)

Only **353,594 records (1.71%)** have a category code, despite all records having a category ID. Relying on category code and dropping missing labels would discard most of the available activity. Category ID provides a much more complete grouping key, although the readable names of many categories may remain unknown.

There are **11,935,723 events (57.68%)** with a recorded brand. Missing-brand rates range from 40.45% in October to 43.93% in February. These proportions measure event-level attribute coverage, not the percentage of products or brands in the catalog. The prepared dataset uses an explicit unknown-brand group to preserve coverage in reports; any attempt to infer brands from other events for the same product must first establish that the recorded attribute is consistent.

The 4,598 events lacking a session label are the only records flagged by the core-field review. Their user identifiers, event types and timestamps remain available. Excluding them from session-based metrics does not require discarding those events from every other analysis.

[Missing-value profile](reports/tables/02_missing_values.csv) · [Quality checks](reports/tables/02_quality_checks.csv)

### Identical records

| Source file | Groups of identical records | Rows in groups | Extra copies | Share of raw rows |
|:--|--:|--:|--:|--:|
| October 2019 | 205,082 | 418,237 | 213,155 | 5.20% |
| November 2019 | 231,945 | 478,638 | 246,693 | 5.32% |
| December 2019 | 174,811 | 358,671 | 183,860 | 5.20% |
| January 2020 | 214,421 | 439,521 | 225,100 | 5.28% |
| February 2020 | 219,503 | 459,793 | 240,290 | 5.78% |
| **Total** | **1,045,762** | **2,154,860** | **1,109,098** | **5.36%** |

![Monthly data quality profile](assets/figures/02_monthly_quality.png)

The check compares all nine parsed source fields. A duplicate group contains two or more records with identical values; an extra copy counts each record beyond the first in its group. In total, **10.41% of source rows belong to identical-record groups**, but only 5.36% are additional copies.

No identical-record group spans multiple files, and the monthly extra-copy counts reconcile exactly to the overall count. The monthly rate remains close to 5.2–5.3% for most of the observation period before reaching 5.78% in February.

Stage 02 established an expected distinct-record count of 19,583,742. Stage 03 confirms that count in the prepared dataset. The source provides no independent event ID, so identical records cannot automatically be classified as erroneous logging. Preparation retains the raw multiplicity and provides a distinct-record representation for sensitivity analysis rather than silently discarding over one million observations. An exact-record comparison does not, by itself, establish the number of genuine repeated actions or purchases.

[Duplicate summary](reports/tables/02_duplicate_summary.csv)

### Price observations and monthly differences

All recorded prices pass the numeric and finite-value checks. Nevertheless, 131 rows contain a negative price and 104,157 contain a zero price.

| Source file | Negative prices | Zero prices | Zero-price share |
|:--|--:|--:|--:|
| October 2019 | 20 | 6,066 | 0.1479% |
| November 2019 | 17 | 11,625 | 0.2508% |
| December 2019 | 18 | 7,589 | 0.2148% |
| January 2020 | 39 | 7,623 | 0.1787% |
| February 2020 | 37 | 71,254 | 1.7142% |
| **Total** | **131** | **104,157** | **0.5033%** |

February contributes 68.41% of all zero-price records, even though its event count is not the highest. The zero-price rate is more than eight times the combined rate for the other four months. This difference merits investigation by event type and product before interpreting price-related conversion or purchase-event value.

The source does not establish whether a zero price represents a free product, a promotion or a different recording practice. Negative prices are flagged and excluded from the eligible price population, while their otherwise eligible behavioral events remain available. Zero prices are retained, flagged and reported separately. Neither condition establishes a refund, net revenue or a distinct order.

[Quality checks](reports/tables/02_quality_checks.csv)

### Session integrity and cross-file activity

| Session check | Result |
|:--|--:|
| Valid distinct user-session pairs | 4,536,272 |
| Distinct valid session labels | 4,535,941 |
| User-session pairs appearing in multiple files | 14,228 |
| Session labels associated with multiple users | 272 |

The difference between valid session pairs and distinct labels is not a count of duplicate sessions. It reflects the fact that some labels are associated with more than one user. A composite key, `(user_id, user_session)`, is therefore required for session-level aggregation.

About 0.31% of valid session pairs appear in multiple source files. Counting or building sessions independently in each monthly file and then summing the results would risk counting those sessions more than once. Stage 04 therefore groups sessions across file boundaries and assigns each session to its first observed eligible event month. Event-month summaries and session-month summaries have separate attribution rules.

[Session integrity checks](reports/tables/02_session_checks.csv)

### Timestamp ties and purchase-path ordering

| Ordering check | Result |
|:--|--:|
| Same-timestamp groups within valid user-session pairs | 1,263,603 |
| Event rows in these groups | 3,727,389 |
| Groups containing different event types | 12,757 |

Approximately 18.01% of all raw rows belong to a same-timestamp group. Of the 1,263,603 groups, about 1.01% contain more than one recognized event type. A group is not a session, and these counts cannot establish how many sessions have an ambiguous conversion path. Identical event copies may also contribute to the tie counts.

Stage 08 requires a later timestamp for each successive stage in the strict funnel. The relaxed comparison allows equal timestamps, but equal timestamps do not prove which action occurred first. Reporting both definitions makes the effect of timestamp resolution visible, particularly when a view and cart event or a cart and purchase event share a time.

[Session integrity checks](reports/tables/02_session_checks.csv)

### Data preparation decisions

The core fields required for behavioral analytics are largely complete, and the source files pass the tested timestamp, identifier-format and event-label checks. The largest limitations concern product descriptions, repeated records and the resolution of event ordering rather than the availability of behavioral data.

| Finding | Preparation decision |
|:--|:--|
| Missing category labels | Use `category_id` as the primary category key; preserve the recorded label |
| Missing brands | Preserve the source value and represent unknown brands explicitly in reports |
| Missing session identifiers | Keep eligible user-level events; exclude these records from session denominators |
| Identical source records | Retain raw event multiplicity and compare with distinct-event counts |
| Negative prices | Flag and exclude from initial monetary summaries; retain eligible behavioral rows |
| Zero prices | Flag and review separately, particularly February |
| Session labels shared across users | Group by `(user_id, user_session)` |
| Sessions spanning monthly files | Build sessions over the combined event population |
| Equal timestamps | Compare strict and relaxed ordered funnels without asserting unobserved event order |

Stage 03 implements these data preparation decisions. The following results show how the prepared representation reconciles with the original population.

### Prepared event dataset

Rather than delete identical rows, the preparation groups records by all nine original source-field values within each monthly file and stores the number of records in each group as `event_multiplicity`. The source filename remains part of the analytical grain. The Parquet file is written with Zstandard compression, and the original CSV files remain unchanged.

| Preparation measure | Result |
|:--|--:|
| Source files | 5 |
| Original event records | 20,692,840 |
| Distinct prepared records | 19,583,742 |
| Extra identical copies represented by weights | 1,109,098 |
| Raw events eligible for user-level analysis | 20,692,840 |
| Raw events eligible for session-level analysis | 20,688,242 |
| Distinct records eligible for session-level analysis | 19,579,657 |
| Raw events eligible for price analysis | 20,692,709 |
| Raw purchase events eligible for value analysis | 1,286,881 |
| Prepared fields | 47 |
| Parquet file size | 1,221.12 MiB |
| Validation checks passed | 161 / 161 |

The difference between raw and prepared row counts is exactly the number of extra copies identified during quality assessment. No cross-file identical groups were found in this dataset, so the per-file distinct rows also reconcile to the global distinct-record count. The analytical representation preserves parsed source-field values and counts, although it does not reconstruct the original physical CSV ordering.

The 4,598 raw events without a session label correspond to 4,085 prepared records. They remain available for user-level activity but are excluded using `session_event_eligible` in session-based analysis. All 1,287,007 raw purchase events have an eligible session; 126 have a negative recorded price and are excluded from purchase-event value calculations.

| Source month | Raw events | Prepared records | Extra copies |
|:--|--:|--:|--:|
| October 2019 | 4,102,283 | 3,889,128 | 213,155 |
| November 2019 | 4,635,837 | 4,389,144 | 246,693 |
| December 2019 | 3,533,286 | 3,349,426 | 183,860 |
| January 2020 | 4,264,752 | 4,039,652 | 225,100 |
| February 2020 | 4,156,682 | 3,916,392 | 240,290 |
| **Total** | **20,692,840** | **19,583,742** | **1,109,098** |

[Preparation summary](reports/tables/03_preparation_summary.csv) · [Dataset information](reports/tables/03_dataset_info.csv) · [Session coverage](reports/tables/03_session_coverage.csv)

### Identical copies by event type

![Prepared event population](assets/figures/03_prepared_population.png)

| Event type | Extra copies | Share of raw events of that type |
|:--|--:|--:|
| `view` | 1,031 | 0.01% |
| `cart` | 115,342 | 2.00% |
| `remove_from_cart` | 991,820 | 24.92% |
| `purchase` | 905 | 0.07% |
| **All events** | **1,109,098** | **5.36%** |

Cart removals account for 89.43% of all extra identical records. Nearly one in four raw cart-removal records is an extra identical copy, compared with about 2% for cart additions and less than 0.1% for views or purchases.

This concentration matters for interpreting shopping-cart behavior. Raw event frequencies may overstate removal activity if repeated records are caused by tracking duplication; counting only distinct records may understate it if they represent genuine repeated actions. The event analysis retains both counts. Stage 09 follows individual products within and across sessions to measure cart outcomes.

[Event type counts](reports/tables/03_event_type_counts.csv)

### Zero-price observations by event type

![Zero-price events by type and month](assets/figures/03_zero_price_by_event.png)

| Event type | January zero-price rate | February zero-price rate | February zero-price events |
|:--|--:|--:|--:|
| `view` | 0.2661% | 0.2679% | 5,234 |
| `cart` | 0.1456% | 3.7802% | 43,423 |
| `remove_from_cart` | 0.0647% | 2.7815% | 22,597 |
| `purchase` | 0.0004% | 0.0000% | 0 |
| **All events** | **0.1787%** | **1.7142%** | **71,254** |

Each event-type rate uses weighted raw events of that type and month as its denominator. Cart additions and removals together account for 92.65% of February's zero-price events. The view rate is nearly unchanged from January, and only one zero-price purchase event exists in the entire observation period (in January).

The increase is therefore concentrated in cart activity rather than completed purchase-event records. It warrants a closer look at affected products and tracking behavior, but the available fields do not establish whether the recorded zeros represent promotions, free items or a data-recording issue. They remain flagged and available for behavioral analysis and transparent price-related sensitivity checks.

[Event type counts](reports/tables/03_event_type_counts.csv) · [Quality profile](reports/tables/03_quality_profile.csv)

### Preparation fields and analytical rules

The prepared dataset combines the original attributes, typed values, derived time features, quality indicators and eligibility rules. The full 47-column schema is available in the exported schema report.

| Field or group | Purpose |
|:--|:--|
| `source_file`, `source_month` | Retain source lineage and expected file month |
| `event_time_raw`, `event_time` | Preserve the source timestamp and its parsed UTC value |
| `event_date`, `event_month`, `event_hour`, `day_of_week`, `is_weekend` | Calendar features; ISO weekday uses Monday = 1 and Sunday = 7 |
| `price_raw`, `price` | Preserve the source price and its parsed numeric value |
| `brand_group` | Represent missing brands as `Unknown` without changing the source brand field |
| `session_key`, `session_key_valid` | Identify valid composite user-session pairs across source files |
| `event_multiplicity`, `is_repeated_group` | Recover raw event frequencies and identify groups with extra identical copies |
| `user_event_eligible`, `session_event_eligible` | Define valid behavioral populations for user- and session-level analysis |
| `price_eligible`, `purchase_value_eligible` | Define usable price and purchase-event value populations |
| `core_review` and 19 quality flags | Retain record-level quality indicators for review |

The following query illustrates the two event-counting conventions:

```sql
SELECT
    COUNT(*) AS distinct_records,
    SUM(event_multiplicity) AS raw_events,
    COUNT(DISTINCT session_key) FILTER (WHERE session_event_eligible) AS eligible_sessions
FROM read_parquet('dataset/processed/events.parquet');
```

The expected result is 19,583,742 distinct records, 20,692,840 raw events and 4,536,272 valid sessions. Eligibility is applied separately for each analytical purpose; a price issue does not invalidate an otherwise eligible event, and a missing session does not invalidate an otherwise eligible user event.

[Prepared schema](reports/tables/03_schema.csv) · [Quality profile](reports/tables/03_quality_profile.csv)

### Preparation validation

All 161 checks in the stage 03 validation export report a zero difference between expected and observed values. These include the prepared Parquet row count, weighted raw population, per-month and per-event-type reconciliation, identical-record counts, the 19 quality checks and session-integrity totals.

| Reconciled measure | Expected | Observed |
|:--|--:|--:|
| Raw event population | 20,692,840 | 20,692,840 |
| Distinct prepared records | 19,583,742 | 19,583,742 |
| Extra identical copies | 1,109,098 | 1,109,098 |
| Valid user-session pairs | 4,536,272 | 4,536,272 |
| Cross-file user-session pairs | 14,228 | 14,228 |
| Session labels associated with multiple users | 272 | 272 |

The preparation runner validates the candidate Parquet dataset before replacing the published output, so a failed reconciliation does not overwrite an existing prepared dataset. The passing checks establish consistency with the reported source-quality baseline; they do not prove that the underlying tracking system captured every real customer action.

Stage 04 uses this validated event dataset to group eligible user-session pairs across all source files. Session purchase presence can now be measured without counting multiple events in a session as separate visits.

[Validation report](reports/tables/03_validation.csv)

### Session feature engineering

A session is represented by the composite key `(user_id, user_session)`, using the source session identifiers rather than a newly imposed inactivity threshold. The Python runner partitions eligible prepared events by a hash of this key into 16 temporary groups, so events from the same pair are aggregated together even if they appear in different monthly files. The SQL aggregation produces one row per eligible session, and the runner validates the exported Parquet before publishing it.

| Session dataset measure | Result |
|:--|--:|
| Raw event population | 20,692,840 |
| Session-eligible raw events | 20,688,242 |
| Session-eligible distinct prepared records | 19,579,657 |
| Raw events excluded from session analysis | 4,598 |
| Distinct prepared records excluded from session analysis | 4,085 |
| Eligible sessions | 4,536,272 |
| Distinct users with eligible sessions | 1,639,151 |
| Eligible sessions spanning multiple source files | 14,228 |
| Valid pairs without any eligible events | 0 |
| Fields in the session dataset | 44 |
| Parquet file size | 346.24 MiB |
| Validation checks passed | 156 / 156 |

Every valid pair has at least one eligible event. The session dataset preserves both the weighted raw event count and the distinct prepared-record count, including 1,108,585 extra identical copies represented by event weights. It also retains session start and end times, calendar features, per-event-type counts, distinct product counts, the earliest timestamp of each event type, presence indicators and eligible purchase-event values.

Across the observation period, users with an eligible session average **2.77 sessions per user**. Sessions average **4.56 raw events**, **4.32 distinct prepared records** and **3.05 distinct products**. These means describe the observed data, not necessarily a typical individual visit.

[Session coverage](reports/tables/04_session_coverage.csv) · [Session summary](reports/tables/04_session_summary.csv) · [Dataset information](reports/tables/04_dataset_info.csv)

### Monthly session activity and purchase presence

The month assigned to a session is the UTC month of its first observed eligible event. Events in later months can therefore contribute to an earlier session's measures. Monthly session counts are additive, but monthly distinct user counts are not: the same user may have sessions starting in several months.

![Monthly session profile](assets/figures/04_monthly_sessions.png)

| First observed month | Sessions | Users with sessions | Purchase sessions | Session purchase rate | Avg. raw events per session |
|:--|--:|--:|--:|--:|--:|
| October 2019 | 873,984 | 399,634 | 29,743 | 3.40% | 4.94 |
| November 2019 | 940,165 | 366,761 | 36,269 | 3.86% | 4.88 |
| December 2019 | 837,539 | 368,444 | 28,629 | 3.42% | 4.17 |
| January 2020 | 963,271 | 408,345 | 32,098 | 3.33% | 4.38 |
| February 2020 | 921,313 | 388,508 | 28,878 | 3.13% | 4.42 |
| **Overall** | **4,536,272** | **1,639,151** | **155,617** | **3.43%** | **4.56** |

January records the highest session count, while November has both the highest number of purchase sessions (36,269) and the highest session purchase rate (3.86%). The decrease from November's 3.86% to February's 3.13% corresponds to **0.72 percentage points**, or an 18.75% relative decline using the unrounded rates.

Between December and January, session volume increases by 15.01%, while the number of purchase sessions increases by 12.12%. The difference illustrates why traffic and purchase rate should be considered separately. It does not by itself identify what caused the change in purchasing behavior.

[Monthly sessions](reports/tables/04_monthly_sessions.csv)

### Session duration, engagement and purchase behavior

![Session engagement distributions](assets/figures/04_session_engagement.png)

Observed duration is calculated as the difference between the last and first eligible event timestamps. It is not a measurement of active time spent on the site. The distribution is strongly right-skewed.

| Duration or activity measure | Result |
|:--|--:|
| Median observed duration | 0 seconds |
| Mean observed duration | 4.28 hours |
| 90th percentile | 15.23 minutes |
| 99th percentile | 16.04 hours |
| Maximum observed duration | 151.62 days |
| Sessions containing one raw event | 2,887,489 (63.65%) |
| Sessions containing one distinct record | 2,893,336 (63.78%) |
| Sessions with zero observed duration | 2,910,244 (64.15%) |

The mean is heavily influenced by long spans of recorded activity; the maximum is nearly the length of the entire observation period. This may indicate that some source session labels are reused or remain persistent for long periods. A zero duration does not establish a bounce: single-event sessions and multiple events sharing a timestamp can both produce zero observed duration. In fact, 16,908 of the zero-duration sessions contain more than one distinct prepared record.

The source session identifiers are retained as the baseline. A sensitivity analysis using an inactivity-gap rule would help determine how strongly duration and ordered conversion results depend on that definition. Long sessions should be investigated rather than silently removed.

| Observed duration | Sessions | Share of sessions | Purchase sessions | Session purchase rate |
|:--|--:|--:|--:|--:|
| 0 sec | 2,910,244 | 64.15% | 15,746 | 0.54% |
| (0, 10] sec | 65,679 | 1.45% | 36 | 0.05% |
| (10, 60] sec | 313,597 | 6.91% | 965 | 0.31% |
| (1, 5] min | 457,734 | 10.09% | 22,808 | 4.98% |
| (5, 15] min | 331,401 | 7.31% | 39,817 | 12.01% |
| (15, 30] min | 169,114 | 3.73% | 28,624 | 16.93% |
| >30 min | 288,503 | 6.36% | 47,621 | 16.51% |

Purchase presence is higher among sessions with longer observed spans. The 15–30-minute group has the highest purchase rate (16.93%), followed by sessions lasting more than 30 minutes (16.51%). Overall, 74.58% of purchase sessions have a duration longer than five minutes. This is an observational association: purchasing may itself lengthen a session, and session duration is known only after the events have occurred.

Grouping by raw event count rather than distinct records produces relatively small changes in the session-level activity distribution. For example, 63.65% of sessions have one raw event versus 63.78% with one distinct record. The share with 21 or more events is 4.69% under raw weighting and 4.37% under distinct-record counting.

[Session duration](reports/tables/04_session_duration.csv) · [Session activity](reports/tables/04_session_activity.csv)

### Event combinations and preliminary cart behavior

![Session event presence](assets/figures/04_session_event_presence.png)

| Event present in session | Sessions | Share of all eligible sessions |
|:--|--:|--:|
| View | 4,281,001 | 94.37% |
| Cart addition | 985,813 | 21.73% |
| Cart removal | 484,259 | 10.68% |
| Purchase | 155,617 | 3.43% |

These groups overlap. The following exact combinations are mutually exclusive, but they describe presence, not the chronological order of events.

| Exact event combination | Sessions | Share of sessions |
|:--|--:|--:|
| View | 3,431,995 | 75.66% |
| View + Cart | 431,004 | 9.50% |
| View + Cart + Remove | 250,918 | 5.53% |
| Cart | 130,530 | 2.88% |
| View + Cart + Remove + Purchase | 77,764 | 1.71% |
| View + Remove | 50,679 | 1.12% |
| Cart + Remove | 47,077 | 1.04% |
| Remove | 38,452 | 0.85% |
| View + Cart + Purchase | 28,753 | 0.63% |
| Purchase | 15,797 | 0.35% |
| Cart + Remove + Purchase | 11,344 | 0.25% |
| Cart + Purchase | 8,423 | 0.19% |
| View + Purchase | 5,511 | 0.12% |
| View + Remove + Purchase | 4,377 | 0.10% |
| Remove + Purchase | 3,648 | 0.08% |
| **Total** | **4,536,272** | **100.00%** |

Three findings stand out:

- 3,431,995 sessions (75.66%) contain only product-view events. They provide a useful population for investigating product discovery and the transition to cart activity.
- Of purchase sessions, 39,212 (25.20%) have no recorded view and 29,333 (18.85%) have no recorded cart addition. Only 106,517 purchase sessions (68.45%) contain all three view, cart and purchase event types. Even these are not necessarily ordered paths or journeys involving the same product.
- Of purchase sessions, 97,133 (62.42%) also contain at least one cart removal. Removal is not necessarily a terminal event or evidence of abandoning the entire cart.

Among the 985,813 sessions with cart additions, 126,284 (12.81%) also contain a purchase, while 859,529 (87.19%) contain no purchase. The latter is a **session-level cart-without-purchase proxy**. It does not establish whether the same product was purchased, whether a cart remained open or whether the user purchased in a later session. These questions require ordered and product-specific analyses.

[Event presence](reports/tables/04_session_event_presence.csv)

### Recorded purchase-event value

| Measure | Result |
|:--|--:|
| Raw purchase events in eligible sessions | 1,287,007 |
| Raw purchase events with eligible prices | 1,286,881 |
| Distinct purchase records with eligible prices | 1,285,983 |
| Weighted recorded purchase-event value | 6,351,830.29 |
| Distinct-record purchase-event value | 6,348,267.70 |
| Difference between counting conventions | 3,562.59 |
| Difference relative to the weighted value | 0.0561% |

All raw purchase events belong to eligible sessions. Of these, 126 contain negative prices and are excluded from value calculations but retained for behavioral analysis. One zero-price purchase event remains eligible. The weighted estimate and distinct-record estimate are close, indicating that identical copies have little effect on the recorded purchase-event value in this dataset, despite their considerable impact on cart-removal counts.

The amounts use the recorded price units. They are not verified revenue, order totals or net sales. No order ID or quantity field is available to independently establish a basket's value.

[Session summary](reports/tables/04_session_summary.csv) · [Event type counts](reports/tables/03_event_type_counts.csv)

### Session dataset features and validation

The session table stores the following groups of fields. Full field names and types are available in the schema report.

| Feature group | Examples |
|:--|:--|
| Identifiers | `user_id`, `user_session`, `session_key` |
| Session timing | `first_event_time`, `last_event_time`, `duration_seconds`, `session_date`, `session_month`, `session_hour`, `day_of_week`, `is_weekend` |
| Source coverage | `source_file_count`, `spans_source_files` |
| Event activity | `raw_events`, `distinct_records`, `extra_events`, weighted and distinct counts for all four event types |
| Product activity | `distinct_products`, `viewed_products`, `carted_products`, `purchased_products` |
| Event timing and presence | `first_view_time`, `first_cart_time`, `first_remove_time`, `first_purchase_time`, the four presence flags and `cart_without_purchase` |
| Price and purchase-value eligibility | Eligible, zero-price and negative-price event counts; weighted and distinct counts and values of eligible purchase events |

The earliest timestamps describe occurrence, not necessarily a qualifying sequence. For example, a later cart event may follow a view even if the first cart occurred before the first view. Ordered funnels should use eligible event histories rather than comparing only the earliest timestamps in the session table.

| Reconciled measure | Expected | Observed |
|:--|--:|--:|
| Eligible sessions | 4,536,272 | 4,536,272 |
| Eligible raw events | 20,688,242 | 20,688,242 |
| Eligible distinct records | 19,579,657 | 19,579,657 |
| Eligible cross-file sessions | 14,228 | 14,228 |
| Duplicate user-session pairs | 0 | 0 |
| Invalid session times or event counts | 0 | 0 |
| Invalid presence flags | 0 | 0 |

All 156 checks pass. Counts reconcile exactly; four purchase-value checks have absolute differences below 0.000001 due to floating-point arithmetic, within the runner's numerical tolerance. The validation also reconciles monthly summaries, duration and activity distributions, price eligibility and exact event-combination counts.

[Session schema](reports/tables/04_session_schema.csv) · [Session validation](reports/tables/04_validation.csv)

### Product KPI baseline

Stage 05 separates user-level and session-level KPIs. Active users and buyers are counted from eligible events, including the otherwise valid events without a session label. Session metrics use the validated session dataset. The following overall values can be established from the reviewed stage 04, 06 and 07 reports; the dedicated stage 05 exports are not included in this revision.

| KPI | Overall result | Population |
|:--|--:|:--|
| Active users | 1,639,358 | Users with eligible events |
| Observed buyers | 110,518 | Users with at least one purchase event |
| User purchase rate | 6.74% | All active users |
| Eligible sessions | 4,536,272 | Valid user-session pairs |
| Users with eligible sessions | 1,639,151 | Users represented in the session dataset |
| Purchase sessions | 155,617 | Sessions with at least one purchase event |
| Session purchase rate | 3.43% | All eligible sessions |
| Raw events per active user | 12.62 | User-eligible raw activity |
| Sessions per user | 2.77 | Users with eligible sessions |
| Raw events per session | 4.56 | Eligible sessions |
| Raw purchase events per buyer | 11.65 | Observed buyers |
| Weighted purchase-event value per session | 1.40 | Eligible sessions, in recorded price units |

The 207-user difference between the two user populations reflects users not represented by an eligible session. The user purchase rate is measured over the full five-month window; it should not be interpreted as a daily or session conversion rate. The higher user-level rate is consistent with users having multiple opportunities to purchase over the observation period.

The stage 05 workflow also calculates daily active users (DAU), monthly active users (MAU), average DAU and DAU/MAU stickiness. The monthly user population in stage 07 independently supplies MAU and the monthly purchase-presence measures:

| Event month | Monthly active users | Users with purchase | User purchase rate |
|:--|--:|--:|--:|
| October 2019 | 399,664 | 25,762 | 6.45% |
| November 2019 | 368,232 | 31,524 | 8.56% |
| December 2019 | 370,154 | 25,613 | 6.92% |
| January 2020 | 410,073 | 28,220 | 6.88% |
| February 2020 | 391,055 | 25,759 | 6.59% |

Mean MAU across the five months is 387,836. November has the highest monthly user purchase rate despite having the smallest monthly active-user population. These rates are not funnel completion rates. The five monthly user counts sum to 1,939,178 user-month observations, not 1,939,178 unique people; the overall distinct user count remains 1,639,358. DAU, average DAU, stickiness, the dedicated stage 05 figures and its validation results are still not reproduced because their exports were not supplied.

[Event summary](reports/tables/06_event_summary.csv) · [Session summary](reports/tables/04_session_summary.csv) · [Monthly funnel](reports/tables/07_monthly_funnel.csv)

### Event behavior analysis

Stage 06 examines event composition, changes in activity over time, user and session reach, and differences between sessions with and without a recorded purchase. It uses the two validated Parquet datasets. Temporal summaries use the UTC timestamp of each event, while session comparisons use the full observed history of each eligible user-session pair.

The analysis covers 152 calendar days from October 2019 through February 2020. All 20,692,840 raw events are eligible for user-level behavioral analysis, corresponding to 19,583,742 distinct prepared records. Session comparisons cover 20,688,242 raw events and 19,579,657 distinct records, excluding only the previously identified events without valid session identifiers.

### Monthly event composition and activity

![Monthly event composition and record-count sensitivity](assets/figures/06_monthly_event_mix.png)

| Event month | View | Cart | Remove | Purchase | All raw events/day | Purchase events/day | Purchase event share |
|:--|--:|--:|--:|--:|--:|--:|--:|
| October 2019 | 1,862,164 | 1,232,385 | 762,110 | 245,624 | 132,332 | 7,923 | 5.99% |
| November 2019 | 2,076,132 | 1,311,807 | 925,481 | 322,417 | 154,528 | 10,747 | 6.95% |
| December 2019 | 1,728,331 | 927,124 | 664,655 | 213,176 | 113,977 | 6,877 | 6.03% |
| January 2020 | 2,037,608 | 1,148,323 | 815,024 | 263,797 | 137,573 | 8,510 | 6.19% |
| February 2020 | 1,953,586 | 1,148,694 | 812,409 | 241,993 | 143,334 | 8,345 | 5.82% |

November has the highest total activity and the highest daily purchase-event count. Purchase events decrease from 322,417 in November to 213,176 in December, a 33.88% decline in monthly volume. Accounting for the different number of calendar days, daily purchase activity falls by 36.01%. January and February show a recovery in activity, but February still has 24.94% fewer purchase events than November. Its daily purchase-event count remains below November's as well.

The purchase share of raw activity drops from 6.95% in November to 5.82% in February. Together with the decline in the session purchase rate reported in stage 04, this makes the monthly funnel comparison a useful next step. Event share alone is not a conversion rate, and the available data cannot establish whether the change is driven by traffic quality, product mix, seasonality or the shopping experience.

The raw and distinct monthly compositions are broadly consistent, except for cart removals. Across the entire period, removals account for 19.23% of raw events but only 15.26% of distinct records. Each composition uses its own denominator, so both series sum to 100% within the corresponding month before rounding.

[Monthly events](reports/tables/06_monthly_events.csv) · [Event summary](reports/tables/06_event_summary.csv)

### Daily trends and unusual activity periods

![Daily event behavior](assets/figures/06_daily_event_trends.png)

Daily raw event counts and seven-day moving averages reveal short-term spikes and broader changes in activity. The distinct-record moving average provides a sensitivity comparison, especially for cart removals. A seven-day average requires seven consecutive calendar days; the first six days therefore do not have a full-window average.

| Event type | Highest daily count | Date |
|:--|--:|:--|
| View | 111,247 | 2019-11-22 |
| Cart | 89,124 | 2019-10-02 |
| Remove from cart | 54,660 | 2019-11-22 |
| Purchase | 22,780 | 2019-11-22 |

November 22 has the highest combined daily activity at **270,074 raw events**. Product views, cart removals and purchases all reach their daily maxima on that date. Promotions or seasonal demand are plausible explanations, but the dataset contains no campaign or promotion calendar to verify them.

December 31 has the lowest combined activity at **31,096 raw events**, and all four event types reach their daily minima on the same day. The simultaneous reduction points to a broad change in observed activity rather than an isolated purchase-stage change. Holidays, demand and tracking coverage remain possible explanations, not confirmed causes.

[Daily events](reports/tables/06_daily_events.csv)

### Hourly and weekday activity

![Hourly activity and weekday-hour intensity](assets/figures/06_temporal_activity.png)

| Event type | Peak UTC hour | Mean raw events per calendar day at that hour |
|:--|:--|--:|
| View | 19:00 | 4,219.44 |
| Cart | 19:00 | 2,508.60 |
| Remove from cart | 19:00 | 1,738.97 |
| Purchase | 11:00 | 563.22 |

Overall activity peaks at 19:00 UTC with an average of 8,970.72 raw events per calendar day in that hour. The late-day peak in browsing and cart activity differs from the purchase-event peak at 11:00 UTC. This suggests that aggregate activity and purchase intensity have different temporal profiles. It does not show that the same users browse in the evening and purchase the next morning; that requires linking events along individual journeys.

| Weekday | Average raw events per calendar day of that weekday |
|:--|--:|
| Monday | 144,140 |
| Thursday | 142,466 |
| Wednesday | 141,025 |
| Tuesday | 138,475 |
| Friday | 133,778 |
| Sunday | 132,256 |
| Saturday | 121,007 |

Monday averages 19.12% more recorded activity than Saturday. Sunday at 19:00 UTC has the highest weekday-hour intensity, averaging 9,666.19 events per Sunday at that hour. Weekday totals are normalized by the number of occurrences of each weekday in the available calendar, including days with no activity. All hours use UTC; the customer's local time zone is unknown.

These patterns can help formulate campaign-scheduling experiments, but peak volume does not establish the best time for conversion or an incremental marketing effect.

[Hourly events](reports/tables/06_hourly_events.csv) · [Weekday-hour activity](reports/tables/06_weekday_hour.csv)

### User reach and session reach

![Behavioral reach and purchase-session activity](assets/figures/06_behavioral_reach.png)

| Event type | Distinct users | User reach | Sessions containing event | Session reach | Raw events per user with event |
|:--|--:|--:|--:|--:|--:|
| `view` | 1,597,754 | 97.46% | 4,281,001 | 94.37% | 6.04 |
| `cart` | 398,308 | 24.30% | 985,813 | 21.73% | 14.48 |
| `remove_from_cart` | 183,232 | 11.18% | 484,259 | 10.68% | 21.72 |
| `purchase` | 110,518 | 6.74% | 155,617 | 3.43% | 11.65 |

User reach uses the full population of 1,639,358 active users. Session reach uses 4,536,272 eligible sessions. The event-specific user intensity divides the raw event count by the users with that event, rather than all active users.

Nearly all active users have a recorded product view (97.46%), whereas 24.30% have a cart addition and 6.74% have a purchase. At session level, 94.37% contain a view, 21.73% a cart addition and 3.43% a purchase. These are overlapping presence groups, not successive stages of a closed funnel. In particular, dividing the purchase reach by the view reach does not establish the share of viewers who subsequently purchased.

[Event summary](reports/tables/06_event_summary.csv)

### Purchase and non-purchase session behavior

| Metric | No purchase recorded | Purchase present |
|:--|--:|--:|
| Eligible sessions | 4,380,655 | 155,617 |
| Raw events | 16,377,096 | 4,311,146 |
| Distinct records | 15,497,121 | 4,082,536 |
| Average raw events per session | 3.74 | 27.70 |
| Average distinct records per session | 3.54 | 26.23 |
| Average raw view events | 1.98 | 6.33 |
| Average raw cart events | 1.05 | 7.58 |
| Average raw removal events | 0.71 | 5.52 |
| Average raw purchase events | 0.00 | 8.27 |
| Sessions with a view | 95.07% | 74.80% |
| Sessions with a cart addition | 19.62% | 81.15% |
| Sessions with a cart removal | 8.84% | 62.42% |
| Sessions with a purchase | 0.00% | 100.00% |

Purchase sessions record about 7.41 times as many raw events on average. Part of this difference is expected because purchase events are included in the activity count and determine group membership. Even excluding purchase events, these sessions show substantially more recorded views, additions and removals. The group assignment uses the complete observed session and must not be used as a pre-purchase prediction feature.

Cart additions are present in 81.15% of purchase sessions, compared with 19.62% of non-purchase sessions. Cart removals occur in 97,133 purchase sessions (62.42%), versus 387,126 non-purchase sessions (8.84%). The removal event is therefore not a reliable standalone indicator of abandonment. A user may remove one product and purchase another, or alter a cart before completing a purchase.

Recorded purchases also occur in sessions without a view or cart event. As shown in stage 04, 25.20% of purchase sessions have no recorded view and 18.85% have no recorded cart addition. These patterns make the distinction between an open presence-based comparison and an ordered, nested conversion funnel important.

[Session behavior](reports/tables/06_session_behavior.csv)

### Event-count sensitivity and cart behavior

![Identical-record sensitivity by event type](assets/figures/06_event_count_sensitivity.png)

| Event type | Extra identical copies | Share of raw events of that type | Share of all extra copies |
|:--|--:|--:|--:|
| View | 1,031 | 0.01% | 0.09% |
| Cart | 115,342 | 2.00% | 10.40% |
| Remove from cart | 991,820 | 24.92% | 89.43% |
| Purchase | 905 | 0.07% | 0.08% |
| **Total** | **1,109,098** | **5.36%** | **100.00%** |

The raw removal-to-addition count ratio is 68.99%, compared with 52.85% using distinct records. The difference of 16.14 percentage points illustrates how strongly the interpretation of cart activity can depend on counting conventions. Neither ratio measures the fraction of products removed after a corresponding addition, and neither is a cart abandonment rate.

The large concentration of extra copies in removal events warrants reporting both raw and distinct event volumes. Presence-based user and session measures count each eligible key once, so identical copies do not increase reach. The prepared multiplicity is retained; no further source cleaning is implied by these results.

[Event summary](reports/tables/06_event_summary.csv) · [Metric definitions](reports/tables/06_metric_definitions.csv)

### Event behavior validation

All 142 validation checks in the stage 06 export pass, with zero reported differences. The daily, monthly, hourly and weekday-hour raw and distinct counts also reconcile independently to the event summary for every event type. Session behavior totals reconcile to the eligible stage 04 population.

| Reconciled measure | Expected | Observed |
|:--|--:|--:|
| User-eligible raw events | 20,692,840 | 20,692,840 |
| User-eligible distinct records | 19,583,742 | 19,583,742 |
| Session-eligible raw events | 20,688,242 | 20,688,242 |
| Session-eligible distinct records | 19,579,657 | 19,579,657 |
| Eligible sessions | 4,536,272 | 4,536,272 |
| Calendar days | 152 | 152 |
| Invalid prepared event fields | 0 | 0 |
| Source-key mismatches | 0 | 0 |
| Failed validation checks | 0 | 0 |

The checks establish consistency across the reported populations and aggregations. They do not prove that every interaction was recorded, that repeated events are errors, or that the observed differences have causal explanations.

[Validation report](reports/tables/06_validation.csv)

### Behavioral findings and next analytical questions

| Finding | Next analytical question |
|:--|:--|
| Purchase activity and session purchase rate weaken after November | Which funnel stage accounts for the difference between months? |
| Browsing and purchase events have different peak hours | How much time elapses between qualifying product views and purchases? |
| Most sessions contain only views | Which products or categories have high reach but low downstream conversion? |
| Cart removals are common in purchase sessions | How often is the removed product eventually purchased, in the same or a later session? |
| Cart-removal frequency is sensitive to identical records | How robust are cart-behavior conclusions to the raw and distinct counting conventions? |
| Some purchase sessions lack earlier recorded stages | How much do closed, open, ordered and same-product funnel definitions differ? |

Stage 07 addresses the first and last questions by comparing nested event-presence stages at user, session and session-product grain. Stage 08 enforces event ordering and examines timestamp ties, keeping the presence-based baseline distinct from observed chronological paths.

### Conversion funnel analysis

I use a nested presence-based funnel as a baseline before imposing chronological order. Each eligible analytical unit enters the first stage if a view is present. It reaches the second stage only if a view and cart addition are both present, and reaches the final stage only if all three event types are present. This prevents unrelated purchase-only units from inflating the closed funnel's completion count.

| Analytical grain | Key | Scope and month attribution |
|:--|:--|:--|
| User | `user_id` | All user-eligible events; monthly measures use the events occurring in that UTC calendar month |
| Session | `(user_id, user_session)` | Complete eligible observed session, assigned to its first observed UTC event month |
| Session-product | `(user_id, user_session, product_id)` | Complete observed history of a specified product within a session, assigned to that triple's first observed UTC event month |

At user grain, the events can belong to different sessions and products. At session grain, different products can still account for different funnel stages. Only session-product grain requires the same product in the same session. None of the three requires that the view occurs before the cart addition or the purchase.

The analysis builds event-presence flags, including cart removal as a separate fourth flag. Each distinct key belongs to exactly one of the 15 nonempty combinations of the four event types. Counts use the eligible key once; weighted raw and distinct event volumes are retained for reconciliation. Identical event copies therefore do not increase the presence-based stage counts.

[Metric definitions](reports/tables/07_metric_definitions.csv) · [Event combinations](reports/tables/07_event_combinations.csv)

### Multi-grain funnel performance

![Conversion funnel by analytical grain](assets/figures/07_funnel_comparison.png)

| Stage or metric | User | Session | Session-product |
|:--|--:|--:|--:|
| Eligible units | 1,639,358 | 4,536,272 | 13,844,437 |
| View | 1,597,754 | 4,281,001 | 8,324,479 |
| View + cart | 358,026 | 788,439 | 1,247,779 |
| View + cart + purchase | 104,757 | 106,517 | 185,182 |
| View-to-cart rate | 22.41% | 18.42% | 14.99% |
| Cart-to-purchase rate | 29.26% | 13.51% | 14.84% |
| **Overall funnel conversion** | 6.56% | 2.49% | 2.22% |
| View-to-cart drop-off | 77.59% | 81.58% | 85.01% |
| Cart-to-purchase drop-off | 70.74% | 86.49% | 85.16% |

The full-period user funnel completes for 104,757 of 1,597,754 viewed users. The session funnel completes for 106,517 of 4,281,001 viewed sessions. The session-product funnel completes for 185,182 of 8,324,479 viewed session-product units.

The user conversion rate is around 2.64 times the session rate. A longer observation window at user grain allows events from separate sessions and products to satisfy the presence conditions. This difference is descriptive, not an estimate of the causal effect of longer engagement. The 2.22% session-product conversion rate imposes a same-product constraint, but also has a different denominator. It should not be subtracted from the session rate to estimate the exact number of sessions converting on different products.

There are 13,844,437 observed session-product units, not 13,844,437 distinct products or customers; each eligible session contributes one unit for each distinct observed product. Their event volumes reconcile to the same 20,688,242 raw events and 19,579,657 distinct records as the session population.

[Overall funnel](reports/tables/07_funnel_summary.csv) · [Funnel steps](reports/tables/07_funnel_steps.csv)

### Funnel drop-off and optimization priorities

![Where units leave the presence-based funnel](assets/figures/07_funnel_dropoff.png)

| Analytical grain | View-to-cart loss (share of view stage) | Cart-to-purchase loss (share of view + cart stage) |
|:--|--:|--:|
| User | 1,239,728 (77.59%) | 253,269 (70.74%) |
| Session | 3,492,562 (81.58%) | 681,922 (86.49%) |
| Session-Product | 7,076,700 (85.01%) | 1,062,597 (85.16%) |

The largest absolute loss occurs at the first transition for every analytical grain. In the session funnel alone, 3,492,562 viewed sessions have no cart event, compared with 681,922 sessions containing both view and cart but no purchase. The conditional loss rate at the second step is higher (86.49% versus 81.58%) because the two loss counts are divided by different preceding stage populations.

The product-specific funnel has substantial loss at both transitions: 85.01% of viewed session-product units lack a cart addition and 85.16% of units with both view and cart lack a purchase. These are useful starting points for examining product pages, pricing, availability and the purchase experience. The source does not establish which of these factors causes the loss.

A drop-off here is an absence of recorded event presence in the defined unit and observation window, not proof that the customer abandoned a chronological journey.

[Funnel steps](reports/tables/07_funnel_steps.csv)

### Monthly conversion performance

![Monthly conversion funnel performance](assets/figures/07_monthly_conversion.png)

| Month | User | Session | Session-product |
|:--|--:|--:|--:|
| October 2019 | 6.16% | 2.53% | 2.26% |
| November 2019 | 8.30% | 2.81% | 2.51% |
| December 2019 | 6.62% | 2.47% | 2.20% |
| January 2020 | 6.61% | 2.40% | 2.15% |
| February 2020 | 6.33% | 2.24% | 1.99% |

November has the highest overall conversion for each grain, consistent with the earlier purchase-event and session-activity findings. Between November and February, the user rate falls by 1.98 percentage points (23.82% relative), the session rate by 0.57 percentage points (20.35% relative), and the session-product rate by 0.52 percentage points (20.72% relative).

The overall rate is the product of the two conditional stage rates (expressed as proportions):

```text
Overall conversion = (N(view AND cart) / N(view))
                   × (N(view AND cart AND purchase) / N(view AND cart))
```

October-to-November results show that the stronger cart-to-purchase transition outweighed the weaker view-to-cart transition at all three grains. Both transitions then deteriorate between November and February.

| Grain | View-to-cart (October → November) | Cart-to-purchase (October → November) | View-to-cart change (November → February) | Cart-to-purchase change (November → February) |
|:--|:--|:--|--:|--:|
| User | 31.74% → 23.69% | 19.42% → 35.05% | -3.04 pp | -4.42 pp |
| Session | 23.14% → 18.99% | 10.93% → 14.78% | -2.30 pp | -1.38 pp |
| Session-Product | 17.55% → 15.42% | 12.90% → 16.24% | -1.54 pp | -1.94 pp |

This decomposition explains the arithmetic of the changes, not their underlying cause. Promotional activity, changes in product mix, seasonality or tracking differences have not been independently established.

Monthly session and session-product counts can be added to reconcile with their corresponding overall totals because each unit is assigned to one first-observed month. Monthly user counts cannot be added to obtain distinct users across the full observation period. In addition, the month of a session-product unit need not be the same as the month assigned to its containing session. These rates compare different analytical windows and should not be treated as identically attributed event-month cohorts.

[Monthly funnel](reports/tables/07_monthly_funnel.csv)

### Purchase presence inside and outside the funnel

![Purchase presence inside and outside the funnel](assets/figures/07_purchase_paths.png)

| Event presence among units with purchase | User | Session | Session-product |
|:--|--:|--:|--:|
| View + Cart + Purchase | 104,757 (94.79%) | 106,517 (68.45%) | 185,182 (14.51%) |
| View + Purchase (no cart) | 449 (0.41%) | 9,888 (6.35%) | 55,953 (4.38%) |
| Cart + Purchase (no view) | 4,850 (4.39%) | 19,767 (12.70%) | 442,397 (34.66%) |
| Purchase (no view or cart) | 462 (0.42%) | 19,445 (12.50%) | 592,759 (46.44%) |

The four groups are mutually exclusive within each purchasing population, ignoring the separate cart-removal flag. They describe event combinations, not chronological paths. The most striking result is that 94.79% of observed buyers contain all three event types at user grain, compared with 68.45% of purchase sessions and only 14.51% of purchasing session-product units.

In total, **1,091,109 of 1,276,291 purchasing session-product units (85.49%)** lack a view, a cart addition or both in the same session for that product. For 592,759 such units (46.44% of purchasing session-product units), neither view nor cart presence is observed. These results motivate an analysis of earlier sessions, repeated purchases, cart persistence and the coverage of event logging. The present data do not establish which explanation applies to each unit.

The closed funnel therefore captures only a subset of the observed purchasing population. Purchase presence is reported alongside it rather than treating purchases outside the full funnel as invalid observations.

| Metric | User | Session | Session-product |
|:--|--:|--:|--:|
| Units with purchase | 110,518 | 155,617 | 1,276,291 |
| Purchase presence rate (all eligible units) | 6.74% | 3.43% | 9.22% |
| Complete funnel conversion (view units) | 6.56% | 2.49% | 2.22% |
| Purchases outside complete presence funnel | 5,761 | 49,100 | 1,091,109 |

The 9.22% session-product purchase presence rate is not a visitor conversion rate. Its denominator includes every session-product unit with eligible activity, including product units with no observed view. By contrast, the 2.22% complete-funnel rate uses only viewed session-product units as its denominator.

[Purchase paths](reports/tables/07_purchase_paths.csv) · [Funnel summary](reports/tables/07_funnel_summary.csv)

### Cart-without-purchase baseline

| Metric | User | Session | Session-product |
|:--|--:|--:|--:|
| Units with cart | 398,308 | 985,813 | 4,838,868 |
| Units with cart and purchase | 109,607 | 126,284 | 627,579 |
| Cart without purchase | 288,701 | 859,529 | 4,211,289 |
| Cart without purchase rate | 72.48% | 87.19% | 87.03% |

There are 4,211,289 session-product units with a cart addition but no purchase of that product recorded within the same session. At session grain, 859,529 of 985,813 sessions with cart activity have no recorded purchase, matching the earlier stage 04 result. At user grain the proxy is lower (72.48%) because purchases elsewhere in the observed user history can qualify.

The cart-without-purchase proxy uses all cart units, not only those that also contain a view. It differs from the second-stage drop-off of the closed funnel. Neither metric confirms that a cart was abandoned: the customer may purchase in a later session, or the relevant follow-up may lie outside the five-month observation window. [Stage 09](#cart-abandonment-and-recovery) follows the same product across sessions and compares outcomes by removal history.

[Funnel summary](reports/tables/07_funnel_summary.csv)

### Funnel validation

All **179 validation checks** in the stage 07 report pass with zero reported differences. In addition, the three overall and 15 monthly grain-period summaries reconcile independently to the exact event combinations, funnel steps and mutually exclusive purchase groups. The session population matches the previous session exports; the session-product population reconciles to the sum of distinct products per eligible session.

| Reconciled measure | Expected | Observed |
|:--|--:|--:|
| Eligible users | 1,639,358 | 1,639,358 |
| Eligible sessions | 4,536,272 | 4,536,272 |
| Session-product units | 13,844,437 | 13,844,437 |
| User-eligible raw events | 20,692,840 | 20,692,840 |
| User-eligible distinct records | 19,583,742 | 19,583,742 |
| Session-eligible raw events | 20,688,242 | 20,688,242 |
| Session-eligible distinct records | 19,579,657 | 19,579,657 |
| Invalid input records | 0 | 0 |
| Failed validation checks | 0 | 0 |

All stage counts are nested within each grain-period population, and the reported conversion rates use their stated denominators. The purchase groups partition the purchasing population exactly. This establishes consistency across the observed exports; it does not prove a specific event order or eliminate incomplete tracking and observation-window limitations.

[Validation report](reports/tables/07_validation.csv)

### Conversion findings and next analytical questions

| Finding | Next analytical question |
|:--|:--|
| 85.01% of viewed session-product units lack cart presence | Which high-traffic products or categories have weak view-to-cart conversion? |
| 86.49% of sessions reaching the presence-based cart stage lack purchase presence | Where do same-product chronological journeys stop, and how much cart activity later converts? |
| November's strongest conversion is explained arithmetically by the second stage | How do product mix and within-product conversion contribute to changes over time? |
| 85.49% of purchasing session-product units lie outside the complete presence funnel | Do earlier sessions contain qualifying views or cart additions for the purchased product? |
| 4.21 million carted session-product units have no recorded purchase in the same session | How do cart removal, later purchases and follow-up windows affect abandonment estimates? |

### Ordered funnel analysis

The presence-based funnel is a useful baseline, but having a view, a cart addition and a purchase recorded in the same unit does not establish their order. Stage 08 reconstructs qualifying sequences using the prepared event histories and retains the exact same populations, analytical keys and month attribution rules as stage 07.

| Ordering rule | View-to-cart condition | Complete funnel condition |
|:--|:--|:--|
| Presence | Both event types are present | All three event types are present |
| Relaxed | A view timestamp is less than or equal to a cart timestamp | `view_time <= cart_time <= purchase_time` |
| Strict | A view timestamp precedes a cart timestamp | `view_time < cart_time < purchase_time` |

For each analytical unit, the SQL first identifies the earliest observed view and the latest observed purchase. It then examines all observed cart events. A strict complete path exists if at least one cart timestamp falls strictly between those two bounds. This is equivalent to finding at least one valid ordered triple, rather than requiring the first cart or first purchase to follow the first view. A later qualifying cart or purchase can therefore complete the funnel even when earlier events occurred in a different order.

The inclusive rule accepts equal timestamps only as a sensitivity comparison. The strict rule is the main chronological measure. Neither definition reconstructs checkout, order identity, product quantities or the complete state of a shopping cart. A cart removal does not automatically terminate a path, and no maximum elapsed-time gap is imposed.

[Metric definitions](reports/tables/08_metric_definitions.csv) · [Ordered funnel SQL](sql/08_ordered_funnel.sql)

### Presence versus ordered conversion

![Presence versus ordered conversion](assets/figures/08_ordered_funnel_comparison.png)

| Analytical grain | View units | Presence full | Relaxed full | Strict full | Full-stage reduction (strict versus presence) |
|:--|--:|--:|--:|--:|--:|
| User | 1,597,754 | 104,757 | 101,682 | 101,672 | 3,085 (2.94%) |
| Session | 4,281,001 | 106,517 | 100,939 | 100,909 | 5,608 (5.26%) |
| Session-product | 8,324,479 | 185,182 | 141,695 | 141,485 | 43,697 (23.60%) |

| Grain and rule | View-to-cart | Cart-to-purchase | Overall conversion |
|:--|--:|--:|--:|
| User — Presence | 22.41% | 29.26% | 6.56% |
| User — Relaxed | 21.02% | 30.28% | 6.36% |
| User — Strict | 21.01% | 30.29% | 6.36% |
| Session — Presence | 18.42% | 13.51% | 2.49% |
| Session — Relaxed | 16.93% | 13.92% | 2.36% |
| Session — Strict | 16.92% | 13.93% | 2.36% |
| Session-product — Presence | 14.99% | 14.84% | 2.22% |
| Session-product — Relaxed | 11.12% | 15.31% | 1.70% |
| Session-product — Strict | 11.10% | 15.31% | 1.70% |

The strongest difference appears at session-product grain. Enforcing strict chronology reduces the full stage by 43,697 units, or 23.60% of the presence-based full population, and lowers overall conversion by 0.525 percentage points (from 2.2245% to 1.6996%). The session rate falls by 0.131 percentage points, and the user rate by 0.193 percentage points. The relatively modest change at user grain is consistent with the longer observation window, within which events from different products or sessions can form a qualifying sequence.

Cart-to-purchase rates increase slightly when chronology is imposed. This does not mean more units complete the funnel. The strict definition reduces the cart-stage denominator as well as the purchase-stage numerator; the denominator falls proportionally more. Overall conversion, which uses the unchanged view population, is lower under the stricter definition at all three grains.

[Ordered funnel summary](reports/tables/08_ordered_funnel_summary.csv) · [Funnel steps](reports/tables/08_ordered_funnel_steps.csv)

### Ordered funnel drop-off

| Analytical grain | Strict cart stage | Strict view-to-cart loss | Strict cart-to-purchase loss |
|:--|--:|--:|--:|
| User | 335,678 | 1,262,076 (78.99%) | 234,006 (69.71%) |
| Session | 724,307 | 3,556,694 (83.08%) | 623,398 (86.07%) |
| Session-product | 924,090 | 7,400,389 (88.90%) | 782,605 (84.69%) |

At session-product grain, 88.90% of viewed units do not contain a qualifying subsequent cart event. Among the 924,090 units reaching the strict cart stage, 782,605 do not complete the strict purchase stage. The first transition remains the largest absolute source of funnel loss. These are counts of observed qualifying paths, not verified abandoned carts or lost sales. For product optimization, this points toward investigating why viewed products do not progress, while also separating repeat visits, cart removals and purchases occurring in other sessions.

[Funnel steps](reports/tables/08_ordered_funnel_steps.csv)

### Timestamp sensitivity and purchase-path classification

![Timestamp sensitivity by analytical grain](assets/figures/08_timestamp_sensitivity.png)

The inclusive-only group measures the units whose full path can qualify only with at least one equal-timestamp transition. It is not a count of all tied timestamp groups or all units containing ties.

| Analytical grain | Strict full | Inclusive-only full | All three stages present, no inclusive path |
|:--|--:|--:|--:|
| User | 101,672 | 10 | 3,075 |
| Session | 100,909 | 30 | 5,578 |
| Session-product | 141,485 | 210 | 43,487 |

Only 210 of the 185,182 complete presence-based session-product units (0.113%) require an inclusive timestamp tie to qualify. A much larger group of 43,487 units has no qualifying sequence even when equal timestamps are allowed. Thus the loss between presence and strict conversion is overwhelmingly associated with the ordering of recorded event types, rather than the treatment of equal timestamps. At the cart stage, 180 users, 677 sessions and 1,573 session-product units qualify under the inclusive rule but not the strict rule.

The purchase population can also be divided into four mutually exclusive groups.

![Purchase path ordering](assets/figures/08_purchase_path_ordering.png)

| Purchase-path classification | User | Session | Session-product |
|:--|--:|--:|--:|
| Strict chronological path | 101,672 (92.00%) | 100,909 (64.84%) | 141,485 (11.09%) |
| Inclusive-only path | 10 (0.009%) | 30 (0.019%) | 210 (0.016%) |
| All three stages present, no inclusive path | 3,075 (2.78%) | 5,578 (3.58%) | 43,487 (3.41%) |
| Purchase without all stages present | 5,761 (5.21%) | 49,100 (31.55%) | 1,091,109 (85.49%) |
| **All purchasing units** | **110,518** | **155,617** | **1,276,291** |

Only 11.09% of all purchasing session-product units contain a strict same-product, same-session path. This is not the same measure as the 1.70% overall session-product conversion rate: the former uses purchasing units as its denominator, whereas the latter uses viewed units. Purchases outside the strict funnel remain legitimate recorded purchase events; earlier activity may be in another session or outside the observation window.

[Purchase paths](reports/tables/08_purchase_paths.csv) · [Timestamp sensitivity figure](assets/figures/08_timestamp_sensitivity.png) · [Purchase-path ordering figure](assets/figures/08_purchase_path_ordering.png)

### Monthly ordered conversion performance

![Monthly conversion by ordering rule](assets/figures/08_monthly_ordered_conversion.png)

| Month | Strict user conversion | Strict session conversion | Strict session-product conversion |
|:--|--:|--:|--:|
| October 2019 | 5.96% | 2.40% | 1.71% |
| November 2019 | 8.03% | 2.65% | 1.89% |
| December 2019 | 6.39% | 2.34% | 1.70% |
| January 2020 | 6.39% | 2.28% | 1.67% |
| February 2020 | 6.08% | 2.12% | 1.53% |

November remains the strongest conversion month across all three grains after enforcing strict chronology. Between November and February, strict overall conversion declines by 1.95 percentage points at user grain (24.26% relative), 0.54 points at session grain (20.17%) and 0.36 points at session-product grain (18.90%). This confirms that the broad November-to-February pattern is not simply an artifact of ignoring event order.

Monthly user paths must occur within a UTC calendar month; overall user paths may span months. Complete sessions and session-product units are assigned to the month of their first eligible observed event, including cart removals. Their monthly counts reconcile to the full-period totals, whereas monthly distinct users and qualifying user paths are not additive. The trend does not establish seasonality or a causal explanation for the decline.

[Monthly ordered funnel](reports/tables/08_monthly_ordered_funnel.csv)

### Same-product constraints and cross-session purchase journeys

![Same-product and cross-session journeys](assets/figures/08_product_journeys.png)

A session may contain a view of one product, a cart addition for another and a purchase of a third. The session funnel can qualify without any one product completing the same path. Comparing session rates and session-product rates directly cannot quantify this difference, because the denominators are not interchangeable. Stage 08 separately counts sessions containing at least one qualifying same-product path.

| Ordering rule | Complete sessions | Sessions with a same-product path | Complete sessions without one |
|:--|--:|--:|--:|
| Presence | 106,517 | 84,276 (79.12%) | 22,241 |
| Relaxed | 100,939 | 75,062 (74.36%) | 25,877 |
| Strict | 100,909 | 74,988 (74.31%) | 25,921 |

Of the 100,909 sessions completing a strict sequence, **25,921 (25.69%)** do not contain any product that completes all three stages strictly within that session. The remaining 74,988 sessions contain at least one qualifying same-product path. The result demonstrates why the product constraint matters independently of the chronological constraint.

The cross-session analysis groups session-eligible events by `(user_id, product_id)` across the full observation period. It identifies 10,156,318 user-product units, of which 6,899,143 contain a view and 1,225,886 contain a purchase. It then distinguishes qualifying journeys that can be completed in a single observed session from those requiring activity across more than one session.

| Ordering rule | Complete user-product journeys | Same-session path exists | Cross-session required | Cross-session share of full |
|:--|--:|--:|--:|--:|
| Presence | 454,242 | 183,643 | 270,599 | 59.57% |
| Relaxed | 315,666 | 140,432 | 175,234 | 55.51% |
| Strict | 315,318 | 140,222 | 175,096 | 55.53% |

The strict user-product conversion rate is 4.57% of viewed user-product units, compared with 6.58% under presence and 4.58% under the inclusive rule. Of the 315,318 complete strict user-product journeys, **175,096 (55.53%)** have no qualifying same-session path and therefore require more than one observed session. This is a conservative count: the 140,222 user-product units with a same-session path may also contain other cross-session paths. The unit is a user-product pair, not a buyer, order or cart. Events without valid session identifiers are excluded from this particular comparison.

The findings demonstrate that same-session conversion misses substantial observed longitudinal product activity. They do not prove that earlier cart additions persisted across sessions, nor do they identify the abandoned carts later recovered. That requires matching cart and purchase activity with explicit follow-up windows.

[Same-product sessions](reports/tables/08_same_product_sessions.csv) · [Cross-session journeys](reports/tables/08_cross_session_journeys.csv) · [Product journeys figure](assets/figures/08_product_journeys.png)

### Session duration sensitivity

![Session duration and ordered conversion](assets/figures/08_session_duration_conversion.png)

| Observed duration | Eligible sessions | Viewed sessions | Strict completed sessions | Strict conversion |
|:--|--:|--:|--:|--:|
| 0 seconds | 2,910,244 | 2,820,828 | 0 | 0.00% |
| (0, 60] seconds | 379,276 | 319,799 | 159 | 0.05% |
| (1, 5] minutes | 457,734 | 406,075 | 9,790 | 2.41% |
| (5, 15] minutes | 331,401 | 298,659 | 25,785 | 8.63% |
| (15, 30] minutes | 169,114 | 158,221 | 23,140 | 14.63% |
| Over 30 minutes | 288,503 | 277,419 | 42,035 | 15.15% |

Strict conversion rises sharply with observed duration. Sessions longer than 15 minutes represent only 10.09% of the eligible session population but contain 65,175 strict completions (64.59% of all strict completed sessions). Sessions with zero observed duration cannot contain a strictly increasing three-event sequence; the three full inclusive paths in that group do not establish chronological order.

Longer observed durations give more opportunity to record sequential events, and duration itself is measured after all observed session activity. The association should not be interpreted as proof that extending visits would increase conversion, nor as a pre-purchase prediction feature. Unusually long source sessions and finite observation boundaries remain relevant limitations.

[Session duration](reports/tables/08_session_duration.csv) · [Duration conversion figure](assets/figures/08_session_duration_conversion.png)

### Ordered funnel validation

All **437 validation checks** in the stage 08 report pass with zero reported differences. The independent report reconciliation matches every stage 07 count across all 18 grain-period combinations (three overall and 15 monthly), and checks the 162 funnel-step rows, 72 purchase-path classifications, duration-band sums and same-product/cross-session partitions. Strict counts are nested within inclusive counts, and inclusive counts within presence counts.

| Reconciled measure | Expected | Observed |
|:--|--:|--:|
| User-eligible raw events | 20,692,840 | 20,692,840 |
| User-eligible distinct records | 19,583,742 | 19,583,742 |
| Session-eligible raw events | 20,688,242 | 20,688,242 |
| Session-eligible distinct records | 19,579,657 | 19,579,657 |
| Eligible sessions | 4,536,272 | 4,536,272 |
| Eligible session-product units | 13,844,437 | 13,844,437 |
| Zero-duration sessions | 2,910,244 | 2,910,244 |
| Invalid nesting / input records | 0 | 0 |
| Failed validation checks | 0 | 0 |

These checks support internal consistency of the observed populations and definitions; they do not establish tracking completeness, causal effects or verified orders.

[Validation report](reports/tables/08_validation.csv)

### Ordered conversion findings and next analytical questions

| Finding | Next analytical question |
|:--|:--|
| Strict chronology removes 23.60% of complete presence-based session-product paths | Which products or categories show the greatest gap between presence and ordered conversion? |
| 88.90% of viewed session-product units lack a qualifying later cart event | Which high-reach products have unusually weak ordered view-to-cart conversion? |
| 25.69% of strict complete sessions lack a strict same-product path | How do mixed-product journeys affect product performance metrics? |
| 55.53% of strict full user-product units require multiple observed sessions | What share of carted user-product units is purchased later, and within which follow-up windows? |
| November remains the strongest month under strict ordering | Does the subsequent decline reflect product mix or changes in within-product conversion? |

### Cart abandonment and recovery

**How much of the apparent drop-off is still visible a week later?** In 87.05% of carted session-product units, the user did not buy that product after adding it to the cart during the same session. Among those cases with seven full days of follow-up, **12.29%** had a matching purchase within the week. Stopping at the session boundary misses these later purchases.

Stage 09 starts with all **4,838,868 carted session-product units** from the [stage 07 baseline](#cart-without-purchase-baseline). Each user, session and product combination counts once, starting at its first cart addition. Repeated additions of the same product within that session do not increase the count. Unlike the [ordered funnel](#ordered-funnel-analysis), this analysis requires no preceding product view.

| Outcome | Approximate units | Share of all carted session-product units |
|:--|--:|--:|
| Same product purchased after the first cart addition in the same session | 626,400 | 12.95% |
| No same-session completion, followed by a matching purchase after the session | 640,000 | 13.23% |
| No qualifying purchase observed before coverage ended | 3.57 million | 73.83% |

![Observed outcomes for all carted session-product units](assets/figures/09_cart_recovery_outcomes.png)

The number of later matches slightly exceeds the number of same-session completions. A shopper who adds the same product in two sessions and buys it in a third illustrates why the distinction matters. That one purchase can match both earlier additions. The chart counts session-product units, so the 640,000 matches cannot be interpreted as distinct orders or additional sales. Counts and percentages are rounded independently.

For each incomplete unit, I looked for the first purchase by the **same user of the same product** strictly after the last eligible event in the entire session, including activity on other products. Follow-up ends at the last recorded event before a missing UTC day or the end of the dataset. A purchase beyond a gap is recorded separately. This rule limits how far a match can extend, although daily activity alone cannot establish that tracking was complete.

[Cart summary](reports/tables/09_cart_summary.csv) · [Recovery summary](reports/tables/09_recovery_summary.csv) · [Calendar coverage](reports/tables/09_calendar_coverage.csv)

#### Does the order of events change the result?

| Unit | Carted units | No purchase anywhere in the unit | No purchase strictly after the first cart addition |
|:--|--:|--:|--:|
| Session, any product | 985,813 | 87.19% | 87.27% |
| Session-product, same product | 4,838,868 | 87.03% | 87.05% |

![Cart non-completion by purchase presence and chronological order](assets/figures/09_cart_abandonment.png)

A purchase recorded before or at the first cart addition can satisfy the presence rule. Requiring a later timestamp raises non-completion by just **0.02 percentage points** for the same product. The much larger difference in stage 08 concerned the full view → cart → purchase sequence. Once the analysis starts at the cart, the two definitions give nearly identical results.

![Monthly non-completion by first eligible event month](assets/figures/09_monthly_cart_abandonment.png)

The two lines nearly overlap in every month. At session level, non-completion fell from roughly 89% in October to 86% in December before rising again. At product level it stayed close to 86–87% through January and reached about 88% in February. These months refer to the first eligible event in each unit, consistent with stage 08.

#### How much follow-up is enough?

A cart recorded near the end of February has little time to produce a later match. For each window, I included only cases with coverage through the full period after the session ended. This rule also excludes an early match if the full window was unavailable. The second column includes products purchased only before or at the first cart addition. The third excludes those cases.

| Time after session end | No strictly later purchase in the session | No purchase at all in the session |
|:--|--:|--:|
| 1 hour | 3.31% | 3.30% |
| 24 hours | 7.99% | 7.99% |
| 7 days | 12.29% | 12.29% |
| 30 days | 15.38% | 15.38% |

![Recovery by window, cumulative recovery in a fixed cohort and incomplete follow-up](assets/figures/09_recovery_windows.png)

The **13.23%** in the outcomes chart uses all carted session-product units and whatever follow-up was available. The **15.38%** above uses only incomplete units with 30 full days of coverage. Roughly 23% of candidates lack that much follow-up, compared with about 5% at seven days. The two percentages answer different questions.

To compare time windows directly, the middle panel follows the same group for 30 days. About **12.7%** had a match by day seven, rising to **15.38%** by day 30. That puts roughly **four in five** of the 30-day matches within the first week. I would use seven days for routine comparisons and keep 30 days as a follow-up measure for older cohorts.

[Recovery windows](reports/tables/09_recovery_windows.csv) · [Metric definitions](reports/tables/09_metric_definitions.csv)

#### Which month had the highest recovery rate?

![Post-session recovery by month of first cart addition and observation window](assets/figures/09_monthly_cart_recovery.png)

November led at every available horizon. Its seven-day rate was approximately **13.8%**, compared with **11.2%** in October and February. The seven-day rate rose from about 12.1% in December to 12.5% in January. November also had the highest strict same-product funnel conversion in stage 08. Both measures peaked in November, even though they start with different groups of shoppers.

Recovery cohorts use the month of the **first cart addition** for that product in the session. A session that starts on October 31 and first adds the product on November 1 enters the October session baseline and the November recovery cohort. February has no complete 30-day window because the data end that month. Its missing point means **unavailable**, and treating it as zero would create a false decline.

[Monthly cart baseline](reports/tables/09_monthly_cart.csv) · [Monthly recovery windows](reports/tables/09_recovery_windows.csv)

#### When did observed purchases occur?

![Time from first cart addition to same-session purchase and from session end to a later match](assets/figures/09_purchase_timing.png)

Of the products purchased after a cart addition in the same session, **85.94%** were purchased within an hour of that addition and **98.20%** within a day. Later matches followed a different pattern. Measured from the end of the original session, **21.75%** occurred within an hour, another **30.63%** in the rest of the first day and **27.27%** between one and seven days.

The first day therefore accounts for **52.38% of observed post-session matches**. The 24-hour recovery rate of **7.99%** uses a much wider denominator that includes eligible cases with no subsequent purchase. The timing chart only describes cases where a purchase was observed.

[Purchase timing](reports/tables/09_purchase_timing.csv)

#### What does removing a product tell us?

| Same-product removal after the first addition | Same-session completion | Seven-day recovery among incomplete units with full follow-up |
|:--|--:|--:|
| Removal observed before completion | 5.13% | 3.75% |
| No such removal observed | 15.05% | 14.82% |
| Difference in percentage points | 9.92 | 11.07 |

![Same-session completion and seven-day recovery by product removal history](assets/figures/09_removal_behavior.png)

Stage 06 found that **62.42% of purchase sessions** contained a removal. A shopper can remove one product and buy another. Following the removed product itself reveals a different pattern. The seven-day recovery rate for removed products was **11.07 percentage points lower** than the rate for products without a recorded removal.

A removal counts only if it follows the first addition and precedes the first qualifying same-session purchase, or if it follows the addition and no such purchase occurs. The groups reflect actions taken during the session. A change of mind could explain both the removal and the lower purchase rate, so these results cannot establish that removing a product caused a lost sale.

[Removal behavior](reports/tables/09_removal_behavior.csv) · [Matching logic](sql/09_cart_recovery.sql)

#### How I would test a cart reminder

I would first test reminders for products that shoppers left in the cart without an observed removal. After a 24-hour wait, I would select one eligible product per user, exclude products already purchased, and randomly assign users to a reminder or a holdout group. I would compare the share of users who buy the selected product within seven days of assignment, with a 30-day check for purchases that may simply have shifted earlier. The holdout would show how often shoppers buy without the new reminder. The historical data contain no reminder assignments, so these recovery rates alone cannot measure its impact.

### Product performance and conversion

Product **5809910** led the catalog in views, purchase events and completed funnels. Yet only **1.38%** of sessions that viewed it completed the full sequence, below the [pooled rate of 1.70%](#presence-versus-ordered-conversion). Product **5808664** ranked first when I measured how many more paths might finish if each product matched its peers. These rankings point to two different decisions. One tells us where to monitor a large share of activity. The other helps decide where to investigate a conversion gap.

#### How concentrated are purchases?

![Cumulative purchase events by share of the observed product catalog](assets/figures/10_product_pareto.png)

Just **9,149 products (16.8% of the observed catalog)** accounted for 80% of purchase events. The top fifth accounted for **83.5%**. I ranked every product with eligible session activity, including those with no purchases, and counted through the product that crossed the 80% threshold.

This gives the team a manageable list for monitoring sudden drops in purchase activity. A decision about which products to stock would also require availability, margins and substitution data. The curve measures event volume, and a product’s share of revenue could look quite different.

#### Do the most viewed products also lead in purchases?

![Products ranked by view events and distinct viewers](assets/figures/10_top_viewed_products.png)

![Products ranked by purchase events and distinct buyers](assets/figures/10_top_purchased_products.png)

Only **five products** appear in both top-ten lists for view events and purchase events. Product 5809910 recorded **93,524 views from 53,389 viewers** and **7,549 purchase events from 7,049 buyers**. It attracted just over three times as many views as the runner-up, 5809912. Meanwhile, 5854897 ranked second for purchases with 4,631 events and 4,285 buyers despite falling outside the ten most viewed products.

Dividing buyers by viewers would mix people who may have followed different paths. To measure conversion, I followed the same user and product within one session and required a view, a later cart addition and a still later purchase.

#### Where do high-volume products lose shoppers?

![Highest strict conversion rates and largest counts of completed paths](assets/figures/10_product_conversion.png)

![Viewed sessions lost before cart and ordered carts lost before purchase](assets/figures/10_product_dropoff.png)

Product **5686099** had the highest conversion rate at **13.64%** among products with at least 100 viewed sessions. None of the ten rate leaders appeared in the top ten by completed paths. To see how traffic changes the picture, I reconstructed the funnel for the four products that appear in both drop-off panels and the completed-path ranking.

| Product ID | Viewed sessions | Reached cart after view | Completed paths | View to cart | Cart to purchase | Overall |
|:--|--:|--:|--:|--:|--:|--:|
| 5809910 | 76,469 | 7,592 | 1,058 | 9.93% | 13.94% | 1.38% |
| 5809912 | 24,332 | 3,004 | 395 | 12.35% | 13.15% | 1.62% |
| 5751383 | 20,222 | 2,052 | 358 | 10.15% | 17.45% | 1.77% |
| 5751422 | 18,444 | 1,453 | 293 | 7.88% | 20.17% | 1.59% |
| **All products pooled** | **8,324,479** | **924,090** | **141,485** | **11.10%** | **15.31%** | **1.70%** |

For 5809910, the **68,877** viewed sessions without a subsequent cart, **6,534** ordered carts without a subsequent purchase and **1,058** completions sum to **76,469** viewed sessions. The 93,524 raw views include repeat views. Using them as the denominator would understate conversion.

Products 5809912 and 5751422 finished just 0.03 percentage points apart, but their bottlenecks differed. For 5809912, a relatively high share of viewers added the product to their cart, then only 13.15% of those paths finished. I would inspect removals and later purchases first. For 5751422, one in five ordered carts finished, but only 7.88% of viewed sessions reached the cart. I would start with product-page information and availability at the time of the view.

#### Which products warrant a closer look?

![Product traffic versus conversion gap and the ten largest estimated opportunities](assets/figures/10_product_opportunity_matrix.png)

The matrix covers **15,683 products** with at least 100 viewed sessions and a qualifying comparison group. The traffic cutoff is the 75th percentile among products meeting the view threshold. The vertical axis shows each product’s conversion rate minus its peer rate in percentage points.

| Segment | Products | Traffic | Conversion relative to peers |
|:--|--:|:--|:--|
| Star Products | 1,844 | High | At or above |
| High-Traffic Underperformers | 2,083 | High | Below |
| Hidden Gems | 4,675 | Lower | At or above |
| Low Performers | 7,081 | Lower | Below |

Of the 3,927 high-traffic products in the matrix, **53.0%** converted below their peers. I excluded the product itself from its benchmark and pooled the completed paths and viewed sessions of the remaining products. The first choice was the same category and price band. If fewer than five other eligible products or 500 viewed sessions remained, I tried category alone, then price band alone. Products without a qualifying group stayed unranked.

The opportunity estimate holds viewed sessions constant and multiplies them by the positive difference between peer and product conversion, expressed as a fraction.

| Product ID | Additional completed paths if the product matched its peers | Viewed sessions without a later cart |
|:--|--:|--:|
| 5808664 | 196.1 | 15,370 |
| 5828610 | 169.0 | Outside the displayed top ten |
| 5649236 | 108.5 | 16,313 |
| 5769877 | 101.6 | Outside the displayed top ten |
| 5793703 | 96.8 | Outside the displayed top ten |

The ten displayed estimates sum to about **1,071 additional completed paths** under this scenario. I would start with **5808664** and **5649236** because both also appear among the largest pre-cart losses. Before testing a page change, I would verify the peer group, compare each transition against similar products and check whether the gap persists across months. The estimate assumes unchanged traffic and gives no guarantee of incremental orders or revenue.

#### What happens after the session ends?

![Seven-day purchase matches and recovery rates for incomplete product carts](assets/figures/10_product_recovery.png)

Product 5809910 had the most seven-day matches (**3,316**), followed by 5854897 (**2,181**). Product **5786840** led by rate at **33.71%**, compared with **12.29%** across all eligible candidates in [stage 09](#how-much-follow-up-is-enough). Ranking by rate required at least 100 incomplete units with seven full days of coverage.

The 3,316 matches cannot be divided by the 6,534 ordered cart losses above. Recovery includes carts without a prior view and requires a full week of follow-up. A later purchase can also match more than one earlier cart. For products with frequent later purchases, a reminder experiment should include a holdout group to measure how many shoppers would have returned anyway.

#### How does conversion vary by price?

![Conversion by median eligible view price and pooled price band](assets/figures/10_price_vs_conversion.png)

Across positive median view prices, conversion fell from **1.93%** in the lowest band (above 0 through 5) to **1.67%**, **1.60%**, **1.12%** and finally **0.66%** above 50. The lowest positive band converted about **2.9 times** as often as the highest. Products with a median of zero converted at **0.42%** and were kept separate because the meaning of a recorded zero is uncertain.

Each band pools viewed sessions across products. The 100-session filter applies to the scatter plot only. To investigate pricing, I would compare the same products across periods with different observed prices and check changes in availability and traffic. Comparing different products across bands cannot establish the effect of a discount.

#### Why did November convert better than October?

![Monthly conversion from view to cart and from view through cart to purchase](assets/figures/10_monthly_product_performance.png)

| First eligible event month | View to cart | Cart to purchase, approximate | View through cart to purchase |
|:--|--:|--:|--:|
| October 2019 | 13.57% | 12.6% | 1.71% |
| November 2019 | 11.19% | 16.9% | 1.89% |
| December 2019 | 10.09% | 16.8% | 1.70% |
| January 2020 | 10.47% | 16.0% | 1.67% |
| February 2020 | 10.20% | 15.0% | 1.53% |

October led in cart additions per viewed session. November led in completed paths per viewed session because a larger share of its ordered carts finished. The middle column divides the two rounded rates in the chart, so it is approximate. By February, both transitions had weakened relative to November. Overall conversion fell **0.36 percentage points**, about **19%** relative to November.

All five months use the first eligible event of each user-session-product combination. [Stage 11](#category-and-brand-performance) separates changes in product traffic from changes in conversion.

### Category and brand performance

#### What explains the November to February decline?

Strict same-product conversion fell from **1.885% in November 2019 to 1.529% in February 2020**, a relative decline of about **18.9%**. The largest contribution came from lower conversion among products viewed in both months. Changes in which products attracted views offset a small part of that decline.

![Four contributions to the conversion change and the largest category contributions](assets/figures/11_product_mix_decomposition.png)

| Component | Contribution in percentage points |
|:--|--:|
| Conversion changes within products viewed in both months | −0.3826 |
| Changes in the view shares of those products | −0.0490 |
| Products viewed only in February | +0.0900 |
| Products viewed only in November | −0.0148 |
| **Overall change** | **−0.3563** |

For shared products, I weighted each conversion change by the product's average share of views across the two months. I also weighted each change in view share by the product's average conversion rate. Products viewed in only one month contribute their observed share of completed paths per total viewed unit, with November contributions subtracted. These observations cannot establish when products launched or left the catalog.

The last three components together added roughly **0.026 percentage points**. The rounded components differ from the displayed total by 0.0001 percentage points. The comparison identifies where conversion weakened. Differences in inventory, promotions and visitor intent remain possible explanations to test.

Two categories, `1487580007675986893` and `1487580005595612013`, contributed **−0.0525** and **−0.0329** percentage points respectively. Together they accounted for about **24% of the net decline**. Each category contribution includes all four components. Products with conflicting category labels contributed another −0.0223 points, which makes the mapping worth reviewing before assigning responsibility.

#### Where should the team investigate first?

![Category traffic versus price-adjusted peer conversion and the largest gaps in completed paths](assets/figures/11_category_opportunity_matrix.png)

Of **337** categories with sufficient comparable views, 85 were in the high-traffic group. **38 of those 85 (44.7%)** converted below their benchmark.

| Traffic | At or above peer conversion | Below peer conversion |
|:--|--:|--:|
| High | 47 stars | 38 high-traffic underperformers |
| Lower | 126 hidden gems | 126 low performers |

For each price band, the benchmark pools views and completions across at least three other known categories with at least 500 combined views. Each category retains its own price mix. The matrix requires 1,000 views in supported bands and splits traffic at the 75th percentile. Check the share of views covered by the benchmark before acting on a ranking.

| Category ID | Additional completed paths if peer rates were reached at current traffic |
|:--|--:|
| `1487580007675986893` | 2,433.9 |
| `1487580013841613016` | 1,572.4 |
| `1487580005595612013` | 1,406.3 |

The first and third categories also had the two largest negative contributions to the monthly change. That overlap makes them good starting points for investigation. The scenario covers the full period and assumes fixed traffic. Its **5,412.6** paths across the top three represent a benchmark gap. Actual incremental orders would require a controlled test.

#### Which funnel step weakened?

![Monthly cart and purchase conversion for the five most viewed categories](assets/figures/11_monthly_category.png)

For category `1487580007675986893`, about 10% of viewed units reached the cart in both December and February. Over the same interval, full conversion fell from roughly 1.47% to 1.00%. That implies a decline from about 15% to 10% in the share of ordered carts that converted. I would first check product availability and the costs shown after cart addition for the same products across these months.

Category `1487580005595612013` showed a similar pattern between January and February. View-to-cart stayed close to 12% while conversion fell from about 1.62% to 1.09%. In contrast, `1487580006300255120` stayed below 5% view-to-cart throughout the five months. Product page relevance and traffic sources deserve attention there.

![Monthly view-to-cart and full conversion for the five most viewed brands](assets/figures/11_monthly_brand.png)

Among the five most viewed known brands, **masura** weakened at both steps in February. Its view-to-cart rate fell from about 11.6% in January to 9.2%, and full conversion fell from about 1.57% to 0.88%. **estel** remained close to 1.9% full conversion in both months. These monthly readings are approximate. Product mix can change within each brand.

#### How concentrated are purchases across categories and brands?

![Cumulative shares of purchase events among known categories and brands](assets/figures/11_pareto.png)

**83 of 498 known categories (16.7%)** reached 80% of category-attributed purchase events. Only **28 of 273 known brands (10.3%)** reached the same threshold among brand-attributed events. Each ranking includes known groups with zero purchases. The two curves use separate denominators because the available labels differ.

![Category purchase event volume and strict same-product conversion](assets/figures/11_category_performance.png)

Category `1487580007675986893` led volume with **80,137 purchase events** and also had the largest peer gap. Category `1487580006509970331` led conversion at **5.60%**. The rate rankings require at least 1,000 viewed session-product units. A completed path requires a view, a later cart and a later purchase of the same product in the same session.

![Brand purchase event volume and strict same-product conversion](assets/figures/11_brand_performance.png)

**runail** recorded 111,443 purchase events, followed by **irisk** with 73,851. **elskin** led conversion at 5.48%, followed by **shary** at 4.41%. The volume ranking helps prioritize monitoring. Before expanding exposure for a high-converting brand, compare its products with similarly priced alternatives in the same category.

![Conversion by brand label coverage and brand shares of all purchase events](assets/figures/11_brand_coverage.png)

Including unresolved brands in the denominator, runail and irisk together accounted for **14.40% of all purchase events** in this dataset. Events may repeat within an order. These figures describe activity on the observed platform.

Conversion was **1.70% overall**, **1.74%** for products without a brand, **1.67%** for products with one identifiable brand and **1.21%** for conflicting labels. Restricting the known group to products labeled on every eligible event reduced the rate to **1.44%**. That restriction changes the sample by excluding products with partially missing labels. Keep the overall rate visible alongside brand rankings.

#### How often do incomplete carts convert later?

![Category cart non-completion and seven-day recovery](assets/figures/11_category_cart.png)

Category `1487580006509970331` led both strict conversion and seven-day recovery (**21.99%**). The rates answer different questions. Conversion starts with viewed units. Recovery starts with incomplete carts that have a full week of follow-up. Adding these rates would mix denominators.

![Brand cart non-completion and seven-day recovery](assets/figures/11_brand_cart.png)

**elizavecca** and **vichy** had the highest shares of carts without a later same-session purchase, at 95.29% and 95.26%. **severina** and **smart** led seven-day recovery at 19.00% and 18.90%. Each ranking requires at least 100 eligible cases. One later purchase can match multiple earlier carts. A reminder experiment should use a holdout group to measure purchases above the return rate that would occur without a reminder.

### Price sensitivity and conversion

**Shoppers completed fewer purchases at the higher of two prices for the same product in the same month.** Across 2,768 qualifying product-month pairs, the weighted conversion gap was **−0.5319 percentage points (pp)**. Yet products with a measurable price increase contributed only **−0.0167 pp** to the overall November–February decline of **−0.3563 pp**. The first comparison measures a difference within selected pairs. The second weights each product by its share of total traffic.

#### How does conversion differ at two prices for the same product?

For each product and month, I compared the two most frequent prices with at least 30 viewed session-product units each. The higher price had to be at least 5% above the lower one. Each pair received a weight equal to its smaller view count. This limits the influence of a price observed only occasionally.

![Higher price minus lower price for the same product and month, by size of price gap](assets/figures/12_matched_summary.png)

| Price gap | Difference in view-to-cart rate | Difference in full conversion |
|:--|--:|--:|
| 5% to less than 10% | −0.5635 pp | −0.3585 pp |
| 10% to less than 20% | −1.2017 pp | −0.5805 pp |
| 20% or more | −3.3305 pp | −0.7981 pp |

Both gaps widened across the three groups. At a price difference of 20% or more, the higher price coincided with roughly **33 fewer cart additions and 8 fewer completed paths per 1,000 viewed units**. The product sets can differ across rows. The comparison also leaves room for differences in promotion timing, inventory and shopper intent within a month.

#### Does the result depend on the traffic threshold?

![Number of qualifying product-month pairs and conversion difference at four minimum view counts](assets/figures/12_support_sensitivity.png)

| Minimum views per price | Matched product-month pairs | Higher minus lower conversion |
|--:|--:|--:|
| 10 | 9,437 | −0.5117 pp |
| **30** | **2,768** | **−0.5319 pp** |
| 50 | 1,439 | −0.5202 pp |
| 100 | 508 | −0.5415 pp |

The weighted gap varied by only **0.0298 pp** across the four thresholds, even as the sample narrowed from 9,437 pairs to 508. The direction held among higher-traffic products. These overlapping samples provide a sensitivity check. They do not establish statistical significance or a causal price response.

#### What changed between consecutive months?

![Changes in cart and purchase rates for products with falling, rising or stable monthly median prices](assets/figures/12_change_summary.png)

| Monthly median price movement | Change in view-to-cart rate | Change in full conversion |
|:--|--:|--:|
| Decrease of at least 5% | +0.8416 pp | +0.1302 pp |
| Change of less than 5% in either direction | −0.4730 pp | −0.0898 pp |
| Increase of at least 5% | −1.9758 pp | −0.6183 pp |

This comparison requires 100 valid positive first-view prices in each of two consecutive months. I weighted each product transition by the smaller monthly view count. Conversion fell **0.5285 pp more** in the price-increase group than in the stable group. Conversion also fell when the median price barely moved, so the next question is how much each group contributed to the overall decline.

#### How much of the November to February decline came from products with rising prices?

![November 2019 to February 2020 within-product and overall contributions by price movement](assets/figures/12_nov_feb_bridge.png)

| Product group | Within-product contribution | Total contribution |
|:--|--:|--:|
| Stable median price | −0.1989 pp | −0.2007 pp |
| Insufficient priced views | −0.1692 pp | −0.2177 pp |
| Higher median price | −0.0159 pp | −0.0167 pp |
| Lower median price | +0.0014 pp | +0.0036 pp |
| Viewed only in November | — | −0.0148 pp |
| Viewed only in February | — | +0.0900 pp |
| **Total** | **−0.3826 pp** | **−0.3563 pp** |

Both columns reconcile to the [Stage 11 decomposition](#what-explains-the-november-to-february-decline) at the displayed precision. The total includes shifts in traffic and products observed in just one month. The higher-price group's contribution was about **4.7% of the net decline**. This ratio describes the group's contribution and cannot identify the share caused by price increases.

The biggest unresolved question concerns products with fewer than 100 valid priced views in at least one of the two months. Their contribution was −0.2177 pp, and the available comparison cannot classify their price movement reliably. The stable group also warrants attention. Its −0.1989 pp within-product contribution accounts for roughly **52%** of the overall within-product decline.

#### Where do the price bands diverge?

![Share of viewed products by first-view price quality and conversion in each group](assets/figures/12_price_quality.png)

A positive price was available for **99.67%** of viewed session-product units. Zero prices represented 0.33% and converted at 0.39%, compared with 1.70% for valid positive prices. Invalid prices rounded to 0.00% of views. High price coverage across the catalog can coexist with too few observations for individual products in a particular month.

![View-to-cart and full conversion by the price at the first product view](assets/figures/12_price_bands.png)

| First-view price in source units | View to cart | View through cart to purchase | Cart to purchase, approximate |
|:--|--:|--:|--:|
| (0, 5] | 12.98% | 1.94% | 14.9% |
| (5, 10] | 11.18% | 1.67% | 14.9% |
| (10, 20] | 9.17% | 1.60% | 17.4% |
| (20, 50] | 6.59% | 1.11% | 16.8% |
| Above 50 | 3.92% | 0.65% | 16.6% |

The largest difference appears before the cart. The lowest and highest bands differed by **9.06 pp** in cart additions. Among ordered carts, the highest band actually had a higher completion rate than the lowest. The last column divides the two displayed rates, so it is approximate. Stage 10 gave each product one median price band. Here, the same product can appear in different bands across sessions.

![Monthly first-view price bands and their cart and purchase rates](assets/figures/12_monthly_bands.png)

From November to February, conversion in the lowest band fell from about 2.15% to 1.75%. The band above 50 stayed close to 0.64% at both endpoints. The decline extended to relatively inexpensive products. Monthly rates can also change as different products attract views.

#### How comparable are the products in different price bands?

![Observed conversion gaps and the contribution from differences in product mix](assets/figures/12_band_decomposition.png)

The **1.290 pp** gap between the lowest and highest bands came entirely from differences in the products observed in each band. No product appeared in both extremes. For the two lowest bands, the −0.275 pp gap split into −0.193 pp from product mix and −0.082 pp from conversion differences among shared products.

![Traffic overlap and the within-product contribution for price bands with shared products](assets/figures/12_overlap.png)

Even the best overlap was limited. For (5, 10] versus (10, 20], shared products accounted for **2.88%** of views on the side with less overlap. In that comparison, a +0.020 pp mix contribution partly offset a −0.090 pp within-product contribution. The resulting gap was −0.070 pp. The same-month comparison above is more useful for selecting products to test because it compares observed prices for the same item, including changes within a single band.

#### What would I test next?

I would start with high-traffic products that repeatedly show a cart-rate gap at different prices. Check promotion dates and stock availability first. Then test a limited price change with consistent assignment per shopper, tracking contribution margin per eligible visitor alongside cart and purchase rates. A blanket discount would be hard to justify from these figures alone. In parallel, split the stable-price group by new and returning shoppers to investigate the decline that persisted with little movement in median prices.

### User segmentation and behavioral analysis

**High-intent non-buyers are the first group I would test for first purchases.** Of 14,507 users who added products to a cart on multiple days, most recently within 30 days, **46.72%** returned in February. They added viewed products to a cart almost as often as users with one recent cart day (12.04% vs. 12.36%). The larger gap appeared afterward. Only **0.82%** of their viewed products completed the full path to purchase, compared with **1.40%** for the single-cart-day group.

#### Who came back in February?

I assigned **1,341,499 users** to eight mutually exclusive segments using eligible activity from October 1, 2019 through January 31, 2020 UTC. I froze the profiles on February 1 and measured outcomes through February 29. Return means any eligible activity. Buyer rate counts users who purchased any product. Both rates include inactive users in the denominator and exclude users first seen in February.

| Historical segment | Users | Returned | Mean active days | Mean eligible sessions |
|:--|--:|--:|--:|--:|
| Occasional visitors | 949,234 | 3.76% | 1.11 | 1.37 |
| Older cart activity | 188,708 | 5.31% | 1.80 | 2.98 |
| Single-day buyers | 71,871 | 18.34% | 3.25 | 7.85 |
| Frequent visitors | 53,366 | 19.72% | 4.33 | 6.52 |
| Recent single cart day | 43,032 | 16.85% | 1.53 | 2.65 |
| High-intent non-buyers | 14,507 | 46.72% | 5.91 | 12.83 |
| Repeat buyers | 11,523 | 44.19% | 9.09 | 21.53 |
| High-value buyers | 9,258 | 50.18% | 12.66 | 31.80 |

Occasional visitors made up **70.76%** of profiles. Even at a 3.76% return rate, roughly 35,700 came back, compared with about 6,800 high-intent non-buyers. The larger audience matters for reach. The smaller one offers a more specific behavior to investigate.

![Historical segment sizes and February return rates](assets/figures/13_segments.png)

![Average active dates and eligible sessions before February](assets/figures/13_engagement.png)

Return and purchase rates rose together across historical activity groups. Users with one active day returned at **3.34%** and bought at **0.27%**. Among those with eight or more active days, the corresponding rates were **56.02%** and **15.86%**. Users first observed earlier had more time to accumulate active days.

![February return and purchase rates by prior active days](assets/figures/13_active_days.png)

#### Which prior non-buyers made a first observed purchase?

Among the **1,248,847** historical non-buyers, purchase rates varied with both the time since the last cart addition and the number of distinct cart days. Recency is measured on February 1.

| Last cart addition | One cart day | Multiple cart days |
|:--|--:|--:|
| 1–7 days ago | 4.77% | **13.42%** |
| 8–30 days ago | 1.71% | 5.33% |
| 31+ days ago | 0.40% | 1.60% |

Within the most recent week, the gap was **8.65 percentage points**. The 4,991 users with multiple cart days made up the highest-rate group. Among 1,002,600 users with no previous cart, 0.20% bought in February. A purchase can involve a different product from the earlier cart, so these rates cannot measure cart recovery.

![First observed purchase rates by prior cart recency and frequency](assets/figures/13_intent.png)

#### How do recency, frequency and monetary value relate to repeat buying?

Of **92,652 prior buyers**, 74,551 bought on a single date. Their February buyer rate was **4.78%**. It rose to **15.17%** for two purchase days, **32.20%** for three or four, and **56.79%** for five or more. Frequency counts distinct UTC purchase dates because several events can belong to one order. The segment table assigns high-value buyers first, leaving 71,871 in the single-day segment.

![February buyer rates by number of historical purchase days](assets/figures/13_frequency.png)

High-value buyers accounted for **41.46%** of historical recorded purchase value and **26.64%** of them bought again in February. Middle-value buyers contributed a slightly larger share of value (42.73%) but had a lower February buyer rate (9.15%). High value starts at the 90th percentile among buyers with complete positive amounts, keeping ties together. Repeated events can inflate recorded value, which does not account for returns or costs.

![Recorded purchase value shares and February buyer rates](assets/figures/13_value.png)

Recency helps distinguish buyers even within the same value group. For high-value buyers, the February buyer rate fell from **39.53%** when the last purchase was 1–30 days ago to **21.04%** at 31–60 days and **8.76%** at 61+ days. Among buyers with five or more purchase days, the corresponding endpoints were 63.99% and 11.49%. Only 87 users were in the latter cell, so that estimate deserves caution.

![February buyer rates by purchase recency, frequency and recorded value](assets/figures/13_rfm.png)

#### Where did the February funnel narrow?

Both funnel rates start with viewed user-session-product combinations. Each step must occur later than the previous one for the same product in the same session during February. The final two columns cover **all** carted combinations, including those without a preceding view.

| Segment | View → cart | View → cart → purchase | Incomplete carted units | Incomplete share |
|:--|--:|--:|--:|--:|
| Occasional visitors | 8.48% | 1.27% | 51,650 | 87.81% |
| Older cart activity | 12.12% | 1.48% | 48,463 | 92.19% |
| Single-day buyers | 13.54% | 2.04% | 103,863 | 87.85% |
| Frequent visitors | 4.22% | 0.70% | 11,927 | 88.80% |
| Recent single cart day | 12.36% | 1.40% | 40,735 | 90.35% |
| High-intent non-buyers | 12.04% | 0.82% | 78,768 | 95.08% |
| Repeat buyers | 12.82% | 2.17% | 51,463 | 85.88% |
| High-value buyers | 14.08% | 2.53% | 102,259 | 84.92% |

Frequent visitors had the lowest view-to-cart rate, suggesting a reason to examine product discovery. High-intent non-buyers reached the cart more often. Among their ordered view-to-cart paths, approximately **6.8%** continued to purchase (0.82 ÷ 12.04), compared with **11.3%** for users with one recent cart day.

![Ordered February same-product paths by segment](assets/figures/13_funnel.png)

High-intent non-buyers had the highest incomplete share. Single-day and high-value buyers together accounted for **206,122 of 489,128 incomplete units (42.14%)**. These counts measure products without a later same-session purchase by month end. A user can contribute several units and may still buy later.

![Counts and shares of February carted products without a later same-session purchase](assets/figures/13_cart.png)

#### Which customer segments should we test first?

The matrix compares each segment’s February buyer rate with the pooled rate of all other segments sharing its prior buyer status. The vertical line marks the median segment size in each panel. The gaps describe historical differences and cannot predict incremental purchases.

![Audience size and buyer-rate gaps for prior non-buyers and buyers](assets/figures/13_opportunity.png)

| Matrix priority | Segments | Proposed action |
|:--|:--|:--|
| Test expansion | High-intent non-buyers and recent single-cart-day users | Randomly assign eligible users within each segment to a reminder or a holdout. Exclude removed or already purchased items. Compare first purchases per assigned user and monitor opt-outs. |
| Test expansion | High-value buyers | Test replenishment reminders separately by purchase recency. Measure incremental repeat buyers against a holdout. |
| Investigate | Occasional visitors and single-day buyers | Examine the first return visit and the transition to a second purchase day separately. |
| Maintain | Older cart activity, frequent visitors and repeat buyers | Track baseline buyer rates and investigate the low cart rate among frequent visitors before scaling outreach. |


### New vs returning users

**The decline in conversion from November 2019 to February 2020 reflects weaker rates within user types, not an unfavorable shift toward new users.** Returning users became a larger share of the active population and supplied a disproportionate share of purchase events and recorded purchase value. Nevertheless, both user types purchased less frequently in February than in November.

Stage 14 builds one profile per eligible user and UTC calendar month. New means the user is first observed in that month; returning means the user was already observed in a preceding month and is active again. The classification is fixed throughout each month. October is the initial observation window: all October users are classified as new by construction, and purchases or visits before October are unknown. The following comparisons use the nine real-data figures; values read from axes or bars are approximate, while decomposition annotations are reproduced at their displayed precision. See the [stage 14 guide](docs/14_new_returning_users.md) for formulas.

#### How did the active user mix change?

| Month | New active users (approx.) | Returning active users (approx.) | Returning share (approx.) |
|:--|--:|--:|--:|
| October 2019 | 400,000 | — | — |
| November 2019 | 314,000 | 55,000 | 15% |
| December 2019 | 299,000 | 71,000 | 19% |
| January 2020 | 329,000 | 81,000 | 20% |
| February 2020 | 298,000 | 93,000 | 24% |

The returning share rose by about nine percentage points between November and February. New users still represented about three quarters of February's active audience. The expanding returning share is observed within the available five-month history and must not be interpreted as a directly measured improvement in lifetime loyalty.

![New and returning active user counts and shares](assets/figures/14_population.png)

#### How did engagement differ?

| Engagement per active user (approx.) | New, Nov | Returning, Nov | New, Feb | Returning, Feb |
|:--|--:|--:|--:|--:|
| Active UTC dates | 1.28 | 2.67 | 1.24 | 2.17 |
| Eligible sessions | 2.02 | 5.61 | 1.84 | 4.14 |

In February, returning users averaged roughly 2.2 eligible sessions for every session per new user. Both types showed lower activity per user than in November, especially returning users. New users can enter partway through a month, so exposure time differs between groups. Users with missing session labels remain eligible for user-level measures but those labels do not contribute eligible sessions.

![Average active dates and eligible sessions by user type](assets/figures/14_engagement.png)

#### Who purchased, and who contributed the recorded value?

| Metric (approx.) | New, Nov | Returning, Nov | New, Feb | Returning, Feb |
|:--|--:|--:|--:|--:|
| Active-user buyer rate | 6.3% | 21.4% | 4.2% | 14.1% |
| Purchase-event share | 52% | 48% | 39% | 61% |
| Recorded purchase-value share | 55% | 45% | 42% | 58% |

Returning users were about **3.3 times as likely to record a purchase** as new users in February. Although they accounted for only about 24% of active users, they generated roughly 61% of purchase events and 58% of recorded purchase value. The share of activity from returning users grew while their own buyer rate fell. Purchase rate here measures users with at least one purchase of any product divided by all active users in the group; purchase-event share instead uses recorded event multiplicity.

![Active-user buyer rates and purchase-event shares](assets/figures/14_purchases.png)

Value coverage is visually close to 100% in the displayed groups. Recorded purchase value sums eligible prices multiplied by event multiplicity. It is not net revenue, profit, verified order value or customer lifetime value. Repeated events and multiple items in a transaction can affect both event counts and reported value.

![Recorded purchase-value shares and coverage](assets/figures/14_value.png)

#### Does earlier purchase history distinguish later buying?

Returning users are split by whether a purchase was observed before the month begins. New users and returning users without an earlier observed purchase can record their first observed purchase, whereas returning prior buyers can record a repeat purchase. The groups are assigned without using current-month purchase outcomes.

| Active user group | November buyer rate (approx.) | February buyer rate (approx.) |
|:--|--:|--:|
| New | 6.3% | 4.2% |
| Returning / no prior purchase | 15.6% | 7.5% |
| Returning / prior buyer | 46.4% | 34.4% |

In February about 12,600 new users bought, alongside approximately 5,300 returning users without a prior observed purchase and 7,900 returning prior buyers. Prior buyers remained the strongest purchasing group despite a substantial decline from November. Returning non-buyers also bought more often than new users, making first-purchase activation worth testing separately from repeat-purchase campaigns. These rates are conditional on current-month activity, unlike Stage 13's forward outcomes for all historical profiles, including inactive users.

![Monthly buyer rate and active buyers by prior purchase history](assets/figures/14_buyer_history.png)

#### Where did each user type lose conversion?

Both rates below use viewed user-session-product-month units. Events must occur in strict chronological order for the same product and session within the same UTC month.

| Funnel rate (approx.) | New, Nov | Returning, Nov | New, Feb | Returning, Feb |
|:--|--:|--:|--:|--:|
| View to later cart | 10.6% | 11.9% | 9.0% | 11.4% |
| View to later cart to later purchase | 1.88% | 1.86% | 1.44% | 1.63% |

Returning users added a viewed product to the cart more often than new users in every comparable month. The new-user pre-cart gap widened to about 2.4 percentage points by February. Both groups' final strict conversion fell; returning users were slightly below new users in November but ahead by February. The final conversion gap is much smaller than the pre-cart gap, so stronger addition-to-cart behavior is not equivalent to proportionally stronger purchase completion.

![Strict same-product conversion rates by user type](assets/figures/14_funnel.png)

Across all carted session-product-month units (including carts without a prior view), roughly 86–89% had no strictly later same-session purchase in the observed month. In February the incomplete shares were about 88% for new and 89% for returning users. Approximately 860,000 carted units remained incomplete, with returning users accounting for about 490,000 and new users for about 370,000. The high incomplete volume in the returning group is relevant even though its overall active-user buyer rate is much higher. This is observed cart non-completion, not permanent abandonment or a diagnosis of checkout failure; purchases after the month or in a different session may still occur.

![Carted units without a later purchase and their shares](assets/figures/14_cart.png)

#### Who returned in the following calendar month?

| Base month | New next-month return (approx.) | Returning next-month return (approx.) |
|:--|--:|--:|
| October 2019 | 13.7% | — |
| November 2019 | 10.9% | 40.8% |
| December 2019 | 9.2% | 38.3% |
| January 2020 | 10.1% | 38.0% |
| February 2020 | Not observable | Not observable |

Returning users had substantially higher next-month return rates. For the January cohort, their observed February return rate was approximately 3.8 times that of new users. About 64,000 users active in January were active again in February; the roughly 93,000 February returning users also include users last active before January. The denominator for next-month return is every active user in the base month, not only those who return. March is outside the dataset, so February follow-up is unavailable rather than zero. Prior activity selects a group that has already demonstrated return behavior: these gaps are descriptive, not a causal retention lift or proof of permanent churn.

![Next-calendar-month return counts and rates by user type](assets/figures/14_retention.png)

#### Did user mix explain the November to February decline?

A midpoint decomposition separates the change in each overall rate into changes in user-type weights and changes in rates within user types.

| Metric | November 2019 | February 2020 | Observed change | User-type mix | Within user type |
|:--|--:|--:|--:|--:|--:|
| Active-user buyer rate | 8.561% | 6.587% | −1.9739 pp | +1.1211 pp | −3.0950 pp |
| Strict same-product conversion | 1.872% | 1.531% | −0.3406 pp | +0.0071 pp | −0.3477 pp |

Both components add to the observed change at the displayed precision. Active-user weights are used for buyer rates; viewed-unit weights are used for strict conversion. The more favorable mix offset approximately 36% of the within-type buyer-rate decline (1.1211 / 3.0950). Its offset for strict conversion was only about 2% (0.0071 / 0.3477). The observed buyer rate fell approximately 23% relative to November and strict conversion fell approximately 18%.

The main numerical explanation is weaker performance within the two broad user types. The contribution from changing user composition was positive rather than negative. This agrees in direction with earlier product-level findings, but Stage 14 clips session-product paths at calendar-month boundaries, whereas Stages 10–12 assign paths to the month of the first eligible event. Thus Stage 14's strict monthly rate and decomposition should not be equated with those earlier monthly figures. The decomposition is arithmetic, not a causal attribution of marketing, price, product or interface effects.

![November to February decomposition of the buyer rate and same-product conversion](assets/figures/14_decomposition.png)

#### What should the business investigate or test next?

| Priority | Observed evidence | Proposed test or investigation | Success metric |
|:--|:--|:--|:--|
| Improve new-user activation | February new-user view-to-cart was about 9%, buyer rate about 4.2%, and January-to-February return about 10%. | Test product-page clarity and first-purchase assistance with a randomized holdout. | Incremental first observed buyers per eligible assigned user; view-to-cart and next-month return. |
| Recover first purchases from returning non-buyers | February active returning non-buyers purchased at about 7.5%; Stage 13 identified recent multi-day cart activity as a more specific signal. | Test reminders among eligible high-intent non-buyers; exclude already purchased or removed products. | Incremental first observed buyer rate, not clicks alone. |
| Retain prior buyers | February active prior buyers purchased at about 34.4%, down from about 46.4% in November. | Investigate availability, relevant product discovery and replenishment; test repeat-purchase messages against a holdout. | Incremental repeat buyers and recorded purchase value with coverage checks. |
| Improve cart completion for both groups | February incomplete cart rates approached 90% for each type. | Review cart-to-purchase transitions and compare supported recovery windows before testing checkout or recovery changes. | Ordered conversion, cart non-completion and incremental recovered purchases. |

These priorities are hypotheses for testing, not predicted uplifts. Analyze cohort age, changing product and price mix, session eligibility and seasonality before drawing causal conclusions. The real-data figures support the findings above; the underlying Stage 14 CSVs and real-data validation report were not supplied for independent verification. The supplied synthetic tests check the implementation but do not validate the actual dataset.

### Customer retention and cohort analysis

Stage 15 measures retention, first observed buying, repeat purchasing, reactivation and cumulative recorded purchase value across October 2019–February 2020. It uses two distinct cohorts: first observed eligible activity month (acquisition cohort) and first observed purchase month (purchase cohort). Monthly cohort age M0 is the anchor month; M1 is the next calendar month, not a fixed 30-day interval. Fixed-day measures use UTC dates and complete follow-up windows. See the [stage 15 guide](docs/15_customer_retention.md) for definitions and execution.

The nine supplied real-data figures cover **1,639,358 distinct observed users** and **110,518 distinct observed buyers** across the mutually exclusive acquisition and purchase cohorts, respectively. Rates below use the displayed precision; axis-derived amounts are approximate. October is the initial observation month, so users and buyers may have earlier unobserved history. The later cohorts are not necessarily verified first-ever customers either.

#### How quickly do newly observed users return?

| First observed activity month | Original users | M1 activity | M2 activity | M3 activity | M4 activity |
|:--|--:|--:|--:|--:|--:|
| 2019-10 | 399,664 | 13.7% | 9.1% | 7.9% | 6.7% |
| 2019-11 | 313,436 | 11.0% | 7.0% | 5.6% | — |
| 2019-12 | 299,461 | 9.2% | 5.2% | — | — |
| 2020-01 | 328,938 | 10.1% | — | — | — |
| 2020-02 | 297,859 | — | — | — | — |

![Activity cohorts: active users and buyers relative to original cohort size](assets/figures/15_activity_cohorts.png)

Activity retention uses the original cohort size at every observable monthly age. M0 equals 100% by definition. November's 11.0% M1 retention fell to 9.2% for December, then recovered to 10.1% for January. At M2, December also lagged November (5.2% vs 7.0%). October's stronger observed retention requires particular caution because the observation window begins in that month. These results identify a substantial early-engagement gap, not permanent churn.

The right panel measures monthly buyers relative to all original acquisition users, including inactive users. The M0 buyer rate decreased from 6.3% in November to 4.2% in February (−2.1 percentage points based on rounded labels). It is not the buyer rate conditional on remaining active at each later age.

#### How many acquired users make a first observed purchase?

| Acquisition month | M0 | M1 | M2 | M3 | M4 |
|:--|--:|--:|--:|--:|--:|
| 2019-10 | 6.4% | 8.2% | 8.8% | 9.3% | 9.6% |
| 2019-11 | 6.3% | 7.2% | 7.7% | 8.0% | — |
| 2019-12 | 4.8% | 5.5% | 5.8% | — | — |
| 2020-01 | 4.5% | 5.2% | — | — | — |
| 2020-02 | 4.2% | — | — | — | — |

![Cumulative first observed buyers by acquisition cohort](assets/figures/15_first_purchase.png)

The cumulative rate counts each user once when their first observed purchase occurs. At M1, November reached 7.2%, compared with 5.5% for December and 5.2% for January. October reached 9.6% by M4 versus 6.4% in M0, a 3.2-point increase after the anchor month. Later purchases therefore matter, but newer cohorts also lag on a matched-age basis. February has no subsequent calendar-month follow-up. The eventual first-purchase rate is unknown.

#### How often do buyers purchase again?

| First observed purchase month | Original buyers | M1 purchase | M1 cumulative repeat | M2 cumulative repeat | M3 cumulative repeat | M4 cumulative repeat |
|:--|--:|--:|--:|--:|--:|--:|
| 2019-10 | 25,762 | 18.5% | 18.5% | 24.6% | 28.7% | 30.8% |
| 2019-11 | 26,761 | 9.8% | 9.8% | 16.8% | 20.4% | — |
| 2019-12 | 19,702 | 8.5% | 8.5% | 12.9% | — | — |
| 2020-01 | 20,427 | 8.9% | 8.9% | — | — | — |
| 2020-02 | 17,866 | — | — | — | — | — |

![Purchase cohorts: monthly repurchasing and cumulative repeat buying](assets/figures/15_purchase_cohorts.png)

Monthly purchase retention measures users who purchased at the specified age, regardless of earlier inactivity. Cumulative repeat buying measures users with at least one purchase in a later calendar month by the stated age. It excludes purchases in the anchor month (M0 cumulative repeat is zero by definition). It is not the sum of monthly purchase rates: a user can buy in multiple months. At matched M2, December's cumulative repeat rate was 12.9% against November's 16.8% (−3.9 pp). January recovered modestly at M1. October's 30.8% through M4 is informative for the available history, but its longer follow-up and initial-window bias limit comparisons against newer cohorts.

#### What happens in the first 1, 7 and 30 days?

Exact-day retention measures activity on the specified UTC date after the anchor. Within-window retention measures at least one return on a later date through that horizon, excluding the anchor date. For repeat purchases the anchor is the first observed purchase date; a repeat purchase on a later date in the same calendar month qualifies here, unlike monthly repeat buying.

| Acquisition cohort | Exact D1 | Exact D7 | Exact D30 | Within D7 | Within D30 | Eligible D30 users |
|:--|--:|--:|--:|--:|--:|--:|
| 2019-10 | 6.6% | 2.1% | 1.2% | 14.5% | 22.0% | 399,664 |
| 2019-11 | 6.4% | 1.7% | 0.6% | 14.1% | 21.3% | 313,436 |
| 2019-12 | 5.8% | 1.3% | 0.5% | 12.3% | 18.2% | 299,461 |
| 2020-01 | 6.2% | 1.6% | 0.6% | 13.6% | 20.5% | 317,010 |
| 2020-02 | 6.0% | 1.5% | — | 12.8% | — | — |

![Fixed-day activity retention and return within each window](assets/figures/15_daily_activity.png)

| Purchase cohort | Exact D1 | Exact D7 | Exact D30 | Repeat within D7 | Repeat within D30 | Eligible D30 buyers |
|:--|--:|--:|--:|--:|--:|--:|
| 2019-10 | 1.2% | 0.9% | 0.9% | 4.8% | 17.0% | 25,762 |
| 2019-11 | 1.2% | 0.7% | 0.4% | 4.7% | 13.6% | 26,761 |
| 2019-12 | 1.1% | 0.4% | 0.3% | 3.6% | 9.2% | 19,702 |
| 2020-01 | 1.1% | 0.5% | 0.4% | 3.9% | 11.3% | 19,754 |
| 2020-02 | 1.0% | 0.5% | — | 3.8% | — | — |

![Fixed-day repeat purchasing and repeat purchase within each window](assets/figures/15_daily_purchase.png)

D1 exact-day and within-window rates coincide by definition. For December, only 5.8% of newly observed users returned on D1; 12.3% returned within seven days and 18.2% within 30 days. Among December first observed buyers, just 9.2% repurchased within 30 days versus 13.6% in November. January improved to 20.5% activity return and 11.3% repeat purchase within 30 days among eligible users.

Each horizon excludes users without complete follow-up for that horizon, even if they returned early. In February the D1 and D7 activity denominators were 287,293 and 227,886; the corresponding purchase denominators were 17,347 and 13,757. January D30 denominators are also smaller than their original cohorts. February D30 is unavailable, not zero. Calendar-month M1 and fixed-day D30 are different measures.

#### Does a growing returning-user share mean stronger retention?

![Monthly lifecycle and reactivation](assets/figures/15_lifecycle.png)

New users are first observed in the current month; consecutive users were also active in the preceding month; reactivated users had earlier observed activity but were not active in the preceding month. The latter two groups together form returning users. Reactivation first becomes observable in December because October is the initial month.

The returning share among current active users increased from about **14.9% in November to 23.8% in February**. In contrast, the fraction of the previous month's active users who returned rose from 13.7% to about 15.6% over that interval, with fluctuations between months. February had roughly 64,000 consecutive and 29,000 reactivated users (about 31% of returning users were reactivated, based on the plotted counts). The denominators differ: returning share describes current-month composition, while consecutive return rate measures the previous month's active population. As observable history expands, the returning pool can grow even without a comparable improvement in consecutive retention. Reactivation counts alone do not measure campaign impact.

#### Are active buyers more likely to return in the following month?

![Next-month return by current buyer status](assets/figures/15_buyer_status.png)

| Base month | Buyers: next-month activity | Non-buyers: next-month activity |
|:--|--:|--:|
| 2019-10 | ~39.8% | ~11.9% |
| 2019-11 | ~38.7% | ~13.2% |
| 2019-12 | ~36.1% | ~13.1% |
| 2020-01 | ~41.3% | ~13.7% |

In January, the subsequent return rate of active buyers was roughly three times the rate of active non-buyers. Buyer status is assigned from purchase activity within the base month only. The much larger non-buyer population can still produce more returning users in absolute terms and offers scale for first-purchase experiments. Buying is associated with later engagement; this comparison does not establish that buying causes retention. March is outside the dataset, so February is omitted.

#### How much of the original cohort remains observable at each age?

| Age | Original activity users with observable age | Weighted activity retention | Original purchase users with observable age | Weighted monthly purchase retention |
|:--|--:|--:|--:|--:|
| M0 | 1,639,358 | 100% | 110,518 | 100% |
| M1 | 1,341,499 | ~11.18% | 92,652 | ~11.74% |
| M2 | 1,012,561 | ~7.30% | 72,225 | ~10.08% |
| M3 | 713,100 | ~6.89% | 52,523 | ~10.50% |
| M4 | 399,664 | 6.7% | 25,762 | 10.4% |

![Weighted retention and available cohort support by age](assets/figures/15_age_summary.png)

Weighted rates are reconstructed using original cohort sizes and displayed one-decimal cohort rates, so additional digits are approximate. The age-specific pool includes only observable cohorts. At M4 it consists solely of October, whereas at M1 four cohorts contribute. Thus the series is neither a fixed-cohort survival curve nor a measure of continuous activity. The pool of observable original users decreases with age because of the finite data window, not because of churn.

#### How does cumulative recorded purchase value vary by cohort?

![Cumulative recorded value per original member of each acquisition and purchase cohort](assets/figures/15_cohort_value.png)

At matched age M2, the November acquisition cohort generated approximately 3.8 recorded price units per original user, versus 2.5 for December. The corresponding first-purchase cohorts accumulated approximately 55.5 and 46 units per original buyer. October reaches about 7.5 per acquired user and 82 per first-purchase cohort member by M4; initial-window bias and different follow-up constrain comparisons across final endpoints. The matched-age gaps are consistent with weaker observed conversion and repeat buying for some later cohorts, but do not isolate shopping frequency, basket composition or price effects.

Recorded value sums eligible recorded purchase-event prices multiplied by event multiplicity. Cohort denominators remain the original users or buyers, including those who never return. This is not verified revenue, order value, margin, customer lifetime value (CLV), or a prediction of future value. Currency is not inferred, repeated events may inflate value, and no transaction or refund reconciliation is available.

#### What should the business investigate or test next?

| Priority | Observed evidence | Proposed test or investigation | Success metric |
|:--|:--|:--|:--|
| Improve first-week activation | D1 activity 5.8–6.4% and within D7 12.3–14.1% for November–January | Randomize first-visit assistance, relevant product discovery or consented reminders versus a holdout. | Incremental D7 activity and first observed buyers per eligible assigned user. |
| Improve second-purchase conversion | November–January D30 repeat purchasing 9.2–13.6% | Test relevant replenishment or post-purchase recommendations against a holdout. | Incremental 30-day repeat buyers, recorded value with coverage checks, opt-outs. |
| Reactivate high-intent users | February included about 29,000 reactivated users; Stage 13 identified recent multi-day cart activity as a signal. | Test targeted reminders for eligible inactive prior cart users, excluding already purchased or removed products. | Incremental reactivation and first observed purchase rates, not clicks alone. |
| Monitor matched-age cohort quality | November M1 cumulative first purchasing 7.2% vs January 5.2%; December M2 cumulative repeat 12.9% vs November 16.8%. | Review product and price mix and calendar effects; monitor equal-age cohorts and complete follow-up. | M1/M2 first observed buying, repeat purchasing and recorded value with denominator coverage. |

These observations are descriptive; no intervention uplift is estimated. Missing follow-up is not zero, and disappearance from the data is not proof of permanent churn. The nine real-data figures support the findings above. The underlying Stage 15 CSVs and real-data validation report were not provided for independent review; the status reflects completion of the figure-based analysis and documentation, not verification of the full validation run.


### Customer lifetime value analysis

Stage 16 extends the observed cohort-value analysis to buyer-level historical recorded value, frequency, price coverage, value segmentation and concentration. It also introduces a fixed 28-day estimate of future recorded purchase-event value for customers with an observed purchase in the preceding 60 days.

The historical analysis preserves event multiplicity and uses distinct UTC purchase days as the frequency measure. Complete positive-value buyers are segmented using P50 and P90, keeping ties together. Partial, zero and no eligible recorded value are shown separately. The concentration report includes all observed buyers ranked by recorded value.

For the future-value estimate, December 1 and January 1 snapshots provide training observations, February 1 is the chronological holdout, and March 1 is the scoring cutoff. Features use only the preceding 60 days; outcomes use the following 28 days. Training-only thresholds and a supported RFM/RF/recency/global hierarchy define empirical estimates, with a global training mean as the holdout baseline. March outcomes are unavailable. The opportunity analysis compares an illustrative one-percentage-point improvement in buyer rate at fixed conditional observed value, not causal campaign impact.

The event data do not establish order counts, verified revenue, margin, permanent churn or lifetime profit. The model estimates a finite-horizon **recorded-value proxy**, not true lifetime value or AOV. See the [stage 16 guide](docs/16_customer_lifetime_value.md) for formulas, cutoff dates, denominators, evaluation and output filenames.

**Status:** implementation and synthetic tests are available. Real-data results and validation remain pending; the project status remains Step 15 Completed until the new outputs have been reviewed.

## Business questions

### Conversion and customer journeys

- At which stage do the largest numbers of eligible sessions leave the purchase funnel?
- How often do product-view sessions lead to cart additions and purchases in the correct temporal order?
- How different are simple event-presence conversion rates from an ordered funnel?
- How much time passes between a product view, adding it to the cart and completing a purchase?
- How frequently do cart additions lead to removals or end without a recorded purchase?
- How often does the same user purchase the product within an hour, a day, a week or a month after the session ends?
- How does seven-day recovery differ when the shopper explicitly removes the product?

### Product and category performance

- Which products attract substantial traffic but convert poorly?
- Which categories and brands have the strongest same-product conversion rates?
- How much of the November to February change came from shifts in product traffic?
- Where do high-traffic categories fall behind peers after accounting for price mix?
- How does conversion vary when the same product appears at two prices in one month?
- How much of the difference across price bands reflects product mix?
- Which price groups contributed most to the decline in conversion?
- Do the highest-viewed products also generate the most purchase events?
- How do conversion rates and product demand change across the observed months?

### User behavior and retention

- How does browsing behavior differ between first-observed and returning users?
- Which users return after their first observed visit?
- How often do observed buyers make purchases in more than one session?
- How does retention vary between cohorts with adequate follow-up time?
- How do prior cart activity, purchase frequency and recorded value relate to February buying?
- Which behavioral segments warrant further investigation or a controlled experiment?
- How do new and returning users differ in engagement, first observed purchases, repeat buying, cart completion and following-month return?
- Does the aggregate conversion change reflect the user-type mix or changing rates within each user type?
- How do equal-age acquisition and purchase cohorts differ in monthly retention, first observed buying and cumulative repeat buying?
- How many users return or repurchase on exact UTC days and within complete D1, D7 and D30 windows?
- How much current activity comes from consecutive and reactivated users, and how does recorded value accumulate at equal cohort ages?
- How concentrated is observed purchase-event value, and which historical buyer groups contribute most?
- How accurately can recent buyer history estimate recorded purchase-event value in the next 28 days versus a global baseline?

## Definitions and limitations

### Data grain

The source has an event-level grain. A single user can be associated with multiple sessions; a session can contain several events for different products. The prepared event dataset stores one row per identical source-field group per source file, with the original group size recorded in `event_multiplicity`. The stage 04 session dataset stores one row for each valid user-session pair with at least one eligible event.

| Grain | Analytical unit | Main use |
|:--|:--|:--|
| Raw event | One source record (represented by `event_multiplicity`) | Activity counts and event mix |
| Prepared record | Identical nine-field source group within one file | Quality flags and distinct-record sensitivity analysis |
| User | `user_id` | Unique users, returning behavior and retention |
| User-day | `(user_id, UTC date)` | Stage 15 fixed-day activity and repeat-purchase retention |
| User-month | `(user_id, UTC month)` | Stages 14–15 active-user profiles, purchase history, lifecycle and return |
| User-session-product-month | `(user_id, user_session, product_id, UTC month)` | Stage 14 strictly ordered monthly paths and cart outcomes |
| Session | `(user_id, user_session)` with eligible observed activity | Session engagement and purchase presence |
| Session-product | `(user_id, user_session, product_id)` | Product-specific purchase paths |
| User-product | `(user_id, product_id)` using session-eligible events | Longitudinal same-product journeys and cross-session requirement |
| Product | `product_id` | Product performance and demand |
| Cohort | First observed activity or purchase month | Stage 15 acquisition and purchase cohorts, retention and recorded value by age |

Using the correct grain is especially important when comparing a monthly event count with a distinct count or joining product information to session-level summaries. On the prepared data, raw frequencies use `SUM(event_multiplicity)`, whereas distinct prepared-record frequencies use `COUNT(*)`. Session and user denominators use distinct eligible keys, not event weights. On the session dataset, `COUNT(*)` counts sessions and `SUM(raw_events)` counts the eligible weighted raw events represented by those sessions.

### Conversion funnel

```mermaid
flowchart TD
    V["Product view"] -->|"Later cart event"| C["Add to cart"]
    C -->|"Later purchase event"| P["Purchase"]
    V -.->|"No qualifying cart"| D1["View-to-cart drop-off"]
    C -.->|"No qualifying purchase"| D2["Cart-to-purchase drop-off"]
    C -.->|"Separate behavior"| R["Remove from cart"]
```

The diagram represents the intended ordered funnel, not measured results. Cart removals can occur before a subsequent addition or purchase, so they are not necessarily terminal events.

Stage 07 establishes the nested presence-based baseline without requiring the temporal arrows shown above. A qualifying stage requires all previous funnel event types to be present in the same analytical unit; it does not require the events to occur in that order. The separate purchase presence rate includes purchases outside the nested funnel.

An ordered session funnel requires a qualifying cart event after a view and a qualifying purchase after that cart event, all within the same session. A product-level funnel also requires the same product identifier at each stage. Events with equal timestamps need an explicit tie-handling rule because the source does not establish their order. Stage 08 uses `view_time < cart_time < purchase_time` for the strict definition; its inclusive definition allows equal timestamps to assess sensitivity rather than to claim the actual order. The qualifying sequence may use any events satisfying the conditions, not just the first event of each type.

### Metric definitions

The following definitions establish the denominators and scope for the reported and subsequent analyses. All rates require a nonzero denominator and clearly identified observation periods.

| Metric | Definition | Grain |
|:--|:--|:--|
| Active users | Distinct users with eligible observed activity in the period | User |
| Daily active users (DAU) | Distinct users with eligible activity on a UTC calendar day | User / day |
| Monthly active users (MAU) | Distinct users with eligible activity in a UTC calendar month | User / month |
| Average DAU / MAU | Mean daily active users across the calendar month divided by that month's distinct active users | User / month |
| User purchase rate | Distinct users with a purchase event divided by all eligible active users in the same period | User |
| Events per active user | Weighted eligible event count divided by all eligible active users | User |
| Purchase events per buyer | Weighted purchase-event count divided by observed buyers | User |
| Purchase-event value per session | Eligible recorded purchase-event value divided by all eligible sessions | Session |
| User reach | Distinct users with an event type divided by all eligible active users in the observation period | User |
| Session reach | Sessions containing an event type divided by all eligible sessions | Session |
| Event share | Event-type count divided by all event counts in the same time group; separate raw and distinct denominators | Event |
| Events per calendar day | Event count divided by the number of available UTC calendar days; weekday-hour metrics use occurrences of that weekday | Event / time |
| Event intensity within purchase group | Event count divided by all sessions in the purchase-presence group, including those without the specified event | Session |
| Extra-record rate | Raw count minus distinct count, divided by raw count | Event |
| Total sessions | Distinct user-session pairs with at least one eligible observed event | Session |
| Sessions per user | Eligible sessions divided by distinct users with eligible sessions | User / session |
| Observed session duration | Last eligible event timestamp minus first eligible event timestamp | Session |
| Session start month | UTC calendar month of the first observed eligible event | Session |
| Events per session | Sum of eligible session event weights divided by distinct eligible sessions; distinct-record count reported separately for sensitivity | Session |
| Session purchase rate | Sessions with at least one purchase event divided by all eligible sessions | Session |
| Event presence rate | Sessions containing the specified event type divided by all eligible sessions | Session |
| Recorded purchase-event value | Sum of eligible purchase-event prices multiplied by `event_multiplicity`; compare with unweighted record value | Event |
| Presence-based view-to-cart rate | Units with both view and cart divided by units with view | User / session / session-product |
| Presence-based cart-to-purchase rate | Units with view, cart and purchase divided by units with both view and cart | User / session / session-product |
| Presence-based overall funnel conversion | Units with all three funnel event types divided by units with view | User / session / session-product |
| Presence-based stage drop-off | Previous-stage units minus next-stage units, divided by previous-stage units | User / session / session-product |
| Purchase presence rate | Units with any purchase divided by all eligible units at the specified grain | User / session / session-product |
| Purchase outside complete funnel | Purchasing units missing at least one of view or cart, divided by all purchasing units | User / session / session-product |
| Cart without purchase rate | Units with cart and no purchase divided by all units with cart | User / session / session-product |
| Session-product start month | UTC calendar month of the first observed eligible event for the specific user-session-product triple | Session-product |
| Ordered view-to-cart rate | Units with a qualifying ordered view-cart pair divided by viewed units, under the stated rule | User / session / session-product |
| Ordered cart-to-purchase rate | Units with a qualifying complete ordered path divided by units reaching the corresponding ordered cart stage | User / session / session-product |
| Ordered overall funnel conversion | Units completing the ordered path divided by viewed units | User / session / session-product |
| Ordered cart-to-purchase drop-off | Units reaching the ordered cart stage without a qualifying subsequent purchase divided by units reaching that stage | User / session / session-product |
| Tie-sensitive full stage | Inclusive full-stage units minus strict full-stage units | User / session / session-product |
| Same-product share of full sessions | Complete sessions with at least one same-product full path divided by full sessions under the same ordering rule | Session |
| Cross-session-required share | Complete user-product units without any qualifying same-session product path divided by all full user-product units under the same rule | User-product |
| Cart abandonment proxy | Sessions with a cart addition but no observed purchase in that session divided by sessions with a cart addition; no ordering or same-product requirement | Session |
| Strict cart non-completion | Carted units with no purchase strictly after the first addition divided by all carted units at that grain | Session / session-product |
| Post-session match | First purchase by the same user of the same product strictly after the final eligible session event and within continuous observed coverage, for an incomplete unit | Session-product |
| Fixed-window recovery rate | Incomplete units with a match by the specified deadline and full follow-up divided by all incomplete units with full follow-up for that window | Session-product |
| Common 30-day cohort | Incomplete units with at least 30 days of follow-up, using the same denominator at all four horizons | Session-product |
| Recovery cohort month | UTC month of the first cart addition for the product in the session | Session-product |
| Product conversion | Strict same-session, same-product completions divided by viewed sessions for that product | Product |
| Median view price | Median of eligible view prices weighted by event multiplicity, including zero | Product |
| Purchase concentration | Cumulative share of weighted purchase events after sorting by descending count and breaking ties by product ID | Observed product catalog |
| Peer conversion | Other eligible products’ strict completions divided by their pooled viewed session-product units | Product comparison group |
| Conversion gap | Product conversion minus peer conversion in percentage points | Product |
| Potential completions | Viewed sessions multiplied by the positive shortfall from the benchmark, using rates as fractions | Product scenario |
| Time to purchase | Elapsed time between the specified qualifying event and subsequent purchase | Ordered session / product |
| Repeat purchase rate | Users purchasing in at least two distinct sessions divided by observed buyers | User |
| Retention rate | Users from a cohort active in a later period divided by the original eligible cohort size | User cohort |
| Monthly purchase retention | Buyers purchasing at a specified calendar-month age / original purchase cohort | Purchase cohort |
| Cumulative first observed purchase | Users with an observed first purchase by the stated age / original acquisition cohort | Acquisition cohort |
| Cumulative later-month repeat | Users with at least one purchase in a later calendar month by that age / original purchase cohort | Purchase cohort |
| Exact-day / within-window retention | Activity or purchase exactly D days after the anchor date / at least once on days 1 through D, using only users with complete D-day follow-up | Eligible user cohort |
| Consecutive / reactivated users | Current active users also active in the preceding month / earlier observed active users absent in the preceding month | User-month |

Session purchase rate and overall funnel conversion answer different questions. A purchase may be recorded without a preceding view or cart event in the same session and still count toward the former.

### Limits of the analysis

- The observation period is finite. A user's first recorded event is not necessarily their first visit, and a user with no later activity is not necessarily lost.
- Some sessions may begin before or end after the observed data window. Apparent cart abandonment and retention must therefore be interpreted within the available follow-up period.
- Observed duration measures the span of recorded eligible events, not active time or a verified visit length. Source session identifiers can span long periods; zero duration is not a bounce-rate measure. Inactivity-based session definitions warrant sensitivity testing.
- Monthly session statistics use the first observed eligible session event month, while monthly event and user statistics use the event month. Session-product funnel and cart baseline statistics use the first observed month of the triple, which can differ from its containing session month. Stage 09 recovery cohorts use the first cart month instead. Monthly distinct user totals cannot be summed to obtain the overall distinct user count.
- Presence-based funnels establish co-occurrence, not event chronology. User- and session-level stages may concern different products, while session-product stages require the same product. The counts and rates have different populations and must not be interpreted as interchangeable measures of conversion.
- Purchases or cart activity without an observed earlier stage do not necessarily imply incorrect tracking, a skipped step or abandonment. Earlier interactions may fall outside the observation unit or data window.
- The source does not identify a separate checkout step, payment errors, acquisition channels, device types or experimental assignments.
- The dataset does not contain a verified order ID. Multiple purchase events should not be counted as separate orders without supporting evidence.
- Summed purchase-event prices can be reported as recorded purchase-event value, but they are not independently verified revenue, order value, profit or net sales.
- Brand and category-code coverage is incomplete at 57.68% and 1.71% of raw event rows, respectively. Missing labels should not silently exclude otherwise eligible events.
- Session labels are not universally unique to one user. Session-level calculations must use the composite user-session key and account for sessions spanning monthly files.
- Identical records and equal timestamps do not establish true event multiplicity or a unique order of actions. Stage 08 compares strict and inclusive chronology, but strict recorded timestamps still do not identify a verified order or basket.
- Stage 08 ordered paths use the available observation window without a maximum time gap or removal-based termination. Same-product paths can span multiple sessions in the user-product analysis; the cross-session-required measure excludes events with invalid session identifiers and does not enumerate every possible cross-session path.
- A session-product path is a qualifying sequence for a product, not a reconstruction of cart quantity or inventory, and a cross-session path is not a directly matched cart-recovery transaction.
- Stage 09 allows one later purchase to match multiple earlier sessions. A matching purchase may come from a new cart. Missing UTC dates break follow-up, and shorter histories are excluded from windows they cannot cover.
- Stage 15 uses separate first-observed activity and first-observed purchase cohorts. Monthly cohort cells outside the dataset and fixed-day horizons without complete follow-up are unavailable, not zero. Compare equal ages; weighted age summaries change their eligible cohort composition. Exact-day and within-window measures use UTC dates and exclude the anchor date. Monthly repeat buying excludes the anchor month. Recorded cohort value is not verified revenue or CLV. Associations are descriptive. See the [stage 15 guide](docs/15_customer_retention.md).
- Stage 14 classifies new and returning users based on first observed activity in the available history, not verified acquisition dates. Prior buyer status is fixed before the month; user-level purchase rates include all active users, and strict paths are clipped to each calendar month. March follow-up is unavailable. See the [stage 14 guide](docs/14_new_returning_users.md).
- Stage 13 fixes segments before February. User rates include inactive profiles. Same-product paths require valid sessions. See the [segment definitions](docs/13_user_segmentation.md) for assignment order and thresholds.
- Stage 12 assigns the first observed view price to each user-session-product unit. Tied first views with conflicting prices, invalid prices and zero prices are excluded from price comparisons. The November–February decomposition retains all viewed units. All price comparisons are observational.
- Stage 11 uses a single category ID and normalized brand per product across eligible events. A single observed label fills gaps. Missing and conflicting labels remain separate in the totals and are excluded from named rankings. Category and brand rates pool session-product counts before division.
- Stage 10 assigns monthly results to the first eligible event for the product in the session. Stage 09 recovery uses the first cart month. Compare recovery totals over the full period across these stages.
- The Wilson intervals in the opportunity report describe uncertainty around the product rate. Repeat users, peer-rate uncertainty and screening across many products limit statistical interpretation. A price-only comparison may span unrelated categories.
- Temporal activity is measured in UTC, not customer-local time. Differences in peak hours do not establish a sequence of actions by the same individual or a causal marketing opportunity.
- Purchase-presence groups are defined over the complete observed session. Engagement measures computed after the session are descriptive, not features available before a purchase occurs.
- Differences between user segments or products are observational associations. They do not establish that a specific interface change, price or marketing intervention caused conversion.

## Dataset

**eCommerce Events History in Cosmetics Shop**

The original dataset was collected by REES46 and published on Kaggle. The provider describes approximately 20 million anonymized events recorded over five months. The stage 02 run on all five monthly files confirms an exact total of 20,692,840 raw event records, with no parsed timestamps outside their respective file months. Stage 03 prepares those files as `dataset/processed/events.parquet`, preserving source lineage, event weights and quality flags. Stage 04 creates `dataset/processed/sessions.parquet` with 4,536,272 eligible sessions, preserving the raw and distinct event counts needed for later analytics.

[Original dataset on Kaggle](https://www.kaggle.com/datasets/mkechinov/ecommerce-events-history-in-cosmetics-shop) · [REES46 dataset catalog](https://rees46.com/en/datasets) · [Direct download source](https://data.rees46.com/)

### Monthly files

| File | Period | Download |
|:--|:--|:--|
| `2019-Oct.csv.gz` | October 2019 | [Download CSV.GZ](https://data.rees46.com/datasets/cosmetics/2019-Oct.csv.gz) |
| `2019-Nov.csv.gz` | November 2019 | [Download CSV.GZ](https://data.rees46.com/datasets/cosmetics/2019-Nov.csv.gz) |
| `2019-Dec.csv.gz` | December 2019 | [Download CSV.GZ](https://data.rees46.com/datasets/cosmetics/2019-Dec.csv.gz) |
| `2020-Jan.csv.gz` | January 2020 | [Download CSV.GZ](https://data.rees46.com/datasets/cosmetics/2020-Jan.csv.gz) |
| `2020-Feb.csv.gz` | February 2020 | [Download CSV.GZ](https://data.rees46.com/datasets/cosmetics/2020-Feb.csv.gz) |

### Source columns

| Column | Description | Analysis use |
|:--|:--|:--|
| `event_time` | Timestamp of the event (UTC) | Date features, event sequence and elapsed time |
| `event_type` | Recorded interaction type | Funnel stages and event classification |
| `product_id` | Product identifier | Product-level performance |
| `category_id` | Category identifier | Category grouping |
| `category_code` | Readable category label, when provided | Category reporting |
| `brand` | Brand name, when provided | Brand-level comparison |
| `price` | Recorded product price | Price-related analysis and purchase-event value |
| `user_id` | Anonymous user identifier | User segmentation and retention |
| `user_session` | Session identifier | Session grouping and customer journeys |

### Logical relationships

```mermaid
flowchart LR
    U["User"] -->|"user_id"| S["Session"]
    S -->|"user_id + user_session"| E["Event records"]
    P["Product"] -->|"product_id"| E
    C["Category attributes"] -.-> P
    B["Brand attributes"] -.-> P
```

This diagram illustrates logical analytical relationships, not separate source tables or declared foreign keys. All nine fields are recorded together in the monthly event files. Product attributes may change or be incomplete, so their consistency must be checked before deriving a standalone product dimension.

## Script guide

| Script | What to learn | Input | Result to inspect |
|:--|:--|:--|:--|
| [01_data_understanding.py](scripts/01_data_understanding.py) | Read compressed CSV files, inspect structure, preserve identifiers, parse dates, count distinct values and profile missing data | Monthly CSV or CSV.GZ files | Monthly overview, column types, missing values, event summaries and sample rows |
| [01_data_understanding.sql](sql/01_data_understanding.sql) | Query external CSV files with DuckDB, use grouped aggregates, filtered counts, distinct composite keys, safe casts and window functions | Monthly CSV.GZ files | Sample records, schema, per-file summaries, event distribution, missing-value counts and global distinct counts |
| [02_data_quality.sql](sql/02_data_quality.sql) | Profile missing fields, safely parse timestamps and prices, validate identifiers, use grouping sets, identify identical records and inspect session-time groups | Monthly CSV.GZ files, or CSV/CSV.GZ paths supplied by the Python runner | Quality checks, duplicate summaries, session checks and diagnostic examples |
| [02_check_data_quality.py](scripts/02_check_data_quality.py) | Execute numbered DuckDB statements, manage temporary disk storage, reconcile row counts and export CSV reports | Monthly CSV or CSV.GZ files + stage 02 SQL | [Quality summary](reports/tables/02_quality_summary.csv) · [Quality checks](reports/tables/02_quality_checks.csv) · [Session checks](reports/tables/02_session_checks.csv) |
| [02_plot_data_quality.py](scripts/02_plot_data_quality.py) | Visualize missing attributes, essential-field coverage and identical-record rates with Matplotlib | Stage 02 CSV reports | [Missing values](assets/figures/02_missing_values.png) · [Monthly quality](assets/figures/02_monthly_quality.png) |
| [03_prepare_events.sql](sql/03_prepare_events.sql) | Group identical source records, preserve multiplicity, derive calendar fields, use safe casts and define eligibility flags | Monthly CSV.GZ files, or CSV/CSV.GZ paths supplied by the Python runner | Prepared event view and schema |
| [03_prepare_events.py](scripts/03_prepare_events.py) | Build and validate a compressed Parquet dataset; reconcile prepared data with the stage 02 baseline and export diagnostic summaries | Monthly source files + stage 02 reports + stage 03 SQL | `dataset/processed/events.parquet` · [Preparation summary](reports/tables/03_preparation_summary.csv) · [Validation](reports/tables/03_validation.csv) |
| [03_plot_preparation.py](scripts/03_plot_preparation.py) | Compare weighted raw activity with distinct records and identify event-type-specific zero-price patterns | Stage 03 CSV reports | [Prepared population](assets/figures/03_prepared_population.png) · [Zero-price profile](assets/figures/03_zero_price_by_event.png) |
| [04_session_features.sql](sql/04_session_features.sql) | Aggregate event data by composite session key, use filtered aggregates, derive elapsed times and count distinct products | Prepared event Parquet | Session features view and schema |
| [04_build_session_features.py](scripts/04_build_session_features.py) | Partition sessions by hash, generate session features, reconcile eligible events, and summarize engagement and purchase presence | Stage 03 Parquet + stage 03 reports + stage 04 SQL | `dataset/processed/sessions.parquet` · [Session summary](reports/tables/04_session_summary.csv) · [Validation](reports/tables/04_validation.csv) |
| [04_plot_session_features.py](scripts/04_plot_session_features.py) | Visualize monthly session counts, duration percentiles, event-count sensitivity and exact event-presence combinations | Stage 04 CSV reports | [Monthly sessions](assets/figures/04_monthly_sessions.png) · [Engagement](assets/figures/04_session_engagement.png) · [Event presence](assets/figures/04_session_event_presence.png) |
| [05_product_kpis.sql](sql/05_product_kpis.sql) | Calculate user and session KPIs, distinguish event-month and session-month denominators | Prepared event and session Parquet | Daily, monthly and overall KPI queries |
| [05_analyze_product_kpis.py](scripts/05_analyze_product_kpis.py) | Calculate active users, engagement, purchase presence and stickiness; reconcile KPI totals | Stage 03 and 04 Parquet + stage 05 SQL | [KPI summary](reports/tables/05_kpi_summary.csv) · [Validation](reports/tables/05_validation.csv) |
| [05_plot_product_kpis.py](scripts/05_plot_product_kpis.py) | Plot active users, rolling activity, monthly KPIs and session performance | Stage 05 CSV reports | Daily and monthly user and session figures |
| [06_event_behavior.sql](sql/06_event_behavior.sql) | Aggregate weighted and distinct events by time, calculate reach and compare session groups | Prepared event and session Parquet | Event, temporal and session-behavior summaries |
| [06_analyze_event_behavior.py](scripts/06_analyze_event_behavior.py) | Execute DuckDB behavioral queries, normalize by calendar days and reconcile event counts | Stage 03 and 04 Parquet and validation reports + stage 06 SQL | [Event summary](reports/tables/06_event_summary.csv) · [Session behavior](reports/tables/06_session_behavior.csv) · [Validation](reports/tables/06_validation.csv) |
| [06_plot_event_behavior.py](scripts/06_plot_event_behavior.py) | Compare event mix, seven-day trends, hourly heatmaps, reach and identical-record sensitivity | Stage 06 CSV reports | Five behavioral-analysis figures |
| [07_conversion_funnel.sql](sql/07_conversion_funnel.sql) | Aggregate presence flags and event counts by user, session and session-product using conditional aggregation | Prepared event and session Parquet | Multi-grain event-presence summaries |
| [07_analyze_conversion_funnel.py](scripts/07_analyze_conversion_funnel.py) | Hash-partition eligible events, construct nested stages, calculate conversion and drop-off rates, compare monthly results and reconcile exact combinations | Stage 03/04 Parquet and reports, stage 06 reports + stage 07 SQL | [Funnel summary](reports/tables/07_funnel_summary.csv) · [Monthly funnel](reports/tables/07_monthly_funnel.csv) · [Validation](reports/tables/07_validation.csv) |
| [07_plot_conversion_funnel.py](scripts/07_plot_conversion_funnel.py) | Visualize multi-grain funnels, monthly conversion, purchase groups and stage losses | Stage 07 CSV reports | Four conversion-analysis figures |
| [08_ordered_funnel.sql](sql/08_ordered_funnel.sql) | Use per-unit timestamp bounds and all qualifying cart events to find strict and inclusive sequences | Hash-partitioned eligible event histories | Ordered unit flags |
| [08_analyze_ordered_funnel.py](scripts/08_analyze_ordered_funnel.py) | Compare chronology rules, classify purchase paths, measure same-product and cross-session paths and reconcile the stage 07 baseline | Stage 03/04 Parquet and validation reports, stage 07 baseline and validation + stage 08 SQL | [Ordered funnel summary](reports/tables/08_ordered_funnel_summary.csv) · [Cross-session journeys](reports/tables/08_cross_session_journeys.csv) · [Validation](reports/tables/08_validation.csv) |
| [08_plot_ordered_funnel.py](scripts/08_plot_ordered_funnel.py) | Compare ordered conversion, timestamp sensitivity, product journeys and session duration | Stage 08 CSV reports | Six ordered-funnel figures |
| [09_cart_recovery.sql](sql/09_cart_recovery.sql) | Identify cart additions, removals, same-session completions and the first subsequent same-product purchase | Eligible events by user partition and UTC coverage dates | Session, session-product and matched cart tables |
| [09_analyze_cart_recovery.py](scripts/09_analyze_cart_recovery.py) | Reconcile stage 08 totals and calculate outcomes, follow-up, timing and removal measures | Event Parquet, stage 03/04/08 validation, stage 08 summaries and stage 09 SQL | [Cart summary](reports/tables/09_cart_summary.csv) · [Recovery windows](reports/tables/09_recovery_windows.csv) · [Validation](reports/tables/09_validation.csv) |
| [09_plot_cart_recovery.py](scripts/09_plot_cart_recovery.py) | Compare cart outcomes, monthly cohorts, time windows and removal groups | Stage 09 CSV reports | Seven cart analysis figures |
| [10_product_performance.sql](sql/10_product_performance.sql) | Match ordered product paths and combine them with cart outcomes | User partitions and stage 09 matching tables | Product and monthly aggregates |
| [10_analyze_product_performance.py](scripts/10_analyze_product_performance.py) | Reconcile the funnel and cart results, then calculate product rankings, concentration and peer comparisons | Prepared events, stage 03, 08 and 09 reports and stage 09 and 10 SQL | [Product summary](reports/tables/10_product_summary.csv) · [Validation](reports/tables/10_validation.csv) |
| [10_plot_product_performance.py](scripts/10_plot_product_performance.py) | Plot product reach, conversion, recovery, prices and opportunities | Stage 10 CSV reports | Nine PNG figures |
| [11_category_brand.sql](sql/11_category_brand.sql) | Resolve category and brand labels per product | Eligible prepared events | Product mapping |
| [11_analyze_category_brand.py](scripts/11_analyze_category_brand.py) | Compare groups and decompose conversion changes | Prepared events and stage 10 tables | 16 CSV reports |
| [11_plot_category_brand.py](scripts/11_plot_category_brand.py) | Plot group performance and conversion changes | Stage 11 tables | Ten PNG figures |
| [12_price_sensitivity.sql](sql/12_price_sensitivity.sql) | Identify first-view prices and strictly ordered paths | Prepared event partitions | Product-month counts by price |
| [12_analyze_price_sensitivity.py](scripts/12_analyze_price_sensitivity.py) | Match prices and decompose conversion gaps | Prepared events and stage 10 tables | 13 CSV files |
| [12_plot_price_sensitivity.py](scripts/12_plot_price_sensitivity.py) | Plot price comparisons, overlap and monthly changes | Stage 12 tables | Nine PNG figures |
| [13_user_segmentation.sql](sql/13_user_segmentation.sql) | Build user histories and February outcomes | Prepared event partitions | User-level measures |
| [13_analyze_user_segmentation.py](scripts/13_analyze_user_segmentation.py) | Assign segments and compare buyer rates | Prepared events | 13 CSV files |
| [13_plot_user_segmentation.py](scripts/13_plot_user_segmentation.py) | Plot engagement, RFM, funnel and opportunity | Stage 13 tables | Ten PNG figures |
| [14_new_returning_users.sql](sql/14_new_returning_users.sql) | Build monthly user profiles and strict same-product paths | Prepared event partitions | User-month measures |
| [14_analyze_new_returning_users.py](scripts/14_analyze_new_returning_users.py) | Compare user types, purchase history, return and conversion mix | Prepared events | 11 CSV reports |
| [14_plot_new_returning_users.py](scripts/14_plot_new_returning_users.py) | Plot monthly behavior and decomposition | Stage 14 tables | Nine PNG figures |
| [15_customer_retention.sql](sql/15_customer_retention.sql) | Build user histories and cohort retention measures | Prepared event partitions | User-day and user-month measures |
| [15_analyze_customer_retention.py](scripts/15_analyze_customer_retention.py) | Analyze acquisition, purchase and fixed-day cohorts, lifecycle and value | Prepared events | Eight CSV reports |
| [15_plot_customer_retention.py](scripts/15_plot_customer_retention.py) | Plot monthly and fixed-day cohorts, lifecycle and value | Stage 15 tables | Nine PNG figures |
| [16_customer_lifetime_value.sql](sql/16_customer_lifetime_value.sql) | Build purchase-day histories and chronological snapshots | Prepared events | Historical buyer and snapshot aggregates |
| [16_analyze_customer_lifetime_value.py](scripts/16_analyze_customer_lifetime_value.py) | Historical value, frequency, concentration, finite-horizon estimate and opportunity | Prepared events | Thirteen CSV reports |
| [16_plot_customer_lifetime_value.py](scripts/16_plot_customer_lifetime_value.py) | Plot historical value, segmentation, forecast evaluation and scenario | Stage 16 tables | Nine PNG figures |

### Stage 01 — Data understanding output files

The Python script writes six reports into `reports/tables/`. They are generated locally when the original data is available.

| Report | Contents |
|:--|:--|
| `01_monthly_overview.csv` | File-level row and column counts, distinct identifiers, date bounds and initial validity checks |
| `01_column_types.csv` | Observed pandas data types for each loaded column |
| `01_missing_values.csv` | Number and percentage of missing values per column and source file |
| `01_monthly_event_counts.csv` | Event counts and percentages within each source file |
| `01_total_event_counts.csv` | Aggregated event counts and percentages across the inspected files |
| `01_sample_rows.csv` | First five source records from each inspected file, with the source filename |

The SQL file provides an independent way to inspect the data. Its results are displayed by the SQL client; the Python script produces the CSV reports. The SQL script reads the compressed files matching its source pattern, while Python searches for the five expected filenames.

### Stage 02 — Data quality output files

The Python runner executes the SQL assessment and exports six reports. The plotting script reads the report files and produces two PNG figures without needing the original event files.

| Report or figure | Contents |
|:--|:--|
| [02_quality_summary.csv](reports/tables/02_quality_summary.csv) | Per-file and overall raw event counts and distinct rows with flagged core-field issues |
| [02_quality_checks.csv](reports/tables/02_quality_checks.csv) | 19 checks for each file and the combined population, including counts, review types and percentages |
| [02_missing_values.csv](reports/tables/02_missing_values.csv) | Missing-value counts and percentages for all nine fields |
| [02_duplicate_summary.csv](reports/tables/02_duplicate_summary.csv) | Identical-record groups, all group members, excess copies and cross-file group counts |
| [02_session_checks.csv](reports/tables/02_session_checks.csv) | Valid user-session pairs, repeated labels, cross-file sessions and timestamp ties |
| [02_issue_examples.csv](reports/tables/02_issue_examples.csv) | Up to 50 diagnostic examples; the sample is not intended to represent the distribution of all issues |
| [02_missing_values.png](assets/figures/02_missing_values.png) | Overall missing-value profile, with product attributes distinguished visually |
| [02_monthly_quality.png](assets/figures/02_monthly_quality.png) | Monthly core-field review rates and extra identical-record rates |

### Stage 03 — Data preparation output files

The preparation runner creates a Zstandard-compressed Parquet file in `dataset/processed/` and seven small CSV reports in `reports/tables/`. The plot script generates two figures directly from those reports.

| Output | Contents |
|:--|:--|
| `dataset/processed/events.parquet` | Validated prepared dataset, 47 fields and explicit event weights; generated locally and excluded from Git |
| [03_preparation_summary.csv](reports/tables/03_preparation_summary.csv) | Raw and distinct counts, repeated groups, extra copies, analysis eligibility and reconciliation by file and overall |
| [03_quality_profile.csv](reports/tables/03_quality_profile.csv) | Weighted raw and distinct prepared affected counts and percentages for all 19 checks |
| [03_event_type_counts.csv](reports/tables/03_event_type_counts.csv) | Raw and distinct counts, extra copies, session eligibility and price observations by event type and source file |
| [03_session_coverage.csv](reports/tables/03_session_coverage.csv) | Valid user-session pairs, distinct labels, cross-file sessions and labels shared by multiple users |
| [03_schema.csv](reports/tables/03_schema.csv) | Prepared field names, DuckDB types and schema metadata |
| [03_dataset_info.csv](reports/tables/03_dataset_info.csv) | Parquet filename, source coverage, row counts, file size, grain and weight column |
| [03_validation.csv](reports/tables/03_validation.csv) | Expected and observed reconciliation values, differences and PASS/FAIL status |
| [03_prepared_population.png](assets/figures/03_prepared_population.png) | Raw versus distinct prepared population and extra-copy rates by event type |
| [03_zero_price_by_event.png](assets/figures/03_zero_price_by_event.png) | Weighted zero-price rates by event type and source month |

### Stage 04 — Session feature engineering output files

The session runner writes a Zstandard-compressed Parquet dataset, nine CSV reports and, through the plotting script, three PNG figures. Session metrics are based exclusively on eligible events.

| Output | Contents |
|:--|:--|
| `dataset/processed/sessions.parquet` | Validated session-level dataset with 44 fields; generated locally and excluded from Git |
| [04_session_summary.csv](reports/tables/04_session_summary.csv) | Overall session counts, distinct users, duration percentiles, event activity, purchase presence and eligible recorded purchase-event value |
| [04_monthly_sessions.csv](reports/tables/04_monthly_sessions.csv) | Equivalent measures by first observed session month |
| [04_session_duration.csv](reports/tables/04_session_duration.csv) | Session counts and purchase presence by observed duration band |
| [04_session_activity.csv](reports/tables/04_session_activity.csv) | Distribution of raw and distinct event counts per session |
| [04_session_event_presence.csv](reports/tables/04_session_event_presence.csv) | Exact combinations of the four observed event types and their session and event counts |
| [04_session_coverage.csv](reports/tables/04_session_coverage.csv) | Input and eligible populations, excluded events, session-pair coverage, reused labels and cross-file sessions |
| [04_session_schema.csv](reports/tables/04_session_schema.csv) | Names, types and metadata of the 44 session fields |
| [04_dataset_info.csv](reports/tables/04_dataset_info.csv) | Dataset grain, file size, session and event counts and month attribution |
| [04_validation.csv](reports/tables/04_validation.csv) | Expected and observed results, differences, and PASS/FAIL status |
| [04_monthly_sessions.png](assets/figures/04_monthly_sessions.png) | Monthly session counts, median duration and the 90th percentile |
| [04_session_engagement.png](assets/figures/04_session_engagement.png) | Duration distribution and activity-count sensitivity |
| [04_session_event_presence.png](assets/figures/04_session_event_presence.png) | Exact event-presence combinations and their shares |

### Stage 05 — Product KPI output files

The KPI runner is designed to export six CSV reports; the plotting script generates four PNG figures. The dedicated stage 05 exports have not been independently reviewed for this README revision. The following is the output guide, not a claim that the files have been inspected.

| Report or figure | Contents |
|:--|:--|
| [05_kpi_summary.csv](reports/tables/05_kpi_summary.csv) | Overall user and session KPIs |
| [05_daily_user_kpis.csv](reports/tables/05_daily_user_kpis.csv) | Daily active users and purchase activity |
| [05_monthly_user_kpis.csv](reports/tables/05_monthly_user_kpis.csv) | Monthly user activity, engagement and stickiness |
| [05_monthly_session_kpis.csv](reports/tables/05_monthly_session_kpis.csv) | Monthly session engagement, purchase presence and recorded value |
| [05_kpi_definitions.csv](reports/tables/05_kpi_definitions.csv) | KPI definitions and denominators |
| [05_validation.csv](reports/tables/05_validation.csv) | KPI reconciliation and validation |
| [05_daily_active_users.png](assets/figures/05_daily_active_users.png) | Daily active users and seven-day trend |
| [05_monthly_user_activity.png](assets/figures/05_monthly_user_activity.png) | Monthly active users and stickiness |
| [05_monthly_user_kpis.png](assets/figures/05_monthly_user_kpis.png) | Monthly purchase and engagement KPIs |
| [05_monthly_session_kpis.png](assets/figures/05_monthly_session_kpis.png) | Monthly session performance |

### Stage 06 — Event behavior output files

The analysis runner exports eight CSV reports, and the plotting script produces five PNG figures from those reports. The reported five-month execution passes all 142 validation checks.

| Report or figure | Contents |
|:--|:--|
| [06_event_summary.csv](reports/tables/06_event_summary.csv) | Four event-type summaries: raw and distinct volumes, user and session reach and event intensity |
| [06_monthly_events.csv](reports/tables/06_monthly_events.csv) | 20 event-month rows with event composition and calendar-day-normalized counts |
| [06_daily_events.csv](reports/tables/06_daily_events.csv) | 608 event-day rows, covering 152 UTC calendar days |
| [06_hourly_events.csv](reports/tables/06_hourly_events.csv) | 96 event-hour rows with daily-normalized activity |
| [06_weekday_hour.csv](reports/tables/06_weekday_hour.csv) | 672 weekday-hour-event combinations, normalized by weekday occurrence |
| [06_session_behavior.csv](reports/tables/06_session_behavior.csv) | Eight purchase-group/event-type rows with event presence and activity intensity |
| [06_metric_definitions.csv](reports/tables/06_metric_definitions.csv) | Nine metric definitions and scope notes |
| [06_validation.csv](reports/tables/06_validation.csv) | 142 reconciliation checks and their status |
| [06_monthly_event_mix.png](assets/figures/06_monthly_event_mix.png) | Monthly event composition under raw and distinct count conventions |
| [06_daily_event_trends.png](assets/figures/06_daily_event_trends.png) | Daily counts and seven-day moving averages |
| [06_temporal_activity.png](assets/figures/06_temporal_activity.png) | Hourly activity and normalized weekday-hour heatmap |
| [06_behavioral_reach.png](assets/figures/06_behavioral_reach.png) | User and session reach; event presence by purchase group |
| [06_event_count_sensitivity.png](assets/figures/06_event_count_sensitivity.png) | Extra identical-record rates by event type |

### Stage 07 — Conversion funnel output files

The analysis runner generates seven CSV reports and the plotting script generates four PNG figures. The reported five-month execution passes all 179 validation checks.

| Report or figure | Contents |
|:--|:--|
| [07_funnel_summary.csv](reports/tables/07_funnel_summary.csv) | Three overall grain summaries, stage populations, presence, conversion, drop-off and cart-without-purchase metrics |
| [07_monthly_funnel.csv](reports/tables/07_monthly_funnel.csv) | 15 grain-month rows covering five months and three analytical grains |
| [07_funnel_steps.csv](reports/tables/07_funnel_steps.csv) | 54 stage rows, including counts and proportions relative to the preceding stage, eligible population and view population |
| [07_event_combinations.csv](reports/tables/07_event_combinations.csv) | 270 exact presence-combination rows, including zero-count combinations |
| [07_purchase_paths.csv](reports/tables/07_purchase_paths.csv) | 72 mutually exclusive purchase-combination rows across grains and periods |
| [07_metric_definitions.csv](reports/tables/07_metric_definitions.csv) | 11 definitions and scope notes |
| [07_validation.csv](reports/tables/07_validation.csv) | 179 reconciliation and bounds checks |
| [07_funnel_comparison.png](assets/figures/07_funnel_comparison.png) | Overall nested funnel comparison normalized to each view population |
| [07_monthly_conversion.png](assets/figures/07_monthly_conversion.png) | Monthly view-to-cart, cart-to-purchase and overall conversion rates |
| [07_purchase_paths.png](assets/figures/07_purchase_paths.png) | Complete and incomplete event-presence combinations among purchasing units |
| [07_funnel_dropoff.png](assets/figures/07_funnel_dropoff.png) | Conditional drop-off at the two funnel transitions |

### Stage 08 — Ordered funnel output files

The analysis runner generates nine CSV reports; the plotting script generates six PNG figures. The reported five-month execution passes all 437 validation checks.

| Report or figure | Contents |
|:--|:--|
| [08_ordered_funnel_summary.csv](reports/tables/08_ordered_funnel_summary.csv) | Three overall grain summaries with presence, inclusive and strict stages, conversion and drop-off rates |
| [08_monthly_ordered_funnel.csv](reports/tables/08_monthly_ordered_funnel.csv) | 15 grain-month rows across the five observed months |
| [08_ordered_funnel_steps.csv](reports/tables/08_ordered_funnel_steps.csv) | 162 grain-period-rule-stage rows with counts, rates and drop-off |
| [08_purchase_paths.csv](reports/tables/08_purchase_paths.csv) | 72 mutually exclusive purchase-path rows |
| [08_cross_session_journeys.csv](reports/tables/08_cross_session_journeys.csv) | Three user-product journey comparisons, separating same-session paths from cross-session-required units |
| [08_same_product_sessions.csv](reports/tables/08_same_product_sessions.csv) | Three comparisons of full sessions with and without a qualifying same-product path |
| [08_session_duration.csv](reports/tables/08_session_duration.csv) | Six duration bands with ordered stage and conversion metrics |
| [08_metric_definitions.csv](reports/tables/08_metric_definitions.csv) | 18 definitions and scope notes |
| [08_validation.csv](reports/tables/08_validation.csv) | 437 reconciliation, nesting and partition checks |
| [08_ordered_funnel_comparison.png](assets/figures/08_ordered_funnel_comparison.png) | Presence, inclusive and strict conversion at the two transitions and overall |
| [08_monthly_ordered_conversion.png](assets/figures/08_monthly_ordered_conversion.png) | Monthly overall conversion by ordering rule |
| [08_purchase_path_ordering.png](assets/figures/08_purchase_path_ordering.png) | Mutually exclusive purchase-path groups by grain |
| [08_timestamp_sensitivity.png](assets/figures/08_timestamp_sensitivity.png) | Strict, tie-sensitive and presence-only stage populations |
| [08_product_journeys.png](assets/figures/08_product_journeys.png) | Same-product session paths and cross-session-required user-product journeys |
| [08_session_duration_conversion.png](assets/figures/08_session_duration_conversion.png) | Session counts and conversion by observed duration |

### Stage 09 — Cart abandonment and recovery output files

The analysis writes eight analytical CSV files and one validation report. The plotting script reads the reports and generates seven PNG figures.

| Report or figure | Contents |
|:--|:--|
| [09_cart_summary.csv](reports/tables/09_cart_summary.csv) | Overall purchase presence, strict completion and non-completion at both grains |
| [09_monthly_cart.csv](reports/tables/09_monthly_cart.csv) | Session and session-product baselines by first eligible event month |
| [09_recovery_summary.csv](reports/tables/09_recovery_summary.csv) | Candidate counts, observed matches and purchases beyond a gap by scope and first-cart month |
| [09_recovery_windows.csv](reports/tables/09_recovery_windows.csv) | Window-specific rates, incomplete follow-up and cumulative rates for the common 30-day cohort |
| [09_purchase_timing.csv](reports/tables/09_purchase_timing.csv) | Five delay bands for same-session completions and post-session matches |
| [09_removal_behavior.csv](reports/tables/09_removal_behavior.csv) | Completion and recovery by removal history |
| [09_calendar_coverage.csv](reports/tables/09_calendar_coverage.csv) | Observed and missing UTC dates, contiguous blocks and coverage boundaries |
| [09_metric_definitions.csv](reports/tables/09_metric_definitions.csv) | Cohort rules, time origins and metric definitions |
| [09_validation.csv](reports/tables/09_validation.csv) | Checks against stage 08, monthly totals, coverage, matching rules and follow-up denominators |
| [09_cart_abandonment.png](assets/figures/09_cart_abandonment.png) | Purchase presence and ordering by grain |
| [09_monthly_cart_abandonment.png](assets/figures/09_monthly_cart_abandonment.png) | Monthly non-completion using both rules |
| [09_cart_recovery_outcomes.png](assets/figures/09_cart_recovery_outcomes.png) | Three outcomes across all carted session-product units |
| [09_recovery_windows.png](assets/figures/09_recovery_windows.png) | Recovery rates and incomplete follow-up by horizon |
| [09_monthly_cart_recovery.png](assets/figures/09_monthly_cart_recovery.png) | First-cart month cohorts by follow-up window |
| [09_purchase_timing.png](assets/figures/09_purchase_timing.png) | Conditional timing of observed purchases |
| [09_removal_behavior.png](assets/figures/09_removal_behavior.png) | Same-session completion and seven-day recovery by removal group |

### Stage 10 — Product performance and conversion output files

The analysis generates 11 CSV files including validation. The chart script creates nine PNG figures.

| Report or figure | Contents |
|:--|:--|
| [10_product_summary.csv](reports/tables/10_product_summary.csv) | Catalog totals, pooled rates, concentration and benchmark coverage |
| [10_product_performance.csv](reports/tables/10_product_performance.csv) | Product-level reach, event counts, eligible purchase value, category and median view price |
| [10_product_funnel.csv](reports/tables/10_product_funnel.csv) | Strict view, cart and purchase counts and transition rates |
| [10_product_dropoff.csv](reports/tables/10_product_dropoff.csv) | Losses at both transitions in counts and percentages |
| [10_product_recovery.csv](reports/tables/10_product_recovery.csv) | Removal, non-completion and seven-day recovery with follow-up counts |
| [10_product_price_analysis.csv](reports/tables/10_product_price_analysis.csv) | Pooled conversion by median view price band |
| [10_product_pareto.csv](reports/tables/10_product_pareto.csv) | Ranked purchase events, cumulative shares and the group reaching 80% |
| [10_product_opportunity.csv](reports/tables/10_product_opportunity.csv) | Peer groups, Wilson intervals, segments and ranked scenarios |
| [10_monthly_product_performance.csv](reports/tables/10_monthly_product_performance.csv) | Product outcomes by first eligible event month |
| [10_metric_definitions.csv](reports/tables/10_metric_definitions.csv) | Counting rules, rate denominators and benchmark selection |
| [10_validation.csv](reports/tables/10_validation.csv) | Source totals, monthly checks, stage 08 and 09 comparisons and bounds |
| [10_top_viewed_products.png](assets/figures/10_top_viewed_products.png) | View events and distinct viewers |
| [10_top_purchased_products.png](assets/figures/10_top_purchased_products.png) | Purchase events and distinct buyers |
| [10_product_conversion.png](assets/figures/10_product_conversion.png) | Conversion rates and completed paths |
| [10_product_dropoff.png](assets/figures/10_product_dropoff.png) | Largest losses at each step |
| [10_product_recovery.png](assets/figures/10_product_recovery.png) | Seven-day matches and recovery rates |
| [10_price_vs_conversion.png](assets/figures/10_price_vs_conversion.png) | Product prices and conversion by band |
| [10_product_pareto.png](assets/figures/10_product_pareto.png) | Purchase event concentration |
| [10_product_opportunity_matrix.png](assets/figures/10_product_opportunity_matrix.png) | Traffic, conversion gaps and additional paths under the peer scenario |
| [10_monthly_product_performance.png](assets/figures/10_monthly_product_performance.png) | Monthly view-to-cart and overall conversion |

### Stage 11 — Category and brand performance output files

| Report or figure | Contents |
|:--|:--|
| [11_brand_contributions.csv](reports/tables/11_brand_contributions.csv) | Brand contributions to the overall change |
| [11_brand_in_category.csv](reports/tables/11_brand_in_category.csv) | Brand shares within categories |
| [11_brand_pareto.csv](reports/tables/11_brand_pareto.csv) | Known-brand concentration |
| [11_brand_performance.csv](reports/tables/11_brand_performance.csv) | Brand funnels and cart outcomes |
| [11_brand_sensitivity.csv](reports/tables/11_brand_sensitivity.csv) | Sensitivity to missing brand labels |
| [11_category_contributions.csv](reports/tables/11_category_contributions.csv) | Category contributions to the overall change |
| [11_category_opportunity.csv](reports/tables/11_category_opportunity.csv) | Peer gaps and supported view coverage |
| [11_category_pareto.csv](reports/tables/11_category_pareto.csv) | Known-category concentration |
| [11_category_peer_bands.csv](reports/tables/11_category_peer_bands.csv) | Price band support and expected paths |
| [11_category_performance.csv](reports/tables/11_category_performance.csv) | Category funnels and cart outcomes |
| [11_mix_summary.csv](reports/tables/11_mix_summary.csv) | Four components of the conversion change |
| [11_monthly_brand.csv](reports/tables/11_monthly_brand.csv) | Brand results by month |
| [11_monthly_category.csv](reports/tables/11_monthly_category.csv) | Category results by month |
| [11_product_mapping.csv](reports/tables/11_product_mapping.csv) | Product labels and missing events |
| [11_product_mix.csv](reports/tables/11_product_mix.csv) | Conversion contributions by product |
| [11_validation.csv](reports/tables/11_validation.csv) | Input reconciliation and consistency checks |
| [11_brand_cart.png](assets/figures/11_brand_cart.png) | Brand cart outcomes |
| [11_brand_coverage.png](assets/figures/11_brand_coverage.png) | Brand coverage and purchase share |
| [11_brand_performance.png](assets/figures/11_brand_performance.png) | Brand demand and conversion |
| [11_category_cart.png](assets/figures/11_category_cart.png) | Category cart outcomes |
| [11_category_opportunity_matrix.png](assets/figures/11_category_opportunity_matrix.png) | Category opportunity matrix |
| [11_category_performance.png](assets/figures/11_category_performance.png) | Category demand and conversion |
| [11_monthly_brand.png](assets/figures/11_monthly_brand.png) | Monthly brand trends |
| [11_monthly_category.png](assets/figures/11_monthly_category.png) | Monthly category trends |
| [11_pareto.png](assets/figures/11_pareto.png) | Purchase event concentration |
| [11_product_mix_decomposition.png](assets/figures/11_product_mix_decomposition.png) | Product mix and conversion changes |

### Stage 12 — Price sensitivity and conversion output files

The analysis generates the CSV files locally. The findings above use the nine figures and their displayed precision.

| Report or figure | Contents |
|:--|:--|
| [12_band_decomposition.csv](reports/tables/12_band_decomposition.csv) | Product mix and within-product contributions |
| [12_change_summary.csv](reports/tables/12_change_summary.csv) | Consecutive months by price movement |
| [12_matched_prices.csv](reports/tables/12_matched_prices.csv) | Price pairs within each product and month |
| [12_matched_summary.csv](reports/tables/12_matched_summary.csv) | Results by price difference |
| [12_monthly_bands.csv](reports/tables/12_monthly_bands.csv) | Monthly conversion by exposure price |
| [12_monthly_changes.csv](reports/tables/12_monthly_changes.csv) | Price changes by transition month |
| [12_nov_feb_bridge.csv](reports/tables/12_nov_feb_bridge.csv) | November to February contributions |
| [12_price_bands.csv](reports/tables/12_price_bands.csv) | Funnel by first-view price |
| [12_price_changes.csv](reports/tables/12_price_changes.csv) | Consecutive product-month comparisons |
| [12_price_quality.csv](reports/tables/12_price_quality.csv) | Coverage and conversion by price status |
| [12_product_month.csv](reports/tables/12_product_month.csv) | Monthly product medians and funnel counts |
| [12_support_sensitivity.csv](reports/tables/12_support_sensitivity.csv) | Minimum traffic checks |
| [12_validation.csv](reports/tables/12_validation.csv) | Stage 10 reconciliation and arithmetic checks |
| [12_band_decomposition.png](assets/figures/12_band_decomposition.png) | Observed gaps and product mix |
| [12_change_summary.png](assets/figures/12_change_summary.png) | Adjacent months |
| [12_matched_summary.png](assets/figures/12_matched_summary.png) | Matched prices |
| [12_monthly_bands.png](assets/figures/12_monthly_bands.png) | Price band trends |
| [12_nov_feb_bridge.png](assets/figures/12_nov_feb_bridge.png) | Contributions to the decline |
| [12_overlap.png](assets/figures/12_overlap.png) | Shared products and view coverage |
| [12_price_bands.png](assets/figures/12_price_bands.png) | First-view price funnel |
| [12_price_quality.png](assets/figures/12_price_quality.png) | Price coverage |
| [12_support_sensitivity.png](assets/figures/12_support_sensitivity.png) | Results under four thresholds |

### Stage 13 — User segmentation and behavioral analysis output files

The figures supply the results above. Run the analysis locally to generate the aggregate CSV files under `reports/tables/`.

| Report or figure | Contents |
|:--|:--|
| `13_coverage.csv` | Monthly active users, dates and event counts |
| `13_population.csv` | Historical population and February-only users |
| `13_segments.csv` | All segment sizes, engagement and February outcomes |
| `13_engagement.csv` | Outcomes by historical active days |
| `13_frequency.csv` | Outcomes by historical purchase days |
| `13_intent.csv` | Prior non-buyers by cart recency and frequency |
| `13_value.csv` | Recorded value and future buying by value group |
| `13_value_thresholds.csv` | Historical median and 90th percentile |
| `13_rfm.csv` | Recency, frequency and monetary combinations |
| `13_funnel.csv` | Ordered February paths by historical segment |
| `13_cart.csv` | Carted, completed and incomplete units |
| `13_opportunity.csv` | Peer rates, gaps, scenario counts and priorities |
| `13_validation.csv` | Coverage, totals and funnel bounds |
| [13_segments.png](assets/figures/13_segments.png) | Historical segment sizes and February return rates |
| [13_engagement.png](assets/figures/13_engagement.png) | Average active dates and eligible sessions before February |
| [13_active_days.png](assets/figures/13_active_days.png) | February return and purchase rates by prior active days |
| [13_intent.png](assets/figures/13_intent.png) | First observed purchase rates by prior cart recency and frequency |
| [13_frequency.png](assets/figures/13_frequency.png) | February buyer rates by number of historical purchase days |
| [13_value.png](assets/figures/13_value.png) | Recorded purchase value shares and February buyer rates |
| [13_rfm.png](assets/figures/13_rfm.png) | February buyer rates by purchase recency, frequency and recorded value |
| [13_funnel.png](assets/figures/13_funnel.png) | Ordered February same-product paths by segment |
| [13_cart.png](assets/figures/13_cart.png) | Counts and shares of February carted products without a later same-session purchase |
| [13_opportunity.png](assets/figures/13_opportunity.png) | Audience size and buyer-rate gaps for prior non-buyers and buyers |

### Stage 14 — New vs returning users output files

The nine figures supply the results above. Generate the 11 aggregate CSVs locally under `reports/tables/`. The real-data CSVs and validation report were not supplied for this README update.

| Report | Contents |
|---|---|
| `14_coverage.csv` | Direct monthly source counts and date coverage |
| `14_population.csv` | Unique users and buyers, active-user-months and buyer-months |
| `14_monthly_totals.csv` | Monthly metrics pooled over both user types |
| `14_monthly_users.csv` | Complete monthly group metrics and shares |
| `14_buyer_history.csv` | Monthly new users and returning users by prior buyer status |
| `14_gaps.csv` | Returning minus new rate gaps |
| `14_funnel.csv` | Pooled strictly ordered view/cart/purchase paths |
| `14_cart.csv` | Cart completion and non-completion |
| `14_retention.csv` | Eligible users and following-month return |
| `14_decomposition.csv` | Observed, mix and within-type changes in buyer and funnel rates |
| `14_validation.csv` | Data coverage, key, reconciliation and arithmetic checks |

| Figure under assets/figures | Contents |
|---|---|
| [14_population.png](assets/figures/14_population.png) | Active user count and share |
| [14_engagement.png](assets/figures/14_engagement.png) | Active dates and sessions per active user |
| [14_purchases.png](assets/figures/14_purchases.png) | Buyer rate and purchase event share |
| [14_value.png](assets/figures/14_value.png) | Recorded value share and price coverage |
| [14_buyer_history.png](assets/figures/14_buyer_history.png) | First observed purchases and prior buyer behavior |
| [14_funnel.png](assets/figures/14_funnel.png) | View-to-cart and strict conversion |
| [14_cart.png](assets/figures/14_cart.png) | Incomplete cart units and rates |
| [14_retention.png](assets/figures/14_retention.png) | Following-month return counts and rates |
| [14_decomposition.png](assets/figures/14_decomposition.png) | November–February changes and contributions |

### Stage 15 — Customer retention and cohort analysis output files

The nine supplied figures support the results above. Generate the eight aggregate CSVs locally under `reports/tables/`. The real-data CSVs and validation report were not supplied for this README update.

| Report | Contents |
|---|---|
| `15_coverage.csv` | Source counts and observation coverage |
| `15_acquisition_cohorts.csv` | Activity cohorts, buyer rates, cumulative first observed purchases and recorded value |
| `15_purchase_cohorts.csv` | Purchase cohorts, monthly purchase retention, cumulative repeat purchasing and recorded value |
| `15_daily_retention.csv` | Exact and within-window D1/D7/D30 activity and repeat-purchase rates with eligible denominators |
| `15_monthly_lifecycle.csv` | New, consecutive and reactivated users; returning share and previous-month return |
| `15_retention_by_buyer_status.csv` | Next-month activity by current-month buyer status |
| `15_age_summary.csv` | Weighted cohort-age rates and observable support |
| `15_validation.csv` | Coverage, key, eligibility, reconciliation and arithmetic checks |

| Figure under assets/figures | Contents |
|---|---|
| [15_activity_cohorts.png](assets/figures/15_activity_cohorts.png) | Activity and monthly buyer rates per original acquisition cohort |
| [15_purchase_cohorts.png](assets/figures/15_purchase_cohorts.png) | Monthly and cumulative later-month purchase retention |
| [15_first_purchase.png](assets/figures/15_first_purchase.png) | Cumulative first observed buyer rates |
| [15_daily_activity.png](assets/figures/15_daily_activity.png) | Exact-day and within-window activity retention |
| [15_daily_purchase.png](assets/figures/15_daily_purchase.png) | Exact-day and within-window repeat purchasing |
| [15_lifecycle.png](assets/figures/15_lifecycle.png) | Monthly lifecycle and reactivation |
| [15_buyer_status.png](assets/figures/15_buyer_status.png) | Following-month return by buyer status |
| [15_age_summary.png](assets/figures/15_age_summary.png) | Weighted retention and eligible cohort support |
| [15_cohort_value.png](assets/figures/15_cohort_value.png) | Cumulative recorded purchase value per original cohort member |

### Stage 16 — Customer lifetime value analysis output files

Generate thirteen aggregate CSV reports and nine PNG figures locally. The complete file list and definitions are in the [stage 16 guide](docs/16_customer_lifetime_value.md). No Stage 16 real-data results have been supplied yet.

## Run locally

### 1. Download the source files

Download the five monthly files listed in the [dataset section](#dataset) and place them in the project directory:

```text
dataset/
├── 2019-Oct.csv.gz
├── 2019-Nov.csv.gz
├── 2019-Dec.csv.gz
├── 2020-Jan.csv.gz
└── 2020-Feb.csv.gz
```

The Python script can read compressed or extracted files. Keep the original `.csv.gz` files to run the SQL inspection as provided. For an initial check, one monthly file is sufficient; comparisons and retention analyses require clearly documented coverage.

### 2. Set up Python

Open the repository in PyCharm and select the project's Python interpreter. Install the packages listed in [requirements.txt](requirements.txt) using PyCharm's **Python Interpreter** package manager.

| Package | Use |
|:--|:--|
| `pandas` | Loading files, profiling and preparing data |
| `numpy` | Numerical calculations and plotting |
| `duckdb` | Local analytical SQL |
| `matplotlib` | Analysis figures |
| `seaborn` | Statistical visualization |

### 3. Run the initial inspection

Open [scripts/01_data_understanding.py](scripts/01_data_understanding.py) and run it directly in PyCharm.

The script locates the project directory from its own file path, prints progress and source summaries, and saves the six CSV reports to `reports/tables/`. No command-line arguments are required.

Review the reported date ranges, missing-value percentages and event labels before interpreting conversion rates. The script does not modify or remove any source records.

### 4. Review the SQL queries

Open [sql/01_data_understanding.sql](sql/01_data_understanding.sql) using a SQL client connected to DuckDB, or the standalone DuckDB CLI. Use the repository root as the working directory so the relative dataset path resolves correctly.

Run the statements in sequence. The first statements configure UTC and create a temporary view of the compressed files; the remaining queries inspect the schema, source coverage, event counts, missing values and distinct identifiers.

DuckDB reads the CSV files directly, so a separate SQL Server or PostgreSQL service is not required.

### 5. Assess data quality and generate figures

Run [scripts/02_check_data_quality.py](scripts/02_check_data_quality.py) in PyCharm. It reads the available monthly files, executes [sql/02_data_quality.sql](sql/02_data_quality.sql) through DuckDB and exports six CSV reports into `reports/tables/`.

The runner uses a temporary DuckDB database in the local dataset directory and a configurable memory limit (4 GB by default), with four worker threads. Sufficient free disk space is needed for temporary data and larger queries. The temporary directory is removed after normal completion, and the original source files are not changed.

Review the quality summary, missing fields, identical-record counts and session checks. The stage 02 reports use all inspected rows as the denominator for row-level percentages; their diagnostic counts are not a list of rows to delete.

Then run [scripts/02_plot_data_quality.py](scripts/02_plot_data_quality.py) to generate the two PNG figures in `assets/figures/`. The plotting script requires only the stage 02 reports. No standalone SQL client or command-line arguments are required for these two Python scripts.

### 6. Prepare the analytical event dataset

Run [scripts/03_prepare_events.py](scripts/03_prepare_events.py) in PyCharm after completing stage 02. The runner requires the stage 02 quality summary, duplicate summary, quality checks and session checks. The set of source months must match the quality baseline; rerun stage 02 if the months change.

The script groups the original records, parses timestamps and prices, derives analytical features, and writes a candidate Parquet file using DuckDB. It validates the candidate against the earlier quality reports before publishing it to `dataset/processed/events.parquet`. It uses a configurable 4 GB DuckDB memory limit and four worker threads; sufficient additional free disk space is needed for the temporary database, working data and candidate output.

Review [03_validation.csv](reports/tables/03_validation.csv) before using the prepared file. The reported five-month run passes all 161 checks. Then run [scripts/03_plot_preparation.py](scripts/03_plot_preparation.py) to generate the two diagnostic PNG figures. No command-line arguments are required.

The prepared Parquet file is the input to subsequent session feature engineering and funnel analysis. Keep the original data and generated Parquet locally rather than committing these large files to Git.

### 7. Build the session features and generate figures

Run [scripts/04_build_session_features.py](scripts/04_build_session_features.py) in PyCharm. It requires the stage 03 event Parquet, preparation summary, event-type counts, session coverage and validation report. The runner first reconciles the input with the previous stage and then partitions eligible events into 16 groups by hash of the composite session key. This avoids grouping all millions of sessions at once and keeps sessions spanning multiple files intact.

The default DuckDB settings are a 4 GB memory limit and four worker threads. Keep sufficient free disk space for the temporary partition files, intermediate results and candidate output. The runner writes `dataset/processed/sessions.parquet` only after successful validation. Review [04_validation.csv](reports/tables/04_validation.csv); the reported five-month run passes all 156 checks.

Then run [scripts/04_plot_session_features.py](scripts/04_plot_session_features.py). It reads the stage 04 reports and generates three figures in `assets/figures/`, without loading the complete Parquet dataset. No command-line arguments are required.

The session Parquet provides the foundation for product KPIs, engagement analysis and non-ordered session presence metrics. Time-ordered and product-specific funnels continue to use the prepared event histories.

### 8. Calculate product KPIs

After preparing both Parquet datasets, run [scripts/05_analyze_product_kpis.py](scripts/05_analyze_product_kpis.py) in PyCharm, followed by [scripts/05_plot_product_kpis.py](scripts/05_plot_product_kpis.py). The runner uses [sql/05_product_kpis.sql](sql/05_product_kpis.sql) to calculate the overall and temporal user- and session-level measures. Review the KPI definitions and validation report before interpreting the results.

### 9. Analyze event behavior and generate figures

Run [scripts/06_analyze_event_behavior.py](scripts/06_analyze_event_behavior.py) using the prepared event and session Parquet datasets and the previous validation reports. The runner executes [sql/06_event_behavior.sql](sql/06_event_behavior.sql) through DuckDB and writes the eight stage 06 CSV reports to `reports/tables/`. Review [06_validation.csv](reports/tables/06_validation.csv) before proceeding; the reported run passes all 142 checks.

Then run [scripts/06_plot_event_behavior.py](scripts/06_plot_event_behavior.py) to generate the five PNG figures in `assets/figures/`. The plotting script uses the CSV reports rather than rereading the complete event dataset. Both Python scripts can be run directly in PyCharm without command-line arguments or a standalone SQL client.

Stage 07 uses the same validated event and session populations to construct nested conversion funnels. The original source files and prepared datasets remain unchanged.

### 10. Analyze the conversion funnel and generate figures

Run [scripts/07_analyze_conversion_funnel.py](scripts/07_analyze_conversion_funnel.py) in PyCharm. The runner requires the stage 03 and 04 prepared Parquet datasets, successful stage 03, 04 and 06 validation reports, and the corresponding preparation, session, event-presence and stage 06 summary reports. It executes [sql/07_conversion_funnel.sql](sql/07_conversion_funnel.sql).

The default configuration limits DuckDB memory to 4 GB and uses four worker threads and 16 hash partitions. All eligible events for a user remain in the same partition so sessions and session-product histories are not split across partitions. Keep sufficient free disk space for temporary Parquet partitions and DuckDB spill files. The runner aggregates exact presence combinations rather than exporting millions of individual keys.

Review [07_validation.csv](reports/tables/07_validation.csv) before proceeding. The reported five-month run passes all 179 checks. Then run [scripts/07_plot_conversion_funnel.py](scripts/07_plot_conversion_funnel.py) to generate the four PNG figures from the CSV reports. Neither script requires command-line arguments. The resulting baseline is input to stage 08, where chronological event order is considered.

### 11. Analyze ordered conversion and generate figures

Run [scripts/08_analyze_ordered_funnel.py](scripts/08_analyze_ordered_funnel.py) in PyCharm after successful stages 03, 04 and 07. The runner requires the prepared event and session Parquet files, the three prior validation reports and the overall and monthly stage 07 funnel reports. It executes [sql/08_ordered_funnel.sql](sql/08_ordered_funnel.sql) on 16 user-hash partitions so all observed events for a user remain together. The default configuration uses a 4 GB DuckDB memory limit and four worker threads. Keep sufficient free space for temporary partition and spill files; the source and prepared datasets remain unchanged.

Review [08_validation.csv](reports/tables/08_validation.csv) before interpreting the results. The reported run passes all 437 checks. Then run [scripts/08_plot_ordered_funnel.py](scripts/08_plot_ordered_funnel.py) to generate the six PNG figures from the aggregate reports. No standalone SQL execution, command-line arguments or additional libraries are required.

### 12. Analyze cart outcomes and generate figures

Run [scripts/09_analyze_cart_recovery.py](scripts/09_analyze_cart_recovery.py) in PyCharm. It reads `dataset/processed/events.parquet`, requires successful validation reports from stages 03, 04 and 08, and uses the [overall](reports/tables/08_ordered_funnel_summary.csv) and [monthly](reports/tables/08_monthly_ordered_funnel.csv) stage 08 summaries. The runner groups eligible events by UTC date, then executes [sql/09_cart_recovery.sql](sql/09_cart_recovery.sql) across 16 user partitions. The defaults are four threads and a 4 GB DuckDB memory limit. Allow space for temporary files under `dataset/processed/`.

Check [09_validation.csv](reports/tables/09_validation.csv) for failed comparisons. Once every check passes, run [scripts/09_plot_cart_recovery.py](scripts/09_plot_cart_recovery.py) to generate the seven charts in `assets/figures/`. Both scripts run directly without command-line arguments.

### 13. Analyze product performance and generate figures

In PyCharm, run [10_analyze_product_performance.py](scripts/10_analyze_product_performance.py). It reads `dataset/processed/events.parquet` and checks the validation files from stages 03, 08 and 09. Keep the overall and monthly stage 08 ordered funnel reports, the stage 09 cart summary, monthly cart, recovery windows and removal behavior reports in `reports/tables/`.

The runner executes [the stage 09 matching query](sql/09_cart_recovery.sql) followed by [the product query](sql/10_product_performance.sql) for each of 16 user partitions. DuckDB defaults to four threads and a 4 GB memory limit. Keep free space for temporary files under `dataset/processed/`.

After [10_validation.csv](reports/tables/10_validation.csv) shows PASS for every check, run [10_plot_product_performance.py](scripts/10_plot_product_performance.py). Both scripts run without command-line arguments. The [Persian guide](docs/10_product_performance_FA.md) explains the comparison thresholds and how to read the outputs.

### 14. Compare categories and brands

Run [11_analyze_category_brand.py](scripts/11_analyze_category_brand.py) in PyCharm with the same prepared events and stage 10 product, monthly product and validation CSVs. After all checks in [11_validation.csv](reports/tables/11_validation.csv) pass, run [11_plot_category_brand.py](scripts/11_plot_category_brand.py).

See the [stage 11 guide](docs/11_category_brand.md) for formulas and thresholds. Run [test_stage11.py](tests/test_stage11.py) to check the decomposition and peer exclusions on small synthetic examples. Import category IDs as text to preserve every digit.

### 15. Analyze price sensitivity and conversion

Run [12_analyze_price_sensitivity.py](scripts/12_analyze_price_sensitivity.py) in PyCharm using the same snapshot of `dataset/processed/events.parquet`, `reports/tables/10_monthly_product_performance.csv` and `reports/tables/10_validation.csv`. Allow space for temporary partitions under `dataset/processed/`. Once [12_validation.csv](reports/tables/12_validation.csv) shows PASS throughout, run [12_plot_price_sensitivity.py](scripts/12_plot_price_sensitivity.py).

The [stage 12 guide](docs/12_price_sensitivity.md) explains the matching rules and formulas. Run [test_stage12.py](tests/test_stage12.py) for synthetic checks of price ties, timing, monthly matches and decomposition.

### 16. Analyze user segments and February outcomes

Run [13_analyze_user_segmentation.py](scripts/13_analyze_user_segmentation.py) in PyCharm with the stage 03 file `dataset/processed/events.parquet`. Keep space available for temporary partitions. Check that every row in `reports/tables/13_validation.csv` shows PASS before running [13_plot_user_segmentation.py](scripts/13_plot_user_segmentation.py).

See the [stage 13 guide](docs/13_user_segmentation.md) for profile rules and run [test_stage13.py](tests/test_stage13.py) for synthetic checks.

### 17. Compare new and returning users

Run [14_analyze_new_returning_users.py](scripts/14_analyze_new_returning_users.py) with the Stage 03 prepared dataset `dataset/processed/events.parquet`. Keep free space for temporary partitions and the DuckDB database. Confirm all rows in `reports/tables/14_validation.csv` show PASS before running [14_plot_new_returning_users.py](scripts/14_plot_new_returning_users.py).

See the [stage 14 guide](docs/14_new_returning_users.md) for user-type definitions, month boundaries and midpoint decomposition. Run [test_stage14.py](tests/test_stage14.py) for synthetic checks. Use the corrected analyzer with connection-based `execute().fetchone()` scalar queries for DuckDB compatibility.

### 18. Analyze customer retention and cohorts

Run [15_analyze_customer_retention.py](scripts/15_analyze_customer_retention.py) with the Stage 03 prepared dataset `dataset/processed/events.parquet`. Keep free space for temporary user partitions and the DuckDB database. Confirm all rows in `reports/tables/15_validation.csv` show PASS before running [15_plot_customer_retention.py](scripts/15_plot_customer_retention.py).

See the [stage 15 guide](docs/15_customer_retention.md) for cohort anchors, complete follow-up, lifecycle and recorded value definitions. Run [test_stage15.py](tests/test_stage15.py) for synthetic checks of cohort assignment, repeat purchases, censoring and reconciliations.

### 19. Analyze historical customer value and estimate finite-horizon value

Run [16_analyze_customer_lifetime_value.py](scripts/16_analyze_customer_lifetime_value.py) with the Stage 03 prepared dataset `dataset/processed/events.parquet`. Confirm that all checks in `reports/tables/16_validation.csv` show PASS before running [16_plot_customer_lifetime_value.py](scripts/16_plot_customer_lifetime_value.py). Review `16_forecast_validation.csv` against the global baseline before interpreting future estimates. See the [stage 16 guide](docs/16_customer_lifetime_value.md) and run [test_stage16.py](tests/test_stage16.py) for synthetic checks.

## Repository structure

| Folder | Contents |
|:--|:--|
| `dataset/` | Original monthly event files, downloaded separately and excluded from Git |
| `dataset/processed/` | Validated event and session datasets (`events.parquet`, `sessions.parquet`); excluded from Git |
| `scripts/` | Numbered Python inspection and analysis scripts |
| `sql/` | Reproducible DuckDB inspection and analysis queries |
| `reports/tables/` | Generated CSV summaries and analysis tables |
| `reports/notes/` | Metric definitions and analysis notes |
| `assets/figures/` | Data quality, event preparation, session features, product KPIs, event behavior, conversion funnels, cart recovery, product, category, brand, price, user segmentation, new-versus-returning and customer retention figures |
| `docs/` | Stages 10 through 16 setup and interpretation guides |
| `tests/` | Stages 11 through 16 calculation tests |
| `powerbi/` | Reserved for Power BI reports |
| `requirements.txt` | Python project dependencies |
| `.gitignore` | Rules for excluding local source data and development artifacts |

The original event files, temporary database files and prepared Parquet datasets are excluded from Git. Small aggregate reports and figures can be retained alongside the analysis code so the findings can be reviewed and reproduced.

## Maintainer

[Mehdi Hashemi](https://github.com/mehdi-hashemi-01)
