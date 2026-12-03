# Product Analytics & Conversion Funnel

A product analytics project based on clickstream data from an online cosmetics store. The main goal is to understand how visitors interact with products, where they leave the purchase journey, and which behaviors are associated with conversion and repeat visits.

**Python · SQL (DuckDB) · Pandas · Power BI (planned)**

## Business questions

- Where do visitors drop out of the product-to-purchase funnel?
- Which products receive attention but rarely convert?
- How does conversion vary across sessions, brands, categories and periods?
- How do new and returning observed users differ?
- How often do users return or make another purchase?
- Which findings are worth testing with an experiment?

## Dataset

The [eCommerce Events History in Cosmetics Shop](https://www.kaggle.com/datasets/mkechinov/ecommerce-events-history-in-cosmetics-shop) dataset was provided by [REES46](https://rees46.com/en/datasets). It contains approximately 20 million anonymized events from October 2019 through February 2020.

Each row represents a product-related event. Download the monthly files from the original provider and keep them in `dataset/`.

| File | Download |
| --- | --- |
| 2019-Oct.csv.gz | [CSV.GZ](https://data.rees46.com/datasets/cosmetics/2019-Oct.csv.gz) |
| 2019-Nov.csv.gz | [CSV.GZ](https://data.rees46.com/datasets/cosmetics/2019-Nov.csv.gz) |
| 2019-Dec.csv.gz | [CSV.GZ](https://data.rees46.com/datasets/cosmetics/2019-Dec.csv.gz) |
| 2020-Jan.csv.gz | [CSV.GZ](https://data.rees46.com/datasets/cosmetics/2020-Jan.csv.gz) |
| 2020-Feb.csv.gz | [CSV.GZ](https://data.rees46.com/datasets/cosmetics/2020-Feb.csv.gz) |

| Column | Description |
| --- | --- |
| event_time | Time of the event (UTC) |
| event_type | View, cart, remove_from_cart or purchase |
| product_id | Product identifier |
| category_id | Category identifier |
| category_code | Category label, when available |
| brand | Product brand, when available |
| price | Recorded product price |
| user_id | Anonymous user identifier |
| user_session | Session identifier |

## Analysis approach

The main funnel follows product views, cart additions and purchases. Conversion rates will use explicitly defined user or session denominators rather than raw event counts. A strict ordered funnel will require the stages to occur in sequence within the same session; product-level paths will also require the same product.

Cart removals are a separate behavioral signal. They do not automatically mean a session was abandoned. Repeat visits and retention are measured within the observed period.

The dataset does not identify checkout steps, payment failures, acquisition channels, or individual order IDs. Purchase-event value and purchase-session value can be studied, but they are not verified net revenue or order totals. First observed visits are not necessarily first-ever visits.

## Project structure

```text
product-analytics-conversion-funnel/
├── dataset/           # Monthly raw data (not tracked)
├── scripts/           # Numbered Python analyses
│   └── 01_data_understanding.py
├── sql/               # SQL queries
│   └── 01_data_understanding.sql
├── assets/
│   └── figures/       # Analysis charts
├── reports/
│   ├── tables/        # CSV results
│   └── notes/         # Analysis notes
├── powerbi/           # Dashboard files
├── .gitignore
├── requirements.txt
└── README.md
```

## Getting started

1. Download one or more monthly files into `dataset/`. Keep the original .csv.gz files for the SQL queries; Python also accepts extracted .csv files.
2. Install the dependencies:

```bash
pip install -r requirements.txt
```

3. Run the first script from the project directory (or run it directly in PyCharm):

```bash
python scripts/01_data_understanding.py
```

The Python script processes files one month at a time. It reports basic counts, missing values, observed data types, event distributions and timestamp coverage without changing or cleaning the source files.

To run the SQL version, install the DuckDB CLI separately and run `duckdb` from the project directory, then enter:

```sql
.read sql/01_data_understanding.sql
```

## Analysis

### 01 — Data understanding

The initial inspection is implemented in [Python](scripts/01_data_understanding.py) and [SQL](sql/01_data_understanding.sql). The script exports:

| Output | Contents |
| --- | --- |
| 01_monthly_overview.csv | Monthly row counts, distinct IDs, timestamp range and parsing checks |
| 01_column_types.csv | Loaded pandas data types |
| 01_missing_values.csv | Missing values by file and column |
| 01_monthly_event_counts.csv | Event distribution within each file |
| 01_total_event_counts.csv | Event distribution across inspected files |
| 01_sample_rows.csv | First five records from each inspected file |

The results are written to `reports/tables/`. Distinct users, sessions and products reported per file should not be added across months.

No raw dataset has been analyzed for this initial repository version. Results and charts will be added after the scripts have been run on the downloaded files.

## Credits

The dataset was collected by REES46. See the [original dataset page](https://www.kaggle.com/datasets/mkechinov/ecommerce-events-history-in-cosmetics-shop) and [REES46](https://rees46.com/en/datasets) for attribution and usage information.
