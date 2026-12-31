"""Stage 15: calendar-month cohorts, fixed-day retention, and purchase recurrence."""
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
END = '2020-02-29'
CHECKS = []


def sql_path(path):
    return Path(path).as_posix().replace("'", "''")


def write_checks():
    TABLES.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(CHECKS, columns=['check_name', 'status']).to_csv(
        TABLES / '15_validation.csv', index=False)


def check(name, passed):
    CHECKS.append((name, 'PASS' if bool(passed) else 'FAIL'))
    if not passed:
        write_checks()
        raise ValueError(f'Validation failed: {name}')


def scalar(db, sql):
    # Connection API works with DuckDB versions that removed Relation.fetchone().
    return db.execute(sql).fetchone()[0]


def pct(num, den):
    return 100 * num / den.replace(0, np.nan)


def divide(num, den):
    return num / den.replace(0, np.nan)


def build_profiles(db, work):
    db.execute("SET TimeZone='UTC'")
    db.execute("SET threads=4")
    db.execute("SET memory_limit='4GB'")
    db.execute("SET preserve_insertion_order=false")
    db.execute(f"SET temp_directory='{sql_path(work / 'spill')}'")
    db.execute(f"""CREATE VIEW src AS
        SELECT user_id,event_time,event_type,event_multiplicity,price,purchase_value_eligible
        FROM read_parquet('{sql_path(EVENTS)}')
        WHERE user_event_eligible
          AND event_time>=TIMESTAMP '2019-10-01' AND event_time<TIMESTAMP '2020-03-01'""")
    coverage = db.execute("""SELECT strftime(event_time,'%Y-%m') AS month,
        count(DISTINCT event_time::DATE) AS observed_days,
        count(DISTINCT user_id) AS active_users,
        count(DISTINCT user_id) FILTER (WHERE event_type='purchase') AS buyers,
        sum(event_multiplicity)::BIGINT AS events,
        sum(CASE WHEN event_type='purchase' THEN event_multiplicity ELSE 0 END)::BIGINT AS purchase_events,
        sum(CASE WHEN event_type='purchase' AND purchase_value_eligible AND isfinite(price)
                 THEN event_multiplicity ELSE 0 END)::BIGINT AS valued_events,
        sum(CASE WHEN event_type='purchase' AND purchase_value_eligible AND isfinite(price)
                 THEN price*event_multiplicity ELSE 0 END) AS recorded_value,
        count(*) FILTER (WHERE user_id IS NULL OR event_multiplicity IS NULL
          OR event_multiplicity<1 OR event_type IS NULL
          OR event_type NOT IN ('view','cart','remove_from_cart','purchase')
          OR (event_type='purchase' AND purchase_value_eligible AND
              (price IS NULL OR NOT isfinite(price) OR price<0))) AS invalid
        FROM src GROUP BY 1 ORDER BY 1""").df()
    check('All five full calendar months observed', coverage.month.tolist() == MONTHS
          and coverage.observed_days.tolist() == [31, 30, 31, 31, 29])
    check('Eligible keys, event types, multiplicities and value flags', coverage.invalid.sum() == 0)
    # All dates for a user go into one partition.
    db.execute(f"""COPY (SELECT *,hash(user_id)%{PARTITIONS} AS bucket FROM src)
        TO '{sql_path(work / 'parts')}' (FORMAT PARQUET, PARTITION_BY (bucket))""")
    folders = sorted((work / 'parts').glob('bucket=*'))
    check('Nonempty user partitions', bool(folders))
    sql = (ROOT / 'sql/15_customer_retention.sql').read_text(encoding='utf-8')
    for i, folder in enumerate(folders):
        print(f'  User partition {i+1}/{len(folders)}', flush=True)
        db.execute(f"CREATE OR REPLACE TEMP TABLE part AS FROM read_parquet('{sql_path(folder)}/*.parquet')")
        db.execute(sql)
        for dest, source in [('profiles', 'profile_part'), ('monthly_users', 'month_part')]:
            prefix = f'CREATE TABLE {dest} AS' if i == 0 else f'INSERT INTO {dest}'
            db.execute(f'{prefix} SELECT * FROM {source}')
        for name in ['part', 'daily', 'dates', 'profile_part', 'month_part']:
            db.execute(f'DROP TABLE {name}')
    return coverage


def cohort_grid(raw, sizes, counts):
    # Observable cells only. Empty observable cells have zero outcomes, future ages have no row.
    rows = []
    for i, cohort in enumerate(MONTHS):
        for j in range(i, len(MONTHS)):
            rows.append((cohort, MONTHS[j], j-i))
    full = pd.DataFrame(rows, columns=['cohort', 'month', 'age'])
    full = full.merge(sizes, on='cohort', how='left').merge(raw, on=['cohort', 'month'], how='left')
    full['cohort_users'] = full.cohort_users.fillna(0).astype('int64')
    for field in counts:
        full[field] = full[field].fillna(0).astype('int64')
    full['recorded_value'] = full.recorded_value.fillna(0)
    return full


def acquisition_cohorts(db):
    raw = db.execute("""SELECT strftime(cohort_month,'%Y-%m') AS cohort,
        strftime(month,'%Y-%m') AS month,count(*) AS active_users,
        count(*) FILTER (WHERE purchase_events>0) AS buyers,
        count(*) FILTER (WHERE month=purchase_cohort) AS first_buyers,
        sum(purchase_events)::BIGINT AS purchase_events,
        sum(valued_events)::BIGINT AS valued_events,sum(recorded_value) AS recorded_value
        FROM monthly_users GROUP BY 1,2""").df()
    sizes = db.execute("""SELECT strftime(first_day,'%Y-%m') AS cohort,count(*) AS cohort_users
        FROM profiles GROUP BY 1""").df()
    out = cohort_grid(raw, sizes, ['active_users','buyers','first_buyers','purchase_events','valued_events'])
    out['retention_pct'] = pct(out.active_users, out.cohort_users)
    out['buyer_rate_pct'] = pct(out.buyers, out.cohort_users)
    out['active_buyer_rate_pct'] = pct(out.buyers, out.active_users)
    out['cumulative_first_buyers'] = out.groupby('cohort').first_buyers.cumsum()
    out['cumulative_first_buyer_pct'] = pct(out.cumulative_first_buyers, out.cohort_users)
    out['value_per_acquired_user'] = divide(out.recorded_value, out.cohort_users)
    out['cumulative_value_per_acquired_user'] = out.groupby('cohort').value_per_acquired_user.cumsum()
    out['value_coverage_pct'] = pct(out.valued_events, out.purchase_events)
    return out


def purchase_cohorts(db):
    raw = db.execute("""SELECT strftime(purchase_cohort,'%Y-%m') AS cohort,
        strftime(month,'%Y-%m') AS month,count(*) AS active_users,
        count(*) FILTER (WHERE purchase_events>0) AS buyers,
        count(*) FILTER (WHERE month=second_purchase_month) AS new_repeat_buyers,
        sum(purchase_events)::BIGINT AS purchase_events,
        sum(valued_events)::BIGINT AS valued_events,sum(recorded_value) AS recorded_value
        FROM monthly_users WHERE month>=purchase_cohort GROUP BY 1,2""").df()
    sizes = db.execute("""SELECT strftime(first_purchase_day,'%Y-%m') AS cohort,count(*) AS cohort_users
        FROM profiles WHERE first_purchase_day IS NOT NULL GROUP BY 1""").df()
    out = cohort_grid(raw, sizes, ['active_users','buyers','new_repeat_buyers','purchase_events','valued_events'])
    out['activity_retention_pct'] = pct(out.active_users, out.cohort_users)
    out['purchase_retention_pct'] = pct(out.buyers, out.cohort_users)
    out['cumulative_repeat_buyers'] = out.groupby('cohort').new_repeat_buyers.cumsum()
    out['cumulative_repeat_pct'] = pct(out.cumulative_repeat_buyers, out.cohort_users)
    out['value_per_buyer_cohort_user'] = divide(out.recorded_value, out.cohort_users)
    out['cumulative_value_per_buyer_cohort_user'] = out.groupby('cohort').value_per_buyer_cohort_user.cumsum()
    out['value_coverage_pct'] = pct(out.valued_events, out.purchase_events)
    return out


def daily_retention(db):
    frames = []
    for kind, anchor, prefix, following in [
        ('Activity', 'first_day', 'active', 'next_active_day'),
        ('Purchase', 'first_purchase_day', 'purchase', 'next_purchase_day')]:
        for horizon in [1, 7, 30]:
            df = db.execute(f"""SELECT strftime({anchor},'%Y-%m') AS cohort,
                count(*) AS cohort_users,
                count(*) FILTER (WHERE {anchor}+INTERVAL '{horizon} day'<=DATE '{END}') AS eligible_users,
                count(*) FILTER (WHERE {anchor}+INTERVAL '{horizon} day'<=DATE '{END}'
                  AND {prefix}_d{horizon}=1) AS exact_day_users,
                count(*) FILTER (WHERE {anchor}+INTERVAL '{horizon} day'<=DATE '{END}'
                  AND {following}<={anchor}+INTERVAL '{horizon} day') AS within_window_users
                FROM profiles WHERE {anchor} IS NOT NULL GROUP BY 1""").df()
            df = df.set_index('cohort').reindex(MONTHS, fill_value=0).reset_index()
            df.insert(0, 'cohort_type', kind)
            df.insert(2, 'horizon_days', horizon)
            df['excluded_incomplete_followup'] = df.cohort_users-df.eligible_users
            df['exact_day_pct'] = pct(df.exact_day_users, df.eligible_users)
            df['within_window_pct'] = pct(df.within_window_users, df.eligible_users)
            frames.append(df)
    return pd.concat(frames, ignore_index=True).sort_values(['cohort_type','cohort','horizon_days'])


def lifecycle_table(db):
    raw = db.execute("""SELECT strftime(month,'%Y-%m') AS month,count(*) AS active_users,
        count(*) FILTER (WHERE lifecycle='New') AS new_users,
        count(*) FILTER (WHERE lifecycle='Consecutive') AS consecutive_users,
        count(*) FILTER (WHERE lifecycle='Reactivated') AS reactivated_users,
        count(*) FILTER (WHERE purchase_events>0) AS buyers,
        count(*) FILTER (WHERE month=purchase_cohort) AS first_buyers,
        count(*) FILTER (WHERE purchase_events>0 AND month>purchase_cohort) AS repeat_buyers,
        count(*) FILTER (WHERE purchase_days>=2) AS multi_purchase_day_buyers,
        sum(events)::BIGINT AS events,sum(purchase_events)::BIGINT AS purchase_events,
        sum(valued_events)::BIGINT AS valued_events,sum(recorded_value) AS recorded_value
        FROM monthly_users GROUP BY 1 ORDER BY 1""").df()
    raw['returning_users'] = raw.consecutive_users+raw.reactivated_users
    raw['prior_observed_users'] = raw.new_users.cumsum()-raw.new_users
    raw['prior_users_inactive'] = raw.prior_observed_users-raw.returning_users
    raw['previous_month_users'] = raw.active_users.shift()
    raw['previous_month_not_returned'] = raw.previous_month_users-raw.consecutive_users
    raw['previous_month_return_pct'] = pct(raw.consecutive_users, raw.previous_month_users)
    raw['returning_share_pct'] = pct(raw.returning_users, raw.active_users)
    raw['reactivated_share_pct'] = pct(raw.reactivated_users, raw.active_users)
    raw['buyer_pct'] = pct(raw.buyers, raw.active_users)
    raw['repeat_buyer_share_pct'] = pct(raw.repeat_buyers, raw.buyers)
    raw['multi_purchase_day_buyer_pct'] = pct(raw.multi_purchase_day_buyers, raw.buyers)
    raw['value_coverage_pct'] = pct(raw.valued_events, raw.purchase_events)
    return raw


def status_retention(db):
    raw = db.execute("""SELECT strftime(month,'%Y-%m') AS month,
        CASE WHEN purchase_events>0 THEN 'Buyer' ELSE 'Non-buyer' END AS status,
        count(*) AS active_users,count(next_month_return) AS eligible_users,
        coalesce(sum(next_month_return),0)::BIGINT AS returned_users
        FROM monthly_users GROUP BY 1,2""").df()
    grid = pd.MultiIndex.from_product([MONTHS,['Buyer','Non-buyer']],names=['month','status'])
    raw = raw.set_index(['month','status']).reindex(grid,fill_value=0).reset_index()
    raw['next_month_return_pct'] = pct(raw.returned_users, raw.eligible_users)
    return raw


def age_summary(acquisition, purchase):
    frames = []
    for kind, data, retained, cumulative in [
        ('Activity', acquisition, 'active_users', 'cumulative_first_buyers'),
        ('Purchase', purchase, 'buyers', 'cumulative_repeat_buyers')]:
        x = data.copy()
        x['retained_users'] = x[retained]
        x['cumulative_outcome_users'] = x[cumulative]
        x['cohort_supported'] = (x.cohort_users>0).astype(int)
        x = x.groupby('age',as_index=False)[['cohort_supported','cohort_users','retained_users',
                                            'cumulative_outcome_users']].sum()
        x.insert(0,'cohort_type',kind)
        x['retention_pct'] = pct(x.retained_users,x.cohort_users)
        x['cumulative_outcome_pct'] = pct(x.cumulative_outcome_users,x.cohort_users)
        frames.append(x)
    return pd.concat(frames,ignore_index=True)


def validate_reports(db, coverage, a, p, d, m, s):
    check('Unique user profiles', scalar(db,'SELECT count(*)=count(DISTINCT user_id) FROM profiles'))
    check('Unique active user-months', scalar(db,'SELECT count(*)=count(DISTINCT (user_id,month)) FROM monthly_users'))
    check('Monthly first activity and purchase dates valid', scalar(db,
        """SELECT count(*)=0 FROM monthly_users WHERE month<cohort_month
        OR (purchase_events>0 AND (purchase_cohort IS NULL OR month<purchase_cohort))
        OR (second_purchase_month IS NOT NULL AND second_purchase_month<=purchase_cohort)"""))
    for name in ['active_users','buyers','events','purchase_events','valued_events']:
        check('Exact source reconciliation: '+name, np.array_equal(m[name],coverage[name]))
    check('Recorded value reconciles', np.allclose(m.recorded_value, coverage.recorded_value, rtol=1e-10,atol=1e-6))
    check('Acquisition and purchase cohort totals', int(a.loc[a.age==0,'cohort_users'].sum())
          == scalar(db,'SELECT count(*) FROM profiles') and int(p.loc[p.age==0,'cohort_users'].sum())
          == scalar(db,'SELECT count(*) FROM profiles WHERE first_purchase_day IS NOT NULL'))
    check('Acquisition M0 retention and purchase M0 buying', (a.loc[a.age==0,'active_users']==a.loc[a.age==0,'cohort_users']).all()
          and (p.loc[p.age==0,'buyers']==p.loc[p.age==0,'cohort_users']).all())
    check('Activity cohort outcome bounds', ((a.buyers<=a.active_users)&(a.active_users<=a.cohort_users)
          &(a.first_buyers<=a.buyers)&(a.cumulative_first_buyers<=a.cohort_users)).all())
    check('Purchase cohort outcome bounds', ((p.new_repeat_buyers<=p.buyers)&(p.buyers<=p.active_users)
          &(p.active_users<=p.cohort_users)&(p.cumulative_repeat_buyers<=p.cohort_users)).all()
          and p.loc[p.age==0,'new_repeat_buyers'].sum()==0)
    check('Cumulative distinct outcomes nondecreasing', a.groupby('cohort').cumulative_first_buyers.diff().dropna().ge(0).all()
          and p.groupby('cohort').cumulative_repeat_buyers.diff().dropna().ge(0).all())
    check('Calendar cohort grids do not extend beyond February', len(a)==len(p)==15
          and a.month.le(MONTHS[-1]).all() and p.month.le(MONTHS[-1]).all())
    check('Acquisition cohort monthly counts reconcile', np.array_equal(a.groupby('month').active_users.sum().reindex(MONTHS),m.active_users))
    check('First buyer counts reconcile', np.array_equal(a.groupby('month').first_buyers.sum().reindex(MONTHS),m.first_buyers))
    for label, frame in [('Acquisition',a),('Purchase',p)]:
        check(label+' cohort purchase counts reconcile', np.array_equal(frame.groupby('month').buyers.sum().reindex(MONTHS),m.buyers)
              and np.array_equal(frame.groupby('month').purchase_events.sum().reindex(MONTHS),m.purchase_events)
              and np.array_equal(frame.groupby('month').valued_events.sum().reindex(MONTHS),m.valued_events))
        check(label+' cohort value reconciles', np.allclose(frame.groupby('month').recorded_value.sum().reindex(MONTHS),m.recorded_value,rtol=1e-10,atol=1e-6))
    check('Lifecycle components reconcile', (m.new_users+m.consecutive_users+m.reactivated_users==m.active_users).all()
          and (m.first_buyers+m.repeat_buyers==m.buyers).all()
          and (m.prior_users_inactive>=0).all() and m.iloc[0].returning_users==0)
    check('Consecutive users subset of prior active population', (m.consecutive_users.iloc[1:].to_numpy()<=m.active_users.iloc[:-1].to_numpy()).all())
    check('Daily follow-up and return bounds', ((d.exact_day_users<=d.within_window_users)&
          (d.within_window_users<=d.eligible_users)&(d.eligible_users<=d.cohort_users)).all())
    check('February D30 has no full follow-up', d.loc[(d.cohort=='2020-02')&(d.horizon_days==30),'eligible_users'].sum()==0)
    check('Daily horizon coverage declines with horizon', d.sort_values('horizon_days').groupby(['cohort_type','cohort']).eligible_users.diff().dropna().le(0).all())
    val = s.groupby('month')[['active_users','eligible_users','returned_users']].sum().reindex(MONTHS)
    check('Next-month denominator and censoring', np.array_equal(val.active_users,m.active_users)
          and np.array_equal(val.eligible_users.iloc[:-1],m.active_users.iloc[:-1])
          and val.eligible_users.iloc[-1]==0 and val.returned_users.iloc[-1]==0
          and (s.returned_users<=s.eligible_users).all())
    check('Adjacent-month return reconciliation', np.array_equal(val.returned_users.iloc[:-1],m.consecutive_users.iloc[1:]))
    check('First and repeat buyer day counts bounded', (m.multi_purchase_day_buyers<=m.buyers).all()
          and (m.valued_events<=m.purchase_events).all())


def main():
    CHECKS.clear()
    TABLES.mkdir(parents=True,exist_ok=True)
    (TABLES/'15_validation.csv').unlink(missing_ok=True)
    if not EVENTS.is_file():
        raise FileNotFoundError(f'Run Stage 03 first: {EVENTS}')
    print('[1/3] Building activity and purchase histories',flush=True)
    with TemporaryDirectory(prefix='stage15_',dir=EVENTS.parent) as temp:
        work = Path(temp)
        with duckdb.connect(str(work/'retention.duckdb')) as db:
            coverage = build_profiles(db,work)
            print('[2/3] Building cohort reports and validating',flush=True)
            a,p = acquisition_cohorts(db),purchase_cohorts(db)
            d,m,s = daily_retention(db),lifecycle_table(db),status_retention(db)
            validate_reports(db,coverage,a,p,d,m,s)
    reports = {'coverage':coverage,'acquisition_cohorts':a,'purchase_cohorts':p,
               'daily_retention':d,'monthly_lifecycle':m,'retention_by_buyer_status':s,
               'age_summary':age_summary(a,p)}
    print('[3/3] Exporting aggregate CSVs',flush=True)
    for name,table in reports.items():
        table.to_csv(TABLES/f'15_{name}.csv',index=False,float_format='%.12g')
    write_checks()
    print(m[['month','active_users','new_users','consecutive_users','reactivated_users','buyer_pct']].to_string(index=False))
    print(f'{len(CHECKS)} PASS, 0 FAIL. {len(reports)+1} CSV files.',flush=True)


if __name__ == '__main__':
    main()
