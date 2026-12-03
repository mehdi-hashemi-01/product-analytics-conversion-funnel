<div align="center">

# Product Analytics & Conversion Funnel

**User behavior, purchase journeys, conversion, product performance and customer retention**

![Python](https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-Data_Analysis-150458?logo=pandas&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-SQL-FFF000?logo=duckdb&logoColor=black)
![Matplotlib](https://img.shields.io/badge/Matplotlib-Visualization-11557C)
[![Dataset](https://img.shields.io/badge/Dataset-REES46-087E8B)](https://rees46.com/en/datasets)
![Status](https://img.shields.io/badge/Analysis-Step_02_Completed-25665B)

[Overview](#overview) · [Results](#results) · [Business questions](#business-questions) · [Definitions and limitations](#definitions-and-limitations) · [Dataset](#dataset) · [Script guide](#script-guide) · [Run locally](#run-locally)

</div>

## Overview

A store can attract a large number of visitors without converting many of them into buyers. Sales figures alone reveal little about the people who browse products, add items to their carts, change their minds or return on another day. I wanted to investigate the actions that take place before a purchase and understand where the shopping journey breaks down.

This project uses anonymized event data from an online cosmetics store, published by REES46. The dataset covers five months, from October 2019 through February 2020, and contains approximately 20 million recorded interactions. Unlike a conventional sales dataset, it includes product views, cart additions, cart removals and purchases, together with user and session identifiers.

Python and DuckDB are used to inspect and analyze the data, with numbered scripts and CSV reports that make the calculations reproducible. The analysis will distinguish between event activity, session-level conversion and individual user behavior, rather than treating every recorded interaction as a separate visitor.

The first two stages cover source inspection and data quality. The five monthly files contain **20,692,840 recorded events** and **4,536,272 valid user-session pairs**. Only 4,598 events (0.0222%) have a problem in one of the checked core fields, and all of those records lack a session identifier. The observed timestamps and event labels pass the corresponding consistency checks.

The quality assessment also identifies **1,109,098 extra identical records (5.36%)**, incomplete product attributes, 14,228 sessions spanning more than one monthly file, and groups of events with identical timestamps. These are important distinctions for conversion analysis: an identical record is not necessarily a logging error, a missing brand is not a missing event, and a session identifier alone is not always unique to a user.

The first two stages provide the basis for preparation and subsequent conversion analysis. The results below are drawn from the actual stage 02 exports; no conversion rates or purchase totals have been calculated yet.

## Results

The quality assessment covers all five monthly source files. The following results come from the exported reports and describe the raw event population before preparation or removal of any records.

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

November contains the highest raw event count, while December contains the lowest. These are event-record counts, not counts of visitors, purchases or revenue. The actual first and last timestamps and the number of distinct users and products can be obtained from the stage 01 reports; those figures are not reproduced here because the corresponding exports were not included in the results reviewed for this version.

The stage 01 Python script processes the available files one month at a time. Both inspection stages accept compressed and extracted CSV files; if both copies of a month are present, the compressed file takes precedence.

Identifier columns are preserved as strings. Timestamps are parsed in UTC, while prices are checked for numeric conversion failures, non-finite values and negative values. The checks are diagnostic and the source files remain unchanged.

Distinct counts from individual files cannot be added to obtain global totals, because a user, product or session may appear in multiple months. Stage 02 measures valid session pairs across the entire inspected population.

[Quality summary](reports/tables/02_quality_summary.csv) · [Quality checks](reports/tables/02_quality_checks.csv)

### Event distribution

| Event | Interpretation |
|:--|:--|
| `view` | The user viewed a product |
| `cart` | The user added a product to the shopping cart |
| `remove_from_cart` | The user removed a product from the shopping cart |
| `purchase` | A product purchase event was recorded |

All 20,692,840 records have an event type drawn from these four recognized labels. The stage 02 reports establish event-label validity but do not give the total count for each type; that breakdown is available from the stage 01 event-distribution script when run on the original files.

Raw event frequencies do not describe conversion on their own. A user can view the same product several times, add multiple products to a cart or generate several purchase events in one session. The main conversion analysis will therefore use session-level and ordered-path denominators, supported by user-level and product-level comparisons.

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

There are **11,935,723 events (57.68%)** with a recorded brand. Missing-brand rates range from 40.45% in October to 43.93% in February. These proportions measure event-level attribute coverage, not the percentage of products or brands in the catalog. An unknown-brand group will preserve coverage in reports; any attempt to infer brands from other events for the same product must first establish that the recorded attribute is consistent.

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

Removing every additional copy would reduce the raw population to 19,583,742 distinct source rows. That is a hypothetical deduplicated count, not the size of a cleaned dataset. The source provides no independent event ID, so identical records cannot automatically be classified as erroneous logging. Preparation will retain the raw multiplicity and provide a distinct-event representation for sensitivity analysis rather than silently deleting over one million observations. An exact-record comparison does not, by itself, establish the number of genuine repeated actions or purchases.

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

The source does not establish whether a zero price represents a free product, a promotion or a different recording practice. Negative prices will be flagged and excluded from the initial monetary summaries until reviewed, while their otherwise eligible behavioral events remain available. Zero prices will be retained and reported separately. Neither condition establishes a refund, net revenue or a distinct order.

[Quality checks](reports/tables/02_quality_checks.csv)

### Session integrity and cross-file activity

| Session check | Result |
|:--|--:|
| Valid distinct user-session pairs | 4,536,272 |
| Distinct valid session labels | 4,535,941 |
| User-session pairs appearing in multiple files | 14,228 |
| Session labels associated with multiple users | 272 |

The difference between valid session pairs and distinct labels is not a count of duplicate sessions. It reflects the fact that some labels are associated with more than one user. A composite key, `(user_id, user_session)`, is therefore required for session-level aggregation.

About 0.31% of valid session pairs appear in multiple source files. Counting or building sessions independently in each monthly file and then summing the results would risk counting those sessions more than once. Subsequent session-level preparation must group across file boundaries. Event-month summaries and session-month summaries also need separate attribution rules.

[Session integrity checks](reports/tables/02_session_checks.csv)

### Timestamp ties and purchase-path ordering

| Ordering check | Result |
|:--|--:|
| Same-timestamp groups within valid user-session pairs | 1,263,603 |
| Event rows in these groups | 3,727,389 |
| Groups containing different event types | 12,757 |

Approximately 18.01% of all raw rows belong to a same-timestamp group. Of the 1,263,603 groups, about 1.01% contain more than one recognized event type. A group is not a session, and these counts cannot establish how many sessions have an ambiguous conversion path. Identical event copies may also contribute to the tie counts.

For conversion analysis, a strict ordered funnel will require a later timestamp for each successive stage. A relaxed comparison may allow equal timestamps, but equal timestamps do not prove which action occurred first. Reporting both definitions will make the effect of timestamp resolution visible, particularly when a view and cart event or a cart and purchase event share a time.

[Session integrity checks](reports/tables/02_session_checks.csv)

### Implications for data preparation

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

These are preparation decisions based on the observed quality assessment; the cleaned event dataset and conversion metrics have not yet been generated.

## Business questions

### Conversion and customer journeys

- At which stage do the largest numbers of eligible sessions leave the purchase funnel?
- How often do product-view sessions lead to cart additions and purchases in the correct temporal order?
- How different are simple event-presence conversion rates from an ordered funnel?
- How much time passes between a product view, adding it to the cart and completing a purchase?
- How frequently do cart additions lead to removals or end without a recorded purchase?

### Product and category performance

- Which products attract substantial traffic but convert poorly?
- Which categories and brands have the strongest session-level conversion rates?
- Are differences in conversion associated with product price or browsing activity?
- Do the highest-viewed products also generate the most purchase events?
- How do conversion rates and product demand change across the observed months?

### User behavior and retention

- How does browsing behavior differ between first-observed and returning users?
- Which users return after their first observed visit?
- How often do observed buyers make purchases in more than one session?
- How does retention vary between cohorts with adequate follow-up time?
- Which behavioral segments warrant further investigation or a controlled experiment?

## Definitions and limitations

### Data grain

The source has an event-level grain. A single user can be associated with multiple sessions; a session can contain several events for different products.

| Grain | Analytical unit | Main use |
|:--|:--|:--|
| Event | One source record | Activity counts, event mix and timestamp inspection |
| User | `user_id` | Unique users, returning behavior and retention |
| Session | `(user_id, user_session)` | Session engagement and purchase conversion |
| Session-product | `(user_id, user_session, product_id)` | Product-specific purchase paths |
| Product | `product_id` | Product performance and demand |
| Cohort | First observed period of activity | Retention and repeat behavior over time |

Using the correct grain is especially important when comparing a monthly event count with a distinct count or joining product information to session-level summaries.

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

An ordered session funnel requires a qualifying cart event after a view and a qualifying purchase after that cart event, all within the same session. A product-level funnel also requires the same product identifier at each stage. Events with equal timestamps need an explicit tie-handling rule because the source does not establish their order. The strict definition will require `view_time < cart_time < purchase_time`; an inclusive definition allowing equal timestamps will be used to assess sensitivity rather than to claim the actual order.

### Metric definitions

The following definitions establish the intended denominators and scope for subsequent analyses. All rates require a nonzero denominator and clearly identified observation periods.

| Metric | Definition | Grain |
|:--|:--|:--|
| Active users | Distinct users with eligible observed activity in the period | User |
| Total sessions | Distinct observed user-session pairs | Session |
| Events per session | Eligible session-attributed events divided by distinct eligible sessions | Session |
| Session purchase rate | Sessions with at least one purchase event divided by all eligible sessions | Session |
| View-to-cart rate | Sessions with a qualifying view followed by a cart event divided by sessions with a qualifying view | Ordered session |
| Cart-to-purchase rate | Sessions completing the ordered view-cart-purchase path divided by sessions reaching its cart stage | Ordered session |
| Overall funnel conversion | Sessions completing the ordered path divided by sessions entering it | Ordered session |
| Cart-to-purchase drop-off | Sessions reaching the ordered cart stage without a qualifying subsequent purchase divided by sessions reaching that stage | Ordered session |
| Cart abandonment proxy | Sessions with a cart addition but no observed purchase in that session divided by sessions with a cart addition | Session |
| Time to purchase | Elapsed time between the specified qualifying event and subsequent purchase | Ordered session / product |
| Repeat purchase rate | Users purchasing in at least two distinct sessions divided by observed buyers | User |
| Retention rate | Users from a cohort active in a later period divided by the original eligible cohort size | User cohort |

Session purchase rate and overall funnel conversion answer different questions. A purchase may be recorded without a preceding view or cart event in the same session and still count toward the former.

### Limits of the analysis

- The observation period is finite. A user's first recorded event is not necessarily their first visit, and a user with no later activity is not necessarily lost.
- Some sessions may begin before or end after the observed data window. Apparent cart abandonment and retention must therefore be interpreted within the available follow-up period.
- The source does not identify a separate checkout step, payment errors, acquisition channels, device types or experimental assignments.
- The dataset does not contain a verified order ID. Multiple purchase events should not be counted as separate orders without supporting evidence.
- Summed purchase-event prices can be reported as recorded purchase-event value, but they are not independently verified revenue, order value, profit or net sales.
- Brand and category-code coverage is incomplete at 57.68% and 1.71% of raw event rows, respectively. Missing labels should not silently exclude otherwise eligible events.
- Session labels are not universally unique to one user. Session-level calculations must use the composite user-session key and account for sessions spanning monthly files.
- Identical records and equal timestamps do not establish true event multiplicity or a unique order of actions. Results that depend on these assumptions require sensitivity analysis.
- Differences between user segments or products are observational associations. They do not establish that a specific interface change, price or marketing intervention caused conversion.

## Dataset

**eCommerce Events History in Cosmetics Shop**

The original dataset was collected by REES46 and published on Kaggle. The provider describes approximately 20 million anonymized events recorded over five months. The stage 02 run on all five monthly files confirms an exact total of 20,692,840 raw event records, with no parsed timestamps outside their respective file months.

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

## Repository structure

| Folder | Contents |
|:--|:--|
| `dataset/` | Original monthly event files, downloaded separately and excluded from Git |
| `scripts/` | Numbered Python inspection and analysis scripts |
| `sql/` | Reproducible DuckDB inspection and analysis queries |
| `reports/tables/` | Generated CSV summaries and analysis tables |
| `reports/notes/` | Metric definitions and analysis notes |
| `assets/figures/` | Two stage 02 quality figures, followed by subsequent analysis charts and dashboard previews |
| `powerbi/` | Reserved for Power BI reports |
| `requirements.txt` | Python project dependencies |
| `.gitignore` | Rules for excluding local source data and development artifacts |

The original event files are excluded from Git. Small aggregate reports and figures can be retained alongside the analysis code so the findings can be reviewed and reproduced.

## Maintainer

[Mehdi Hashemi](https://github.com/mehdi-hashemi-01)
