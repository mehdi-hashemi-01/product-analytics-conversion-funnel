from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "dataset"
REPORT_DIR = ROOT / "reports" / "tables"
SQL_FILE = ROOT / "sql" / "02_data_quality.sql"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

MONTHS = ["2019-Oct", "2019-Nov", "2019-Dec", "2020-Jan", "2020-Feb"]
MEMORY_LIMIT = "4GB"
THREADS = 4

files = []

for month in MONTHS:
    compressed = DATA_DIR / f"{month}.csv.gz"
    extracted = DATA_DIR / f"{month}.csv"

    if compressed.exists():
        files.append(compressed)
    elif extracted.exists():
        files.append(extracted)
    else:
        print(f"Not found: {month}")

if not files:
    raise FileNotFoundError(f"No monthly files found in {DATA_DIR}")

print("Stage 02 - Data Quality Assessment")
print(f"Files found: {len(files)}/{len(MONTHS)}")

for file in files:
    print(f"  {file.name}")

# Use one copy per month and quote file paths for DuckDB.
file_list = "[" + ", ".join(
    "'" + file.as_posix().replace("'", "''") + "'" for file in files
) + "]"

sql = SQL_FILE.read_text(encoding="utf-8")
sql = sql.replace("'dataset/*.csv.gz'", file_list)

reports = {
    "02_quality_summary.csv": """
        SELECT source_file, row_count, core_review_rows,
            ROUND(100.0 * core_review_rows / NULLIF(row_count, 0), 6) AS core_review_pct
        FROM quality_summary
        ORDER BY source_file
    """,
    "02_quality_checks.csv": """
        SELECT * FROM quality_checks
        ORDER BY source_file, check_group, check_name
    """,
    "02_missing_values.csv": """
        SELECT source_file, check_name, row_count,
            affected_rows AS missing_rows, affected_pct AS missing_pct
        FROM quality_checks
        WHERE check_group = 'missing'
        ORDER BY source_file, check_name
    """,
    "02_duplicate_summary.csv": """
        SELECT * FROM quality_duplicate_summary ORDER BY source_file
    """,
    "02_session_checks.csv": "SELECT * FROM quality_session_summary",
    "02_issue_examples.csv": "SELECT * FROM quality_issue_examples",
}

steps = [
    "Set UTC timezone",
    "Load raw event files",
    "Define quality checks",
    "Count affected rows",
    "Build check report",
    "Check identical records within and across files",
    "Group valid session pairs",
    "Check session IDs, file boundaries and timestamp ties",
    "Collect diagnostic examples",
]

# Temporary storage is removed after the reports have been exported.
with TemporaryDirectory(prefix="quality_", dir=DATA_DIR) as temp_dir:
    database = Path(temp_dir) / "quality.duckdb"
    conn = duckdb.connect(str(database))

    try:
        conn.execute(f"SET memory_limit = '{MEMORY_LIMIT}'")
        conn.execute(f"SET threads = {THREADS}")
        conn.execute("SET preserve_insertion_order = false")

        statements = conn.extract_statements(sql)

        # The final SELECT statements are for interactive SQL use.
        for index, statement in enumerate(statements[:len(steps)]):
            print(f"[{index + 1:02d}/{len(steps):02d}] {steps[index]}", flush=True)
            conn.execute(statement.query)

        raw_count = conn.execute("SELECT COUNT(*) FROM quality_raw").fetchone()[0]
        summary_count = conn.execute("""
            SELECT row_count FROM quality_summary WHERE source_file = 'ALL_FILES'
        """).fetchone()[0]

        monthly_count = conn.execute("""
            SELECT COALESCE(SUM(row_count), 0)
            FROM quality_summary
            WHERE source_file <> 'ALL_FILES'
        """).fetchone()[0]

        if raw_count != summary_count or raw_count != monthly_count:
            raise ValueError("Raw and report row counts do not match.")

        print("\nExporting reports...")
        for filename, query in reports.items():
            report = conn.execute(query).df()
            report.to_csv(REPORT_DIR / filename, index=False)
            print(f"Saved: {filename}")

        print("\nOverall quality summary")
        print(conn.execute(reports["02_quality_summary.csv"]).df().to_string(index=False))

        print("\nIdentical records")
        print(conn.execute(reports["02_duplicate_summary.csv"]).df().to_string(index=False))

        print("\nSession checks")
        print(conn.execute(reports["02_session_checks.csv"]).df().T.to_string(header=False))

        print(f"\nRaw rows reconciled: {raw_count:,}")
        print("Data quality assessment completed.")
        print("No source records were deleted or changed.")
    finally:
        conn.close()
