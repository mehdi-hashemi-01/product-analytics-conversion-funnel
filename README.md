<div align="center">

# Product Analytics & Conversion Funnel

**User behavior, purchase journeys, conversion, product performance and customer retention**

![Python](https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-Data_Analysis-150458?logo=pandas&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-SQL-FFF000?logo=duckdb&logoColor=black)
![Matplotlib](https://img.shields.io/badge/Matplotlib-Visualization-11557C)
[![Dataset](https://img.shields.io/badge/Dataset-REES46-087E8B)](https://rees46.com/en/datasets)
![Status](https://img.shields.io/badge/Analysis-Step_01_Implemented-25665B)

[Overview](#overview) · [Results](#results) · [Business questions](#business-questions) · [Definitions and limitations](#definitions-and-limitations) · [Dataset](#dataset) · [Script guide](#script-guide) · [Run locally](#run-locally)

</div>

## Overview

A store can attract a large number of visitors without converting many of them into buyers. Sales figures alone reveal little about the people who browse products, add items to their carts, change their minds or return on another day. I wanted to investigate the actions that take place before a purchase and understand where the shopping journey breaks down.

This project uses anonymized event data from an online cosmetics store, published by REES46. The dataset covers five months, from October 2019 through February 2020, and contains approximately 20 million recorded interactions. Unlike a conventional sales dataset, it includes product views, cart additions, cart removals and purchases, together with user and session identifiers.

Python and DuckDB are used to inspect and analyze the data, with numbered scripts and CSV reports that make the calculations reproducible. The analysis will distinguish between event activity, session-level conversion and individual user behavior, rather than treating every recorded interaction as a separate visitor.

The first stage is implemented in Python and SQL. It establishes the source coverage, event distribution, missing values and basic validity checks before any records are cleaned or grouped into purchase journeys. The implementation has been tested with a small synthetic dataset; the results in this README will be updated after the original monthly files have been processed.

## Results

The following table describes the analyses supported by the initial inspection. The figures will be populated from the actual exports, rather than inferred from the dataset description.

| Business question | Result | Report to inspect |
|:--|:--|:--|
| How much activity is recorded? | Pending source inspection | `01_monthly_overview.csv` |
| How many distinct users and sessions are observed in each file? | Pending source inspection | `01_monthly_overview.csv` |
| How many products and category IDs appear in each file? | Pending source inspection | `01_monthly_overview.csv` |
| What dates are actually covered by the available events? | Pending source inspection | `01_monthly_overview.csv` |
| What proportion of events are views, cart additions, removals or purchases? | Pending source inspection | `01_total_event_counts.csv` |
| Does the event mix change between months? | Pending source inspection | `01_monthly_event_counts.csv` |
| Which columns contain missing values? | Pending source inspection | `01_missing_values.csv` |
| Are there invalid timestamps, nonnumeric or negative prices, or unexpected event labels? | Pending source inspection | `01_monthly_overview.csv` |

### Source coverage and initial inspection

The dataset is distributed as five monthly files. The expected schema contains nine columns, with each row representing a recorded product-related event. File counts, actual date ranges and distinct identifier counts are measured when the script is run.

| Source file | Expected period | Inspection status |
|:--|:--|:--|
| `2019-Oct.csv.gz` | October 2019 | Awaiting execution |
| `2019-Nov.csv.gz` | November 2019 | Awaiting execution |
| `2019-Dec.csv.gz` | December 2019 | Awaiting execution |
| `2020-Jan.csv.gz` | January 2020 | Awaiting execution |
| `2020-Feb.csv.gz` | February 2020 | Awaiting execution |

The Python script processes the available files one month at a time and prints a summary of each file. It accepts both compressed and extracted CSV files; if both copies of a month are present, the compressed file takes precedence.

Identifier columns are loaded as strings to preserve their original values. Timestamps are parsed in UTC, while prices are checked for numeric conversion failures and negative values. These checks are diagnostic: the source files remain unchanged, and an unusual value is not automatically classified as a data error.

The Python reports contain distinct counts within each inspected file. A user, product or session may appear in more than one file, so these counts cannot be added to obtain global totals. The SQL inspection includes a separate aggregation across the available compressed files to calculate exact distinct counts for that population.

### Event distribution

| Event | Interpretation |
|:--|:--|
| `view` | The user viewed a product |
| `cart` | The user added a product to the shopping cart |
| `remove_from_cart` | The user removed a product from the shopping cart |
| `purchase` | A product purchase event was recorded |

The event distribution is a useful starting point, but raw event frequencies do not describe conversion on their own. A user can view the same product several times, add multiple products to a cart or generate several purchase events in one session.

For that reason, the main conversion analysis will be built at the session level and compared with user-level and product-level measures. The initial event counts retain missing and unexpected event labels for inspection.

### Data quality considerations

Before constructing sessions or funnels, the following issues need to be evaluated against the source data:

- Missing user or session identifiers, which may prevent reliable grouping.
- Missing product attributes, such as brand and category code, which need not make a recorded event unusable.
- Invalid or missing timestamps, which affect event ordering and elapsed-time calculations.
- Invalid or negative prices, which may affect monetary summaries.
- Identical event records, which could reflect repeated actions or duplicate logging.
- Sessions that cross a file or month boundary and events with identical timestamps.

Because the dataset does not provide a unique event identifier, identical rows cannot be assumed to be erroneous duplicates without further investigation. Any exclusion or transformation should be documented before it affects the funnel denominator.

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

An ordered session funnel requires a qualifying cart event after a view and a qualifying purchase after that cart event, all within the same session. A product-level funnel also requires the same product identifier at each stage. Events with equal timestamps need an explicit tie-handling rule because the source does not establish their order.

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
- Brand and category-code coverage must be measured before comparing groups. Missing labels should not silently exclude otherwise eligible events.
- Differences between user segments or products are observational associations. They do not establish that a specific interface change, price or marketing intervention caused conversion.

## Dataset

**eCommerce Events History in Cosmetics Shop**

The original dataset was collected by REES46 and published on Kaggle. It contains approximately 20 million anonymized events recorded over five months. The provider's published description gives the approximate scale and intended coverage; exact counts and observed date ranges will be verified by the inspection scripts.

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

## Repository structure

| Folder | Contents |
|:--|:--|
| `dataset/` | Original monthly event files, downloaded separately and excluded from Git |
| `scripts/` | Numbered Python inspection and analysis scripts |
| `sql/` | Reproducible DuckDB inspection and analysis queries |
| `reports/tables/` | Generated CSV summaries and analysis tables |
| `reports/notes/` | Metric definitions and analysis notes |
| `assets/figures/` | Reserved for analysis figures and dashboard previews |
| `powerbi/` | Reserved for Power BI reports |
| `requirements.txt` | Python project dependencies |
| `.gitignore` | Rules for excluding local source data and development artifacts |

The original event files are excluded from Git. Small aggregate reports and figures can be retained alongside the analysis code so the findings can be reviewed and reproduced.

## Maintainer

[Mehdi Hashemi](https://github.com/mehdi-hashemi-01)
