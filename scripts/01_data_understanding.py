from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "dataset"
REPORT_DIR = ROOT / "reports" / "tables"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

months = ["2019-Oct", "2019-Nov", "2019-Dec", "2020-Jan", "2020-Feb"]

expected_columns = [
    "event_time", "event_type", "product_id", "category_id",
    "category_code", "brand", "price", "user_id", "user_session",
]
id_columns = ["product_id", "category_id", "user_id", "user_session"]
event_types = ["view", "cart", "remove_from_cart", "purchase"]

files = []
for month in months:
    compressed = DATA_DIR / f"{month}.csv.gz"
    extracted = DATA_DIR / f"{month}.csv"

    # Prefer the compressed file when both copies exist.
    if compressed.exists():
        files.append(compressed)
    elif extracted.exists():
        files.append(extracted)
    else:
        print(f"Not found: {month}")

if not files:
    raise FileNotFoundError(f"Place the monthly CSV or CSV.GZ files in {DATA_DIR}")

summary = []
columns = []
missing = []
events = []
samples = []

for number, file in enumerate(files, start=1):
    print(f"\n[{number}/{len(files)}] Reading {file.name}")
    df = pd.read_csv(
        file,
        dtype={column: "string" for column in id_columns},
        low_memory=False,
    )

    absent = [column for column in expected_columns if column not in df.columns]
    if absent:
        raise ValueError(f"{file.name}: missing columns {absent}")

    times = pd.to_datetime(df["event_time"], errors="coerce", utc=True)
    prices = pd.to_numeric(df["price"], errors="coerce")
    row_count = len(df)

    print(f"Rows: {row_count:,}")
    print(f"Columns: {df.shape[1]}")
    print(df.head(5).to_string(index=False))
    df.info()
    print("\nEvent counts:")
    print(df["event_type"].value_counts(dropna=False).to_string())

    summary.append({
        "file": file.name,
        "rows": row_count,
        "columns": df.shape[1],
        "unique_users": df["user_id"].nunique(),
        "unique_sessions": df[["user_id", "user_session"]].dropna().drop_duplicates().shape[0],
        "unique_products": df["product_id"].nunique(),
        "unique_categories": df["category_id"].nunique(),
        "min_event_time_utc": times.min(),
        "max_event_time_utc": times.max(),
        "invalid_time_rows": (df["event_time"].notna() & times.isna()).sum(),
        "invalid_price_rows": (df["price"].notna() & prices.isna()).sum(),
        "negative_price_rows": (prices < 0).sum(),
        "unexpected_event_rows": (
            df["event_type"].notna() & ~df["event_type"].isin(event_types)
        ).sum(),
    })

    for column in df.columns:
        null_count = df[column].isna().sum()
        columns.append({
            "file": file.name,
            "column": column,
            "loaded_dtype": str(df[column].dtype),
        })
        missing.append({
            "file": file.name,
            "column": column,
            "missing_rows": null_count,
            "missing_pct": round(100 * null_count / row_count, 4) if row_count else 0,
        })

    for event, count in df["event_type"].value_counts(dropna=False).items():
        events.append({
            "file": file.name,
            "event_type": event,
            "event_count": count,
            "event_pct": round(100 * count / row_count, 4) if row_count else 0,
        })

    sample = df.head(5).copy()
    sample.insert(0, "source_file", file.name)
    samples.append(sample)

    del df, times, prices

summary = pd.DataFrame(summary)
event_summary = pd.DataFrame(
    events, columns=["file", "event_type", "event_count", "event_pct"]
)
total_events = event_summary.groupby("event_type", dropna=False, as_index=False)["event_count"].sum()
total_rows = int(summary["rows"].sum())
total_events["event_pct"] = (
    (100 * total_events["event_count"] / total_rows).round(4) if total_rows else 0
)

reports = {
    "01_monthly_overview.csv": summary,
    "01_column_types.csv": pd.DataFrame(columns),
    "01_missing_values.csv": pd.DataFrame(missing),
    "01_monthly_event_counts.csv": event_summary,
    "01_total_event_counts.csv": total_events,
    "01_sample_rows.csv": pd.concat(samples, ignore_index=True),
}

for name, report in reports.items():
    report.to_csv(REPORT_DIR / name, index=False)
    print(f"Saved: {name}")

print(f"\nFiles inspected: {len(files)}")
print(f"Total raw events: {total_rows:,}")
print("User, session and product counts are per file, not global totals.")
print("Data understanding completed. No raw records were changed.")
