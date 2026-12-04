from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "reports" / "tables"
EVENT_FILE = ROOT / "dataset" / "processed" / "events.parquet"
SESSION_FILE = ROOT / "dataset" / "processed" / "sessions.parquet"
SQL_FILE = ROOT / "sql" / "06_event_behavior.sql"
MEMORY_LIMIT = "4GB"
THREADS = 4
EVENT_TYPES = ["view", "cart", "remove_from_cart", "purchase"]
SHORT_NAMES = ["view", "cart", "remove", "purchase"]
COUNTS = ["raw_events", "distinct_records"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

REPORT_DIR.mkdir(parents=True, exist_ok=True)
for path in [EVENT_FILE, SESSION_FILE, SQL_FILE]:
    if not path.is_file():
        raise FileNotFoundError(path)

for stage in ["03", "04"]:
    checks = pd.read_csv(REPORT_DIR / f"{stage}_validation.csv")
    if checks.empty or not checks["status"].eq("PASS").all():
        raise ValueError(f"Stage {stage} validation did not pass.")

baseline = pd.read_csv(REPORT_DIR / "03_event_type_counts.csv")
prep = pd.read_csv(REPORT_DIR / "03_preparation_summary.csv")
previous = pd.read_csv(REPORT_DIR / "04_session_summary.csv")
if len(previous) != 1 or (prep["source_file"] == "ALL_FILES").sum() != 1:
    raise ValueError("Invalid baseline summaries.")
previous = previous.iloc[0]
all_prep = prep.loc[prep["source_file"] == "ALL_FILES"].iloc[0]
source_baseline = baseline.loc[baseline["source_file"] != "ALL_FILES"].copy()
if source_baseline.duplicated(["source_file", "event_type"]).any():
    raise ValueError("Duplicate keys in stage 03 event report.")


def sql_path(path):
    return "'" + path.as_posix().replace("'", "''") + "'"


def ratio(numerator, denominator):
    if isinstance(denominator, pd.Series):
        return numerator / denominator.where(denominator != 0)
    return numerator / denominator if denominator else float("nan")


def add_mix(frame, group=None):
    frame["extra_records"] = frame.raw_events - frame.distinct_records
    frame["extra_record_pct"] = 100 * ratio(frame.extra_records, frame.raw_events)
    for col in COUNTS:
        total = frame.groupby(group)[col].transform("sum") if group else frame[col].sum()
        frame[col + "_share_pct"] = 100 * ratio(frame[col], total)
    return frame


validation = []


def check(name, expected, actual):
    expected, actual = int(expected), int(actual)
    validation.append({"check_name": name, "expected": expected, "actual": actual,
                       "difference": actual - expected,
                       "status": "PASS" if actual == expected else "FAIL"})


print("Stage 06 - Event behavior analysis", flush=True)
sql = SQL_FILE.read_text(encoding="utf-8")
sql = sql.replace("'dataset/processed/events.parquet'", sql_path(EVENT_FILE))
sql = sql.replace("'dataset/processed/sessions.parquet'", sql_path(SESSION_FILE))

with TemporaryDirectory(prefix="stage06_", dir=ROOT / "dataset") as temp_dir:
    con = duckdb.connect()
    try:
        con.execute(f"SET memory_limit = '{MEMORY_LIMIT}'")
        con.execute(f"SET threads = {THREADS}")
        con.execute(f"SET temp_directory = {sql_path(Path(temp_dir))}")
        con.execute("SET preserve_insertion_order = false")
        con.execute(sql)
        frames = {}
        for view in ["source_counts", "event_reach", "daily_activity", "hourly_activity", "session_activity"]:
            print(f"Reading {view}...", flush=True)
            frames[view] = con.execute(f"SELECT * FROM {view}").df()
        active_users = con.execute("SELECT COUNT(DISTINCT user_id) FROM eligible_events").fetchone()[0]
        # Detect malformed prepared time features before building the calendar.
        invalid = con.execute("""
            SELECT COUNT(*) FROM eligible_events
            WHERE event_date IS NULL OR event_hour IS NULL OR day_of_week IS NULL
               OR event_hour NOT BETWEEN 0 AND 23 OR day_of_week NOT BETWEEN 1 AND 7
               OR day_of_week != isodow(event_date)
               OR event_type IS NULL OR event_type NOT IN ('view','cart','remove_from_cart','purchase')
               OR user_id IS NULL OR event_multiplicity IS NULL OR event_multiplicity < 1
        """).fetchone()[0]
    finally:
        con.close()

print("Building reporting calendar and event profiles...", flush=True)
source = frames["source_counts"]
reach = frames["event_reach"]
daily = frames["daily_activity"]
heat = frames["hourly_activity"]
activity = frames["session_activity"]
if daily.empty or active_users == 0 or invalid:
    raise ValueError(f"No usable events or invalid prepared records: {invalid}")

# Count each calendar day in the available source months, including zero-activity days.
months = pd.to_datetime(prep.loc[prep.source_file != "ALL_FILES", "source_file"]
                        .map(lambda name: name.split(".")[0]), format="%Y-%b").dt.to_period("M")
calendar = pd.DatetimeIndex(sorted({date for month in months for date in
                                   pd.date_range(month.start_time, month.end_time.normalize())}))
daily["event_date"] = pd.to_datetime(daily.event_date).dt.normalize()
if not daily.event_date.isin(calendar).all():
    raise ValueError("Event dates fall outside the source-month calendar.")

# Fill absent event types with zero counts, not zero rates.
daily_index = pd.MultiIndex.from_product([calendar, EVENT_TYPES], names=["event_date", "event_type"])
daily = daily.set_index(["event_date", "event_type"]).reindex(daily_index, fill_value=0).reset_index()
daily["event_month"] = daily.event_date.dt.strftime("%Y-%m")
daily = add_mix(daily, "event_date")
monthly = add_mix(daily.groupby(["event_month", "event_type"], as_index=False)[COUNTS].sum(), "event_month")
monthly["calendar_days"] = monthly.event_month.map(calendar.to_period("M").value_counts().rename(index=str))
monthly["raw_events_per_calendar_day"] = ratio(monthly.raw_events, monthly.calendar_days)
monthly["distinct_records_per_calendar_day"] = ratio(monthly.distinct_records, monthly.calendar_days)

heat_index = pd.MultiIndex.from_product([range(1, 8), range(24), EVENT_TYPES],
                                       names=["day_of_week", "event_hour", "event_type"])
heat = heat.set_index(["day_of_week", "event_hour", "event_type"]).reindex(heat_index, fill_value=0).reset_index()
heat["day_name"] = heat.day_of_week.map(dict(enumerate(DAYS, 1)))
heat["calendar_days"] = heat.day_of_week.map(pd.Series(calendar.dayofweek + 1).value_counts()).fillna(0).astype(int)
heat["raw_events_per_calendar_day"] = ratio(heat.raw_events, heat.calendar_days)
heat["distinct_records_per_calendar_day"] = ratio(heat.distinct_records, heat.calendar_days)
heat["extra_records"] = heat.raw_events - heat.distinct_records
heat["extra_record_pct"] = 100 * ratio(heat.extra_records, heat.raw_events)
hourly = add_mix(heat.groupby(["event_hour", "event_type"], as_index=False)[COUNTS].sum(), "event_hour")
hourly["calendar_days"] = len(calendar)
hourly["raw_events_per_calendar_day"] = ratio(hourly.raw_events, len(calendar))
hourly["distinct_records_per_calendar_day"] = ratio(hourly.distinct_records, len(calendar))

# Compare all sessions with and without a recorded purchase, not ordered paths.
behavior_rows = []
for purchased in [False, True]:
    selected = activity.loc[activity.has_purchase == purchased]
    group = selected.iloc[0] if not selected.empty else None
    n = int(group.sessions) if group is not None else 0
    for event, short in zip(EVENT_TYPES, SHORT_NAMES):
        raw = int(group[f"raw_{short}_events"]) if n else 0
        distinct = int(group[f"distinct_{short}_records"]) if n else 0
        present = int(group[f"{short}_sessions"]) if n else 0
        behavior_rows.append({"purchase_group": "Purchase present" if purchased else "No purchase recorded",
                              "event_type": event, "sessions": n, "event_sessions": present,
                              "raw_events": raw, "distinct_records": distinct,
                              "event_session_pct": 100 * ratio(present, n),
                              "raw_events_per_session": ratio(raw, n),
                              "distinct_records_per_session": ratio(distinct, n),
                              "raw_events_per_event_session": ratio(raw, present)})
behavior = pd.DataFrame(behavior_rows)

summary = reach.set_index("event_type").reindex(EVENT_TYPES, fill_value=0).reset_index()
summary = add_mix(summary)
summary["active_users"] = active_users
summary["user_reach_pct"] = 100 * ratio(summary.event_users, active_users)
summary["raw_events_per_event_user"] = ratio(summary.raw_events, summary.event_users)
summary["distinct_records_per_event_user"] = ratio(summary.distinct_records, summary.event_users)
summary["event_sessions"] = summary.event_type.map(behavior.groupby("event_type").event_sessions.sum())
summary["eligible_sessions"] = int(activity.sessions.sum())
summary["session_reach_pct"] = 100 * ratio(summary.event_sessions, summary.eligible_sessions)

print("Reconciling event and session totals...", flush=True)
check("invalid_prepared_event_fields", 0, invalid)
# Compare every source-file/event-type pair with stage 03, including missing pairs.
joined = source.merge(source_baseline, on=["source_file", "event_type"], how="outer",
                      suffixes=("_actual", "_expected"), indicator=True, validate="one_to_one")
check("source_key_mismatches", 0, (joined._merge != "both").sum())
if not joined._merge.eq("both").all():
    pd.DataFrame(validation).to_csv(REPORT_DIR / "06_validation.csv", index=False)
    raise ValueError("Stage 03 event keys do not reconcile.")
for row in joined.itertuples(index=False):
    for col in ["raw_events", "distinct_records", "session_eligible_raw_events"]:
        check(f"{row.source_file}/{row.event_type}/{col}", getattr(row, col + "_expected"), getattr(row, col + "_actual"))
for col, expected in [("raw_events", "raw_rows"), ("distinct_records", "prepared_rows"),
                      ("eligible_raw_events", "user_eligible_raw_rows"),
                      ("eligible_distinct_records", "user_eligible_prepared_rows"),
                      ("session_eligible_raw_events", "session_eligible_raw_rows"),
                      ("session_eligible_distinct_records", "session_eligible_prepared_rows")]:
    check("source_total/" + col, all_prep[expected], source[col].sum())
check("session_total", previous.sessions, activity.sessions.sum())
check("purchase_session_total", previous.purchase_sessions, activity.purchase_sessions.sum())
for event, short in zip(EVENT_TYPES, SHORT_NAMES):
    s = summary.loc[summary.event_type == event].iloc[0]
    subset = source.loc[source.event_type == event]
    b = behavior.loc[behavior.event_type == event]
    for col, eligible_col, session_col, prior_col in [
        ("raw_events", "eligible_raw_events", "session_eligible_raw_events", f"raw_{short}_events"),
        ("distinct_records", "eligible_distinct_records", "session_eligible_distinct_records", f"distinct_{short}_records")]:
        check(f"{event}/eligible/{col}", subset[eligible_col].sum(), s[col])
        for label, frame in [("daily", daily), ("monthly", monthly), ("hourly", hourly), ("weekday_hour", heat)]:
            check(f"{event}/{label}/{col}", s[col], frame.loc[frame.event_type == event, col].sum())
        check(f"{event}/session_bridge/{col}", subset[session_col].sum(), b[col].sum())
        check(f"{event}/stage04/{col}", previous[prior_col], b[col].sum())
    check(f"{event}/session_presence", previous[f"{short}_sessions"], s.event_sessions)
    check(f"{event}/user_reach_bounds", 1, 0 <= s.event_users <= active_users)
    check(f"{event}/session_presence_bounds", 0, (b.event_sessions > b.sessions).sum())
check("calendar_day_count", len(calendar), daily.event_date.nunique())
check("negative_extra_records", 0, (summary.extra_records < 0).sum())
check("purchase_events_in_nonpurchase_sessions", 0, behavior.loc[(behavior.purchase_group == "No purchase recorded") & (behavior.event_type == "purchase"), "raw_events"].sum())
check("purchase_presence_in_purchase_sessions", 0, (behavior.loc[(behavior.purchase_group == "Purchase present") & (behavior.event_type == "purchase"), "event_sessions"] - behavior.loc[(behavior.purchase_group == "Purchase present") & (behavior.event_type == "purchase"), "sessions"]).abs().sum())

checks = pd.DataFrame(validation)
checks.to_csv(REPORT_DIR / "06_validation.csv", index=False)
if not checks.status.eq("PASS").all():
    print(checks.loc[checks.status == "FAIL"].to_string(index=False))
    raise ValueError("Validation failed. Existing analysis reports were not replaced.")

definitions = pd.DataFrame([
    ("raw_events", "Sum of event_multiplicity", "Eligible observed events; not unique actions"),
    ("distinct_records", "Count of prepared records", "Identical source records grouped within each file"),
    ("extra_record_pct", "100 * (raw_events - distinct_records) / raw_events", "Undefined for zero denominator"),
    ("event share", "100 * count / total count in the same time group", "Separate raw and distinct denominators"),
    ("user_reach_pct", "100 * distinct users with event / all eligible users", "Whole observation period; overlapping groups"),
    ("session_reach_pct", "100 * sessions containing event / all eligible sessions", "Whole observation period; not ordered funnel"),
    ("events_per_calendar_day", "Event count / available source calendar days", "UTC; weekday-hour uses count of that weekday"),
    ("event_session_pct", "100 * sessions containing event / sessions in purchase group", "Purchase presence only; groups defined over complete observed session"),
    ("events_per_session", "Event count / all sessions in purchase group", "Includes sessions with no such event; not causal"),
], columns=["metric", "definition", "scope"])

for name, frame in [("event_summary", summary), ("monthly_events", monthly), ("daily_events", daily),
                    ("hourly_events", hourly), ("weekday_hour", heat), ("session_behavior", behavior),
                    ("metric_definitions", definitions)]:
    path = REPORT_DIR / f"06_{name}.csv"
    frame.to_csv(path, index=False, float_format="%.6f")
    print(f"Saved {path.name}: {len(frame):,} rows")
print(f"Validation: {len(checks)}/{len(checks)} PASS")
