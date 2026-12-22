"""Run after stages 08 and 09."""
from pathlib import Path
from tempfile import TemporaryDirectory
import math
import os

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "reports" / "tables"
EVENTS = ROOT / "dataset" / "processed" / "events.parquet"
SQL = ROOT / "sql"
PARTITIONS = 16
THREADS = 4
MEMORY_LIMIT = "4GB"
MIN_VIEWS = 100                 # Viewed session-product units
MIN_PEERS = 5                   # Other eligible products
MIN_PEER_VIEWS = 500
TRAFFIC_QUANTILE = 0.75
SCOPE = "No later same-session purchase"
KEY = ["product_id", "period"]
checks = []


def sql_path(path):
    return "'" + path.as_posix().replace("'", "''") + "'"


def read(name):
    return pd.read_csv(TABLES / name, dtype={"period": str})


def check(name, expected, actual, tolerance=0):
    difference = actual - expected
    checks.append(dict(check_name=name, expected=expected, actual=actual,
                       difference=difference, status="PASS" if abs(difference) <= tolerance else "FAIL"))


def publish_checks():
    result = pd.DataFrame(checks)
    result.to_csv(TABLES / "10_validation.csv", index=False)
    failed = result[result.status != "PASS"]
    if not failed.empty:
        print(failed.head(25).to_string(index=False))
        raise ValueError("Check 10_validation.csv and regenerate any inconsistent inputs.")
    print(f"Validation: {len(result)} PASS, 0 FAIL")


def rate(num, den):
    return 100 * num / den.where(den > 0)


def load_baseline(overall, monthly):
    data = pd.concat([read(overall), read(monthly)], ignore_index=True)
    data = data.loc[data.grain == "Session-Product"].set_index("period")
    if data.index.has_duplicates or "Overall" not in data.index or len(data) < 2:
        raise ValueError(f"Invalid period grid in {overall} / {monthly}")
    return data


def prepare(con, temp):
    con.execute("SET TimeZone = 'UTC'")
    con.execute(f"SET threads = {THREADS}")
    con.execute(f"SET memory_limit = '{MEMORY_LIMIT}'")
    con.execute(f"SET temp_directory = {sql_path(temp / 'spill')}")
    con.execute("SET preserve_insertion_order = false")
    con.execute(f"""
        CREATE TEMP VIEW source_events AS
        SELECT user_id, user_session, CAST(product_id AS VARCHAR) AS product_id,
               NULLIF(TRIM(CAST(category_id AS VARCHAR)), '') AS category_id,
               event_time, event_type, event_multiplicity, price,
               price_eligible, purchase_value_eligible
        FROM read_parquet({sql_path(EVENTS)})
        WHERE session_event_eligible
    """)
    totals = con.execute("""
        SELECT COUNT(*), SUM(event_multiplicity),
               SUM(CASE WHEN event_type='purchase' AND purchase_value_eligible
                        THEN price*event_multiplicity ELSE 0 END),
               COUNT(*) FILTER (WHERE user_id IS NULL OR user_session IS NULL
                   OR product_id IS NULL OR TRIM(product_id)='' OR event_time IS NULL
                   OR event_multiplicity IS NULL OR event_multiplicity < 1
                   OR event_type IS NULL OR event_type NOT IN ('view','purchase','cart','remove_from_cart')
                   OR ((price_eligible OR purchase_value_eligible) AND
                       (price IS NULL OR NOT isfinite(price) OR price < 0)))
        FROM source_events
    """).fetchone()
    if not totals[0] or totals[3]:
        raise ValueError("Empty or invalid eligible events. Check the stage 03 input.")
    con.execute("""
        CREATE TEMP TABLE coverage_days AS
        WITH daily AS (
            SELECT event_time::DATE AS event_date, MAX(event_time) AS last_seen
            FROM source_events GROUP BY event_time::DATE
        ), blocks AS (
            SELECT *, event_date - (ROW_NUMBER() OVER (ORDER BY event_date))::INTEGER AS block_id
            FROM daily
        )
        SELECT event_date, MAX(last_seen) OVER (PARTITION BY block_id) AS coverage_end
        FROM blocks
    """)
    # Use a weighted median without expanding repeated records.
    attrs = con.execute("""
        WITH categories AS (
            SELECT product_id, COUNT(DISTINCT category_id) AS category_count,
                   CASE WHEN COUNT(DISTINCT category_id)=1 THEN MIN(category_id) END AS category_id
            FROM source_events GROUP BY product_id
        ), prices AS (
            SELECT product_id, price, SUM(event_multiplicity)::BIGINT AS freq
            FROM source_events WHERE event_type='view' AND price_eligible
            GROUP BY product_id, price
        ), ranks AS (
            SELECT *, SUM(freq) OVER (PARTITION BY product_id ORDER BY price) AS running,
                   SUM(freq) OVER (PARTITION BY product_id) AS n
            FROM prices
        ), medians AS (
            SELECT product_id, MAX(n)::BIGINT AS priced_views,
                (MIN(price) FILTER (WHERE 2*running >= n)
                 + MIN(price) FILTER (WHERE 2*running > n))/2.0 AS median_price
            FROM ranks GROUP BY product_id
        )
        SELECT c.*, COALESCE(m.priced_views,0) AS priced_views, m.median_price
        FROM categories c LEFT JOIN medians m USING (product_id)
    """).df()
    con.execute(f"""
        COPY (SELECT * EXCLUDE (category_id, price_eligible),
              (hash(user_id) % {PARTITIONS})::INTEGER AS bucket FROM source_events)
        TO {sql_path(temp / 'events')} (FORMAT PARQUET, PARTITION_BY (bucket), COMPRESSION ZSTD)
    """)
    return totals, attrs


def aggregate(con, temp):
    queries = [(SQL / name).read_text(encoding="utf-8-sig")
               for name in ("09_cart_recovery.sql", "10_product_performance.sql")]
    folders = sorted((temp / "events").glob("bucket=*"))
    output = temp / "parts"
    output.mkdir()
    for i, folder in enumerate(folders, 1):
        print(f"  Partition {i}/{len(folders)}", flush=True)
        con.execute(f"""CREATE TEMP TABLE eligible_events AS
            SELECT * FROM read_parquet({sql_path(folder / '*.parquet')}, hive_partitioning=false)""")
        for sql in queries:
            con.execute(sql)
        con.execute(f"COPY product_part TO {sql_path(output / (str(i) + '.parquet'))} (FORMAT PARQUET)")
        con.execute("DROP TABLE product_part")
    path = sql_path(output / "*.parquet")
    fields = con.execute(f"DESCRIBE SELECT * FROM read_parquet({path})").fetchall()
    measures = []
    for name, *_ in fields:
        if name not in KEY:
            kind = "DOUBLE" if name == "recorded_purchase_value" else "BIGINT"
            measures.append(f'SUM("{name}")::{kind} AS "{name}"')
    return con.execute(f"""
        SELECT product_id, period, {', '.join(measures)}
        FROM read_parquet({path}) GROUP BY product_id, period ORDER BY product_id, period
    """).df()


def validate(data, totals, ordered, carts):
    check("duplicate_product_period", 0, int(data.duplicated(KEY).sum()))
    check("stage08_period_mismatch", 0, len(set(data.period) ^ set(ordered.index)))
    check("stage09_period_mismatch", 0, len(set(data.period) ^ set(carts.index)))
    overall = data.loc[data.period == "Overall"].set_index("product_id")
    check("source_records", totals[0], int(overall.distinct_records.sum()))
    check("source_events", totals[1], int(overall.raw_events.sum()))
    check("source_value", round(float(totals[2]), 2), round(overall.recorded_purchase_value.sum(), 2), 0.01)
    common = ["eligible_units", "view_units", "cart_units", "purchase_units",
              "remove_units", "raw_events", "distinct_records"]
    sums = data.groupby("period").sum(numeric_only=True)
    for name, report, fields in [
        ("08", ordered, common + ["strict_cart_units", "strict_full_units"]),
        ("09", carts, common + ["strict_cart_purchase", "strict_noncompletion_units"])
    ]:
        for period, row in report.iterrows():
            for col in fields:
                actual = "candidate_units" if col == "strict_noncompletion_units" else col
                count = int(sums.loc[period, actual]) if period in sums.index else 0
                check(f"{name}_{period}_{col}", int(row[col]), count)
    windows = read("09_recovery_windows.csv")
    w = windows[(windows.scope == SCOPE) & (windows.period == "Overall") & (windows.window_label == "7 days")]
    if len(w) != 1:
        raise ValueError("Expected one main 7-day stage 09 row.")
    for col, field in [("candidate_units", "candidate_units"), ("complete_followup_units", "complete_7d_followup_units"),
                       ("recovered_units", "recovered_7d_units")]:
        check("09_week_" + col, int(w.iloc[0][col]), int(overall[field].sum()))
    groups = read("09_removal_behavior.csv")
    removed = groups.loc[groups.removal_group == "Removal before completion", "cart_units"]
    check("09_removed", int(removed.item()), int(overall.removal_units.sum()))
    check("09_matches", int(groups.observed_recovered_units.sum()), int(overall.observed_recovered_units.sum()))
    months = data[data.period != "Overall"].groupby("product_id").sum(numeric_only=True)
    check("monthly_product_grid", 0, len(overall.index.symmetric_difference(months.index)))
    for col in months.columns.difference(["unique_viewers", "unique_buyers"]):
        diff = (overall[col] - months[col]).abs()
        check("monthly_" + col, 0, int((diff.fillna(1) > (0.001 if col == "recorded_purchase_value" else 0)).sum()))
    check("event_split", 0, int((data.raw_events != data.total_views + data.cart_additions +
                                data.removal_events + data.purchase_events).sum()))
    check("cart_split", 0, int((data.cart_units != data.candidate_units + data.strict_cart_purchase).sum()))
    for low, high in [
        ("strict_full_units","strict_cart_units"), ("strict_cart_units","view_units"),
        ("strict_cart_units","cart_units"), ("strict_full_units","strict_cart_purchase"),
        ("strict_cart_purchase","purchase_units"), ("removal_units","cart_units"),
        ("unique_viewers","view_units"), ("unique_buyers","purchase_units"),
        ("recovered_7d_units","complete_7d_followup_units"), ("complete_7d_followup_units","candidate_units"),
        ("recovered_7d_units","observed_recovered_units"), ("observed_recovered_units","candidate_units"),
        ("valued_purchase_events","purchase_events")]:
        check(f"bound_{low}_{high}", 0, int((data[low] > data[high]).sum()))


def add_rates(d):
    for col, num, den in [
        ("view_to_cart_pct", "strict_cart_units", "view_units"),
        ("cart_to_purchase_pct", "strict_full_units", "strict_cart_units"),
        ("conversion_pct", "strict_full_units", "view_units"),
        ("cart_removal_pct", "removal_units", "cart_units"),
        ("noncompletion_pct", "candidate_units", "cart_units"),
        ("recovery_7d_pct", "recovered_7d_units", "complete_7d_followup_units")]:
        d[col] = rate(d[num], d[den])
    d["view_dropoff_units"] = d.view_units - d.strict_cart_units
    d["cart_dropoff_units"] = d.strict_cart_units - d.strict_full_units
    d["view_dropoff_pct"] = 100 - d.view_to_cart_pct
    d["cart_dropoff_pct"] = 100 - d.cart_to_purchase_pct
    d["recorded_purchase_value"] = d.recorded_purchase_value.round(2)
    d.loc[d.valued_purchase_events == 0, "recorded_purchase_value"] = np.nan
    return d


def opportunities(d):
    cols = ["product_id", "category_id", "price_band", "view_units", "strict_full_units", "conversion_pct"]
    x = d[cols].copy()
    enough = x.view_units >= MIN_VIEWS
    cutoff = math.ceil(x.loc[enough, "view_units"].quantile(TRAFFIC_QUANTILE)) if enough.any() else np.nan
    x["traffic_threshold"] = cutoff
    x["benchmark_source"] = "Insufficient peers"
    x.loc[~enough, "benchmark_source"] = "Low sample"
    x["peer_products"] = 0
    x["peer_views"] = 0
    x["benchmark_pct"] = np.nan
    for keys, label in [(["category_id", "price_band"], "Category + price"),
                        (["category_id"], "Category"), (["price_band"], "Price band")]:
        pool = x.loc[enough & x[keys].notna().all(axis=1)]
        if "price_band" in keys:
            pool = pool[pool.price_band != "Unknown"]
        if pool.empty:
            continue
        peers = pool.groupby(keys, observed=True)
        counts = peers.product_id.transform("size") - 1
        views = peers.view_units.transform("sum") - pool.view_units
        buys = peers.strict_full_units.transform("sum") - pool.strict_full_units
        ix = pool.index[(counts >= MIN_PEERS) & (views >= MIN_PEER_VIEWS) & pool.benchmark_pct.isna()]
        x.loc[ix, "benchmark_source"] = label
        x.loc[ix, "peer_products"] = counts.loc[ix]
        x.loc[ix, "peer_views"] = views.loc[ix]
        x.loc[ix, "benchmark_pct"] = rate(buys.loc[ix], views.loc[ix])

    # Wilson intervals are descriptive. A user may contribute several sessions.
    z = 1.959963984540054
    n = x.view_units.where(x.view_units > 0)
    p = x.conversion_pct / 100
    center = (p + z*z/(2*n)) / (1 + z*z/n)
    half = z*np.sqrt(p*(1-p)/n + z*z/(4*n*n)) / (1 + z*z/n)
    x["wilson_low_pct"] = 100 * (center - half).clip(0, 1)
    x["wilson_high_pct"] = 100 * (center + half).clip(0, 1)
    x["gap_pp"] = x.conversion_pct - x.benchmark_pct
    x["potential_completions"] = (-x.gap_pp * x.view_units / 100).clip(lower=0)
    x["upper_below_peer"] = x.wilson_high_pct < x.benchmark_pct
    qualified = x.benchmark_pct.notna()
    high = x.view_units >= cutoff
    good = x.gap_pp >= 0
    x["segment"] = np.select(
        [~enough, ~qualified, high & good, high, good],
        ["Low sample", "Insufficient peers", "Star Products",
         "High-Traffic Underperformers", "Hidden Gems"], default="Low Performers")
    check("opportunity_eligibility", 0, int((qualified & (~enough | (x.peer_products < MIN_PEERS)
          | (x.peer_views < MIN_PEER_VIEWS))).sum()))
    check("opportunity_bounds", 0, int((x.potential_completions > x.view_units - x.strict_full_units + 1e-8).sum()))
    x = x.sort_values(["potential_completions", "view_units", "product_id"], ascending=[False, False, True])
    x["opportunity_rank"] = x.potential_completions.where(x.potential_completions > 0).rank(
        method="first", ascending=False).astype("Int64")
    return x


def pareto_table(d):
    x = d[["product_id", "purchase_events", "unique_buyers", "recorded_purchase_value"]].copy()
    x = x.sort_values(["purchase_events", "product_id"], ascending=[False, True]).reset_index(drop=True)
    total = int(x.purchase_events.sum())
    x["product_rank"] = np.arange(1, len(x)+1)
    x["product_share_pct"] = 100 * x.product_rank / len(x)
    x["purchase_share_pct"] = 100 * x.purchase_events / total if total else np.nan
    x["cumulative_purchase_pct"] = x.purchase_share_pct.cumsum()
    # Include the product crossing 80%. Break tied counts by product ID.
    cumulative = x.purchase_events.cumsum()
    x["in_first_80pct"] = (cumulative - x.purchase_events) * 5 < 4 * total
    check("pareto_event_sum", total, int(cumulative.iloc[-1]))
    if total:
        k = int(x.in_first_80pct.sum())
        check("pareto_minimal_prefix", 1, int(5*cumulative.iloc[k-1] >= 4*total and
              (k == 1 or 5*cumulative.iloc[k-2] < 4*total)))
    return x


def reports(data, attrs):
    full = add_rates(data.copy())
    monthly = full[full.period != "Overall"].sort_values(["period", "product_id"])
    d = full[full.period == "Overall"].drop(columns="period").merge(
        attrs, how="left", on="product_id", validate="one_to_one")
    check("missing_product_attributes", 0, int(d.category_count.isna().sum()))
    check("eligible_price_count", 0, int((d.priced_views > d.total_views).sum()))
    labels = ["0", "(0, 5]", "(5, 10]", "(10, 20]", "(20, 50]", ">50"]
    d["price_band"] = pd.cut(d.median_price, [-np.inf, 0, 5, 10, 20, 50, np.inf],
                             labels=labels).astype(object).fillna("Unknown")
    price = d.groupby("price_band").agg(products=("product_id", "size"), view_units=("view_units", "sum"),
        strict_cart_units=("strict_cart_units", "sum"), strict_full_units=("strict_full_units", "sum"),
        purchase_events=("purchase_events", "sum")).reindex(labels + ["Unknown"], fill_value=0).reset_index()
    price["conversion_pct"] = rate(price.strict_full_units, price.view_units)
    price["view_to_cart_pct"] = rate(price.strict_cart_units, price.view_units)
    check("price_band_views", int(d.view_units.sum()), int(price.view_units.sum()))
    check("price_band_completions", int(d.strict_full_units.sum()), int(price.strict_full_units.sum()))
    opp = opportunities(d)
    pareto = pareto_table(d)
    p80 = int(pareto.in_first_80pct.sum())
    summary = dict(products=len(d), products_viewed=int((d.view_units > 0).sum()),
                   products_purchased=int((d.purchase_events > 0).sum()),
                   products_without_views=int((d.view_units == 0).sum()),
                   products_multi_category=int((d.category_count > 1).sum()),
                   products_for_matrix=int(opp.benchmark_pct.notna().sum()),
                   min_views=MIN_VIEWS, min_peers=MIN_PEERS, min_peer_views=MIN_PEER_VIEWS,
                   high_traffic_cutoff=opp.traffic_threshold.iloc[0],
                   products_for_80pct=p80 if p80 else np.nan,
                   catalog_pct_for_80pct=100*p80/len(d) if p80 else np.nan,
                   top_20pct_purchase_share=pareto.cumulative_purchase_pct.iloc[math.ceil(0.2*len(d))-1],
                   scenario_completions=opp.potential_completions.sum(min_count=1))
    for col in ["raw_events", "total_views", "cart_additions", "purchase_events", "removal_events",
                "view_units", "strict_cart_units", "strict_full_units", "cart_units", "candidate_units",
                "complete_7d_followup_units", "recovered_7d_units", "valued_purchase_events", "recorded_purchase_value"]:
        summary[col] = d[col].sum(min_count=1)
    for name, a, b in [("conversion_pct","strict_full_units","view_units"),
                       ("recovery_7d_pct","recovered_7d_units","complete_7d_followup_units")]:
        summary[name] = 100*summary[a]/summary[b] if summary[b] else np.nan
    fields = {
        "product_funnel": "view_units strict_cart_units strict_full_units view_to_cart_pct cart_to_purchase_pct conversion_pct",
        "product_dropoff": "view_units strict_cart_units strict_full_units view_dropoff_units view_dropoff_pct cart_dropoff_units cart_dropoff_pct",
        "product_recovery": "cart_units strict_cart_purchase removal_units cart_removal_pct candidate_units noncompletion_pct observed_recovered_units complete_7d_followup_units recovered_7d_units recovery_7d_pct"
    }
    out = {k: d[["product_id"] + v.split()] for k, v in fields.items()}
    out.update(product_summary=pd.DataFrame([summary]), product_performance=d, product_pareto=pareto,
               product_price_analysis=price, product_opportunity=opp, monthly_product_performance=monthly)
    definitions = {
        "population": "Stage 03 session-eligible events. Each product unit is one user-session-product triple.",
        "raw_events": "Sum of event_multiplicity. Views, additions, removals and purchases are weighted event counts.",
        "unique_viewers / unique_buyers": "Distinct users per product and period. Never add across products or months to count people.",
        "recorded_purchase_value": "Eligible purchase price times multiplicity, summed. Blank with no eligible purchases. Not verified revenue.",
        "median_price": "Weighted median eligible view price, including zero. Blank when unavailable. No purchase-price substitution.",
        "category_id": "Single nonblank category for this product. Blank for missing or inconsistent categories.",
        "period": "UTC month of first eligible event for this triple. Entire unit assigned to it, including later events.",
        "view_units / cart_units / purchase_units": "Units with that event, independently of chronology.",
        "strict_cart_units": "Units with any view strictly before a cart addition of the same product.",
        "strict_full_units": "Units with a strictly ordered view, cart and purchase in the same session for this product.",
        "view_to_cart_pct": "100 * strict_cart_units / view_units.",
        "cart_to_purchase_pct": "100 * strict_full_units / strict_cart_units.",
        "conversion_pct": "100 * strict_full_units / view_units. All undefined rates are blank.",
        "dropoff": "Previous strict stage minus next stage. Percentages use the previous stage.",
        "strict_cart_purchase": "Any purchase after first cart within the unit, with no view requirement.",
        "cart_removal_pct": "100 * units removed after first cart and before completion (or with no completion) / cart_units.",
        "candidate_units": "All cart units without a strictly later same-session purchase. Denominator for noncompletion_pct is cart_units.",
        "observed_recovered_units": "Stage 09 candidates matched before a UTC coverage break. One purchase may match several units.",
        "recovery_7d_pct": "100 * matches within 7 days after session end / candidates with full week. Both counts require full coverage.",
        "price_band": "Product median view price band. Rates pool session-product counts. Association only.",
        "in_first_80pct": "Smallest leading group reaching 80% of weighted purchase events. Catalog includes products with no sales.",
        "benchmark_pct": f"Pooled strict conversion of other products with >= {MIN_VIEWS} views in session-product units. Require {MIN_PEERS} peers and {MIN_PEER_VIEWS} peer units. Try category plus price, category, then price.",
        "gap_pp": "Product conversion minus leave-one-out peer rate in percentage points.",
        "potential_completions": "view_units * max(0, -gap_pp) / 100. Scenario estimate of additional completed units. No causal inference.",
        "segment": f"High traffic starts at the rounded-up {TRAFFIC_QUANTILE:.0%} quantile of qualifying traffic volumes before peer checks. Conversion compared with own peer rate.",
        "upper_below_peer": "95% Wilson upper bound below observed peer rate for a scored product. Screening only. Repeated users and peer uncertainty are not modeled.",
        "monthly recovery": "By first unit event month, unlike stage 09 first-cart cohorts. Reconcile recovery to stage 09 overall only."
    }
    out["metric_definitions"] = pd.DataFrame(definitions.items(), columns=["metric", "definition"])
    return out


def main():
    print("Stage 10 - Product performance and conversion", flush=True)
    TABLES.mkdir(parents=True, exist_ok=True)
    validation = TABLES / "10_validation.csv"
    # Block chart generation if a rerun stops before validation.
    validation.write_text("check_name,expected,actual,difference,status\nrun_complete,1,0,-1,PENDING\n", encoding="utf-8")
    print("[1/5] Checking stage 03, 08 and 09 inputs...", flush=True)
    for stage in ["03", "08", "09"]:
        v = read(stage + "_validation.csv")
        if v.empty or v.check_name.duplicated().any() or not v.status.eq("PASS").all():
            raise ValueError(f"Stage {stage} validation is incomplete.")
    ordered = load_baseline("08_ordered_funnel_summary.csv", "08_monthly_ordered_funnel.csv")
    carts = load_baseline("09_cart_summary.csv", "09_monthly_cart.csv")
    if not EVENTS.is_file():
        raise FileNotFoundError(f"Run stage 03 first. Missing {EVENTS}")
    with TemporaryDirectory(prefix="stage10_", dir=EVENTS.parent) as temp:
        con = duckdb.connect()
        try:
            print("[2/5] Preparing UTC coverage, prices and user partitions...", flush=True)
            totals, attrs = prepare(con, Path(temp))
            print("[3/5] Matching paths and aggregating products...", flush=True)
            data = aggregate(con, Path(temp))
        finally:
            con.close()
    print("[4/5] Validating counts and calculating peer comparisons...", flush=True)
    validate(data, totals, ordered, carts)
    output = reports(data, attrs)
    if any(c["status"] != "PASS" for c in checks):
        publish_checks()
    print("[5/5] Writing aggregate reports...", flush=True)
    with TemporaryDirectory(prefix="stage10_", dir=TABLES) as tmp:
        for name, frame in output.items():
            frame.to_csv(Path(tmp) / f"10_{name}.csv", index=False, float_format="%.8f")
        for path in Path(tmp).glob("*.csv"):
            os.replace(path, TABLES / path.name)
    publish_checks()
    print(output["product_summary"].T.to_string(header=False))
    print("Stage 10 complete. Run 10_plot_product_performance.py.")


if __name__ == "__main__":
    main()
