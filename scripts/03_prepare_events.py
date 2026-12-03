from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "dataset"
PROCESSED_DIR = DATA_DIR / "processed"
REPORT_DIR = ROOT / "reports" / "tables"
SQL_FILE = ROOT / "sql" / "03_prepare_events.sql"

MONTHS = ["2019-Oct", "2019-Nov", "2019-Dec", "2020-Jan", "2020-Feb"]
MEMORY_LIMIT = "4GB"
THREADS = 4

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

files = []
for month in MONTHS:
    compressed = DATA_DIR / f"{month}.csv.gz"
    extracted = DATA_DIR / f"{month}.csv"

    if compressed.exists():
        files.append(compressed)
    elif extracted.exists():
        files.append(extracted)

if not files:
    raise FileNotFoundError(f"No monthly files found in {DATA_DIR}")

baseline_files = [
    "02_quality_summary.csv",
    "02_duplicate_summary.csv",
    "02_quality_checks.csv",
    "02_session_checks.csv",
]

for filename in baseline_files:
    if not (REPORT_DIR / filename).exists():
        raise FileNotFoundError(
            f"Missing {filename}. Run 02_check_data_quality.py first."
        )

quality_baseline = pd.read_csv(REPORT_DIR / baseline_files[0])
duplicate_baseline = pd.read_csv(REPORT_DIR / baseline_files[1])
check_baseline = pd.read_csv(REPORT_DIR / baseline_files[2])
session_baseline = pd.read_csv(REPORT_DIR / baseline_files[3])

# Match the same month even if a CSV was compressed after stage 02.
def file_key(filename):
    return str(filename).split(".")[0]


for report in [quality_baseline, duplicate_baseline, check_baseline]:
    report["file_key"] = report["source_file"].map(file_key)

expected_files = set(quality_baseline["file_key"]) - {"ALL_FILES"}
current_files = {file_key(file.name) for file in files}

if expected_files != current_files:
    raise ValueError(
        "The source months differ from stage 02. "
        "Run the quality assessment again with the same files."
    )

flags = [
    "missing_time", "missing_event_type", "missing_product", "missing_category",
    "missing_category_code", "missing_brand", "missing_price", "missing_user",
    "missing_session", "invalid_time", "outside_file_month", "unexpected_event_type",
    "invalid_product_id", "invalid_category_id", "invalid_user_id",
    "session_outer_whitespace", "invalid_price", "negative_price", "zero_price",
]

# Reject incomplete or repeated baseline rows before touching the source data.
expected_scopes = current_files | {"ALL_FILES"}

for report in [quality_baseline, duplicate_baseline]:
    if set(report["file_key"]) != expected_scopes or report["file_key"].duplicated().any():
        raise ValueError("Incomplete stage 02 summary. Run stage 02 again.")

expected_checks = {(scope, flag) for scope in expected_scopes for flag in flags}
received_checks = set(zip(check_baseline["file_key"], check_baseline["check_name"]))

if received_checks != expected_checks or len(check_baseline) != len(expected_checks):
    raise ValueError("Incomplete stage 02 quality checks. Run stage 02 again.")

if len(session_baseline) != 1:
    raise ValueError("Invalid stage 02 session summary. Run stage 02 again.")

print("Stage 03 - Data Preparation & Cleaning")
print(f"Files found: {len(files)}/{len(MONTHS)}")
for file in files:
    print(f"  {file.name}")


def sql_path(path):
    return "'" + path.as_posix().replace("'", "''") + "'"


file_list = "[" + ", ".join(sql_path(file) for file in files) + "]"
sql = SQL_FILE.read_text(encoding="utf-8").replace("'dataset/*.csv.gz'", file_list)

validation = []


def add_check(name, expected, actual):
    expected = int(expected)
    actual = int(actual)
    validation.append({
        "check_name": name,
        "expected": expected,
        "actual": actual,
        "difference": actual - expected,
        "status": "PASS" if actual == expected else "FAIL",
    })


def sum_where(condition):
    return (
        "COALESCE(SUM(event_multiplicity) FILTER "
        f"(WHERE {condition}), 0)::BIGINT"
    )


# All large working tables and the candidate Parquet file remain temporary.
with TemporaryDirectory(prefix="prepare_", dir=DATA_DIR) as temp_dir:
    temp_dir = Path(temp_dir)
    database = temp_dir / "prepare.duckdb"
    candidate = temp_dir / "events.parquet"
    conn = duckdb.connect(str(database))

    try:
        conn.execute(f"SET memory_limit = '{MEMORY_LIMIT}'")
        conn.execute(f"SET threads = {THREADS}")
        conn.execute("SET preserve_insertion_order = false")

        statements = conn.extract_statements(sql)

        print("[01/08] Grouping identical source records...", flush=True)
        for statement in statements[:2]:
            conn.execute(statement.query)

        input_totals = conn.execute("""
            SELECT COUNT(*) AS prepared_rows,
                COALESCE(SUM(event_multiplicity), 0)::BIGINT AS raw_rows
            FROM event_groups
        """).fetchone()

        print(f"  Raw event records: {input_totals[1]:,}")
        print(f"  Distinct records within files: {input_totals[0]:,}")

        print("[02/08] Preparing typed fields, time features and quality flags...", flush=True)
        conn.execute(statements[2].query)

        print("[03/08] Writing compressed Parquet...", flush=True)
        conn.execute(f"""
            COPY (SELECT * FROM prepared_events)
            TO {sql_path(candidate)}
            (FORMAT PARQUET, COMPRESSION ZSTD, ROW_GROUP_SIZE 100000)
        """)

        # Read the saved file back, so all following checks test the actual export.
        conn.execute(f"""
            CREATE TEMP VIEW events AS
            SELECT * FROM read_parquet({sql_path(candidate)})
        """)

        print("[04/08] Summarizing prepared records...", flush=True)
        summary = conn.execute(f"""
            SELECT
                COALESCE(source_file, 'ALL_FILES') AS source_file,
                COALESCE(SUM(event_multiplicity), 0)::BIGINT AS raw_rows,
                COUNT(*) AS prepared_rows,
                COALESCE(SUM(event_multiplicity - 1), 0)::BIGINT AS extra_rows,
                COUNT(*) FILTER (WHERE event_multiplicity > 1) AS repeated_groups,
                {sum_where("event_multiplicity > 1")} AS rows_in_repeated_groups,
                {sum_where("user_event_eligible")} AS user_eligible_raw_rows,
                {sum_where("session_event_eligible")} AS session_eligible_raw_rows,
                {sum_where("core_review")} AS core_review_raw_rows,
                {sum_where("price_eligible")} AS price_eligible_raw_rows,
                {sum_where("purchase_value_eligible")} AS purchase_value_eligible_raw_rows,
                COUNT(*) FILTER (WHERE user_event_eligible) AS user_eligible_prepared_rows,
                COUNT(*) FILTER (WHERE session_event_eligible) AS session_eligible_prepared_rows
            FROM events
            GROUP BY GROUPING SETS ((source_file), ())
            ORDER BY source_file
        """).df()

        summary["extra_row_pct"] = (
            100 * summary["extra_rows"] / summary["raw_rows"].replace(0, float("nan"))
        ).round(6)
        summary["session_eligible_pct"] = (
            100 * summary["session_eligible_raw_rows"] /
            summary["raw_rows"].replace(0, float("nan"))
        ).round(6)
        summary["file_key"] = summary["source_file"].map(file_key)

        print("[05/08] Building quality and event profiles...", flush=True)
        # Compute all weighted and distinct quality counts in one scan.
        expressions = []
        for flag in flags:
            expressions.append(f"{sum_where(flag)} AS raw_{flag}")
            expressions.append(f"COUNT(*) FILTER (WHERE {flag}) AS distinct_{flag}")

        flag_counts = conn.execute(f"""
            SELECT COALESCE(source_file, 'ALL_FILES') AS source_file,
                {", ".join(expressions)}
            FROM events
            GROUP BY GROUPING SETS ((source_file), ())
            ORDER BY source_file
        """).df()

        profiles = []
        for _, row in flag_counts.iterrows():
            for flag in flags:
                profiles.append({
                    "source_file": row["source_file"],
                    "check_name": flag,
                    "raw_affected_rows": int(row[f"raw_{flag}"]),
                    "prepared_affected_rows": int(row[f"distinct_{flag}"]),
                })

        profile = pd.DataFrame(profiles)
        profile = profile.merge(
            summary[["source_file", "raw_rows", "prepared_rows"]],
            on="source_file",
            validate="many_to_one",
        )
        profile["raw_affected_pct"] = (
            100 * profile["raw_affected_rows"] /
            profile["raw_rows"].replace(0, float("nan"))
        ).round(6)
        profile["prepared_affected_pct"] = (
            100 * profile["prepared_affected_rows"] /
            profile["prepared_rows"].replace(0, float("nan"))
        ).round(6)
        profile["file_key"] = profile["source_file"].map(file_key)

        event_counts = conn.execute(f"""
            SELECT
                COALESCE(source_file, 'ALL_FILES') AS source_file,
                event_type,
                COALESCE(SUM(event_multiplicity), 0)::BIGINT AS raw_events,
                COUNT(*) AS distinct_records,
                COALESCE(SUM(event_multiplicity - 1), 0)::BIGINT AS extra_rows,
                {sum_where("session_event_eligible")} AS session_eligible_raw_events,
                {sum_where("missing_session")} AS missing_session_raw_events,
                {sum_where("negative_price")} AS negative_price_raw_events,
                {sum_where("zero_price")} AS zero_price_raw_events,
                {sum_where("price_eligible")} AS price_eligible_raw_events
            FROM events
            GROUP BY GROUPING SETS ((source_file, event_type), (event_type))
            ORDER BY source_file, raw_events DESC
        """).df()

        event_counts["extra_row_pct"] = (
            100 * event_counts["extra_rows"] /
            event_counts["raw_events"].replace(0, float("nan"))
        ).round(6)
        event_counts["zero_price_pct"] = (
            100 * event_counts["zero_price_raw_events"] /
            event_counts["raw_events"].replace(0, float("nan"))
        ).round(6)

        print("[06/08] Checking session key coverage...", flush=True)
        sessions = conn.execute("""
            WITH pairs AS (
                SELECT user_id, user_session,
                    MIN(source_file) <> MAX(source_file) AS crosses_files
                FROM events
                WHERE session_key_valid
                GROUP BY user_id, user_session
            ),
            reused AS (
                SELECT user_session
                FROM pairs
                GROUP BY user_session
                HAVING COUNT(*) > 1
            )
            SELECT
                (SELECT COUNT(*) FROM pairs) AS valid_session_pairs,
                (SELECT COUNT(DISTINCT user_session) FROM pairs) AS distinct_session_labels,
                (SELECT COUNT(*) FROM pairs WHERE crosses_files) AS cross_file_session_pairs,
                (SELECT COUNT(*) FROM reused) AS session_labels_with_multiple_users
        """).df()

        # The 03 checks reconcile weighted counts to the real 02 baseline.
        print("[07/08] Validating export against stage 02...", flush=True)
        overall = summary.loc[summary["file_key"] == "ALL_FILES"].iloc[0]

        add_check("parquet_row_count", input_totals[0], overall["prepared_rows"])
        add_check("parquet_weighted_row_count", input_totals[1], overall["raw_rows"])
        add_check(
            "raw_rows_equal_distinct_plus_extra",
            overall["raw_rows"],
            overall["prepared_rows"] + overall["extra_rows"],
        )
        add_check(
            "monthly_weighted_rows",
            overall["raw_rows"],
            summary.loc[summary["file_key"] != "ALL_FILES", "raw_rows"].sum(),
        )
        add_check(
            "event_type_weighted_rows",
            overall["raw_rows"],
            event_counts.loc[event_counts["source_file"] == "ALL_FILES", "raw_events"].sum(),
        )
        add_check(
            "event_type_distinct_rows",
            overall["prepared_rows"],
            event_counts.loc[event_counts["source_file"] == "ALL_FILES", "distinct_records"].sum(),
        )
        add_check(
            "session_eligibility_partition",
            overall["raw_rows"],
            overall["session_eligible_raw_rows"] + overall["core_review_raw_rows"],
        )

        invalid_flags = conn.execute("""
            SELECT
                COUNT(*) FILTER (WHERE event_multiplicity IS NULL OR event_multiplicity < 1),
                COUNT(*) FILTER (WHERE session_event_eligible AND session_key IS NULL),
                COUNT(*) FILTER (WHERE NOT session_key_valid AND session_key IS NOT NULL),
                COUNT(*) FILTER (WHERE session_event_eligible AND NOT user_event_eligible),
                COUNT(*) FILTER (WHERE price_eligible AND (price IS NULL OR price < 0)),
                COUNT(*) FILTER (WHERE NOT missing_time AND NOT invalid_time AND event_time IS NULL),
                COUNT(*) FILTER (WHERE source_month IS NULL)
            FROM events
        """).fetchone()

        for name, actual in zip([
            "invalid_multiplicity",
            "eligible_session_without_key",
            "invalid_session_with_key",
            "session_eligible_but_user_ineligible",
            "eligible_price_invalid",
            "valid_time_not_preserved",
            "missing_source_month",
        ], invalid_flags):
            add_check(name, 0, actual)

        summary_by_file = summary.set_index("file_key")
        for _, row in quality_baseline.iterrows():
            scope = row["file_key"]
            actual = summary_by_file.loc[scope]
            add_check(f"{scope}:raw_rows", row["row_count"], actual["raw_rows"])
            add_check(f"{scope}:core_review_rows", row["core_review_rows"],
                      actual["core_review_raw_rows"])

        # Stage 02 reports global extra copies across all files. The prepared
        # grain preserves file lineage, so compare within-file controls first.
        monthly_duplicates = duplicate_baseline[
            duplicate_baseline["file_key"] != "ALL_FILES"
        ]

        for _, row in monthly_duplicates.iterrows():
            scope = row["file_key"]
            actual = summary_by_file.loc[scope]
            add_check(f"{scope}:extra_rows", row["extra_rows"], actual["extra_rows"])
            add_check(f"{scope}:duplicate_groups", row["duplicate_groups"],
                      actual["repeated_groups"])
            add_check(f"{scope}:rows_in_duplicate_groups", row["rows_in_duplicate_groups"],
                      actual["rows_in_repeated_groups"])

        add_check(
            "ALL_FILES:within_file_extra_rows",
            monthly_duplicates["extra_rows"].sum(),
            overall["extra_rows"],
        )

        global_duplicates = duplicate_baseline[
            duplicate_baseline["file_key"] == "ALL_FILES"
        ].iloc[0]

        if int(global_duplicates["cross_file_groups"]) == 0:
            add_check("ALL_FILES:distinct_source_records",
                      int(global_duplicates["row_count"]) - int(global_duplicates["extra_rows"]),
                      overall["prepared_rows"])
        else:
            print("  Note: cross-file identical groups exist in stage 02.")
            print("  Distinct prepared rows preserve file lineage; they are not globally deduplicated.")

        profile_by_file = profile.set_index(["file_key", "check_name"])
        for _, row in check_baseline.iterrows():
            scope = row["file_key"]
            flag = row["check_name"]
            actual = profile_by_file.loc[(scope, flag), "raw_affected_rows"]
            add_check(f"{scope}:{flag}", row["affected_rows"], actual)

        for column in sessions.columns:
            add_check(column, session_baseline.iloc[0][column], sessions.iloc[0][column])

        validation_report = pd.DataFrame(validation)
        failures = validation_report[validation_report["status"] == "FAIL"]

        # Keep the diagnostic report even when validation prevents publication.
        validation_report.to_csv(REPORT_DIR / "03_validation.csv", index=False)

        if not failures.empty:
            print(failures.to_string(index=False))
            raise ValueError(
                "Stage 03 reconciliation failed. Existing processed data was not replaced."
            )

        print(f"  Passed: {len(validation_report)}/{len(validation_report)} checks")

        print("[08/08] Publishing prepared dataset and reports...", flush=True)
        schema = conn.execute("DESCRIBE events").df()
        parquet_size_mb = round(candidate.stat().st_size / (1024 ** 2), 2)

        reports = {
            "03_preparation_summary.csv": summary.drop(columns="file_key"),
            "03_quality_profile.csv": profile.drop(columns="file_key"),
            "03_event_type_counts.csv": event_counts,
            "03_session_coverage.csv": sessions,
            "03_schema.csv": schema,
            "03_dataset_info.csv": pd.DataFrame([{
                "file": "events.parquet",
                "source_files": len(files),
                "raw_events": int(overall["raw_rows"]),
                "prepared_rows": int(overall["prepared_rows"]),
                "file_size_mb": parquet_size_mb,
                "grain": "one row per identical source-field group per file",
                "weight_column": "event_multiplicity",
            }]),
        }

        # Save the small reports in temporary storage before publication.
        for filename, report in reports.items():
            report.to_csv(temp_dir / filename, index=False)

        # Close file readers before replacing the output on Windows.
        conn.close()
        conn = None

        output = PROCESSED_DIR / "events.parquet"
        candidate.replace(output)

        for filename in reports:
            (temp_dir / filename).replace(REPORT_DIR / filename)
            print(f"Saved: {filename}")

        print("\nPreparation summary")
        print(summary[[
            "source_file", "raw_rows", "prepared_rows",
            "extra_rows", "session_eligible_raw_rows",
        ]].to_string(index=False))
        print(f"\nParquet: {output}")
        print(f"Parquet size: {parquet_size_mb:,.2f} MB")
        print("Data preparation completed. Raw source files remain unchanged.")

    finally:
        if conn is not None:
            conn.close()
