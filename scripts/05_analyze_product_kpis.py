from pathlib import Path
from tempfile import TemporaryDirectory
import math

import duckdb
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "reports" / "tables"
EVENT_FILE = ROOT / "dataset" / "processed" / "events.parquet"
SESSION_FILE = ROOT / "dataset" / "processed" / "sessions.parquet"
SQL_FILE = ROOT / "sql" / "05_product_kpis.sql"
MEMORY_LIMIT = "4GB"
THREADS = 4

REPORT_DIR.mkdir(parents=True, exist_ok=True)

for path in [EVENT_FILE, SESSION_FILE]:
    if not path.is_file():
        raise FileNotFoundError(f"Missing {path}. Run stages 03 and 04 first.")

for stage in ["03", "04"]:
    checks = pd.read_csv(REPORT_DIR / f"{stage}_validation.csv")
    if (checks.empty or checks["check_name"].duplicated().any()
            or not checks["status"].eq("PASS").all()):
        raise ValueError(f"Stage {stage} validation failed. Rerun that stage.")

preparation = pd.read_csv(REPORT_DIR / "03_preparation_summary.csv")
previous_total = pd.read_csv(REPORT_DIR / "04_session_summary.csv")
previous_monthly = pd.read_csv(REPORT_DIR / "04_monthly_sessions.csv")

if (
    (preparation["source_file"] == "ALL_FILES").sum() != 1
    or preparation["source_file"].duplicated().any()
    or len(previous_total) != 1
    or previous_monthly["session_month"].duplicated().any()
):
    raise ValueError("Invalid stage 03 or 04 baseline reports.")

prepared = preparation.loc[preparation["source_file"] == "ALL_FILES"].iloc[0]

ADDITIVE_USER = [
    "raw_events", "distinct_records", "raw_purchase_events",
    "distinct_purchase_records", "value_eligible_raw_purchase_events",
    "value_eligible_distinct_purchase_records", "raw_purchase_event_value",
    "distinct_purchase_record_value", "session_eligible_raw_events",
    "session_eligible_distinct_records",
]
VALUES = ["raw_purchase_event_value", "distinct_purchase_record_value"]
ADDITIVE_SESSION = [
    "sessions", "purchase_sessions", "raw_events", "distinct_records",
    "raw_purchase_events", "distinct_purchase_records",
    "value_eligible_raw_purchase_events", "value_eligible_distinct_purchase_records",
    "raw_purchase_event_value", "distinct_purchase_record_value",
]
validation = []


def sql_path(path):
    return "'" + path.as_posix().replace("'", "''") + "'"


def add_check(name, expected, actual, floating=False):
    if floating:
        expected, actual = float(expected), float(actual)
        passed = math.isclose(expected, actual, rel_tol=1e-10, abs_tol=0.0001)
    else:
        expected, actual = int(expected), int(actual)
        passed = expected == actual
    validation.append({
        "check_name": name,
        "expected": expected,
        "actual": actual,
        "difference": actual - expected,
        "status": "PASS" if passed else "FAIL",
    })


def ratio(numerator, denominator, scale=1):
    return numerator.div(denominator.where(denominator.ne(0))) * scale


def user_rates(frame):
    frame["user_purchase_pct"] = ratio(frame["buyers"], frame["active_users"], 100)
    frame["raw_events_per_user"] = ratio(frame["raw_events"], frame["active_users"])
    frame["distinct_records_per_user"] = ratio(frame["distinct_records"], frame["active_users"])
    frame["raw_purchase_events_per_buyer"] = ratio(frame["raw_purchase_events"], frame["buyers"])
    frame["distinct_purchase_records_per_buyer"] = ratio(
        frame["distinct_purchase_records"], frame["buyers"]
    )
    frame["session_eligible_event_pct"] = ratio(
        frame["session_eligible_raw_events"], frame["raw_events"], 100
    )
    return frame


def session_rates(frame):
    frame["purchase_session_pct"] = ratio(frame["purchase_sessions"], frame["sessions"], 100)
    frame["sessions_per_session_user"] = ratio(frame["sessions"], frame["distinct_users"])
    frame["raw_events_per_session"] = ratio(frame["raw_events"], frame["sessions"])
    frame["distinct_records_per_session"] = ratio(frame["distinct_records"], frame["sessions"])
    frame["raw_purchase_event_value_per_session"] = ratio(
        frame["raw_purchase_event_value"], frame["sessions"]
    )
    frame["distinct_purchase_record_value_per_session"] = ratio(
        frame["distinct_purchase_record_value"], frame["sessions"]
    )
    return frame


print("Stage 05 - Product KPI analysis", flush=True)
print("[1/5] Aggregating eligible user events and session features...", flush=True)

sql = SQL_FILE.read_text(encoding="utf-8")
sql = sql.replace("'dataset/processed/events.parquet'", sql_path(EVENT_FILE))
sql = sql.replace("'dataset/processed/sessions.parquet'", sql_path(SESSION_FILE))

with TemporaryDirectory(prefix="stage05_") as temp_dir:
    con = duckdb.connect()
    try:
        con.execute(f"SET memory_limit = '{MEMORY_LIMIT}'")
        con.execute(f"SET threads = {THREADS}")
        con.execute(f"SET temp_directory = {sql_path(Path(temp_dir))}")
        con.execute("SET preserve_insertion_order = false")
        con.execute(sql)
        print("  Daily user KPIs...", flush=True)
        daily = con.execute("SELECT * FROM daily_user_kpis ORDER BY event_date").df()
        print("  Monthly and overall unique users...", flush=True)
        user_counts = con.execute("SELECT * FROM user_month_and_total").df()
        print("  Monthly and overall session KPIs...", flush=True)
        session_counts = con.execute("SELECT * FROM session_month_and_total").df()
        bridge = con.execute("SELECT * FROM session_event_bridge").df().iloc[0]
    finally:
        con.close()

if daily.empty or session_counts["sessions"].max() == 0:
    raise ValueError("No eligible user events or sessions.")

print("[2/5] Constructing UTC reporting calendar and rates...", flush=True)

# Include every calendar day of each available source month, plus any
# additional UTC event months. Zero means no eligible event was recorded.
source_names = preparation.loc[preparation["source_file"] != "ALL_FILES", "source_file"]
source_months = pd.to_datetime(
    source_names.map(lambda name: Path(name).stem), format="%Y-%b"
).dt.to_period("M")
daily["event_date"] = pd.to_datetime(daily["event_date"])
event_months = daily["event_date"].dt.to_period("M")
months = sorted(set(source_months) | set(event_months))
calendar = pd.DatetimeIndex([
    day for month in months
    for day in pd.date_range(month.start_time, month.end_time.normalize(), freq="D")
])
daily = daily.set_index("event_date").reindex(calendar, fill_value=0)
daily.index.name = "event_date"
daily = daily.reset_index()
daily["event_month"] = daily["event_date"].dt.strftime("%Y-%m")
daily["has_eligible_events"] = daily["raw_events"].gt(0)
daily["source_month_available"] = daily["event_date"].dt.to_period("M").isin(source_months)
daily = user_rates(daily)

monthly = daily.groupby("event_month", as_index=False)[ADDITIVE_USER].sum()
calendar_stats = daily.groupby("event_month", as_index=False).agg(
    calendar_days=("event_date", "size"),
    days_with_eligible_events=("has_eligible_events", "sum"),
    avg_dau=("active_users", "mean"),
    source_month_available=("source_month_available", "all"),
)
monthly_counts = user_counts.loc[user_counts["event_month"].notna()].copy()
monthly_counts["event_month"] = pd.to_datetime(monthly_counts["event_month"]).dt.strftime("%Y-%m")
monthly = monthly.merge(monthly_counts, on="event_month", how="left", validate="one_to_one")
monthly[["active_users", "buyers"]] = monthly[["active_users", "buyers"]].fillna(0).astype("int64")
monthly = monthly.merge(calendar_stats, on="event_month", validate="one_to_one")
monthly["avg_dau_observed_days"] = (
    daily.groupby("event_month")["active_users"].sum().reindex(monthly["event_month"]).to_numpy()
    / monthly["days_with_eligible_events"].where(monthly["days_with_eligible_events"].ne(0))
)
monthly["dau_mau_pct"] = ratio(monthly["avg_dau"], monthly["active_users"], 100)
monthly = user_rates(monthly)

total_users = user_counts.loc[user_counts["event_month"].isna()].drop(columns="event_month").reset_index(drop=True)
for field in ADDITIVE_USER:
    total_users[field] = daily[field].sum()
total_users["calendar_days"] = len(daily)
total_users["days_with_eligible_events"] = int(daily["has_eligible_events"].sum())
total_users["avg_dau"] = daily["active_users"].mean()
total_users["avg_dau_observed_days"] = daily.loc[daily["has_eligible_events"], "active_users"].mean()
total_users["avg_mau"] = monthly["active_users"].mean()
total_users["avg_monthly_dau_mau_pct"] = monthly["dau_mau_pct"].mean()
total_users = user_rates(total_users)

monthly_sessions = session_counts.loc[session_counts["session_month"].notna()].copy()
monthly_sessions["session_month"] = pd.to_datetime(
    monthly_sessions["session_month"]
).dt.strftime("%Y-%m")
monthly_sessions = session_rates(monthly_sessions.sort_values("session_month").reset_index(drop=True))
total_sessions = session_rates(
    session_counts.loc[session_counts["session_month"].isna()].drop(columns="session_month").reset_index(drop=True)
)

# Prefix the overall columns so event and session denominators remain explicit.
summary = pd.concat(
    [total_users.add_prefix("user_"), total_sessions.add_prefix("session_")], axis=1
)
summary = summary.rename(columns={
    "user_active_users": "active_users",
    "user_buyers": "buyers",
    "user_user_purchase_pct": "user_purchase_pct",
    "user_avg_dau": "avg_dau",
    "user_avg_dau_observed_days": "avg_dau_observed_days",
    "user_avg_mau": "avg_mau",
    "user_avg_monthly_dau_mau_pct": "avg_monthly_dau_mau_pct",
    "session_sessions": "sessions",
    "session_distinct_users": "session_users",
    "session_purchase_sessions": "purchase_sessions",
    "session_purchase_session_pct": "purchase_session_pct",
    "session_sessions_per_session_user": "sessions_per_session_user",
})
summary.insert(0, "period_end", daily["event_date"].max().strftime("%Y-%m-%d"))
summary.insert(0, "period_start", daily["event_date"].min().strftime("%Y-%m-%d"))

print("[3/5] Reconciling counts, purchases, and values...", flush=True)

for field, baseline in {
    "raw_events": "user_eligible_raw_rows",
    "distinct_records": "user_eligible_prepared_rows",
    "session_eligible_raw_events": "session_eligible_raw_rows",
    "session_eligible_distinct_records": "session_eligible_prepared_rows",
    "value_eligible_raw_purchase_events": "purchase_value_eligible_raw_rows",
}.items():
    add_check(f"stage03_{field}", prepared[baseline], total_users[field].iloc[0])

for field in ADDITIVE_SESSION + ["distinct_users"]:
    add_check(f"stage04_{field}", previous_total[field].iloc[0],
              total_sessions[field].iloc[0], field in VALUES)
    if field in bridge.index:
        add_check(f"session_event_bridge_{field}", bridge[field],
                  total_sessions[field].iloc[0], field in VALUES)

for field in ADDITIVE_USER:
    add_check(f"monthly_user_sum_{field}", total_users[field].iloc[0],
              monthly[field].sum(), field in VALUES)

for field in ADDITIVE_SESSION:
    add_check(f"monthly_session_sum_{field}", total_sessions[field].iloc[0],
              monthly_sessions[field].sum(), field in VALUES)

add_check("session_month_coverage", 1, set(monthly_sessions["session_month"]) == set(previous_monthly["session_month"]))
old_months = previous_monthly.set_index("session_month")
for _, row in monthly_sessions.iterrows():
    month = row["session_month"]
    if month not in old_months.index:
        continue
    for field in ADDITIVE_SESSION + ["distinct_users"]:
        add_check(f"stage04_{month}_{field}", old_months.loc[month, field],
                  row[field], field in VALUES)

for name, frame in [("daily", daily), ("monthly", monthly), ("overall", total_users)]:
    add_check(f"{name}_buyer_bounds", 0, (frame["buyers"] > frame["active_users"]).sum())
    add_check(f"{name}_purchase_count_bounds", 0, (frame["buyers"] > frame["distinct_purchase_records"]).sum())
    add_check(f"{name}_multiplicity_bounds", 0, (frame["distinct_records"] > frame["raw_events"]).sum())
    add_check(f"{name}_value_eligible_bounds", 0, (frame["value_eligible_raw_purchase_events"] > frame["raw_purchase_events"]).sum())
    add_check(f"{name}_session_eligible_bounds", 0, (frame["session_eligible_raw_events"] > frame["raw_events"]).sum())

daily_bounds = daily.groupby("event_month")[["active_users", "buyers"]].agg(["max", "sum"])
daily_bounds = daily_bounds.reindex(monthly["event_month"])
for field in ["active_users", "buyers"]:
    add_check(f"monthly_{field}_at_least_daily_max", 0,
              (monthly[field].to_numpy() < daily_bounds[(field, "max")].to_numpy()).sum())
    add_check(f"monthly_{field}_at_most_daily_sum", 0,
              (monthly[field].to_numpy() > daily_bounds[(field, "sum")].to_numpy()).sum())
    add_check(f"overall_{field}_at_most_monthly_sum", 1,
              total_users[field].iloc[0] <= monthly[field].sum())

add_check("monthly_unique_user_bounds", 0, (monthly["active_users"] > total_users["active_users"].iloc[0]).sum())
add_check("monthly_unique_buyer_bounds", 0, (monthly["buyers"] > total_users["buyers"].iloc[0]).sum())
add_check("overall_session_user_subset", 1, total_sessions["distinct_users"].iloc[0] <= total_users["active_users"].iloc[0])
add_check("monthly_stickiness_bounds", 0, (monthly["dau_mau_pct"] > 100).sum())
add_check("session_purchase_bounds", 0, (monthly_sessions["purchase_sessions"] > monthly_sessions["sessions"]).sum())

checks = pd.DataFrame(validation)
checks.to_csv(REPORT_DIR / "05_validation.csv", index=False, float_format="%.8f")
if not checks["status"].eq("PASS").all():
    raise ValueError("Stage 05 validation failed. Review 05_validation.csv before plotting.")

print("[4/5] Writing KPI definitions and reports...", flush=True)

definitions = pd.DataFrame([
    ["Active users / DAU / MAU", "Distinct eligible user IDs in the selected UTC event period", "user_event_eligible; missing session IDs included"],
    ["Average DAU", "Sum of daily active users / calendar days", "Available source months plus additional event months; no recorded eligible events = 0; not proof of complete tracking"],
    ["Average MAU", "Unweighted mean of monthly active-user counts", "Distinct users over the full period are reported separately"],
    ["DAU/MAU (%)", "Monthly average DAU / monthly active users x 100", "Blank when MAU = 0; overall mean is the unweighted mean of defined monthly ratios"],
    ["User purchase rate (%)", "Distinct users with purchase / distinct active users x 100", "Any recorded purchase, regardless of price or session validity"],
    ["Events per user", "Weighted event count / active users", "Distinct-record version is a sensitivity measure"],
    ["Purchase events per buyer", "Weighted purchase events / distinct buyers", "Not orders or units; distinct-record version is sensitivity"],
    ["Session purchase rate (%)", "Sessions with any purchase / eligible sessions x 100", "Not an ordered funnel; session assigned to first observed UTC month"],
    ["Sessions per user", "Eligible sessions / distinct users with eligible sessions in the same session-start period", "Not divided by event-month active users"],
    ["Events per session", "Weighted session events / eligible sessions", "All events of sessions assigned by first observed month"],
    ["Purchase-event value", "Sum(price x event_multiplicity) for value-eligible purchases", "Recorded price units; nonnegative finite prices only; not net revenue, order value or profit"],
    ["Distinct purchase-record value", "Sum(price) once per eligible distinct purchase record", "Sensitivity to identical copies; not confirmed deduplicated sales"],
    ["Purchase-event value per session", "Weighted purchase-event value of eligible sessions / eligible sessions", "Includes sessions without purchases; separate distinct-record sensitivity"],
    ["Session-eligible event share (%)", "Weighted session-eligible events / weighted user-eligible events x 100", "Measures coverage, not conversion"],
], columns=["metric", "definition", "interpretation"])

daily["event_date"] = daily["event_date"].dt.strftime("%Y-%m-%d")
# Keep headline user counts near the start of each report.
front = ["event_month", "active_users", "buyers", "calendar_days",
         "days_with_eligible_events", "source_month_available", "avg_dau",
         "avg_dau_observed_days", "dau_mau_pct", "user_purchase_pct"]
monthly = monthly[front + [field for field in monthly.columns if field not in front]]
front = ["event_date", "event_month", "has_eligible_events", "source_month_available",
         "active_users", "buyers", "user_purchase_pct"]
daily = daily[front + [field for field in daily.columns if field not in front]]
reports = {
    "05_kpi_summary.csv": summary,
    "05_daily_user_kpis.csv": daily,
    "05_monthly_user_kpis.csv": monthly,
    "05_monthly_session_kpis.csv": monthly_sessions,
    "05_kpi_definitions.csv": definitions,
}
for name, frame in reports.items():
    frame.to_csv(REPORT_DIR / name, index=False, float_format="%.6f")
    print(f"  Saved: {name}", flush=True)

print(f"[5/5] {len(checks)} validation checks passed.", flush=True)
print(f"Active users: {total_users['active_users'].iloc[0]:,}")
print(f"Eligible sessions: {total_sessions['sessions'].iloc[0]:,}")
print(f"User purchase rate: {total_users['user_purchase_pct'].iloc[0]:.2f}%")
print(f"Session purchase rate: {total_sessions['purchase_session_pct'].iloc[0]:.2f}%")
print("Stage 05 complete.", flush=True)
