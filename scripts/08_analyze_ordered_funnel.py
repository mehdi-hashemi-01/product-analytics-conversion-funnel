from pathlib import Path
from tempfile import TemporaryDirectory
import math

import duckdb
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "reports" / "tables"
EVENT_FILE = ROOT / "dataset" / "processed" / "events.parquet"
SESSION_FILE = ROOT / "dataset" / "processed" / "sessions.parquet"
SQL_FILE = ROOT / "sql" / "08_ordered_funnel.sql"
MEMORY_LIMIT = "4GB"
THREADS = 4
PARTITIONS = 16

REPORT_DIR.mkdir(parents=True, exist_ok=True)

for path in [EVENT_FILE, SESSION_FILE, SQL_FILE]:
    if not path.is_file():
        raise FileNotFoundError(f"Missing {path}. Run previous stages first.")

for stage in ["03", "04", "07"]:
    checks = pd.read_csv(REPORT_DIR / f"{stage}_validation.csv")
    if (checks.empty or checks["check_name"].duplicated().any()
            or not checks["status"].eq("PASS").all()):
        raise ValueError(f"Stage {stage} validation failed. Rerun that stage.")

baseline = pd.concat([
    pd.read_csv(REPORT_DIR / "07_funnel_summary.csv", dtype={"period": str}),
    pd.read_csv(REPORT_DIR / "07_monthly_funnel.csv", dtype={"period": str}),
], ignore_index=True)
GRAINS = ["User", "Session", "Session-Product"]
if (baseline.empty or baseline.duplicated(["grain", "period"]).any()
        or set(baseline["grain"]) != set(GRAINS)
        or set(baseline.loc[baseline["period"] == "Overall", "grain"]) != set(GRAINS)):
    raise ValueError("Invalid stage 07 baseline reports.")

MONTHS = sorted(baseline.loc[baseline["period"] != "Overall", "period"].unique())
if not MONTHS or set(map(tuple, baseline[["grain", "period"]].values)) != {
    (grain, period) for grain in GRAINS for period in ["Overall", *MONTHS]
}:
    raise ValueError("Incomplete grain/month grid in stage 07 reports.")

validation = []
tables = []
cross_tables = []
duration_tables = []
session_product_bridge = []


def sql_path(path):
    return "'" + path.as_posix().replace("'", "''") + "'"


def add_check(name, expected, actual):
    expected, actual = int(expected), int(actual)
    validation.append({"check_name": name, "expected": expected, "actual": actual,
                       "difference": actual - expected,
                       "status": "PASS" if expected == actual else "FAIL"})


def read_query(con, query):
    return con.execute(query).df()


def ratio(numerator, denominator):
    return 100 * numerator / denominator if denominator else math.nan


# Aggregate integer counts before calculating rates.
COUNTS = """
    COUNT(*) AS eligible_units,
    COALESCE(SUM(raw_events), 0)::BIGINT AS raw_events,
    COALESCE(SUM(distinct_records), 0)::BIGINT AS distinct_records,
    COUNT(*) FILTER (WHERE has_view) AS view_units,
    COUNT(*) FILTER (WHERE has_cart) AS cart_units,
    COUNT(*) FILTER (WHERE has_purchase) AS purchase_units,
    COUNT(*) FILTER (WHERE has_remove) AS remove_units,
    COUNT(*) FILTER (WHERE presence_cart) AS view_cart_units,
    COUNT(*) FILTER (WHERE has_view AND has_purchase) AS view_purchase_units,
    COUNT(*) FILTER (WHERE has_cart AND has_purchase) AS cart_purchase_units,
    COUNT(*) FILTER (WHERE presence_full) AS full_funnel_units,
    COUNT(*) FILTER (WHERE has_purchase AND NOT has_view) AS purchase_without_view,
    COUNT(*) FILTER (WHERE has_purchase AND NOT has_cart) AS purchase_without_cart,
    COUNT(*) FILTER (WHERE has_purchase AND NOT presence_full) AS purchase_outside_funnel,
    COUNT(*) FILTER (WHERE has_cart AND NOT has_purchase) AS cart_without_purchase,
    COUNT(*) FILTER (WHERE strict_cart) AS strict_cart_units,
    COUNT(*) FILTER (WHERE relaxed_cart) AS relaxed_cart_units,
    COUNT(*) FILTER (WHERE strict_full) AS strict_full_units,
    COUNT(*) FILTER (WHERE relaxed_full) AS relaxed_full_units,
    COUNT(*) FILTER (WHERE relaxed_cart AND NOT strict_cart) AS tie_sensitive_cart_units,
    COUNT(*) FILTER (WHERE relaxed_full AND NOT strict_full) AS tie_sensitive_full_units,
    COUNT(*) FILTER (WHERE presence_cart AND NOT relaxed_cart) AS presence_only_cart_units,
    COUNT(*) FILTER (WHERE presence_full AND NOT relaxed_full) AS presence_only_full_units,
    COUNT(*) FILTER (WHERE
        (strict_cart AND NOT relaxed_cart)
        OR (relaxed_cart AND NOT presence_cart)
        OR (strict_full AND NOT relaxed_full)
        OR (relaxed_full AND NOT presence_full)
        OR (strict_full AND NOT strict_cart)
        OR (relaxed_full AND NOT relaxed_cart)
        OR (presence_full AND NOT presence_cart)
    ) AS invalid_nesting
"""
BASELINE_COLUMNS = [
    "eligible_units", "raw_events", "distinct_records", "view_units",
    "cart_units", "purchase_units", "remove_units", "view_cart_units",
    "view_purchase_units", "cart_purchase_units", "full_funnel_units",
    "purchase_without_view", "purchase_without_cart", "purchase_outside_funnel",
    "cart_without_purchase",
]
SQL_TEMPLATE = SQL_FILE.read_text(encoding="utf-8")


def build_units(con, keys, session_only=False, monthly_user=False):
    key_list = ", ".join(keys)
    # The only filters are static internal fragments, not user-provided SQL.
    replacements = {
        "{{keys}}": key_list,
        "{{month}}": "event_month" if monthly_user else "MIN(event_month)",
        "{{filter}}": "session_event_eligible" if session_only else "TRUE",
        "{{join}}": " AND ".join(f"e.{k} = b.{k}" for k in keys),
        "{{qualified_keys}}": ", ".join(f"b.{k}" for k in keys),
    }
    sql = SQL_TEMPLATE
    for marker, value in replacements.items():
        sql = sql.replace(marker, value)
    con.execute(sql)


def collect_counts(con, grain, overall=True, monthly=True):
    if overall:
        tables.append(read_query(con, f"""
            SELECT '{grain}' AS grain, 'Overall' AS period, {COUNTS}
            FROM ordered_units
        """))
    if monthly:
        tables.append(read_query(con, f"""
            SELECT '{grain}' AS grain, strftime(unit_month, '%Y-%m') AS period,
                {COUNTS}
            FROM ordered_units GROUP BY unit_month
        """))


def collect_duration(con):
    duration_tables.append(read_query(con, f"""
        WITH duration_units AS (
            SELECT *,
                CASE WHEN last_event_time = first_event_time THEN '0 sec'
                     WHEN epoch(last_event_time - first_event_time) <= 60 THEN '(0, 60] sec'
                     WHEN epoch(last_event_time - first_event_time) <= 300 THEN '(1, 5] min'
                     WHEN epoch(last_event_time - first_event_time) <= 900 THEN '(5, 15] min'
                     WHEN epoch(last_event_time - first_event_time) <= 1800 THEN '(15, 30] min'
                     ELSE '>30 min' END AS duration_band
            FROM ordered_units
        )
        SELECT duration_band, {COUNTS} FROM duration_units GROUP BY duration_band
    """))


def collect_cross_session(con):
    # All user-product events here have valid session IDs.
    # A full user-product path without ANY full session-product path must
    # involve at least two sessions. This is a conservative classification.
    cross_tables.append(read_query(con, """
        WITH journeys AS (
            SELECT u.*,
                COALESCE(s.same_session_presence, FALSE) AS same_session_presence,
                COALESCE(s.same_session_relaxed, FALSE) AS same_session_relaxed,
                COALESCE(s.same_session_strict, FALSE) AS same_session_strict
            FROM ordered_units u
            LEFT JOIN same_session_products s USING (user_id, product_id)
        )
        SELECT COUNT(*) AS eligible_user_products,
            SUM(raw_events)::BIGINT AS raw_events,
            SUM(distinct_records)::BIGINT AS distinct_records,
            COUNT(*) FILTER (WHERE has_view) AS viewed_user_products,
            COUNT(*) FILTER (WHERE has_purchase) AS purchasing_user_products,
            COUNT(*) FILTER (WHERE presence_full) AS presence_full,
            COUNT(*) FILTER (WHERE relaxed_full) AS relaxed_full,
            COUNT(*) FILTER (WHERE strict_full) AS strict_full,
            COUNT(*) FILTER (WHERE same_session_presence) AS same_session_presence,
            COUNT(*) FILTER (WHERE same_session_relaxed) AS same_session_relaxed,
            COUNT(*) FILTER (WHERE same_session_strict) AS same_session_strict,
            COUNT(*) FILTER (WHERE presence_full AND NOT same_session_presence) AS presence_cross_session_required,
            COUNT(*) FILTER (WHERE relaxed_full AND NOT same_session_relaxed) AS relaxed_cross_session_required,
            COUNT(*) FILTER (WHERE strict_full AND NOT same_session_strict) AS strict_cross_session_required,
            COUNT(*) FILTER (WHERE (same_session_presence AND NOT presence_full)
                OR (same_session_relaxed AND NOT relaxed_full)
                OR (same_session_strict AND NOT strict_full)
                OR (strict_full AND NOT relaxed_full)
                OR (relaxed_full AND NOT presence_full)) AS invalid_nesting
        FROM journeys
    """))


print("Stage 08 - Ordered funnel analysis", flush=True)
print("[1/5] Checking and partitioning eligible event histories...", flush=True)

with TemporaryDirectory(prefix="stage08_", dir=EVENT_FILE.parent) as temp_dir:
    work = Path(temp_dir)
    con = duckdb.connect()
    try:
        con.execute("SET TimeZone = 'UTC'")
        con.execute(f"SET memory_limit = '{MEMORY_LIMIT}'")
        con.execute(f"SET threads = {THREADS}")
        spill = work / "spill"
        spill.mkdir()
        con.execute(f"SET temp_directory = {sql_path(spill)}")
        con.execute("SET preserve_insertion_order = false")
        con.execute(f"CREATE TEMP VIEW prepared AS SELECT * FROM read_parquet({sql_path(EVENT_FILE)})")
        invalid = con.execute("""
            SELECT COUNT(*) FROM prepared
            WHERE (session_event_eligible AND NOT COALESCE(user_event_eligible, FALSE))
                OR (user_event_eligible AND (
                    user_id IS NULL OR trim(user_id) = ''
                    OR product_id IS NULL OR trim(product_id) = ''
                    OR event_time IS NULL
                    OR event_type IS NULL
                    OR event_type NOT IN ('view', 'cart', 'remove_from_cart', 'purchase')
                    OR event_multiplicity IS NULL OR event_multiplicity < 1
                    OR session_event_eligible IS NULL
                    OR (session_event_eligible AND (user_session IS NULL OR trim(user_session) = ''))
                ))
        """).fetchone()[0]
        add_check("invalid_input_records", 0, invalid)
        if invalid:
            pd.DataFrame(validation).to_csv(REPORT_DIR / "08_validation.csv", index=False)
            raise ValueError("Invalid eligible events. Rerun stage 03.")
        partitions = work / "partitions"
        con.execute(f"""
            COPY (
                SELECT user_id, user_session, product_id, event_type, event_time,
                    date_trunc('month', event_time)::DATE AS event_month,
                    event_multiplicity, session_event_eligible,
                    (hash(user_id) % {PARTITIONS})::INTEGER AS bucket
                FROM prepared WHERE user_event_eligible
            ) TO {sql_path(partitions)}
            (FORMAT PARQUET, PARTITION_BY (bucket), COMPRESSION ZSTD)
        """)
        source_sessions = con.execute(f"""
            SELECT COUNT(*) AS sessions, COUNT(*) FILTER (WHERE has_purchase) AS purchases,
                SUM(raw_events)::BIGINT, SUM(distinct_records)::BIGINT,
                COUNT(*) FILTER (WHERE duration_seconds = 0)
            FROM read_parquet({sql_path(SESSION_FILE)})
        """).fetchone()

        print("[2/5] Measuring ordered paths in each partition...", flush=True)
        for folder in sorted(partitions.glob("bucket=*")):
            print(f"  {folder.name} / {PARTITIONS} partitions", flush=True)
            con.execute(f"""
                CREATE OR REPLACE TEMP TABLE eligible_events AS
                SELECT * EXCLUDE (bucket)
                FROM read_parquet({sql_path(folder / '*.parquet')}, hive_partitioning = TRUE)
            """)
            build_units(con, ["user_id"])
            collect_counts(con, "User", monthly=False)
            build_units(con, ["user_id", "event_month"], monthly_user=True)
            collect_counts(con, "User", overall=False)
            build_units(con, ["user_id", "user_session"], session_only=True)
            collect_counts(con, "Session")
            collect_duration(con)
            # Save session strict flags to compare with product-specific flags.
            con.execute("""
                CREATE OR REPLACE TEMP TABLE session_strict AS
                SELECT user_id, user_session, strict_full, relaxed_full, presence_full
                FROM ordered_units
            """)
            build_units(con, ["user_id", "user_session", "product_id"], session_only=True)
            collect_counts(con, "Session-Product")
            session_product_bridge.append(con.execute("""
                WITH p AS (
                    SELECT user_id, user_session,
                        BOOL_OR(strict_full) AS strict_full,
                        BOOL_OR(relaxed_full) AS relaxed_full,
                        BOOL_OR(presence_full) AS presence_full
                    FROM ordered_units GROUP BY user_id, user_session
                )
                SELECT COUNT(*) FILTER (WHERE
                    (p.strict_full AND NOT s.strict_full)
                    OR (p.relaxed_full AND NOT s.relaxed_full)
                    OR (p.presence_full AND NOT s.presence_full)
                    OR s.user_id IS NULL OR p.user_id IS NULL
                ) AS invalid,
                COUNT(*) FILTER (WHERE p.strict_full) AS same_product_strict_sessions,
                COUNT(*) FILTER (WHERE p.relaxed_full) AS same_product_relaxed_sessions,
                COUNT(*) FILTER (WHERE p.presence_full) AS same_product_presence_sessions
                FROM p FULL OUTER JOIN session_strict s USING (user_id, user_session)
            """).fetchone())
            con.execute("DROP TABLE session_strict")
            con.execute("""
                CREATE OR REPLACE TEMP TABLE same_session_products AS
                SELECT user_id, product_id,
                    BOOL_OR(presence_full) AS same_session_presence,
                    BOOL_OR(relaxed_full) AS same_session_relaxed,
                    BOOL_OR(strict_full) AS same_session_strict
                FROM ordered_units GROUP BY user_id, product_id
            """)
            build_units(con, ["user_id", "product_id"], session_only=True)
            collect_cross_session(con)
            con.execute("DROP TABLE same_session_products")
            con.execute("DROP TABLE ordered_units")
            con.execute("DROP TABLE eligible_events")
    finally:
        con.close()

if not tables:
    raise ValueError("No eligible event histories found.")

print("[3/5] Reconciling stage 07 populations and deriving rates...", flush=True)
counts = pd.concat(tables, ignore_index=True).groupby(
    ["grain", "period"], as_index=False).sum(numeric_only=True)
expected_keys = set(map(tuple, baseline[["grain", "period"]].values))
actual_keys = set(map(tuple, counts[["grain", "period"]].values))
add_check("unexpected_grain_periods", 0, len(actual_keys - expected_keys))
# A stage 07 calendar may include zero-activity months.
base_index = baseline.set_index(["grain", "period"])
for key in sorted(expected_keys - actual_keys):
    add_check(f"{key[0]}|{key[1]}|missing_nonzero_population", 0,
              base_index.loc[key, "eligible_units"])
counts = (counts.set_index(["grain", "period"])
          .reindex(base_index.index, fill_value=0).reset_index())
for row in counts.to_dict("records"):
    prefix = f"{row['grain']}|{row['period']}"
    expected = base_index.loc[(row["grain"], row["period"])]
    for column in BASELINE_COLUMNS:
        add_check(f"{prefix}|stage07_{column}", expected[column], row[column])
    add_check(f"{prefix}|invalid_unit_nesting", 0, row["invalid_nesting"])
    add_check(f"{prefix}|cart_partition", row["view_cart_units"],
              row["strict_cart_units"] + row["tie_sensitive_cart_units"] + row["presence_only_cart_units"])
    add_check(f"{prefix}|full_partition", row["full_funnel_units"],
              row["strict_full_units"] + row["tie_sensitive_full_units"] + row["presence_only_full_units"])

count_fields = [c for c in counts.columns if c not in ("grain", "period")]
for grain in ["Session", "Session-Product"]:
    data = counts[counts["grain"] == grain]
    overall = data[data["period"] == "Overall"].iloc[0]
    monthly = data[data["period"] != "Overall"]
    for column in count_fields:
        add_check(f"{grain}|monthly_sum_{column}", overall[column], monthly[column].sum())
# User monthly unit counts are not additive; only event volumes are additive.
user_data = counts[counts["grain"] == "User"]
for column in ["raw_events", "distinct_records"]:
    add_check(f"User|monthly_sum_{column}",
              user_data.loc[user_data["period"] == "Overall", column].iloc[0],
              user_data.loc[user_data["period"] != "Overall", column].sum())


def add_rates(record):
    for method, cart, full in [
        ("presence", "view_cart_units", "full_funnel_units"),
        ("relaxed", "relaxed_cart_units", "relaxed_full_units"),
        ("strict", "strict_cart_units", "strict_full_units"),
    ]:
        record[f"{method}_view_to_cart_pct"] = ratio(record[cart], record["view_units"])
        record[f"{method}_cart_to_purchase_pct"] = ratio(record[full], record[cart])
        record[f"{method}_conversion_pct"] = ratio(record[full], record["view_units"])
        record[f"{method}_view_dropoff_pct"] = ratio(record["view_units"] - record[cart], record["view_units"])
        record[f"{method}_cart_dropoff_pct"] = ratio(record[cart] - record[full], record[cart])
    record["tie_sensitive_full_pct_of_presence"] = ratio(record["tie_sensitive_full_units"], record["full_funnel_units"])
    record["strict_loss_pct_of_presence"] = ratio(record["full_funnel_units"] - record["strict_full_units"], record["full_funnel_units"])
    return record


summary = pd.DataFrame([add_rates(r) for r in counts.drop(columns="invalid_nesting").to_dict("records")])
overall = summary[summary["period"] == "Overall"].reset_index(drop=True)
monthly = summary[summary["period"] != "Overall"].reset_index(drop=True)
session = overall[overall["grain"] == "Session"].iloc[0]
product = overall[overall["grain"] == "Session-Product"].iloc[0]
for column, expected in zip(["eligible_units", "purchase_units", "raw_events", "distinct_records"], source_sessions[:4]):
    add_check(f"stage04_session_{column}", expected, session[column])
for column in ["raw_events", "distinct_records"]:
    add_check(f"session_product_event_bridge_{column}", session[column], product[column])

duration = (pd.concat(duration_tables, ignore_index=True)
            .groupby("duration_band", as_index=False).sum(numeric_only=True))
bands = ["0 sec", "(0, 60] sec", "(1, 5] min", "(5, 15] min", "(15, 30] min", ">30 min"]
duration = duration.set_index("duration_band").reindex(bands, fill_value=0).reset_index()
for column in count_fields:
    add_check(f"duration_sum_{column}", session.get(column, 0), duration[column].sum())
zero = duration.iloc[0]
add_check("stage04_zero_duration_sessions", source_sessions[4], zero["eligible_units"])
add_check("zero_duration_strict_cart", 0, zero["strict_cart_units"])
add_check("zero_duration_strict_full", 0, zero["strict_full_units"])
duration = pd.DataFrame([add_rates(r) for r in duration.drop(columns="invalid_nesting").to_dict("records")])

cross = pd.concat(cross_tables, ignore_index=True).sum(numeric_only=True).to_dict()
for column in ["raw_events", "distinct_records"]:
    add_check(f"user_product_event_bridge_{column}", session[column], cross[column])
add_check("user_product_invalid_nesting", 0, cross.pop("invalid_nesting"))
for method in ["presence", "relaxed", "strict"]:
    add_check(f"user_product_{method}_partition", cross[f"{method}_full"],
              cross[f"same_session_{method}"] + cross[f"{method}_cross_session_required"])
cross_rows = []
for method in ["presence", "relaxed", "strict"]:
    cross_rows.append({
        "method": method,
        **{c: cross[c] for c in ["eligible_user_products", "viewed_user_products",
                                 "purchasing_user_products", "raw_events", "distinct_records"]},
        "full_journey_units": cross[f"{method}_full"],
        "same_session_full_units": cross[f"same_session_{method}"],
        "cross_session_required_units": cross[f"{method}_cross_session_required"],
        "conversion_pct": ratio(cross[f"{method}_full"], cross["viewed_user_products"]),
        "cross_session_required_pct_of_full": ratio(cross[f"{method}_cross_session_required"], cross[f"{method}_full"]),
    })
cross_report = pd.DataFrame(cross_rows)
bridge = [sum(row[i] for row in session_product_bridge) for i in range(4)]
add_check("same_product_session_nesting_errors", 0, bridge[0])
product_constraint = pd.DataFrame([
    {"method": method, "full_sessions": session[column],
     "same_product_full_sessions": n,
     "no_same_product_full_sessions": session[column] - n,
     "same_product_pct_of_full_sessions": ratio(n, session[column])}
    for method, column, n in [
        ("presence", "full_funnel_units", bridge[3]),
        ("relaxed", "relaxed_full_units", bridge[2]),
        ("strict", "strict_full_units", bridge[1]),
    ]
])
for r in product_constraint.to_dict("records"):
    add_check(f"same_product_{r['method']}_partition", r["full_sessions"],
              r["same_product_full_sessions"] + r["no_same_product_full_sessions"])

print("[4/5] Building funnel steps and purchase-path diagnostics...", flush=True)
steps = []
paths = []
for r in summary.to_dict("records"):
    for method, cart, full in [
        ("Presence", "view_cart_units", "full_funnel_units"),
        ("Relaxed", "relaxed_cart_units", "relaxed_full_units"),
        ("Strict", "strict_cart_units", "strict_full_units"),
    ]:
        stages = [("View", r["view_units"]), ("Cart", r[cart]), ("Purchase", r[full])]
        for i, (stage, units) in enumerate(stages):
            previous = stages[i - 1][1] if i else r["view_units"]
            steps.append({"grain": r["grain"], "period": r["period"], "method": method,
                          "stage": stage, "stage_order": i + 1, "units": units,
                          "previous_stage_units": previous, "dropoff_units": previous - units,
                          "step_conversion_pct": ratio(units, previous),
                          "step_dropoff_pct": ratio(previous - units, previous),
                          "pct_of_view_units": ratio(units, r["view_units"])})
    categories = [
        ("Strict chronological path", r["strict_full_units"]),
        ("Inclusive path only (tie-sensitive)", r["tie_sensitive_full_units"]),
        ("All stages present, no inclusive path", r["presence_only_full_units"]),
        ("Purchase without all stages present", r["purchase_outside_funnel"]),
    ]
    add_check(f"{r['grain']}|{r['period']}|purchase_path_partition", r["purchase_units"],
              sum(n for _, n in categories))
    for label, units in categories:
        paths.append({"grain": r["grain"], "period": r["period"],
                      "purchase_path": label, "units": units,
                      "share_of_purchase_units_pct": ratio(units, r["purchase_units"])})

definitions = pd.DataFrame([
    ("Population", "Same eligible events, grains and period definitions as stage 07."),
    ("User", "Overall across all observed months; monthly by UTC event month. User-level paths may span sessions and products."),
    ("Session", "User-session pair across files; month of first eligible event. Products may differ between stages."),
    ("Session-Product", "User-session-product triple; month of first eligible event for that triple, including removal."),
    ("Presence", "View, then joint view and cart presence, then joint presence of view, cart and purchase; no ordering."),
    ("Strict", "Existence of view_time < cart_time < purchase_time in the analytical unit. Strict cart requires view_time < cart_time."),
    ("Relaxed", "Existence of view_time <= cart_time <= purchase_time. Ties are allowed only as sensitivity, not verified order."),
    ("Tie-sensitive", "Relaxed unit count minus strict unit count. At least one tie is necessary for any qualifying relaxed path."),
    ("Presence-only", "All required event types present but no qualifying inclusive chronological path."),
    ("Funnel rates", "View-to-cart uses views; cart-to-purchase uses the method's qualifying cart units; overall conversion uses views."),
    ("Purchase paths", "Mutually exclusive categories among all purchasing units, including those outside the nested funnel."),
    ("Same-product sessions", "Number of sessions with at least one matching session-product path; not number of session-product units."),
    ("Cross-session required", "User-product full path in session-eligible events, with no qualifying same-session product path under the same method. Strict is evidence of a multi-session sequence; presence and relaxed are weaker."),
    ("Cross-session limits", "Only valid session labels, all observed months; not a count of orders or all cross-session paths. Same-session-capable units may also contain cross-session paths."),
    ("Duration", "Last minus first eligible observed session timestamp; 0 sec does not establish a bounce. Descriptive associations only."),
    ("Duplicates", "Prepared identical records are not expanded. Unit flags ignore multiplicity; raw event volume preserves it."),
    ("Other limits", "No order IDs, checkout event or inventory reconstruction. Removal does not terminate a path. Window boundaries may censor journeys. No maximum time gap is imposed."),
    ("Zero denominator", "Undefined rates are blank in CSV exports."),
], columns=["metric", "definition"])

print("[5/5] Validating and exporting stage 08 reports...", flush=True)
checks = pd.DataFrame(validation)
checks.to_csv(REPORT_DIR / "08_validation.csv", index=False)
failed = checks[checks["status"] != "PASS"]
if not failed.empty:
    print(failed.to_string(index=False), flush=True)
    raise ValueError("Stage 08 validation failed. Review 08_validation.csv; rerun previous stages if inputs changed.")

reports = {
    "08_ordered_funnel_summary.csv": overall,
    "08_monthly_ordered_funnel.csv": monthly,
    "08_ordered_funnel_steps.csv": pd.DataFrame(steps),
    "08_purchase_paths.csv": pd.DataFrame(paths),
    "08_cross_session_journeys.csv": cross_report,
    "08_same_product_sessions.csv": product_constraint,
    "08_session_duration.csv": duration,
    "08_metric_definitions.csv": definitions,
}
for name, frame in reports.items():
    frame.to_csv(REPORT_DIR / name, index=False, float_format="%.6f")
    print(f"  Saved {name}: {len(frame):,} rows", flush=True)
print(f"Validation: {len(checks):,} PASS, 0 FAIL", flush=True)
print(overall[["grain", "view_units", "full_funnel_units", "relaxed_full_units",
               "strict_full_units", "strict_conversion_pct"]].to_string(index=False))
print("Stage 08 complete.", flush=True)
