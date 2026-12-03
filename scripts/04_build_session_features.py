from pathlib import Path
from tempfile import TemporaryDirectory
import math

import duckdb
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "dataset"
PROCESSED_DIR = DATA_DIR / "processed"
REPORT_DIR = ROOT / "reports" / "tables"
SQL_FILE = ROOT / "sql" / "04_session_features.sql"
EVENT_FILE = PROCESSED_DIR / "events.parquet"
SESSION_FILE = PROCESSED_DIR / "sessions.parquet"

MEMORY_LIMIT = "4GB"
THREADS = 4
SESSION_PARTITIONS = 16

REPORT_DIR.mkdir(parents=True, exist_ok=True)

baseline_files = [
    "03_preparation_summary.csv",
    "03_event_type_counts.csv",
    "03_session_coverage.csv",
    "03_validation.csv",
]

if not EVENT_FILE.is_file():
    raise FileNotFoundError(f"Missing {EVENT_FILE}. Run 03_prepare_events.py first.")

for name in baseline_files:
    if not (REPORT_DIR / name).is_file():
        raise FileNotFoundError(f"Missing {name}. Run 03_prepare_events.py first.")

preparation = pd.read_csv(REPORT_DIR / baseline_files[0])
event_baseline = pd.read_csv(REPORT_DIR / baseline_files[1], keep_default_na=False)
session_baseline = pd.read_csv(REPORT_DIR / baseline_files[2])
previous_validation = pd.read_csv(REPORT_DIR / baseline_files[3])

required_checks = {
    "parquet_row_count", "parquet_weighted_row_count",
    "session_eligibility_partition", "valid_session_pairs",
    "distinct_session_labels", "cross_file_session_pairs",
    "session_labels_with_multiple_users",
}

if (
    previous_validation.empty
    or previous_validation["check_name"].duplicated().any()
    or not required_checks.issubset(previous_validation["check_name"])
    or not previous_validation["status"].eq("PASS").all()
    or not previous_validation["difference"].eq(0).all()
):
    raise ValueError("Stage 03 validation is incomplete or failed. Rerun stage 03.")

if (
    len(session_baseline) != 1
    or preparation["source_file"].duplicated().any()
    or (preparation["source_file"] == "ALL_FILES").sum() != 1
    or event_baseline.duplicated(["source_file", "event_type"]).any()
    or set(event_baseline["source_file"]) != set(preparation["source_file"])
):
    raise ValueError("Stage 03 reports are inconsistent. Rerun stage 03.")

overall = preparation.loc[preparation["source_file"] == "ALL_FILES"].iloc[0]

if int(overall["session_eligible_raw_rows"]) == 0:
    raise ValueError("No eligible session events were reported by stage 03.")

types = {
    "view": "view",
    "cart": "cart",
    "remove_from_cart": "remove",
    "purchase": "purchase",
}

validation = []


def sql_path(path):
    return "'" + path.as_posix().replace("'", "''") + "'"


def add_check(name, expected, actual, monetary=False):
    if monetary:
        expected = float(expected)
        actual = float(actual)
        passed = math.isclose(expected, actual, rel_tol=1e-10, abs_tol=0.0001)
    else:
        expected = int(expected)
        actual = int(actual)
        passed = expected == actual

    validation.append({
        "check_name": name,
        "expected": expected,
        "actual": actual,
        "difference": actual - expected,
        "status": "PASS" if passed else "FAIL",
    })


def save_validation():
    report = pd.DataFrame(validation)
    report.to_csv(REPORT_DIR / "04_validation.csv", index=False)
    return report


def stop_on_failure(message):
    report = save_validation()
    failures = report[report["status"] == "FAIL"]
    if not failures.empty:
        print(failures.to_string(index=False), flush=True)
        raise ValueError(message)


def weighted(condition):
    return (
        "COALESCE(SUM(event_multiplicity) FILTER "
        f"(WHERE {condition}), 0)::BIGINT"
    )


def sum_column(column):
    return f"COALESCE(SUM({column}), 0)::BIGINT AS {column}"


print("Stage 04 - Session Feature Engineering", flush=True)
print(f"Expected session-eligible raw events: {int(overall['session_eligible_raw_rows']):,}")
print("Session grain: one valid user-session pair across all files.", flush=True)

sql = SQL_FILE.read_text(encoding="utf-8").replace(
    "'dataset/processed/events.parquet'", sql_path(EVENT_FILE)
)

# The candidate stays temporary until all checks pass.
with TemporaryDirectory(prefix="sessions_", dir=DATA_DIR) as temp_dir:
    temp_dir = Path(temp_dir)
    candidate = temp_dir / "sessions.parquet"
    conn = duckdb.connect(str(temp_dir / "sessions.duckdb"))

    try:
        conn.execute(f"SET memory_limit = '{MEMORY_LIMIT}'")
        conn.execute(f"SET threads = {THREADS}")
        conn.execute("SET preserve_insertion_order = false")
        statements = conn.extract_statements(sql)

        print("[01/07] Checking prepared event population...", flush=True)
        for statement in statements[:2]:
            conn.execute(statement.query)

        input_summary = conn.execute(f"""
            SELECT COALESCE(source_file, 'ALL_FILES') AS source_file,
                COALESCE(SUM(event_multiplicity), 0)::BIGINT AS raw_rows,
                COUNT(*) AS prepared_rows,
                {weighted("session_event_eligible")} AS session_eligible_raw_rows,
                COUNT(*) FILTER (WHERE session_event_eligible) AS session_eligible_prepared_rows,
                {weighted("user_event_eligible")} AS user_eligible_raw_rows,
                {weighted("core_review")} AS core_review_raw_rows,
                {weighted("price_eligible")} AS price_eligible_raw_rows,
                {weighted("purchase_value_eligible")} AS purchase_value_eligible_raw_rows
            FROM events
            GROUP BY GROUPING SETS ((source_file), ())
        """).df()

        matching_files = set(preparation["source_file"]) == set(input_summary["source_file"])
        add_check("source_file_scopes_match", 1, matching_files)
        input_by_file = input_summary.set_index("source_file")
        for _, row in preparation.iterrows():
            scope = row["source_file"]
            if scope in input_by_file.index:
                for column in input_summary.columns[1:]:
                    add_check(f"input:{scope}:{column}", row[column], input_by_file.loc[scope, column])

        input_invalid = conn.execute("""
            SELECT
                COUNT(*) FILTER (WHERE event_multiplicity IS NULL OR event_multiplicity < 1),
                COUNT(*) FILTER (WHERE session_event_eligible AND
                    (session_key IS NULL OR event_time IS NULL OR product_id IS NULL
                     OR user_id IS NULL OR user_session IS NULL OR NOT session_key_valid
                     OR session_key <> user_id || ':' || user_session
                     OR NOT user_event_eligible
                     OR event_type IS NULL
                     OR event_type NOT IN ('view', 'cart', 'remove_from_cart', 'purchase'))),
                COUNT(*) FILTER (WHERE session_event_eligible IS NULL)
            FROM events
        """).fetchone()
        for name, count in zip(
            ["invalid_event_weights", "invalid_eligible_records", "null_session_eligibility"],
            input_invalid,
        ):
            add_check(name, 0, count)

        input_events = conn.execute(f"""
            SELECT COALESCE(source_file, 'ALL_FILES') AS source_file, event_type,
                {weighted("session_event_eligible")} AS eligible_raw_events,
                COUNT(*) FILTER (WHERE session_event_eligible) AS eligible_distinct_records
            FROM events
            WHERE event_type IN ('view', 'cart', 'remove_from_cart', 'purchase')
            GROUP BY GROUPING SETS ((source_file, event_type), (event_type))
        """).df()

        baseline_types = event_baseline[event_baseline["event_type"].isin(types)]
        input_event_map = {
            (row["source_file"], row["event_type"]): row
            for _, row in input_events.iterrows()
        }
        baseline_event_map = {
            (row["source_file"], row["event_type"]): row
            for _, row in baseline_types.iterrows()
        }

        for scope in preparation["source_file"]:
            for event_type in types:
                expected = baseline_event_map.get((scope, event_type))
                actual = input_event_map.get((scope, event_type))
                add_check(
                    f"input:{scope}:{event_type}:eligible_raw_events",
                    0 if expected is None else expected["session_eligible_raw_events"],
                    0 if actual is None else actual["eligible_raw_events"],
                )

        # A valid session key can exist even if all its events are ineligible.
        input_sessions = conn.execute("""
            WITH pairs AS (
                SELECT user_id, user_session,
                    COUNT(DISTINCT source_file) AS files,
                    COUNT(*) FILTER (WHERE session_event_eligible) > 0 AS has_eligible,
                    COUNT(DISTINCT source_file) FILTER (WHERE session_event_eligible) AS eligible_files
                FROM events
                WHERE session_key_valid
                GROUP BY user_id, user_session
            ), labels AS (
                SELECT user_session,
                    COUNT(*) AS pair_count,
                    COUNT(*) FILTER (WHERE files > 1) AS cross_file_pairs,
                    COUNT(*) FILTER (WHERE has_eligible) AS eligible_pairs,
                    COUNT(*) FILTER (WHERE eligible_files > 1) AS eligible_cross_file_pairs
                FROM pairs
                GROUP BY user_session
            )
            SELECT
                COALESCE(SUM(pair_count), 0)::BIGINT AS valid_session_pairs,
                COUNT(*) AS distinct_session_labels,
                COALESCE(SUM(cross_file_pairs), 0)::BIGINT AS cross_file_session_pairs,
                COUNT(*) FILTER (WHERE pair_count > 1) AS session_labels_with_multiple_users,
                COALESCE(SUM(eligible_pairs), 0)::BIGINT AS eligible_sessions,
                COUNT(*) FILTER (WHERE eligible_pairs > 0) AS eligible_distinct_session_labels,
                COALESCE(SUM(eligible_cross_file_pairs), 0)::BIGINT AS eligible_cross_file_sessions,
                COUNT(*) FILTER (WHERE eligible_pairs > 1) AS eligible_labels_with_multiple_users
            FROM labels
        """).df().iloc[0]

        for column in session_baseline.columns:
            add_check(f"input:{column}", session_baseline.iloc[0][column], input_sessions[column])

        stop_on_failure("Input differs from stage 03. Existing sessions.parquet was not replaced.")

        print("[02/07] Partitioning eligible events by user-session key...", flush=True)
        event_parts = temp_dir / "event_parts"
        session_parts = temp_dir / "session_parts"
        session_parts.mkdir()

        # Hash partitioning keeps every session together, even across months.
        # Only the columns needed by the session aggregation are materialized.
        conn.execute(f"""
            COPY (
                SELECT user_id, user_session, event_time, source_file, event_multiplicity,
                    event_type, product_id, price, price_eligible, zero_price,
                    negative_price, purchase_value_eligible, session_event_eligible,
                    HASH(user_id, user_session) % {SESSION_PARTITIONS} AS bucket
                FROM events
                WHERE session_event_eligible
            )
            TO {sql_path(event_parts)}
            (FORMAT PARQUET, COMPRESSION ZSTD, PARTITION_BY (bucket), ROW_GROUP_SIZE 100000)
        """)

        partitions = sorted(event_parts.glob("bucket=*"))
        if not partitions:
            raise ValueError("No eligible session partitions were created.")

        print("[03/07] Aggregating partitions and writing compressed Parquet...", flush=True)

        # Each partition is small enough for distinct-product aggregations.
        aggregate_sql = statements[2].query.replace("FROM events", "FROM session_input")
        for index, partition in enumerate(partitions, 1):
            conn.execute(f"""
                CREATE OR REPLACE TEMP VIEW session_input AS
                SELECT * FROM read_parquet({sql_path(partition / "*.parquet")})
            """)
            conn.execute(aggregate_sql)
            conn.execute(f"""
                COPY (SELECT * FROM session_features)
                TO {sql_path(session_parts / f"part_{index:03d}.parquet")}
                (FORMAT PARQUET, COMPRESSION ZSTD, ROW_GROUP_SIZE 100000)
            """)
            print(f"  Session partition {index}/{len(partitions)} completed.", flush=True)

        conn.execute(f"""
            COPY (
                SELECT * FROM read_parquet({sql_path(session_parts / "*.parquet")})
            )
            TO {sql_path(candidate)}
            (FORMAT PARQUET, COMPRESSION ZSTD, ROW_GROUP_SIZE 100000)
        """)
        conn.execute(f"""
            CREATE TEMP VIEW sessions AS
            SELECT * FROM read_parquet({sql_path(candidate)})
        """)

        print("[04/07] Summarizing session engagement and event presence...", flush=True)
        count_columns = [
            "raw_events", "distinct_records", "extra_events",
            "raw_view_events", "raw_cart_events", "raw_remove_events", "raw_purchase_events",
            "distinct_view_records", "distinct_cart_records", "distinct_remove_records",
            "distinct_purchase_records", "price_eligible_raw_events", "zero_price_raw_events",
            "negative_price_raw_events", "value_eligible_raw_purchase_events",
            "value_eligible_distinct_purchase_records",
        ]
        sum_expressions = ",\n".join(sum_column(column) for column in count_columns)

        session_stats = conn.execute(f"""
            SELECT session_month,
                COUNT(*) AS sessions,
                COUNT(DISTINCT user_id) AS distinct_users,
                {sum_expressions},
                COUNT(*) FILTER (WHERE spans_source_files) AS cross_file_sessions,
                COUNT(*) FILTER (WHERE raw_events = 1) AS single_raw_event_sessions,
                COUNT(*) FILTER (WHERE distinct_records = 1) AS single_distinct_record_sessions,
                COUNT(*) FILTER (WHERE duration_seconds = 0) AS zero_duration_sessions,
                COUNT(*) FILTER (WHERE has_view) AS view_sessions,
                COUNT(*) FILTER (WHERE has_cart) AS cart_sessions,
                COUNT(*) FILTER (WHERE has_remove) AS remove_sessions,
                COUNT(*) FILTER (WHERE has_purchase) AS purchase_sessions,
                COUNT(*) FILTER (WHERE cart_without_purchase) AS cart_without_purchase_sessions,
                AVG(raw_events) AS avg_raw_events_per_session,
                AVG(distinct_records) AS avg_distinct_records_per_session,
                AVG(distinct_products) AS avg_distinct_products_per_session,
                AVG(duration_seconds) AS avg_duration_seconds,
                MEDIAN(duration_seconds) AS median_duration_seconds,
                QUANTILE_CONT(duration_seconds, 0.90) AS p90_duration_seconds,
                QUANTILE_CONT(duration_seconds, 0.99) AS p99_duration_seconds,
                MAX(duration_seconds) AS max_duration_seconds,
                COALESCE(SUM(raw_purchase_event_value), 0) AS raw_purchase_event_value,
                COALESCE(SUM(distinct_purchase_record_value), 0) AS distinct_purchase_record_value
            FROM sessions
            GROUP BY GROUPING SETS ((session_month), ())
            ORDER BY session_month NULLS LAST
        """).df()

        # Monthly session counts are assigned to the first observed event month.
        session_stats["purchase_session_pct"] = (
            100 * session_stats["purchase_sessions"] / session_stats["sessions"]
        )
        session_stats["zero_duration_pct"] = (
            100 * session_stats["zero_duration_sessions"] / session_stats["sessions"]
        )
        summary = session_stats[session_stats["session_month"].isna()].drop(
            columns="session_month"
        ).reset_index(drop=True)
        monthly = session_stats[session_stats["session_month"].notna()].copy()
        monthly["session_month"] = pd.to_datetime(monthly["session_month"]).dt.strftime("%Y-%m")
        total = summary.iloc[0]
        print(f"  Sessions: {int(total['sessions']):,}", flush=True)

        print("[05/07] Building duration, activity and presence distributions...", flush=True)
        duration = conn.execute("""
            WITH bucketed AS (
                SELECT *, CASE
                    WHEN duration_seconds = 0 THEN 1
                    WHEN duration_seconds <= 10 THEN 2
                    WHEN duration_seconds <= 60 THEN 3
                    WHEN duration_seconds <= 300 THEN 4
                    WHEN duration_seconds <= 900 THEN 5
                    WHEN duration_seconds <= 1800 THEN 6
                    ELSE 7 END AS bucket_order
                FROM sessions
            )
            SELECT bucket_order,
                COUNT(*) AS sessions,
                COUNT(*) FILTER (WHERE has_purchase) AS purchase_sessions,
                COALESCE(SUM(raw_events), 0)::BIGINT AS raw_events,
                COALESCE(SUM(distinct_records), 0)::BIGINT AS distinct_records
            FROM bucketed GROUP BY bucket_order ORDER BY bucket_order
        """).df()
        duration_labels = [
            "0 sec", "(0, 10] sec", "(10, 60] sec", "(1, 5] min",
            "(5, 15] min", "(15, 30] min", ">30 min",
        ]
        bins = pd.DataFrame({"bucket_order": range(1, 8), "duration_bucket": duration_labels})
        duration = bins.merge(duration, on="bucket_order", how="left")
        for column in ["sessions", "purchase_sessions", "raw_events", "distinct_records"]:
            duration[column] = duration[column].fillna(0).astype("int64")

        activity = conn.execute("""
            WITH counts AS (
                SELECT 'raw_events' AS count_basis, raw_events AS event_count FROM sessions
                UNION ALL
                SELECT 'distinct_records', distinct_records FROM sessions
            ), bucketed AS (
                SELECT count_basis, CASE
                    WHEN event_count = 1 THEN 1
                    WHEN event_count <= 3 THEN 2
                    WHEN event_count <= 5 THEN 3
                    WHEN event_count <= 10 THEN 4
                    WHEN event_count <= 20 THEN 5
                    ELSE 6 END AS bucket_order
                FROM counts
            )
            SELECT count_basis, bucket_order, COUNT(*) AS sessions
            FROM bucketed
            GROUP BY count_basis, bucket_order
            ORDER BY count_basis, bucket_order
        """).df()
        activity_labels = ["1", "2–3", "4–5", "6–10", "11–20", "21+"]
        activity_bins = pd.DataFrame([
            {"count_basis": basis, "bucket_order": i, "event_count_bucket": label}
            for basis in ["raw_events", "distinct_records"]
            for i, label in enumerate(activity_labels, 1)
        ])
        activity = activity_bins.merge(activity, on=["count_basis", "bucket_order"], how="left")
        activity["sessions"] = activity["sessions"].fillna(0).astype("int64")

        presence = conn.execute("""
            SELECT has_view, has_cart, has_remove, has_purchase,
                COUNT(*) AS sessions,
                COALESCE(SUM(raw_events), 0)::BIGINT AS raw_events,
                COALESCE(SUM(distinct_records), 0)::BIGINT AS distinct_records
            FROM sessions
            GROUP BY has_view, has_cart, has_remove, has_purchase
            ORDER BY sessions DESC, has_view DESC, has_cart DESC, has_remove DESC, has_purchase DESC
        """).df()

        presence["event_presence"] = presence.apply(
            lambda row: " + ".join(
                label for flag, label in [
                    ("has_view", "View"), ("has_cart", "Cart"),
                    ("has_remove", "Remove"), ("has_purchase", "Purchase")
                ] if row[flag]
            ) or "None", axis=1
        )

        for report in [duration, activity, presence]:
            report["session_pct"] = 100 * report["sessions"] / int(total["sessions"])

        duration["purchase_session_pct"] = (
            100 * duration["purchase_sessions"] / duration["sessions"].replace(0, float("nan"))
        )

        print("[06/07] Validating the exported session dataset...", flush=True)
        output_coverage = conn.execute("""
            WITH labels AS (
                SELECT user_session,
                    COUNT(*) AS pairs,
                    COUNT(DISTINCT user_id) AS users
                FROM sessions GROUP BY user_session
            )
            SELECT COUNT(*) AS distinct_labels,
                COUNT(*) FILTER (WHERE users > 1) AS reused_labels,
                COALESCE(SUM(pairs - users), 0)::BIGINT AS duplicate_pairs
            FROM labels
        """).df().iloc[0]

        expected_eligible = conn.execute(f"""
            SELECT COUNT(DISTINCT user_id) AS distinct_users,
                {weighted("session_event_eligible AND price_eligible")} AS price_eligible_raw_events,
                {weighted("session_event_eligible AND zero_price")} AS zero_price_raw_events,
                {weighted("session_event_eligible AND negative_price")} AS negative_price_raw_events,
                {weighted("session_event_eligible AND purchase_value_eligible")} AS value_eligible_raw_purchase_events,
                COUNT(*) FILTER (WHERE session_event_eligible AND purchase_value_eligible)
                    AS value_eligible_distinct_purchase_records,
                COALESCE(SUM(price * event_multiplicity) FILTER
                    (WHERE session_event_eligible AND purchase_value_eligible), 0) AS raw_purchase_event_value,
                COALESCE(SUM(price) FILTER
                    (WHERE session_event_eligible AND purchase_value_eligible), 0) AS distinct_purchase_record_value
            FROM events WHERE session_event_eligible
        """).df().iloc[0]

        add_check("eligible_session_count", input_sessions["eligible_sessions"], total["sessions"])
        add_check("eligible_distinct_session_labels",
                  input_sessions["eligible_distinct_session_labels"], output_coverage["distinct_labels"])
        add_check("eligible_shared_session_labels",
                  input_sessions["eligible_labels_with_multiple_users"], output_coverage["reused_labels"])
        add_check("duplicate_user_session_pairs", 0, output_coverage["duplicate_pairs"])
        add_check("eligible_cross_file_sessions",
                  input_sessions["eligible_cross_file_sessions"], total["cross_file_sessions"])
        add_check("eligible_weighted_events", overall["session_eligible_raw_rows"], total["raw_events"])
        add_check("eligible_distinct_records", overall["session_eligible_prepared_rows"], total["distinct_records"])
        add_check("extra_event_reconciliation", total["raw_events"] - total["distinct_records"], total["extra_events"])

        for event_type, short in types.items():
            row = input_event_map.get(("ALL_FILES", event_type))
            add_check(f"session_raw_{short}_events",
                      0 if row is None else row["eligible_raw_events"], total[f"raw_{short}_events"])
            add_check(f"session_distinct_{short}_records",
                      0 if row is None else row["eligible_distinct_records"], total[f"distinct_{short}_records"])

        for column in expected_eligible.index:
            add_check(f"session_{column}", expected_eligible[column], total[column],
                      monetary=column.endswith("_value"))

        for column in [
            "sessions", *count_columns, "cross_file_sessions", "single_raw_event_sessions",
            "single_distinct_record_sessions", "zero_duration_sessions", "view_sessions",
            "cart_sessions", "remove_sessions", "purchase_sessions", "cart_without_purchase_sessions",
        ]:
            add_check(f"monthly:{column}", total[column], monthly[column].sum())
        for column in ["raw_purchase_event_value", "distinct_purchase_record_value"]:
            add_check(f"monthly:{column}", total[column], monthly[column].sum(), monetary=True)

        for column in ["sessions", "raw_events", "distinct_records", "purchase_sessions"]:
            add_check(f"duration:{column}", total[column], duration[column].sum())
        for basis in ["raw_events", "distinct_records"]:
            add_check(f"activity:{basis}:sessions", total["sessions"],
                      activity.loc[activity["count_basis"] == basis, "sessions"].sum())
        for column in ["sessions", "raw_events", "distinct_records"]:
            add_check(f"presence:{column}", total[column], presence[column].sum())
        for flag, column in [("has_view", "view_sessions"), ("has_cart", "cart_sessions"),
                             ("has_remove", "remove_sessions"), ("has_purchase", "purchase_sessions")]:
            add_check(f"presence:{column}", total[column], presence.loc[presence[flag], "sessions"].sum())
        add_check("presence:cart_without_purchase_sessions", total["cart_without_purchase_sessions"],
                  presence.loc[presence["has_cart"] & ~presence["has_purchase"], "sessions"].sum())

        # Check row-level identities in the actual Parquet output.
        rules = {
            "invalid_session_keys": """session_key IS NULL OR user_id IS NULL OR user_session IS NULL
                OR session_key <> user_id || ':' || user_session""",
            "invalid_session_time": """first_event_time IS NULL OR last_event_time IS NULL
                OR duration_seconds IS NULL OR duration_seconds < 0
                OR last_event_time < first_event_time
                OR session_month IS DISTINCT FROM DATE_TRUNC('month', first_event_time)::DATE
                OR session_date IS DISTINCT FROM first_event_time::DATE
                OR ABS(duration_seconds - EPOCH(last_event_time - first_event_time)) > 0.000001""",
            "invalid_event_counts": """distinct_records < 1 OR raw_events < distinct_records
                OR extra_events <> raw_events - distinct_records
                OR raw_events <> raw_view_events + raw_cart_events + raw_remove_events + raw_purchase_events
                OR distinct_records <> distinct_view_records + distinct_cart_records
                    + distinct_remove_records + distinct_purchase_records""",
            "invalid_type_counts": """raw_view_events < distinct_view_records
                OR raw_cart_events < distinct_cart_records OR raw_remove_events < distinct_remove_records
                OR raw_purchase_events < distinct_purchase_records""",
            "invalid_presence_flags": """has_view IS DISTINCT FROM (distinct_view_records > 0)
                OR has_cart IS DISTINCT FROM (distinct_cart_records > 0)
                OR has_remove IS DISTINCT FROM (distinct_remove_records > 0)
                OR has_purchase IS DISTINCT FROM (distinct_purchase_records > 0)
                OR cart_without_purchase IS DISTINCT FROM (has_cart AND NOT has_purchase)""",
            "invalid_first_event_times": """has_view IS DISTINCT FROM (first_view_time IS NOT NULL)
                OR has_cart IS DISTINCT FROM (first_cart_time IS NOT NULL)
                OR has_remove IS DISTINCT FROM (first_remove_time IS NOT NULL)
                OR has_purchase IS DISTINCT FROM (first_purchase_time IS NOT NULL)
                OR first_view_time NOT BETWEEN first_event_time AND last_event_time
                OR first_cart_time NOT BETWEEN first_event_time AND last_event_time
                OR first_remove_time NOT BETWEEN first_event_time AND last_event_time
                OR first_purchase_time NOT BETWEEN first_event_time AND last_event_time""",
            "invalid_product_counts": """distinct_products < 1 OR distinct_products > distinct_records
                OR viewed_products > distinct_products OR carted_products > distinct_products
                OR purchased_products > distinct_products OR viewed_products > distinct_view_records
                OR carted_products > distinct_cart_records OR purchased_products > distinct_purchase_records""",
            "invalid_source_counts": """source_file_count < 1
                OR spans_source_files IS DISTINCT FROM (source_file_count > 1)""",
            "invalid_price_counts": """price_eligible_raw_events > raw_events
                OR zero_price_raw_events > price_eligible_raw_events
                OR negative_price_raw_events > raw_events - price_eligible_raw_events
                OR value_eligible_raw_purchase_events > raw_purchase_events
                OR value_eligible_distinct_purchase_records > distinct_purchase_records
                OR value_eligible_raw_purchase_events < value_eligible_distinct_purchase_records
                OR value_eligible_raw_purchase_events > price_eligible_raw_events""",
            "invalid_purchase_values": """NOT isfinite(raw_purchase_event_value)
                OR NOT isfinite(distinct_purchase_record_value)
                OR distinct_purchase_record_value < 0
                OR raw_purchase_event_value + 0.000001 < distinct_purchase_record_value
                OR (value_eligible_raw_purchase_events = 0 AND raw_purchase_event_value <> 0)""",
        }
        rule_sql = ",\n".join(
            f"COUNT(*) FILTER (WHERE {condition}) AS {name}"
            for name, condition in rules.items()
        )
        row_checks = conn.execute(f"SELECT {rule_sql} FROM sessions").df().iloc[0]
        for name, count in row_checks.items():
            add_check(name, 0, count)

        stop_on_failure("Session reconciliation failed. Existing sessions.parquet was not replaced.")
        print(f"  Passed: {len(validation)}/{len(validation)} checks", flush=True)

        print("[07/07] Publishing session dataset and reports...", flush=True)
        coverage = pd.DataFrame([{
            "input_raw_events": int(overall["raw_rows"]),
            "input_distinct_records": int(overall["prepared_rows"]),
            "eligible_raw_events": int(total["raw_events"]),
            "eligible_distinct_records": int(total["distinct_records"]),
            "excluded_raw_events": int(overall["raw_rows"] - total["raw_events"]),
            "excluded_distinct_records": int(overall["prepared_rows"] - total["distinct_records"]),
            **{name: int(value) for name, value in input_sessions.items()},
            "valid_pairs_without_eligible_events": int(input_sessions["valid_session_pairs"] - total["sessions"]),
            "eligible_raw_event_pct": 100 * total["raw_events"] / int(overall["raw_rows"]),
        }])

        schema = conn.execute("DESCRIBE sessions").df()
        size_mb = round(candidate.stat().st_size / (1024 ** 2), 2)
        dataset_info = pd.DataFrame([{
            "file": "sessions.parquet",
            "sessions": int(total["sessions"]),
            "fields": len(schema),
            "raw_events": int(total["raw_events"]),
            "distinct_records": int(total["distinct_records"]),
            "file_size_mb": size_mb,
            "grain": "one row per eligible user-session pair",
            "month_attribution": "first observed eligible event in UTC",
        }])

        reports = {
            "04_session_summary.csv": summary,
            "04_monthly_sessions.csv": monthly,
            "04_session_duration.csv": duration,
            "04_session_activity.csv": activity,
            "04_session_event_presence.csv": presence,
            "04_session_coverage.csv": coverage,
            "04_session_schema.csv": schema,
            "04_dataset_info.csv": dataset_info,
        }
        for name, report in reports.items():
            report.to_csv(temp_dir / name, index=False, float_format="%.6f")

        # Close readers before replacing the output on Windows.
        conn.close()
        conn = None
        candidate.replace(SESSION_FILE)
        for name in reports:
            (temp_dir / name).replace(REPORT_DIR / name)
            print(f"Saved: {name}")

        print("\nSession summary")
        print(f"  Sessions: {int(total['sessions']):,}")
        print(f"  Distinct users with eligible sessions: {int(total['distinct_users']):,}")
        print(f"  Raw session events: {int(total['raw_events']):,}")
        print(f"  Distinct session records: {int(total['distinct_records']):,}")
        print(f"  Median observed duration: {total['median_duration_seconds']:,.2f} seconds")
        print(f"  Sessions with a purchase event: {int(total['purchase_sessions']):,}")
        print(f"  Cross-file sessions: {int(total['cross_file_sessions']):,}")
        print(f"Parquet: {SESSION_FILE} ({size_mb:,.2f} MiB)")
        print("Session feature engineering completed.")

    finally:
        if conn is not None:
            conn.close()
