from pathlib import Path
from tempfile import TemporaryDirectory
import math

import duckdb
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "reports" / "tables"
EVENT_FILE = ROOT / "dataset" / "processed" / "events.parquet"
SQL_FILE = ROOT / "sql" / "09_cart_recovery.sql"
MEMORY_LIMIT = "4GB"
THREADS = 4
PARTITIONS = 16

WINDOWS = [("1 hour", 3600), ("24 hours", 86400),
           ("7 days", 604800), ("30 days", 2592000)]
GRAINS = ["Session", "Session-Product"]
SCOPES = ["No later same-session purchase", "No same-session purchase presence"]
TIMING_BANDS = ["(0, 1] hour", "(1, 24] hours", "(1, 7] days",
                "(7, 30] days", ">30 days"]
PATHS = ["Same-session completion", "Cross-session observed recovery"]
REMOVAL_GROUPS = ["Removal before completion", "No such observed removal"]

REPORT_DIR.mkdir(parents=True, exist_ok=True)
for path in [EVENT_FILE, SQL_FILE]:
    if not path.is_file():
        raise FileNotFoundError(f"Missing {path}. Run previous stages first.")

for stage in ["03", "04", "08"]:
    validation = pd.read_csv(REPORT_DIR / f"{stage}_validation.csv")
    if (validation.empty or validation["check_name"].duplicated().any()
            or not validation["status"].eq("PASS").all()):
        raise ValueError(f"Stage {stage} validation failed. Rerun that stage.")

baseline = pd.concat([
    pd.read_csv(REPORT_DIR / "08_ordered_funnel_summary.csv", dtype={"period": str}),
    pd.read_csv(REPORT_DIR / "08_monthly_ordered_funnel.csv", dtype={"period": str}),
], ignore_index=True)
baseline = baseline[baseline["grain"].isin(GRAINS)].copy()
MONTHS = sorted(baseline.loc[baseline["period"] != "Overall", "period"].unique())
PERIODS = ["Overall", *MONTHS]
if (not MONTHS or baseline.duplicated(["grain", "period"]).any()
        or set(map(tuple, baseline[["grain", "period"]].values)) !=
        {(g, p) for g in GRAINS for p in PERIODS}):
    raise ValueError("Invalid stage 08 summary/monthly population grid.")

checks = []
cart_rows = []
recovery_rows = []
window_rows = []
timing_rows = []
removal_rows = []
diagnostics = []


def sql_path(path):
    return "'" + path.as_posix().replace("'", "''") + "'"


def add_check(name, expected, actual):
    expected, actual = int(expected), int(actual)
    checks.append({"check_name": name, "expected": expected, "actual": actual,
                   "difference": actual - expected,
                   "status": "PASS" if expected == actual else "FAIL"})


def write_validation():
    frame = pd.DataFrame(checks)
    frame.to_csv(REPORT_DIR / "09_validation.csv", index=False)
    return frame


def ratio(numerator, denominator):
    return 100 * numerator / denominator if denominator else math.nan


def query(con, sql):
    return con.execute(sql).df()


def sum_grid(frames, keys, values):
    data = pd.concat(frames, ignore_index=True)
    data = data.groupby(keys, as_index=False).sum(numeric_only=True)
    index = pd.MultiIndex.from_product(values, names=keys)
    unknown = set(map(tuple, data[keys].values)) - set(index)
    add_check("unexpected_" + "_".join(keys), 0, len(unknown))
    return data.set_index(keys).reindex(index, fill_value=0).reset_index()


CART_COUNTS = """
    COUNT(*) AS eligible_units,
    COALESCE(SUM(raw_events), 0)::BIGINT AS raw_events,
    COALESCE(SUM(distinct_records), 0)::BIGINT AS distinct_records,
    COUNT(*) FILTER (WHERE has_view) AS view_units,
    COUNT(*) FILTER (WHERE has_remove) AS remove_units,
    COUNT(*) FILTER (WHERE last_purchase IS NOT NULL) AS purchase_units,
    COUNT(*) FILTER (WHERE first_cart IS NOT NULL) AS cart_units,
    COUNT(*) FILTER (WHERE first_cart IS NOT NULL AND last_purchase IS NOT NULL) AS cart_purchase_units,
    COUNT(*) FILTER (WHERE first_cart IS NOT NULL AND last_purchase IS NULL) AS cart_without_purchase,
    COUNT(*) FILTER (WHERE last_purchase > first_cart) AS strict_cart_purchase,
    COUNT(*) FILTER (WHERE last_purchase >= first_cart) AS relaxed_cart_purchase,
    COUNT(*) FILTER (WHERE last_purchase = first_cart) AS tie_only_units,
    COUNT(*) FILTER (WHERE last_purchase < first_cart) AS prior_purchase_only_units
"""


def collect_cart(con, grain, table):
    cart_rows.append(query(con, f"""
        SELECT '{grain}' AS grain,
            CASE WHEN GROUPING(unit_month) = 1 THEN 'Overall'
                 ELSE strftime(unit_month, '%Y-%m') END AS period,
            {CART_COUNTS}
        FROM (SELECT *, DATE_TRUNC('month', first_event)::DATE AS unit_month FROM {table})
        GROUP BY GROUPING SETS ((unit_month), ())
    """))


def collect_recovery(con):
    # The narrower cohort excludes ANY same-session purchase, even a prior one.
    con.execute("""
        CREATE OR REPLACE TEMP TABLE candidate_scopes AS
        SELECT 'No later same-session purchase' AS scope, *
        FROM cart_results WHERE NOT same_session_complete
        UNION ALL
        SELECT 'No same-session purchase presence' AS scope, *
        FROM cart_results WHERE NOT purchase_present
    """)
    recovery_rows.append(query(con, """
        SELECT scope,
            CASE WHEN GROUPING(cart_month) = 1 THEN 'Overall'
                 ELSE strftime(cart_month, '%Y-%m') END AS period,
            COUNT(*) AS candidate_units,
            COUNT(*) FILTER (WHERE observed_recovery) AS observed_recovered_units,
            COUNT(*) FILTER (WHERE NOT observed_recovery) AS no_recovery_observed_units,
            COUNT(*) FILTER (WHERE purchase_after_coverage_gap) AS purchase_after_gap_units,
            COUNT(*) FILTER (WHERE removal_before_completion) AS removal_units
        FROM candidate_scopes
        GROUP BY GROUPING SETS ((scope, cart_month), (scope))
    """))
    window_values = ", ".join(f"('{label}', {seconds})" for label, seconds in WINDOWS)
    window_rows.append(query(con, f"""
        WITH expanded AS (
            SELECT a.*, w.window_label, w.window_seconds,
                a.followup_seconds >= w.window_seconds AS complete_followup,
                COALESCE(a.observed_recovery AND a.recovery_seconds <= w.window_seconds, FALSE)
                    AS recovered_in_window
            FROM candidate_scopes a
            CROSS JOIN (VALUES {window_values}) w(window_label, window_seconds)
        )
        SELECT scope,
            CASE WHEN GROUPING(cart_month) = 1 THEN 'Overall'
                 ELSE strftime(cart_month, '%Y-%m') END AS period,
            window_label, window_seconds,
            COUNT(*) AS candidate_units,
            COUNT(*) FILTER (WHERE complete_followup) AS complete_followup_units,
            COUNT(*) FILTER (WHERE NOT complete_followup) AS incomplete_followup_units,
            COUNT(*) FILTER (WHERE complete_followup AND recovered_in_window) AS recovered_units,
            COUNT(*) FILTER (WHERE complete_followup AND NOT recovered_in_window)
                AS no_purchase_by_window_units,
            COUNT(*) FILTER (WHERE NOT complete_followup AND recovered_in_window)
                AS observed_recovery_in_incomplete_units,
            COUNT(*) FILTER (WHERE followup_seconds >= 2592000) AS common_30d_followup_units,
            COUNT(*) FILTER (WHERE followup_seconds >= 2592000 AND recovered_in_window)
                AS recovered_common_30d_units
        FROM expanded
        GROUP BY GROUPING SETS ((scope, cart_month, window_label, window_seconds),
                                (scope, window_label, window_seconds))
    """))
    con.execute("DROP TABLE candidate_scopes")


def collect_timing(con):
    timing_rows.append(query(con, """
        WITH paths AS (
            SELECT 'Same-session completion' AS path, same_session_seconds AS seconds
            FROM cart_results WHERE same_session_complete
            UNION ALL
            SELECT 'Cross-session observed recovery', recovery_seconds
            FROM cart_results WHERE observed_recovery
        ), bands AS (
            SELECT path,
                CASE WHEN seconds <= 3600 THEN '(0, 1] hour'
                     WHEN seconds <= 86400 THEN '(1, 24] hours'
                     WHEN seconds <= 604800 THEN '(1, 7] days'
                     WHEN seconds <= 2592000 THEN '(7, 30] days'
                     ELSE '>30 days' END AS timing_band
            FROM paths
        )
        SELECT path, timing_band, COUNT(*) AS units
        FROM bands GROUP BY path, timing_band
    """))


def collect_removal(con):
    removal_rows.append(query(con, """
        WITH groups AS (
            SELECT *,
                CASE WHEN removal_before_completion THEN 'Removal before completion'
                     ELSE 'No such observed removal' END AS removal_group
            FROM cart_results
        )
        SELECT removal_group, COUNT(*) AS cart_units,
            COUNT(*) FILTER (WHERE same_session_complete) AS same_session_complete_units,
            COUNT(*) FILTER (WHERE NOT same_session_complete) AS candidate_units,
            COUNT(*) FILTER (WHERE observed_recovery) AS observed_recovered_units,
            COUNT(*) FILTER (WHERE NOT same_session_complete AND followup_seconds >= 604800)
                AS complete_7d_followup_units,
            COUNT(*) FILTER (WHERE NOT same_session_complete AND followup_seconds >= 604800
                AND observed_recovery AND recovery_seconds <= 604800) AS recovered_7d_units
        FROM groups GROUP BY removal_group
    """))


print("Stage 09 - Cart abandonment and recovery analysis", flush=True)
print("[1/5] Checking eligible events and observed UTC coverage...", flush=True)

with TemporaryDirectory(prefix="stage09_", dir=EVENT_FILE.parent) as temp_dir:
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
            WHERE session_event_eligible AND (
                NOT COALESCE(user_event_eligible, FALSE)
                OR user_id IS NULL OR trim(user_id) = ''
                OR user_session IS NULL OR trim(user_session) = ''
                OR product_id IS NULL OR trim(product_id) = ''
                OR event_time IS NULL
                OR event_type IS NULL
                OR event_type NOT IN ('view', 'cart', 'remove_from_cart', 'purchase')
                OR event_multiplicity IS NULL OR event_multiplicity < 1
            )
        """).fetchone()[0]
        add_check("invalid_input_records", 0, invalid)
        if invalid:
            write_validation()
            raise ValueError("Invalid eligible events. Rerun stage 03.")

        # A missing UTC date breaks the follow-up coverage block.
        # Coverage is an observed-data proxy, not a guarantee of tracking.
        con.execute("""
            CREATE TEMP TABLE coverage_days AS
            WITH daily AS (
                SELECT event_time::DATE AS event_date,
                    MIN(event_time) AS first_observed_time,
                    MAX(event_time) AS last_observed_time,
                    SUM(event_multiplicity)::BIGINT AS raw_events,
                    COUNT(*) AS distinct_records
                FROM prepared WHERE session_event_eligible
                GROUP BY event_time::DATE
            ), blocks AS (
                SELECT *, event_date - ROW_NUMBER() OVER (ORDER BY event_date)::INTEGER AS block_key
                FROM daily
            )
            SELECT event_date, first_observed_time, last_observed_time, raw_events, distinct_records,
                DENSE_RANK() OVER (ORDER BY block_key) AS coverage_block,
                MIN(first_observed_time) OVER (PARTITION BY block_key) AS coverage_start,
                MAX(last_observed_time) OVER (PARTITION BY block_key) AS coverage_end
            FROM blocks
        """)
        coverage = query(con, "SELECT * FROM coverage_days ORDER BY event_date")
        if coverage.empty:
            write_validation()
            raise ValueError("No eligible session events.")

        partitions = work / "partitions"
        con.execute(f"""
            COPY (
                SELECT user_id, user_session, product_id, event_type, event_time,
                    event_multiplicity, (hash(user_id) % {PARTITIONS})::INTEGER AS bucket
                FROM prepared WHERE session_event_eligible
            ) TO {sql_path(partitions)}
            (FORMAT PARQUET, PARTITION_BY (bucket), COMPRESSION ZSTD)
        """)
        sql = SQL_FILE.read_text(encoding="utf-8")
        print("[2/5] Building cart anchors and matching later same-product purchases...", flush=True)

        folders = sorted(partitions.glob("bucket=*"))
        for index, folder in enumerate(folders, 1):
            print(f"  Partition {index}/{len(folders)} ({folder.name})", flush=True)
            con.execute(f"""
                CREATE OR REPLACE TEMP TABLE eligible_events AS
                SELECT * EXCLUDE (bucket)
                FROM read_parquet({sql_path(folder / '*.parquet')}, hive_partitioning = TRUE)
            """)
            con.execute(sql)
            collect_cart(con, "Session", "session_units")
            collect_cart(con, "Session-Product", "product_units")
            diagnostics.append(con.execute("""
                SELECT COUNT(*) AS anchors,
                    COUNT(*) FILTER (WHERE same_session_complete) AS same_session_complete,
                    COUNT(*) FILTER (WHERE coverage_end IS NULL OR coverage_end < session_end
                        OR first_cart > session_end
                        OR same_session_complete <> expected_same_session_complete
                        OR (same_session_complete AND next_purchase IS NOT NULL)
                        OR (next_purchase IS NOT NULL AND next_purchase <= session_end)
                        OR (same_session_complete AND same_session_seconds <= 0)
                        OR (observed_recovery AND (recovery_seconds <= 0 OR next_purchase > coverage_end))
                    ) AS invalid_anchors
                FROM cart_results
            """).fetchone())
            collect_recovery(con)
            collect_timing(con)
            collect_removal(con)
            for table in ["cart_results", "product_units", "session_units", "eligible_events"]:
                con.execute(f"DROP TABLE {table}")
    finally:
        con.close()

if not cart_rows:
    raise ValueError("No eligible partitions found.")

print("[3/5] Reconciling cart populations and calculating recovery windows...", flush=True)
cart = sum_grid(cart_rows, ["grain", "period"], [GRAINS, PERIODS])
cart["strict_noncompletion_units"] = cart["cart_units"] - cart["strict_cart_purchase"]
base = baseline.set_index(["grain", "period"])
BASE_COLUMNS = ["eligible_units", "raw_events", "distinct_records", "view_units",
                "remove_units", "purchase_units", "cart_units",
                "cart_purchase_units", "cart_without_purchase"]
for row in cart.to_dict("records"):
    prefix = f"{row['grain']}|{row['period']}"
    expected = base.loc[(row["grain"], row["period"])]
    for column in BASE_COLUMNS:
        add_check(f"{prefix}|stage08_{column}", expected[column], row[column])
    add_check(f"{prefix}|cart_status_partition", row["cart_units"],
              row["strict_cart_purchase"] + row["tie_only_units"]
              + row["prior_purchase_only_units"] + row["cart_without_purchase"])
    add_check(f"{prefix}|relaxed_partition", row["relaxed_cart_purchase"],
              row["strict_cart_purchase"] + row["tie_only_units"])
    add_check(f"{prefix}|strict_full_bound", 0,
              max(0, expected["strict_full_units"] - row["strict_cart_purchase"]))
    add_check(f"{prefix}|relaxed_full_bound", 0,
              max(0, expected["relaxed_full_units"] - row["relaxed_cart_purchase"]))

CART_FIELDS = [c for c in cart.columns if c not in ["grain", "period"]]
for grain in GRAINS:
    data = cart[cart["grain"] == grain].set_index("period")
    for col in CART_FIELDS:
        add_check(f"{grain}|monthly_sum_{col}", data.loc["Overall", col],
                  data.drop("Overall")[col].sum())

session = cart[(cart["grain"] == "Session") & (cart["period"] == "Overall")].iloc[0]
product = cart[(cart["grain"] == "Session-Product") & (cart["period"] == "Overall")].iloc[0]
for col in ["raw_events", "distinct_records"]:
    add_check(f"coverage_{col}", session[col], coverage[col].sum())
    add_check(f"session_product_bridge_{col}", session[col], product[col])
add_check("cart_anchor_count", product["cart_units"], sum(r[0] for r in diagnostics))
add_check("same_session_match_count", product["strict_cart_purchase"], sum(r[1] for r in diagnostics))
add_check("invalid_cart_anchor_matches", 0, sum(r[2] for r in diagnostics))

# First-cart month differs from the stage 08 first-event month.
# The same full reporting month grid is retained for both conventions.
recovery = sum_grid(recovery_rows, ["scope", "period"], [SCOPES, PERIODS])
windows = sum_grid(window_rows, ["scope", "period", "window_label"],
                   [SCOPES, PERIODS, [label for label, _ in WINDOWS]])
# window_seconds is a dimension, not an additive statistic across partitions.
windows["window_seconds"] = windows["window_label"].map(dict(WINDOWS))
recovery_index = recovery.set_index(["scope", "period"])

for scope in SCOPES:
    expected = (product["strict_noncompletion_units"] if scope == SCOPES[0]
                else product["cart_without_purchase"])
    add_check(f"{scope}|candidate_baseline", expected,
              recovery_index.loc[(scope, "Overall"), "candidate_units"])
    subset = recovery[recovery["scope"] == scope].set_index("period")
    for col in recovery.columns.drop(["scope", "period"]):
        add_check(f"{scope}|monthly_sum_{col}", subset.loc["Overall", col],
                  subset.drop("Overall")[col].sum())
    for period in PERIODS:
        r = recovery_index.loc[(scope, period)]
        prefix = f"{scope}|{period}"
        add_check(f"{prefix}|observed_status_partition", r["candidate_units"],
                  r["observed_recovered_units"] + r["no_recovery_observed_units"])
        add_check(f"{prefix}|gap_purchase_subset", 0,
                  max(0, r["purchase_after_gap_units"] - r["no_recovery_observed_units"]))
        add_check(f"{prefix}|removal_bound", 0, max(0, r["removal_units"] - r["candidate_units"]))
        w = windows[(windows["scope"] == scope) & (windows["period"] == period)]
        previous_complete = r["candidate_units"]
        previous_known = 0
        previous_common = 0
        common_denominator = w.loc[w.window_label == "30 days", "complete_followup_units"].iloc[0]
        for row in w.to_dict("records"):
            label = row["window_label"]
            p = f"{prefix}|{label}"
            add_check(f"{p}|candidate_count", r["candidate_units"], row["candidate_units"])
            add_check(f"{p}|followup_partition", row["candidate_units"],
                      row["complete_followup_units"] + row["incomplete_followup_units"])
            add_check(f"{p}|complete_outcome_partition", row["complete_followup_units"],
                      row["recovered_units"] + row["no_purchase_by_window_units"])
            known = row["recovered_units"] + row["observed_recovery_in_incomplete_units"]
            add_check(f"{p}|incomplete_recovery_bound", 0,
                      max(0, row["observed_recovery_in_incomplete_units"] - row["incomplete_followup_units"]))
            add_check(f"{p}|observed_recovery_bound", 0,
                      max(0, known - r["observed_recovered_units"]))
            add_check(f"{p}|complete_followup_monotonic", 0,
                      max(0, row["complete_followup_units"] - previous_complete))
            add_check(f"{p}|known_recovery_monotonic", 0, max(0, previous_known - known))
            add_check(f"{p}|common_30d_denominator", common_denominator,
                      row["common_30d_followup_units"])
            add_check(f"{p}|common_30d_recovery_bound", 0,
                      max(0, row["recovered_common_30d_units"]
                          - min(common_denominator, row["recovered_units"])))
            add_check(f"{p}|common_30d_monotonic", 0,
                      max(0, previous_common - row["recovered_common_30d_units"]))
            if label == "30 days":
                add_check(f"{p}|common_30d_final_recovery", row["recovered_units"],
                          row["recovered_common_30d_units"])
            previous_complete = row["complete_followup_units"]
            previous_known = known
            previous_common = row["recovered_common_30d_units"]
    for label, _ in WINDOWS:
        w = windows[(windows.scope == scope) & (windows.window_label == label)].set_index("period")
        for col in windows.columns.drop(["scope", "period", "window_label", "window_seconds"]):
            add_check(f"{scope}|{label}|monthly_sum_{col}", w.loc["Overall", col],
                      w.drop("Overall")[col].sum())

# The narrow no-purchase-presence cohort is a subset of the ordered cohort.
for period in PERIODS:
    for col in ["candidate_units", "observed_recovered_units", "no_recovery_observed_units"]:
        add_check(f"{period}|narrow_subset_{col}", 0,
                  max(0, recovery_index.loc[(SCOPES[1], period), col]
                      - recovery_index.loc[(SCOPES[0], period), col]))

# Time distributions are conditional on observed complete/recovered anchors.
timing = sum_grid(timing_rows, ["path", "timing_band"], [PATHS, TIMING_BANDS])
expected_recovery = recovery_index.loc[(SCOPES[0], "Overall"), "observed_recovered_units"]
for path, expected in zip(PATHS, [product["strict_cart_purchase"], expected_recovery]):
    add_check(f"timing|{path}", expected, timing.loc[timing.path == path, "units"].sum())

removal = (pd.concat(removal_rows, ignore_index=True)
           .groupby("removal_group", as_index=False).sum(numeric_only=True)
           .set_index("removal_group").reindex(REMOVAL_GROUPS, fill_value=0).reset_index())
for col, expected in [
    ("cart_units", product["cart_units"]),
    ("same_session_complete_units", product["strict_cart_purchase"]),
    ("candidate_units", product["strict_noncompletion_units"]),
    ("observed_recovered_units", expected_recovery),
]:
    add_check(f"removal|{col}", expected, removal[col].sum())
w7 = windows[(windows.scope == SCOPES[0]) & (windows.period == "Overall")
             & (windows.window_label == "7 days")].iloc[0]
add_check("removal|complete_7d_followup", w7["complete_followup_units"],
          removal["complete_7d_followup_units"].sum())
add_check("removal|recovered_7d", w7["recovered_units"], removal["recovered_7d_units"].sum())

print("[4/5] Building rates and analytical definitions...", flush=True)

def add_cart_rates(row):
    row["purchase_presence_pct"] = ratio(row["cart_purchase_units"], row["cart_units"])
    row["no_purchase_presence_pct"] = ratio(row["cart_without_purchase"], row["cart_units"])
    row["strict_completion_pct"] = ratio(row["strict_cart_purchase"], row["cart_units"])
    row["relaxed_completion_pct"] = ratio(row["relaxed_cart_purchase"], row["cart_units"])
    row["strict_noncompletion_pct"] = ratio(row["strict_noncompletion_units"], row["cart_units"])
    return row


def add_recovery_rates(row):
    row["observed_recovery_pct"] = ratio(row["observed_recovered_units"], row["candidate_units"])
    row["no_observed_recovery_pct"] = ratio(row["no_recovery_observed_units"], row["candidate_units"])
    return row


def add_window_rates(row):
    row["recovery_pct"] = ratio(row["recovered_units"], row["complete_followup_units"])
    row["no_purchase_by_window_pct"] = ratio(row["no_purchase_by_window_units"], row["complete_followup_units"])
    row["incomplete_followup_pct"] = ratio(row["incomplete_followup_units"], row["candidate_units"])
    row["recovery_common_30d_pct"] = ratio(row["recovered_common_30d_units"], row["common_30d_followup_units"])
    return row


cart = pd.DataFrame([add_cart_rates(r) for r in cart.to_dict("records")])
recovery = pd.DataFrame([add_recovery_rates(r) for r in recovery.to_dict("records")])
windows = pd.DataFrame([add_window_rates(r) for r in windows.to_dict("records")])
timing["share_of_path_pct"] = [
    ratio(r.units, timing.loc[timing.path == r.path, "units"].sum())
    for r in timing.itertuples(index=False)
]
removal["same_session_completion_pct"] = [
    ratio(r.same_session_complete_units, r.cart_units) for r in removal.itertuples(index=False)]
removal["observed_recovery_pct"] = [
    ratio(r.observed_recovered_units, r.candidate_units) for r in removal.itertuples(index=False)]
removal["recovery_7d_pct"] = [
    ratio(r.recovered_7d_units, r.complete_7d_followup_units) for r in removal.itertuples(index=False)]

definitions = pd.DataFrame([
    ("Population", "Stage 03 session-eligible events only; valid user, session, product and timestamp. Raw counts retain multiplicity."),
    ("Session", "Composite user-session pair. Cart and purchase may refer to different products; comparison baseline only."),
    ("Session-Product", "Composite user-session-product triple. One cart anchor per carted triple, regardless of repeated cart records."),
    ("Cart anchor", "First observed cart timestamp in the unit. No view is required in stage 09."),
    ("Purchase presence", "Any recorded purchase in the unit, regardless of its timestamp. No-purchase presence matches stage 08 cart-without-purchase."),
    ("Strict completion", "At least one purchase of the same analytical unit strictly later than its first cart. For recovery the unit is Session-Product."),
    ("Relaxed completion", "Purchase at or later than first cart. Equal timestamps do not verify chronology."),
    ("Tie-only / prior-only", "Latest purchase equals first cart / precedes first cart; neither meets strict completion."),
    ("Candidate scope", "Main cohort: no strictly subsequent same-session product purchase. Narrow cohort: no same-session product purchase at all."),
    ("Session end", "Last eligible observed event of the entire user-session pair, including other products. Not a verified exit time."),
    ("Recovery proxy", "First strictly later purchase of the same user and product after the complete observed session end, within the contiguous observed coverage block. Earlier overlapping-session purchases and timestamp ties at end are excluded."),
    ("Multiple attribution", "One later purchase can match multiple earlier carted session-product units. Counts are anchors, not distinct sales, orders, recovered baskets or quantity."),
    ("Observed coverage", "Consecutive UTC dates with at least one session-eligible event form a block. Follow-up ends at the final observed timestamp of that block. Missing dates break coverage, but observed dates do not guarantee complete tracking."),
    ("Purchase after gap", "Earliest later purchase lies beyond the anchor's observed coverage block; excluded from observed recovery and fixed-window rates."),
    ("Fixed windows", "1 hour, 24 hours, 7 days and 30 days after observed session end. Include boundary at window end; exclude purchases exactly at session end."),
    ("Complete follow-up", "Session end plus the full window does not exceed coverage end. Incomplete anchors excluded even if an early purchase is observed; such known purchases reported separately."),
    ("Recovery rate", "Complete-follow-up candidates with purchase by horizon divided by all candidates with complete follow-up for that horizon."),
    ("Common 30-day cohort", "Sensitivity: all four horizons use only anchors with complete 30-day follow-up. This common denominator yields cumulative nondecreasing observed recovery rates."),
    ("No purchase by window", "Complete-follow-up candidates without a qualifying observed later purchase by horizon. Not permanent abandonment."),
    ("Observed recovery share", "Candidates with any qualifying subsequent purchase within their available coverage divided by all candidates. Descriptive only because follow-up varies."),
    ("Month attribution", "Cart baseline uses first eligible event month (stage 08); recovery reports use first cart month, even if the session ends in a later month."),
    ("Timing", "Same-session delay from first cart to earliest strictly subsequent same-product purchase; recovery delay from session end to first subsequent qualifying purchase. Conditional distributions, not time-to-event survival estimates."),
    ("Removal", "Same-product removal strictly after first cart and strictly before first later same-session purchase, or any strictly later removal if no such purchase. Not evidence of final cart state; groups are descriptive and post-outcome."),
    ("Limitations", "No unique cart/order ID, quantities, tracking completeness or final abandonment status. Purchases may reflect a new cart; no causal recovery intervention is measured."),
    ("Zero denominator", "Undefined rates exported blank."),
], columns=["metric", "definition"])

# Export a continuous date calendar, including missing dates which break blocks.
coverage["event_date"] = pd.to_datetime(coverage["event_date"])
calendar = pd.date_range(coverage.event_date.min(), coverage.event_date.max(), freq="D")
coverage = coverage.set_index("event_date").reindex(calendar).rename_axis("event_date").reset_index()
coverage["observed_day"] = coverage["coverage_block"].notna()
for col in ["raw_events", "distinct_records"]:
    coverage[col] = coverage[col].fillna(0).astype("int64")
coverage["coverage_block"] = coverage["coverage_block"].astype("Int64")
coverage["event_date"] = coverage["event_date"].dt.strftime("%Y-%m-%d")

print("[5/5] Validating and exporting stage 09 reports...", flush=True)
validation = write_validation()
failed = validation[validation.status != "PASS"]
if not failed.empty:
    print(failed.to_string(index=False), flush=True)
    raise ValueError("Stage 09 validation failed. Check 09_validation.csv and previous-stage inputs.")

reports = {
    "09_cart_summary.csv": cart[cart.period == "Overall"],
    "09_monthly_cart.csv": cart[cart.period != "Overall"],
    "09_recovery_summary.csv": recovery,
    "09_recovery_windows.csv": windows,
    "09_purchase_timing.csv": timing,
    "09_removal_behavior.csv": removal,
    "09_calendar_coverage.csv": coverage,
    "09_metric_definitions.csv": definitions,
}
for name, frame in reports.items():
    frame.to_csv(REPORT_DIR / name, index=False, float_format="%.6f")
    print(f"  Saved {name}: {len(frame):,} rows", flush=True)
print(f"Validation: {len(validation):,} PASS, 0 FAIL", flush=True)
print(cart.loc[cart.period == "Overall", ["grain", "cart_units", "cart_without_purchase",
                                          "strict_cart_purchase", "strict_noncompletion_pct"]].to_string(index=False))
print(windows.loc[(windows.scope == SCOPES[0]) & (windows.period == "Overall"),
                  ["window_label", "complete_followup_units", "recovered_units", "recovery_pct"]].to_string(index=False))
print("Stage 09 complete.", flush=True)
