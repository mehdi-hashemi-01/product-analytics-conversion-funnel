"""Stage 16: historical purchase-event value and 28-day value estimation."""
from pathlib import Path
from tempfile import TemporaryDirectory
import math
import os

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
EVENTS = ROOT / "dataset" / "processed" / "events.parquet"
TABLES = ROOT / "reports" / "tables"
SQL = ROOT / "sql" / "16_customer_lifetime_value.sql"
THREADS = 4
MEMORY_LIMIT = "4GB"
MIN_TRAIN = 100
START = pd.Timestamp("2019-10-01")
END = pd.Timestamp("2020-03-01")       # exclusive
LOOKBACK_DAYS = 60
HORIZON_DAYS = 28
CUTS = [("2019-12-01", "train"), ("2020-01-01", "train"),
        ("2020-02-01", "holdout"), ("2020-03-01", "score")]
SCENARIO_PP = 1.0
EXPECTED_USERS = 1_639_358
EXPECTED_BUYERS = 110_518
VALUE_ORDER = ["Lower value", "Middle value", "High value", "Zero value",
               "Partial value", "No eligible value"]
GROUP = ["recency_group", "frequency_group", "value_group"]
REQUIRED = {"user_id", "event_type", "event_date", "event_multiplicity",
            "price", "user_event_eligible", "purchase_value_eligible"}


def ratio(a, b):
    return float(a / b) if b else np.nan


def sql_path(path):
    return "'" + str(path).replace("'", "''") + "'"


def scalar(db, sql):
    # Connection cursor API works on DuckDB 1.x and 2.x.
    return db.execute(sql).fetchone()[0]


def check(checks, name, actual, expected=True, close=False):
    passed = (math.isclose(float(actual), float(expected), rel_tol=1e-9, abs_tol=1e-6)
              if close else bool(actual == expected))
    checks.append(dict(check=name, observed=actual, expected=expected,
                       status="PASS" if passed else "FAIL"))


def read_source(db, path, checks):
    db.execute(f"CREATE VIEW source_events AS SELECT * FROM read_parquet({sql_path(path)})")
    cols = set(db.execute("DESCRIBE source_events").df()["column_name"])
    missing = REQUIRED - cols
    if missing:
        raise ValueError(f"Missing Stage 03 columns: {sorted(missing)}")
    bad = scalar(db, """SELECT COUNT(*) FROM source_events WHERE user_event_eligible
        AND (user_id IS NULL OR event_date IS NULL OR event_type IS NULL
             OR event_multiplicity IS NULL OR event_multiplicity <= 0
             OR event_multiplicity <> FLOOR(event_multiplicity)
             OR (event_type='purchase' AND purchase_value_eligible
                 AND (price IS NULL OR NOT isfinite(CAST(price AS DOUBLE)) OR price < 0)))""")
    check(checks, "Eligible fields and positive integral weights", bad, 0)
    if bad:
        raise ValueError("Invalid eligible event fields. Review Stage 03.")
    coverage = db.execute("""SELECT CAST(event_date AS DATE) AS event_date,
        COUNT(*) AS records, CAST(SUM(event_multiplicity) AS BIGINT) AS raw_events,
        COUNT(*) FILTER (WHERE event_type='purchase') AS purchase_records,
        CAST(SUM(CASE WHEN event_type='purchase' THEN event_multiplicity ELSE 0 END) AS BIGINT) AS purchase_events,
        CAST(SUM(CASE WHEN event_type='purchase' AND purchase_value_eligible THEN event_multiplicity ELSE 0 END) AS BIGINT) AS priced_events
        FROM source_events WHERE user_event_eligible GROUP BY 1 ORDER BY 1""").df()
    observed = pd.DatetimeIndex(pd.to_datetime(coverage.event_date)).normalize().astype("datetime64[ns]")
    required_days = pd.date_range(START, END - pd.Timedelta(days=1), freq="D")
    check(checks, "All 152 expected UTC dates, no extras", observed.equals(required_days))
    if not observed.equals(required_days):
        raise ValueError("Expected uninterrupted October 2019–February 2020 UTC coverage.")
    totals = db.execute("""SELECT COUNT(DISTINCT user_id) AS active_users,
        COUNT(DISTINCT user_id) FILTER (WHERE event_type='purchase') AS buyers,
        COUNT(*) FILTER (WHERE event_type='purchase') AS purchase_records,
        CAST(SUM(CASE WHEN event_type='purchase' THEN event_multiplicity ELSE 0 END) AS BIGINT) AS purchase_events,
        CAST(SUM(CASE WHEN event_type='purchase' AND purchase_value_eligible THEN event_multiplicity ELSE 0 END) AS BIGINT) AS priced_events,
        COUNT(*) FILTER (WHERE event_type='purchase' AND purchase_value_eligible) AS priced_records,
        COALESCE(SUM(CASE WHEN event_type='purchase' AND purchase_value_eligible THEN CAST(price AS DOUBLE)*event_multiplicity ELSE 0 END), 0) AS recorded_value,
        COALESCE(SUM(CASE WHEN event_type='purchase' AND purchase_value_eligible THEN CAST(price AS DOUBLE) ELSE 0 END), 0) AS distinct_value
        FROM source_events WHERE user_event_eligible""").df().iloc[0]
    return coverage, totals


def thresholds(frame):
    eligible = frame.loc[(frame.priced_events == frame.purchase_events) &
                         (frame.recorded_value > 0), "recorded_value"]
    if eligible.empty:
        raise ValueError("No complete positive-value buyers for value bands.")
    return float(eligible.quantile(.50)), float(eligible.quantile(.90))


def value_groups(frame, low, high):
    # Keep ties together; high-value takes precedence at tied thresholds.
    return np.select(
        [frame.priced_events.eq(0), frame.priced_events.lt(frame.purchase_events),
         frame.recorded_value.eq(0), frame.recorded_value.ge(high),
         frame.recorded_value.ge(low)],
        ["No eligible value", "Partial value", "Zero value", "High value", "Middle value"],
        default="Lower value")


def frequency_groups(days):
    return np.select([days.eq(1), days.eq(2), days.between(3, 4), days.between(5, 9)],
                     ["1", "2", "3–4", "5–9"], default="10+")


def describe_buyers(group, total_value):
    n = len(group)
    value = group.recorded_value.sum()
    return dict(buyers=n, purchase_days=int(group.purchase_days.sum()),
                purchase_events=int(group.purchase_events.sum()),
                purchase_records=int(group.purchase_records.sum()),
                priced_events=int(group.priced_events.sum()),
                recorded_value=float(value), distinct_value=float(group.distinct_value.sum()),
                value_share_pct=100 * ratio(value, total_value),
                mean_value_per_buyer=ratio(value, n),
                median_value_per_buyer=float(group.recorded_value.median()) if n else np.nan,
                mean_purchase_days=ratio(group.purchase_days.sum(), n),
                mean_value_per_priced_event=ratio(value, group.priced_events.sum()),
                value_coverage_pct=100 * ratio(group.priced_events.sum(), group.purchase_events.sum()))


def historical_reports(buyers, totals, checks):
    low, high = thresholds(buyers)
    buyers = buyers.copy()
    buyers["value_group"] = value_groups(buyers, low, high)
    buyers["frequency_group"] = frequency_groups(buyers.purchase_days)
    total_value = buyers.recorded_value.sum()
    summary = describe_buyers(buyers, total_value)
    summary.update(active_users=int(totals.active_users),
                   buyer_rate_pct=100 * ratio(len(buyers), totals.active_users),
                   mean_value_per_active_user=ratio(total_value, totals.active_users),
                   mean_value_per_purchase_day=ratio(total_value, buyers.purchase_days.sum()),
                   distinct_raw_value_difference=float(total_value-buyers.distinct_value.sum()),
                   complete_value_buyers=int((buyers.priced_events == buyers.purchase_events).sum()),
                   historical_p50=low, historical_p90=high)
    freq = pd.DataFrame([dict(frequency_group=k, **describe_buyers(
        buyers[buyers.frequency_group == k], total_value)) for k in ["1", "2", "3–4", "5–9", "10+"]])
    segments = pd.DataFrame([dict(value_group=k, **describe_buyers(
        buyers[buyers.value_group == k], total_value)) for k in VALUE_ORDER])
    # Rank all observed buyers by recorded, potentially partial, value.
    values = np.sort(buyers.recorded_value.to_numpy(dtype=float))[::-1]
    cumulative = np.cumsum(values)
    n = len(values)
    conc = []
    for pct in range(1, 101):
        k = math.ceil(n * pct / 100)
        v = float(cumulative[k-1])
        conc.append(dict(top_pct=pct, buyers=k, actual_buyer_share_pct=100*k/n,
                         recorded_value=v, value_share_pct=100*ratio(v, total_value)))
    concentration = pd.DataFrame(conc)
    for name in ["purchase_events", "purchase_records", "priced_events", "priced_records"]:
        check(checks, "Historical " + name, int(buyers[name].sum()), int(totals[name]))
    for name in ["recorded_value", "distinct_value"]:
        check(checks, "Historical " + name, buyers[name].sum(), totals[name], close=True)
    check(checks, "Historical unique buyer keys", buyers.user_id.nunique(), len(buyers))
    check(checks, "Historical buyer count", len(buyers), int(totals.buyers))
    for label, frame in [("Frequency", freq), ("Value segments", segments)]:
        check(checks, label+" population", int(frame.buyers.sum()), len(buyers))
        check(checks, label+" recorded value", frame.recorded_value.sum(), total_value, close=True)
    check(checks, "Concentration final value", concentration.recorded_value.iloc[-1], total_value, close=True)
    check(checks, "Concentration monotonic", bool(concentration.recorded_value.is_monotonic_increasing))
    return {"historical_summary": pd.DataFrame([summary]), "purchase_frequency": freq,
            "value_segments": segments, "value_concentration": concentration}


def add_features(frame, low, high):
    frame = frame.copy()
    frame["recency_group"] = np.select(
        [frame.recency_days.le(14), frame.recency_days.le(30)],
        ["1–14", "15–30"], default="31–60")
    frame["frequency_group"] = np.select([frame.purchase_days.eq(1), frame.purchase_days.eq(2)],
                                          ["1", "2"], default="3+")
    frame["value_group"] = value_groups(frame, low, high)
    return frame


def learned_groups(train):
    # Count observations, not necessarily different people across cutoffs.
    outputs = []
    for level, keys in [("RFM", GROUP), ("RF", GROUP[:2]),
                        ("Recency", GROUP[:1]), ("Global", [])]:
        grouped = train.groupby(keys, observed=True, dropna=False) if keys else [((), train)]
        for key, g in grouped:
            if not isinstance(key, tuple):
                key = (key,)
            item = dict(zip(keys, key))
            n = len(g)
            future_buyers = int(g.future_buyer.sum())
            item.update(level=level, train_observations=n, train_unique_users=g.user_id.nunique(),
                        future_buyers=future_buyers,
                        future_purchase_probability=future_buyers/n,
                        mean_future_value=float(g.future_value.mean()),
                        mean_value_per_future_buyer=ratio(g.future_value.sum(), future_buyers),
                        future_value_coverage_pct=100*ratio(g.future_priced_events.sum(), g.future_purchase_events.sum()))
            outputs.append(item)
    return pd.DataFrame(outputs)


def predict(frame, model, min_train):
    out = frame.copy()
    out["prediction_level"] = ""
    for col in ["train_observations", "train_unique_users", "future_purchase_probability",
                "mean_future_value", "mean_value_per_future_buyer", "future_value_coverage_pct"]:
        out[col] = np.nan
    cols = ["train_observations", "train_unique_users", "future_purchase_probability",
            "mean_future_value", "mean_value_per_future_buyer", "future_value_coverage_pct"]
    for level, keys in [("RFM", GROUP), ("RF", GROUP[:2]), ("Recency", GROUP[:1]), ("Global", [])]:
        m = model[model.level.eq(level)]
        if level != "Global":
            m = m[m.train_observations >= min_train]
        pending = out.prediction_level.eq("")
        if not pending.any():
            break
        if not keys:
            for c in cols:
                out.loc[pending, c] = m.iloc[0][c]
            out.loc[pending, "prediction_level"] = level
        else:
            sub = out.loc[pending, keys].copy()
            sub["_row"] = sub.index
            merged = sub.merge(m[keys+cols], on=keys, how="left")
            matched = merged[merged.train_observations.notna()].set_index("_row")
            if len(matched):
                out.loc[matched.index, cols] = matched[cols].to_numpy()
                out.loc[matched.index, "prediction_level"] = level
    return out


def evaluate(pred, baseline):
    y = pred.future_value.to_numpy(float)
    p = pred.mean_future_value.to_numpy(float)
    b = pred.future_buyer.to_numpy(float)
    q = pred.future_purchase_probability.to_numpy(float)
    rows = []
    for label, v, prob in [("Segment model", p, q),
                            ("Global baseline", np.full(len(y), baseline.mean_future_value),
                             np.full(len(y), baseline.future_purchase_probability))]:
        rows.append(dict(model=label, users=len(y), actual_buyers=int(b.sum()),
                         predicted_buyers=float(prob.sum()),
                         actual_buyer_rate_pct=100*b.mean(), predicted_buyer_rate_pct=100*prob.mean(),
                         actual_recorded_value=float(y.sum()), predicted_recorded_value=float(v.sum()),
                         mean_actual_value=float(y.mean()), mean_predicted_value=float(v.mean()),
                         mae=float(np.abs(y-v).mean()), rmse=float(np.sqrt(np.mean((y-v)**2))),
                         bias_per_user=float((v-y).mean()), brier=float(np.mean((b-prob)**2)),
                         actual_value_coverage_pct=100*ratio(pred.future_priced_events.sum(), pred.future_purchase_events.sum())))
    return pd.DataFrame(rows)


def aggregate_predictions(frame, actual=False):
    rows = []
    for keys, g in frame.groupby(GROUP, observed=True, dropna=False):
        n = len(g)
        prob = g.future_purchase_probability
        future_value = g.mean_future_value
        predicted_buyers = prob.sum()
        # Hypothetical 1pp extra buyers, capped at remaining probability.
        lift = np.minimum(SCENARIO_PP/100, 1-prob)
        conditional = g.mean_value_per_future_buyer
        scenario_ok = conditional.notna() | lift.eq(0)
        scenario = float((lift * conditional.fillna(0)).sum()) if scenario_ok.all() else np.nan
        r = dict(zip(GROUP, keys))
        r.update(users=n, historical_recorded_value=float(g.recorded_value.sum()),
                 mean_historical_value=ratio(g.recorded_value.sum(), n),
                 predicted_buyers=float(predicted_buyers),
                 predicted_buyer_rate_pct=100*ratio(predicted_buyers, n),
                 predicted_recorded_value=float(future_value.sum()),
                 predicted_value_per_user=float(future_value.mean()),
                 mean_value_per_predicted_buyer=ratio(future_value.sum(), predicted_buyers),
                 prediction_level=" / ".join(sorted(g.prediction_level.unique())),
                 min_train_observations=int(g.train_observations.min()),
                 min_train_unique_users=int(g.train_unique_users.min()),
                 min_training_value_coverage_pct=float(g.future_value_coverage_pct.min()) if g.future_value_coverage_pct.notna().any() else np.nan,
                 scenario_extra_buyers=float(lift.sum()), scenario_extra_recorded_value=scenario)
        if actual:
            r.update(actual_buyers=int(g.future_buyer.sum()), actual_buyer_rate_pct=100*g.future_buyer.mean(),
                     actual_recorded_value=float(g.future_value.sum()),
                     actual_value_per_user=float(g.future_value.mean()))
        rows.append(r)
    return pd.DataFrame(rows).sort_values(["predicted_recorded_value", *GROUP], ascending=[False, True, True, True])


def forecast_reports(profiles, outcomes, checks, min_train=MIN_TRAIN):
    df = profiles.merge(outcomes, on=["cutoff", "user_id"], how="left", validate="one_to_one")
    observed = df.role.ne("score")
    check(checks, "Snapshot key unique", not profiles.duplicated(["cutoff", "user_id"]).any())
    check(checks, "All observed snapshots labeled", bool(df.loc[observed, "future_purchase_days"].notna().all()))
    check(checks, "Future scoring outcomes unavailable", bool(df.loc[~observed, "future_value"].isna().all()))
    check(checks, "Recency in 1–60 days", bool(df.recency_days.between(1, 60).all()))
    check(checks, "One to 60 purchase days", bool(df.purchase_days.between(1, 60).all()))
    check(checks, "Purchase counts consistent", bool((df.priced_events <= df.purchase_events).all()))
    check(checks, "Future days in 0–28", bool(df.loc[observed, "future_purchase_days"].between(0, 28).all()))
    check(checks, "Future priced events not above purchases", bool((df.loc[observed, "future_priced_events"] <= df.loc[observed, "future_purchase_events"]).all()))
    check(checks, "Nonnegative values", bool((df.recorded_value >= 0).all() and (df.loc[observed, "future_value"] >= 0).all()))
    for role in ["train", "holdout", "score"]:
        if df[df.role.eq(role)].empty:
            raise ValueError(f"No {role} buyers; forecast cannot be estimated.")
    df["future_buyer"] = np.where(observed, df.future_purchase_days.gt(0).astype(float), np.nan)
    train0 = df[df.role.eq("train")]
    low, high = thresholds(train0)
    df = add_features(df, low, high)
    train = df[df.role.eq("train")]
    model = learned_groups(train)
    baseline = model[model.level.eq("Global")].iloc[0]
    check(checks, "Training observations", int(baseline.train_observations), len(train))
    check(checks, "Global training value mean", baseline.mean_future_value, train.future_value.mean(), close=True)
    holdout = predict(df[df.role.eq("holdout")].reset_index(drop=True), model, min_train)
    score = predict(df[df.role.eq("score")].reset_index(drop=True), model, min_train)
    support = []
    for (cutoff, role), g in df.groupby(["cutoff", "role"]):
        support.append(dict(cutoff=cutoff, role=role, users=len(g),
                            lookback_start=pd.Timestamp(cutoff)-pd.Timedelta(days=LOOKBACK_DAYS),
                            outcome_end_exclusive=pd.Timestamp(cutoff)+pd.Timedelta(days=HORIZON_DAYS),
                            observed_future_buyers=float(g.future_buyer.sum()) if role!="score" else np.nan,
                            observed_future_recorded_value=float(g.future_value.sum()) if role!="score" else np.nan,
                            training_p50=low, training_p90=high,
                            min_training_observations=min_train))
    metrics = evaluate(holdout, baseline)
    holdout_groups = aggregate_predictions(holdout, actual=True)
    score_groups = aggregate_predictions(score)
    for label, p, a in [("Holdout", holdout, holdout_groups), ("Score", score, score_groups)]:
        check(checks, label+" predictions complete", bool(p.mean_future_value.notna().all()))
        check(checks, label+" valid probabilities", bool(p.future_purchase_probability.between(0, 1).all()))
        check(checks, label+" nonnegative predictions", bool((p.mean_future_value >= 0).all()))
        check(checks, label+" grouped users", int(a.users.sum()), len(p))
        check(checks, label+" grouped predicted value", a.predicted_recorded_value.sum(), p.mean_future_value.sum(), close=True)
        check(checks, label+" supported local models", bool((p.loc[p.prediction_level.ne("Global"), "train_observations"] >= min_train).all()))
    check(checks, "Holdout actual buyers reconciliation", int(holdout_groups.actual_buyers.sum()), int(holdout.future_buyer.sum()))
    check(checks, "Holdout actual value reconciliation", holdout_groups.actual_recorded_value.sum(), holdout.future_value.sum(), close=True)
    check(checks, "Scenario probability cap", bool((score_groups.scenario_extra_buyers <= score_groups.users-score_groups.predicted_buyers+1e-8).all()))
    score_groups["suggested_focus"] = np.select(
        [score_groups.recency_group.eq("31–60") & score_groups.value_group.eq("High value"),
         score_groups.recency_group.eq("1–14") & score_groups.frequency_group.eq("3+"),
         score_groups.frequency_group.eq("1")],
        ["Test reactivation", "Test retention", "Test second purchase"], default="Monitor / test")
    score_groups["baseline_comparison"] = (
        "Segment model lower holdout MAE" if metrics.iloc[0].mae < metrics.iloc[1].mae
        else "Segment model did not beat global MAE")
    opportunity = score_groups.sort_values("scenario_extra_recorded_value", ascending=False, na_position="last").copy()
    opportunity.insert(0, "scenario_rank", pd.Series(range(1, len(opportunity)+1), index=opportunity.index).where(opportunity.scenario_extra_recorded_value.notna()))
    return {"snapshot_support": pd.DataFrame(support), "model_groups": model,
            "forecast_validation": metrics, "holdout_groups": holdout_groups,
            "future_value": score_groups, "opportunity": opportunity}


def run(events, tables, strict_population=True, min_train=MIN_TRAIN):
    tables = Path(tables)
    tables.mkdir(parents=True, exist_ok=True)
    events = Path(events)
    val_path = tables/"16_validation.csv"
    # Block plotting stale results if a new run fails before numerical checks finish.
    pd.DataFrame([dict(check="Stage 16 run completed", observed=False, expected=True,
                       status="FAIL")]).to_csv(val_path,index=False,encoding="utf-8-sig")
    if not events.is_file():
        raise FileNotFoundError(f"Run Stage 03 first: {events}")
    checks = []
    print("[1/4] Checking source coverage and building purchase-day histories", flush=True)
    with TemporaryDirectory(prefix="stage16_", dir=str(events.parent)) as work:
        db = duckdb.connect(str(Path(work)/"stage16.duckdb"))
        try:
            db.execute(f"SET threads={THREADS}")
            db.execute(f"SET memory_limit='{MEMORY_LIMIT}'")
            db.execute("SET TimeZone='UTC'")
            db.execute(f"SET temp_directory={sql_path(Path(work)/'spill')}")
            coverage, totals = read_source(db, events, checks)
            if totals.buyers == 0:
                raise ValueError("No historical buyers.")
            if strict_population:
                check(checks, "Stage 15 observed users", int(totals.active_users), EXPECTED_USERS)
                check(checks, "Stage 15 observed buyers", int(totals.buyers), EXPECTED_BUYERS)
                check(checks, "Stage 06 eligible raw events", int(coverage.raw_events.sum()), 20_692_840)
                check(checks, "Stage 06 eligible prepared records", int(coverage.records.sum()), 19_583_742)
            db.execute("CREATE TEMP TABLE cutoffs(cutoff DATE, role VARCHAR)")
            db.executemany("INSERT INTO cutoffs VALUES (?, ?)", CUTS)
            db.execute(SQL.read_text(encoding="utf-8"))
            buyers = db.execute("SELECT * FROM historical_buyers").df()
            check(checks, "Purchase-day key unique", scalar(db, "SELECT COUNT(*) - COUNT(DISTINCT (user_id,purchase_date)) FROM purchase_days"), 0)
            check(checks, "Purchase-day total", int(buyers.purchase_days.sum()), scalar(db,"SELECT COUNT(*) FROM purchase_days"))
            print("[2/4] Historical value, frequency, segmentation and concentration", flush=True)
            frames = historical_reports(buyers, totals, checks)
            monthly = db.execute("""SELECT STRFTIME(purchase_date, '%Y-%m') AS month,
                COUNT(DISTINCT user_id) AS buyers, COUNT(*) AS buyer_purchase_days,
                CAST(SUM(purchase_events) AS BIGINT) AS purchase_events,
                CAST(SUM(priced_events) AS BIGINT) AS priced_events,
                SUM(recorded_value) AS recorded_value, SUM(distinct_value) AS distinct_value
                FROM purchase_days GROUP BY 1 ORDER BY 1""").df()
            monthly["mean_value_per_buyer"] = monthly.recorded_value / monthly.buyers
            monthly["mean_value_per_priced_event"] = monthly.recorded_value / monthly.priced_events.replace(0, np.nan)
            monthly["value_coverage_pct"] = 100 * monthly.priced_events / monthly.purchase_events
            check(checks, "Monthly recorded value", monthly.recorded_value.sum(), totals.recorded_value, close=True)
            check(checks, "Monthly purchase events", int(monthly.purchase_events.sum()), int(totals.purchase_events))
            frames["monthly_value"] = monthly
            del buyers
            print("[3/4] Training and chronological holdout evaluation", flush=True)
            profiles = db.execute("SELECT * FROM snapshot_profiles").df()
            outcomes = db.execute("SELECT * FROM snapshot_outcomes").df()
            frames.update(forecast_reports(profiles, outcomes, checks, min_train))
            final_buyers = int(frames["future_value"].users.sum())
            frames["historical_summary"]["forecast_eligible_buyers"] = final_buyers
            frames["historical_summary"]["buyers_outside_forecast_lookback"] = int(totals.buyers)-final_buyers
            check(checks, "Score audience not larger than historical buyers", final_buyers <= int(totals.buyers))
            # Independently reconcile outcome totals using a semi-join to snapshot keys.
            reference = db.execute("""SELECT s.cutoff, COUNT(DISTINCT d.user_id) AS buyers,
               COALESCE(SUM(d.recorded_value),0) AS recorded_value
               FROM snapshot_profiles s LEFT JOIN purchase_days d
                 ON d.user_id=s.user_id AND d.purchase_date>=s.cutoff
                 AND d.purchase_date<s.cutoff+INTERVAL 28 DAY
               WHERE s.role<>'score' GROUP BY 1 ORDER BY 1""").df()
            for row in reference.itertuples(index=False):
                g = outcomes[outcomes.cutoff.eq(row.cutoff)]
                check(checks, f"{row.cutoff.date()} outcome buyers", int(g.future_purchase_days.gt(0).sum()), int(row.buyers))
                check(checks, f"{row.cutoff.date()} outcome value", g.future_value.sum(), row.recorded_value, close=True)
            frames["coverage"] = coverage
        finally:
            db.close()
    print("[4/4] Saving aggregate reports", flush=True)
    validation = pd.DataFrame(checks)
    # Validation failure never publishes new analytical tables.
    if not validation.status.eq("PASS").all():
        validation.to_csv(val_path, index=False, encoding="utf-8-sig")
        raise RuntimeError(f"Stage 16 validation failed. See {val_path}")
    with TemporaryDirectory(prefix="stage16_reports_", dir=str(tables)) as staging:
        for name, frame in frames.items():
            frame.to_csv(Path(staging)/f"16_{name}.csv", index=False, encoding="utf-8-sig")
        for path in Path(staging).glob("*.csv"):
            os.replace(path, tables/path.name)
    validation.to_csv(val_path, index=False, encoding="utf-8-sig")
    print(f"Completed: {len(validation)} PASS checks; {len(frames)+1} reports in {tables}")
    return frames, validation


if __name__ == "__main__":
    run(EVENTS, TABLES)
