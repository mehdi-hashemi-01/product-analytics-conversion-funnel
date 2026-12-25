"""Run directly in PyCharm. User-level tables stay in temporary local storage."""
from pathlib import Path
from tempfile import TemporaryDirectory
import duckdb
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT/'reports/tables'
EVENTS = ROOT/'dataset/processed/events.parquet'
PARTITIONS = 16
MIN_USERS = 100
checks = []


def validate(name,ok):
    checks.append((name,'PASS' if ok else 'FAIL'))
    if not ok:
        save_checks()
        raise ValueError(f'Check failed: {name}. Verify events.parquet and the observation dates.')


def save_checks():
    pd.DataFrame(checks,columns=['check_name','status']).to_csv(TABLES/'13_validation.csv',index=False)


def profile(db,work):
    db.execute("SET TimeZone='UTC'")
    db.execute("SET threads=4")
    db.execute("SET memory_limit='4GB'")
    db.execute("SET preserve_insertion_order=false")
    db.execute(f"SET temp_directory='{work}/spill'")
    src = EVENTS.as_posix().replace("'","''")
    db.execute(f"""CREATE VIEW src AS
        SELECT user_id,user_session,product_id,event_time,event_type,event_multiplicity,
               price,purchase_value_eligible,session_event_eligible
        FROM read_parquet('{src}') WHERE user_event_eligible
        AND event_time>=TIMESTAMP '2019-10-01' AND event_time<TIMESTAMP '2020-03-01'""")
    coverage = db.sql("""SELECT strftime(event_time,'%Y-%m') AS period,
      count(DISTINCT event_time::DATE) AS days, count(DISTINCT user_id) AS active_users,
      sum(event_multiplicity)::BIGINT AS events,
      count(*) FILTER (WHERE user_id IS NULL OR event_multiplicity IS NULL OR event_multiplicity<1
        OR (session_event_eligible AND (user_session IS NULL OR product_id IS NULL))) AS invalid
      FROM src GROUP BY 1 ORDER BY 1""").df()
    validate('UTC dates present',coverage.days.tolist()==[31,30,31,31,29])
    validate('Event keys and counts',coverage.invalid.sum()==0)
    db.execute(f"""COPY (SELECT *,hash(user_id)%{PARTITIONS} AS bucket FROM src)
        TO '{work}/parts' (FORMAT PARQUET, PARTITION_BY (bucket))""")
    sql = (ROOT/'sql/13_user_segmentation.sql').read_text(encoding='utf8')
    parts = sorted(Path(work.replace("''","'")).glob('parts/bucket=*'))
    for i,folder in enumerate(parts):
        print(f'  User partition {i+1}/{len(parts)}',flush=True)
        path = folder.as_posix().replace("'","''")
        db.execute(f"CREATE OR REPLACE TEMP TABLE part AS FROM read_parquet('{path}/*.parquet')")
        db.execute(('CREATE TABLE profiles AS ' if i==0 else 'INSERT INTO profiles ')+sql)
    return coverage


def score(db):
    # Compute cutoffs exclusively from pre-February buyers with complete value records.
    db.execute("""CREATE TEMP TABLE thresholds AS SELECT
        quantile_disc(amount,0.50) AS p50,quantile_disc(amount,0.90) AS p90
        FROM profiles WHERE purchases>0 AND purchases=valued AND amount>0""")
    db.execute("""CREATE TABLE scored AS WITH base AS (
      SELECT *,
       CASE WHEN purchase_days=0 THEN 'Non-buyer'
            WHEN valued<purchases THEN 'Partial value'
            WHEN amount<=0 THEN 'Zero value'
            WHEN amount>=p90 THEN 'High value'
            WHEN amount>=p50 THEN 'Middle value' ELSE 'Lower value' END AS value_band,
       CASE WHEN purchase_days=0 THEN '0' WHEN purchase_days=1 THEN '1'
            WHEN purchase_days=2 THEN '2' WHEN purchase_days<=4 THEN '3-4' ELSE '5+' END AS frequency,
       CASE WHEN active_days=1 THEN '1' WHEN active_days<=3 THEN '2-3'
            WHEN active_days<=7 THEN '4-7' ELSE '8+' END AS engagement,
       CASE WHEN purchase_days=0 THEN 'No purchase' WHEN recency<=30 THEN '01-30 days'
            WHEN recency<=60 THEN '31-60 days' ELSE '61+ days' END AS recency_band,
       CASE WHEN purchase_days>0 THEN 'Buyer' ELSE 'Non-buyer' END AS audience,
       CASE WHEN purchase_days>0 THEN NULL WHEN cart_days=0 THEN 'No cart'
            WHEN cart_age<=7 THEN '01-07 days' WHEN cart_age<=30 THEN '08-30 days'
            ELSE '31+ days' END AS cart_recency
      FROM profiles CROSS JOIN thresholds)
      SELECT *, CASE WHEN cart_days>=2 THEN 'Multiple days' WHEN cart_days=1 THEN 'One day' ELSE 'None' END AS intensity,
       CASE WHEN value_band='High value' THEN 'High-value buyers'
            WHEN purchase_days>=2 THEN 'Repeat buyers'
            WHEN purchase_days=1 THEN 'Single-day buyers'
            WHEN cart_days>=2 AND cart_age<=30 THEN 'High-intent non-buyers'
            WHEN cart_days>0 AND cart_age<=30 THEN 'Recent single cart day'
            WHEN cart_days>0 THEN 'Older cart activity'
            WHEN active_days>=3 THEN 'Frequent visitors'
            ELSE 'Occasional visitors' END AS segment
      FROM base""")
    return db.sql('FROM thresholds').df()


def aggregate(db,keys,condition='true'):
    return db.sql(f"""SELECT {keys},count(*) AS users,
        sum(active_days)::BIGINT AS active_days,sum(sessions)::BIGINT AS sessions,
        sum(events)::BIGINT AS events, avg(products_viewed) AS avg_products_viewed,
        sum(purchases)::BIGINT AS purchase_events, sum(valued)::BIGINT AS valued_events,
        sum(amount) AS recorded_value, sum(purchase_days)::BIGINT AS purchase_days,
        sum(returned)::BIGINT AS returning_users,sum(buyer)::BIGINT AS buyers,
        sum(feb_days)::BIGINT AS feb_days,sum(views)::BIGINT AS views,
        sum(adds)::BIGINT AS adds,sum(paths)::BIGINT AS paths,
        sum(carts)::BIGINT AS carts,sum(finished)::BIGINT AS finished
        FROM scored WHERE {condition} GROUP BY ALL ORDER BY users DESC, {keys}""").df()


def rates(a):
    x = a.copy()
    x['incomplete'] = x.carts-x.finished
    for name,n,d in [('return','returning_users','users'),('purchase','buyers','users'),
                     ('purchase_given_return','buyers','returning_users'),('view_to_cart','adds','views'),
                     ('conversion','paths','views'),('cart_to_purchase','paths','adds'),
                     ('noncompletion','incomplete','carts')]:
        x[name+'_pct'] = 100*x[n]/x[d].replace(0,np.nan)
    for k in ['events','active_days','sessions','purchase_days','feb_days']:
        x[k+'_per_user'] = x[k]/x.users
    x['user_share_pct'] = 100*x.users/x.users.sum()
    return x


def matrix(s):
    # Use only baseline reach and holdout buyer rates. Separate acquisition and repeat purchase.
    out = s[['audience','segment','users','buyers','purchase_pct']].copy()
    g = out.groupby('audience')
    out['peer_users'] = g.users.transform('sum')-out.users
    other = g.buyers.transform('sum')-out.buyers
    out['peer_pct'] = 100*other/out.peer_users.replace(0,np.nan)
    out['median_size'] = g.users.transform('median')
    ok = (out.users>=MIN_USERS)&(out.peer_users>=MIN_USERS)
    out['gap_pp'] = (out.purchase_pct-out.peer_pct).where(ok)
    out['scenario_buyers'] = (-out.gap_pp*out.users/100).clip(lower=0)
    large = out.users>=out.median_size
    above = out.gap_pp>=0
    out['priority'] = np.select([~ok,large & ~above,large,above],
        ['Limited support','Investigate','Maintain','Test expansion'],default='Monitor')
    return out.sort_values('scenario_buyers',ascending=False)


def reports(db,coverage,cutoffs):
    frames = {'coverage':coverage,'value_thresholds':cutoffs}
    for name,keys in [('segments','audience,segment'),('engagement','engagement'),
                      ('frequency','frequency'),('value','value_band'),('rfm','recency_band,frequency,value_band')]:
        frames[name] = rates(aggregate(db,keys))
    frames['intent'] = rates(aggregate(db,'cart_recency,intensity','scored.purchase_days=0'))
    s = frames['segments']
    frames['funnel'] = s['segment views adds paths view_to_cart_pct cart_to_purchase_pct conversion_pct'.split()]
    frames['cart'] = s['segment carts finished incomplete noncompletion_pct'.split()]
    frames['opportunity'] = matrix(s)
    totals = db.sql("""WITH t AS (SELECT user_id,
        bool_or(event_time<TIMESTAMP '2020-02-01') AS prior,
        bool_or(event_time>=TIMESTAMP '2020-02-01') AS active,
        bool_or(event_time>=TIMESTAMP '2020-02-01' AND event_type='purchase') AS bought
        FROM src GROUP BY user_id)
        SELECT prior,count(*) AS users,count(*) FILTER (WHERE active) AS returning_or_new,
        count(*) FILTER (WHERE bought) AS buyers FROM t GROUP BY prior ORDER BY prior DESC""").df()
    frames['population'] = totals
    prior = totals[totals.prior].iloc[0]
    validate('History population',s.users.sum()==prior.users)
    validate('Returning users',s.returning_users.sum()==prior.returning_or_new)
    validate('February buyers',s.buyers.sum()==prior.buyers)
    validate('Historical event counts',s.events.sum()==coverage.events.iloc[:4].sum())
    validate('February coverage',totals.returning_or_new.sum()==coverage.active_users.iloc[-1])
    validate('Funnel bounds',((s.paths<=s.adds)&(s.adds<=s.views)&(s.adds<=s.carts)&
         (s.paths<=s.finished)&(s.finished<=s.carts)&(s.buyers<=s.returning_users)).all())
    validate('Intent population',frames['intent'].users.sum()==s.loc[s.audience=='Non-buyer','users'].sum())
    for name in ['engagement','frequency','value','rfm']:
        validate(name+' reconciliation',frames[name][['users','buyers','views','paths','carts']].sum().equals(
            s[['users','buyers','views','paths','carts']].sum()))
    validate('Value coverage',(s.valued_events<=s.purchase_events).all())
    return frames


def main():
    TABLES.mkdir(parents=True,exist_ok=True)
    (TABLES/'13_validation.csv').unlink(missing_ok=True)
    checks.clear()
    print('[1/3] Building historical profiles and February outcomes...',flush=True)
    with TemporaryDirectory(dir=EVENTS.parent) as temp, duckdb.connect(str(Path(temp)/'users.duckdb')) as db:
        coverage = profile(db,Path(temp).as_posix().replace("'","''"))
        print('[2/3] Assigning segments and checking totals...',flush=True)
        frames = reports(db,coverage,score(db))
    print('[3/3] Saving aggregate reports...')
    for name,df in frames.items():
        df.to_csv(TABLES/f'13_{name}.csv',index=False,float_format='%.12g')
    save_checks()
    print(frames['segments'][['segment','users','buyers','purchase_pct']].to_string(index=False))
    print(f'{len(checks)} PASS, 0 FAIL. {len(frames)+1} CSV files.')


if __name__=='__main__':
    main()
