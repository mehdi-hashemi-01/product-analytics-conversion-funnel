"""Run in PyCharm after Stage 03. Export aggregates; keep user identifiers temporary."""
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
EVENTS = ROOT / 'dataset/processed/events.parquet'
TABLES = ROOT / 'reports/tables'
PARTITIONS = 16
MONTHS = pd.period_range('2019-10', '2020-02', freq='M').astype(str).tolist()
TYPES = ['New', 'Returning']
HISTORY = ['New', 'Returning / no prior purchase', 'Returning / prior buyer']
METRICS = ['users', 'active_days', 'sessions', 'products_viewed', 'events', 'purchase_events',
           'valued_events', 'recorded_value', 'buyers', 'first_buyers', 'next_month_eligible',
           'next_month_returned', 'views', 'adds', 'paths', 'carts', 'finished']
checks = []


def write_checks():
    TABLES.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(checks, columns=['check_name', 'status']).to_csv(
        TABLES / '14_validation.csv', index=False)


def validate(name, ok):
    checks.append((name, 'PASS' if bool(ok) else 'FAIL'))
    if not ok:
        write_checks()
        raise ValueError(f'Validation failed: {name}. Review the prepared event data.')


def escape_path(path):
    return Path(path).as_posix().replace("'", "''")


def build_monthly_users(db, work):
    db.execute("SET TimeZone='UTC'")
    db.execute("SET threads=4")
    db.execute("SET memory_limit='4GB'")
    db.execute("SET preserve_insertion_order=false")
    db.execute(f"SET temp_directory='{escape_path(work / 'spill')}'")
    db.execute(f"""CREATE VIEW src AS
        SELECT date_trunc('month',event_time)::DATE AS month,
            user_id,user_session,product_id,event_time,event_type,event_multiplicity,
            price,purchase_value_eligible,session_event_eligible
        FROM read_parquet('{escape_path(EVENTS)}')
        WHERE user_event_eligible AND event_time>=TIMESTAMP '2019-10-01'
          AND event_time<TIMESTAMP '2020-03-01'""")
    coverage = db.sql("""SELECT strftime(month,'%Y-%m') AS month,
        count(DISTINCT event_time::DATE) AS observed_days,
        count(DISTINCT user_id) AS users,
        count(DISTINCT user_id) FILTER(WHERE event_type='purchase') AS buyers,
        sum(event_multiplicity)::BIGINT AS events,
        sum(CASE WHEN event_type='purchase' THEN event_multiplicity ELSE 0 END)::BIGINT AS purchase_events,
        sum(CASE WHEN event_type='purchase' AND purchase_value_eligible AND isfinite(price)
                 THEN event_multiplicity ELSE 0 END)::BIGINT AS valued_events,
        sum(CASE WHEN event_type='purchase' AND purchase_value_eligible AND isfinite(price)
                 THEN price*event_multiplicity ELSE 0 END) AS recorded_value,
        count(*) FILTER (WHERE user_id IS NULL OR event_multiplicity IS NULL
            OR event_multiplicity<1 OR session_event_eligible IS NULL
            OR (session_event_eligible AND (user_session IS NULL OR product_id IS NULL))) AS invalid
        FROM src GROUP BY 1 ORDER BY 1""").df()
    validate('All five months and UTC dates present',
             coverage.month.tolist() == MONTHS and coverage.observed_days.tolist() == [31,30,31,31,29])
    validate('Eligible event keys and multiplicities', coverage.invalid.sum() == 0)
    # Partition by user, preserving history across months and keeping joins bounded.
    db.execute(f"""COPY (SELECT *,hash(user_id)%{PARTITIONS} AS bucket FROM src)
        TO '{escape_path(work / 'parts')}' (FORMAT PARQUET, PARTITION_BY (bucket))""")
    sql = (ROOT / 'sql/14_new_returning_users.sql').read_text(encoding='utf8')
    folders = sorted((work / 'parts').glob('bucket=*'))
    validate('Nonempty partition set', bool(folders))
    for i, folder in enumerate(folders):
        print(f'  User partition {i+1}/{len(folders)}', flush=True)
        db.execute(f"CREATE OR REPLACE TEMP TABLE part AS FROM read_parquet('{escape_path(folder)}/*.parquet')")
        db.execute(('CREATE TABLE monthly_users AS ' if i == 0 else 'INSERT INTO monthly_users ') + sql)
    return coverage


def aggregate(db, group):
    return db.sql(f"""SELECT strftime(month,'%Y-%m') AS month, {group},count(*) AS users,
        sum(active_days)::BIGINT AS active_days, sum(sessions)::BIGINT AS sessions,
        sum(products_viewed)::BIGINT AS products_viewed, sum(events)::BIGINT AS events,
        sum(purchase_events)::BIGINT AS purchase_events, sum(valued_events)::BIGINT AS valued_events,
        sum(recorded_value) AS recorded_value, sum(buyer)::BIGINT AS buyers,
        sum(first_buyer)::BIGINT AS first_buyers,
        count(next_month_return) AS next_month_eligible,
        coalesce(sum(next_month_return),0)::BIGINT AS next_month_returned,
        sum(views)::BIGINT AS views,sum(adds)::BIGINT AS adds,sum(paths)::BIGINT AS paths,
        sum(carts)::BIGINT AS carts,sum(finished)::BIGINT AS finished
        FROM monthly_users GROUP BY ALL ORDER BY 1,2""").df()


def complete_groups(df, key, groups):
    index = pd.MultiIndex.from_product([MONTHS, groups], names=['month', key])
    return df.set_index(['month', key]).reindex(index, fill_value=0).reset_index()


def ratio(n, d):
    return 100 * n / d.replace(0, np.nan)


def add_rates(df):
    out = df.copy()
    out['incomplete'] = out.carts - out.finished
    for name, n, d in [
        ('buyer', 'buyers', 'users'), ('first_buyer', 'first_buyers', 'users'),
        ('view_to_cart', 'adds', 'views'), ('conversion', 'paths', 'views'),
        ('cart_to_purchase', 'paths', 'adds'), ('noncompletion', 'incomplete', 'carts'),
        ('next_month_return', 'next_month_returned', 'next_month_eligible'),
        ('value_coverage', 'valued_events', 'purchase_events')]:
        out[name + '_pct'] = ratio(out[n], out[d])
    for name in ['active_days', 'sessions', 'products_viewed', 'events', 'purchase_events']:
        out[name+'_per_user'] = out[name] / out.users.replace(0, np.nan)
    for name in ['users', 'buyers', 'first_buyers', 'purchase_events', 'recorded_value', 'views', 'paths']:
        out[name+'_share_pct'] = ratio(out[name],out.groupby('month')[name].transform('sum'))
    return out


def gap_table(monthly):
    new = monthly[monthly.user_type == 'New'].set_index('month')
    ret = monthly[monthly.user_type == 'Returning'].set_index('month')
    out = pd.DataFrame(index=MONTHS)
    out.index.name = 'month'
    for metric in ['buyer_pct', 'view_to_cart_pct', 'conversion_pct', 'cart_to_purchase_pct',
                   'noncompletion_pct', 'next_month_return_pct']:
        out['new_'+metric] = new[metric]
        out['returning_'+metric] = ret[metric]
        out[metric.replace('_pct','_gap_pp')] = ret[metric]-new[metric]
    return out.reset_index()


def bridge(monthly):
    # Symmetric midpoint decomposition, using a different weight for each denominator.
    # Both groups must have a positive denominator in both months.
    rows = []
    comparisons = list(zip(MONTHS[:-1],MONTHS[1:])) + [('2019-11','2020-02')]
    for start,end in comparisons:
        a = monthly[monthly.month==start].set_index('user_type').reindex(TYPES)
        b = monthly[monthly.month==end].set_index('user_type').reindex(TYPES)
        for metric,num,den in [('User buyer rate','buyers','users'),('Same-product conversion','paths','views')]:
            supported = (a[den]>0).all() and (b[den]>0).all()
            r0 = 100*a[num].sum()/a[den].sum() if a[den].sum()>0 else np.nan
            r1 = 100*b[num].sum()/b[den].sum() if b[den].sum()>0 else np.nan
            base = dict(start_month=start,end_month=end,metric=metric,start_pct=r0,end_pct=r1,
                        observed_change_pp=r1-r0,supported=bool(supported))
            if not supported:
                rows.append(dict(base,user_type='Combined',mix_pp=np.nan,within_pp=np.nan,total_pp=np.nan))
                continue
            w0,w1 = a[den]/a[den].sum(), b[den]/b[den].sum()
            p0,p1 = 100*a[num]/a[den],100*b[num]/b[den]
            mix = (w1-w0)*(p1+p0)/2
            within = (p1-p0)*(w1+w0)/2
            for group in TYPES:
                rows.append(dict(base,user_type=group,mix_pp=mix[group],within_pp=within[group],
                                 total_pp=mix[group]+within[group]))
            rows.append(dict(base,user_type='Combined',mix_pp=mix.sum(),within_pp=within.sum(),
                             total_pp=mix.sum()+within.sum()))
    return pd.DataFrame(rows)


def make_reports(db, coverage):
    monthly = add_rates(complete_groups(aggregate(db,'user_type'),'user_type',TYPES))
    history = add_rates(complete_groups(aggregate(db,'buyer_history'),'buyer_history',HISTORY))
    totals = add_rates(monthly.groupby('month',as_index=False)[METRICS].sum())
    # Fetch scalar results from the connection for compatibility across DuckDB versions.
    validate('Unique active user-months', db.execute(
        'SELECT count(*)=count(DISTINCT (month,user_id)) FROM monthly_users').fetchone()[0])
    for field in ['users','buyers','events','purchase_events','valued_events','recorded_value']:
        validate('Source reconciliation: '+field, np.allclose(totals[field],coverage[field],rtol=1e-12,atol=1e-6))
    validate('History split reconciles', np.allclose(
        history.groupby('month')[METRICS].sum().loc[MONTHS],totals.set_index('month')[METRICS],rtol=1e-12,atol=1e-6))
    validate('Ordered funnel bounds', ((monthly.paths<=monthly.adds)&(monthly.adds<=monthly.views)&
        (monthly.paths<=monthly.finished)&(monthly.adds<=monthly.carts)&
        (monthly.finished<=monthly.carts)).all())
    validate('Buyer and value bounds', ((monthly.first_buyers<=monthly.buyers)&(monthly.buyers<=monthly.users)&
        (monthly.valued_events<=monthly.purchase_events)).all())
    validate('October is initial observation', monthly.loc[(monthly.month=='2019-10')&
        (monthly.user_type=='Returning'),'users'].sum()==0)
    distinct = db.execute("SELECT count(DISTINCT user_id),count(DISTINCT user_id) FILTER(WHERE buyer=1) FROM monthly_users").fetchone()
    validate('New users and first buyers counted once', (int(monthly.loc[monthly.user_type=='New','users'].sum()),
        int(monthly.first_buyers.sum()))==distinct)
    validate('Prior purchase status', db.execute("""SELECT count(*)=0 FROM monthly_users
        WHERE (buyer_history='Returning / prior buyer' AND first_buyer=1)
           OR (buyer_history!='Returning / prior buyer' AND buyer!=first_buyer)""").fetchone()[0])
    validate('Next-month coverage', ((monthly.next_month_returned<=monthly.next_month_eligible)&
        (monthly.next_month_eligible==np.where(monthly.month=='2020-02',0,monthly.users))).all())
    decomposition = bridge(monthly)
    combined = decomposition[(decomposition.user_type=='Combined')&decomposition.supported]
    validate('Conversion decomposition reconciles',np.allclose(combined.total_pp,combined.observed_change_pp,atol=1e-10))
    # Active-user-months are additive across months; distinct people over the period are not.
    population = pd.DataFrame([dict(distinct_users=distinct[0],distinct_buyers=distinct[1],
        active_user_months=int(totals.users.sum()),buyer_months=int(totals.buyers.sum()))])
    return {
        'coverage':coverage, 'population':population, 'monthly_totals':totals,
        'monthly_users':monthly, 'buyer_history':history, 'gaps':gap_table(monthly),
        'funnel':monthly[['month','user_type','views','adds','paths','view_to_cart_pct','conversion_pct','cart_to_purchase_pct']],
        'cart':monthly[['month','user_type','carts','finished','incomplete','noncompletion_pct']],
        'retention':monthly[['month','user_type','users','next_month_eligible','next_month_returned','next_month_return_pct']],
        'decomposition':decomposition,
    }


def main():
    TABLES.mkdir(parents=True,exist_ok=True)
    checks.clear()
    (TABLES/'14_validation.csv').unlink(missing_ok=True)
    if not EVENTS.is_file():
        raise FileNotFoundError(f'Run Stage 03 first: {EVENTS}')
    print('[1/3] Building monthly user profiles',flush=True)
    with TemporaryDirectory(prefix='stage14_',dir=EVENTS.parent) as temp:
        work = Path(temp)
        with duckdb.connect(str(work/'users.duckdb')) as db:
            coverage = build_monthly_users(db,work)
            print('[2/3] Comparing cohorts and checking results',flush=True)
            frames = make_reports(db,coverage)
    print('[3/3] Exporting aggregate reports',flush=True)
    for name,frame in frames.items():
        frame.to_csv(TABLES/f'14_{name}.csv',index=False,float_format='%.12g')
    write_checks()
    print(frames['monthly_users'][['month','user_type','users','buyer_pct','conversion_pct']].to_string(index=False))
    print(f'{len(checks)} PASS, 0 FAIL. {len(frames)+1} CSV files.')


if __name__ == '__main__':
    main()
