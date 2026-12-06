from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / 'reports' / 'tables'
EVENT_FILE = ROOT / 'dataset' / 'processed' / 'events.parquet'
SESSION_FILE = ROOT / 'dataset' / 'processed' / 'sessions.parquet'
SQL_FILE = ROOT / 'sql' / '07_conversion_funnel.sql'
MEMORY_LIMIT = '4GB'
THREADS = 4
PARTITIONS = 16
GRAINS = ['User', 'Session', 'Session-Product']
COUNT_COLS = ['units', 'raw_events', 'distinct_records']
BITS = {'view': 1, 'cart': 2, 'purchase': 4, 'remove': 8}


def sql_path(path):
    return "'" + path.as_posix().replace("'", "''") + "'"


def pct(n, d):
    return 100 * n / d if d else float('nan')


def aggregate_counts(frames):
    data = pd.concat(frames, ignore_index=True)
    for col in COUNT_COLS + ['mask']:
        data[col] = data[col].astype('int64')
    data = data.groupby(['grain', 'period', 'mask'], as_index=False)[COUNT_COLS].sum()
    return data


def build_reports(counts, months):
    # Include absent combinations as zero counts, so all groups are comparable.
    idx = pd.MultiIndex.from_product([GRAINS, ['Overall'] + months, range(1, 16)],
                                     names=['grain', 'period', 'mask'])
    if not counts.set_index(['grain', 'period', 'mask']).index.isin(idx).all():
        raise ValueError('Unexpected month, grain or event-presence mask.')
    combos = counts.set_index(['grain', 'period', 'mask']).reindex(idx, fill_value=0).reset_index()
    for event, bit in BITS.items():
        combos['has_' + event] = combos['mask'].map(lambda x: bool(x & bit))
    combos['event_presence'] = combos['mask'].map(
        lambda x: ' + '.join(label for bit, label in [(1, 'View'), (2, 'Cart'), (8, 'Remove'), (4, 'Purchase')] if x & bit))
    combos['unit_pct'] = 100 * combos.units / combos.groupby(['grain', 'period']).units.transform('sum').replace(0, float('nan'))
    summary, steps, paths = [], [], []
    for (grain, period), g in combos.groupby(['grain', 'period'], sort=False):
        total = int(g.units.sum())
        def count(mask):
            return int(g.loc[(g['mask'] & mask) == mask, 'units'].sum())
        v, c, p, r = [count(bit) for bit in (1, 2, 4, 8)]
        vc, vp, cp, vcp = [count(bit) for bit in (3, 5, 6, 7)]
        summary.append(dict(grain=grain, period=period, eligible_units=total,
                            raw_events=int(g.raw_events.sum()), distinct_records=int(g.distinct_records.sum()),
                            view_units=v, cart_units=c, purchase_units=p, remove_units=r,
                            view_cart_units=vc, view_purchase_units=vp, cart_purchase_units=cp,
                            full_funnel_units=vcp, purchase_without_view=p-vp,
                            purchase_without_cart=p-cp, purchase_outside_funnel=p-vcp,
                            cart_without_purchase=c-cp, purchase_rate_pct=pct(p,total),
                            view_to_cart_pct=pct(vc,v), cart_to_purchase_pct=pct(vcp,vc),
                            overall_conversion_pct=pct(vcp,v),
                            view_dropoff_pct=pct(v-vc,v), cart_dropoff_pct=pct(vc-vcp,vc),
                            cart_purchase_presence_pct=pct(cp,c), cart_without_purchase_pct=pct(c-cp,c)))
        for name, n, base in [('View', v, total), ('View + Cart', vc, v), ('View + Cart + Purchase', vcp, vc)]:
            steps.append(dict(grain=grain, period=period, stage=name, units=n, previous_stage_units=base,
                              stage_rate_pct=pct(n,base), share_of_eligible_pct=pct(n,total),
                              share_of_view_pct=pct(n,v), dropoff_units=base-n, dropoff_pct=pct(base-n,base)))
        for label, n in [('View + Cart + Purchase', vcp), ('View + Purchase (no cart)', vp-vcp),
                         ('Cart + Purchase (no view)', cp-vcp), ('Purchase (no view or cart)', p-vp-cp+vcp)]:
            paths.append(dict(grain=grain, period=period, purchase_path=label, units=n,
                              purchase_units=p, share_of_purchases_pct=pct(n,p)))
    summary = pd.DataFrame(summary)
    return summary, pd.DataFrame(steps), combos, pd.DataFrame(paths)


def validate(summary, combos, paths, months, previous, monthly, presence, reach, prep, product_baseline, invalid, month_baseline):
    checks = []
    def check(name, expected, actual):
        expected, actual = int(expected), int(actual)
        checks.append(dict(check_name=name, expected=expected, actual=actual,
                           difference=actual-expected, status='PASS' if expected == actual else 'FAIL'))
    check('invalid_input_records', 0, invalid)
    overall = summary[summary.period == 'Overall'].set_index('grain')
    session = overall.loc['Session']
    user = overall.loc['User']
    product = overall.loc['Session-Product']
    check('session_units', previous.sessions, session.eligible_units)
    check('product_units_sum_of_session_distinct_products', product_baseline['distinct_products'], product.eligible_units)
    for event, col in [('view','viewed_products'), ('cart','carted_products'), ('purchase','purchased_products')]:
        check('product/'+event, product_baseline[col], product[event+'_units'])
    check('user_units', reach.active_users.iloc[0], user.eligible_units)
    for grain, row, raw, distinct in [('User',user,prep.user_eligible_raw_rows,prep.user_eligible_prepared_rows),
                                      ('Session',session,previous.raw_events,previous.distinct_records),
                                      ('Session-Product',product,previous.raw_events,previous.distinct_records)]:
        check(grain+'/raw_events', raw, row.raw_events)
        check(grain+'/distinct_records', distinct, row.distinct_records)
    check('session/cart_without_purchase', previous.cart_without_purchase_sessions, session.cart_without_purchase)
    for event, short in [('view','view'),('cart','cart'),('purchase','purchase'),('remove_from_cart','remove')]:
        expected = reach[reach.event_type == event].iloc[0]
        check('user/'+event, expected.event_users, user[short+'_units'])
        check('session/'+event, expected.event_sessions, session[short+'_units'])
    # Independently compare every exact session-presence combination with stage 04.
    expected_masks = {}
    for row in presence.itertuples(index=False):
        mask = sum(bit for event, bit in BITS.items() if getattr(row, 'has_'+event))
        expected_masks[mask] = row.sessions
    sc = combos[(combos.grain == 'Session') & (combos.period == 'Overall')].set_index('mask')
    for mask in range(1,16):
        check(f'session/mask_{mask}', expected_masks.get(mask,0), sc.loc[mask,'units'])
    for month in months:
        actual = summary[(summary.grain=='Session') & (summary.period==month)].iloc[0]
        expected = monthly.loc[month]
        for a,b in [('eligible_units','sessions'),('raw_events','raw_events'),('distinct_records','distinct_records'),
                    ('view_units','view_sessions'),('cart_units','cart_sessions'),('purchase_units','purchase_sessions'),
                    ('remove_units','remove_sessions'),('cart_without_purchase','cart_without_purchase_sessions')]:
            check(f'session/{month}/{a}', expected[b], actual[a])
        actual = summary[(summary.grain=='User') & (summary.period==month)].iloc[0]
        for col in ['raw_events','distinct_records']:
            check(f'user/{month}/{col}', month_baseline.loc[month,col], actual[col])
    for grain in GRAINS:
        m = summary[(summary.grain==grain) & (summary.period!='Overall')]
        for col in ['raw_events','distinct_records']:
            check(f'{grain}/monthly/{col}', overall.loc[grain,col], m[col].sum())
        if grain != 'User':
            for col in ['eligible_units','view_units','cart_units','purchase_units','remove_units','view_cart_units','full_funnel_units']:
                check(f'{grain}/monthly/{col}', overall.loc[grain,col], m[col].sum())
    for row in summary.itertuples(index=False):
        key = f'{row.grain}/{row.period}'
        check(key+'/nested_funnel', 0, int(not (0 <= row.full_funnel_units <= row.view_cart_units <= row.view_units <= row.eligible_units)))
        check(key+'/presence_bounds',0,int(not (0 <= row.full_funnel_units <= min(row.purchase_units,row.cart_units) and
                                                0 <= row.cart_purchase_units <= min(row.purchase_units,row.cart_units))))
        subset = paths[(paths.grain==row.grain)&(paths.period==row.period)]
        check(key+'/purchase_path_partition', row.purchase_units, subset.units.sum())
        check(key+'/negative_paths',0,(subset.units < 0).sum())
    return pd.DataFrame(checks)


def main():
    import duckdb
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    for path in [EVENT_FILE, SESSION_FILE, SQL_FILE]:
        if not path.is_file():
            raise FileNotFoundError(path)
    for stage in ['03','04','06']:
        baseline = pd.read_csv(REPORT_DIR / f'{stage}_validation.csv')
        if baseline.empty or not baseline.status.eq('PASS').all():
            raise ValueError(f'Stage {stage} validation did not pass.')
    previous = pd.read_csv(REPORT_DIR/'04_session_summary.csv').iloc[0]
    monthly = pd.read_csv(REPORT_DIR/'04_monthly_sessions.csv').set_index('session_month')
    presence = pd.read_csv(REPORT_DIR/'04_session_event_presence.csv')
    reach = pd.read_csv(REPORT_DIR/'06_event_summary.csv')
    prep = pd.read_csv(REPORT_DIR/'03_preparation_summary.csv').query("source_file == 'ALL_FILES'").iloc[0]
    month_baseline = pd.read_csv(REPORT_DIR/'06_monthly_events.csv').groupby('event_month')[['raw_events','distinct_records']].sum()
    months = sorted(month_baseline.index.tolist())
    print('Stage 07 - Conversion funnel analysis', flush=True)
    sql = SQL_FILE.read_text(encoding='utf-8').replace("'dataset/processed/events.parquet'",sql_path(EVENT_FILE)).replace("'dataset/processed/sessions.parquet'",sql_path(SESSION_FILE))
    frames = []
    with TemporaryDirectory(prefix='stage07_', dir=ROOT/'dataset') as tmp:
        tmp = Path(tmp)
        con = duckdb.connect()
        try:
            con.execute(f"SET memory_limit = '{MEMORY_LIMIT}'")
            con.execute(f'SET threads = {THREADS}')
            con.execute(f'SET temp_directory = {sql_path(tmp / "spill")}')
            con.execute('SET preserve_insertion_order = false')
            con.execute(sql)
            invalid = con.execute("""SELECT COUNT(*) FROM events WHERE
                (user_event_eligible OR session_event_eligible) AND
                (user_id IS NULL OR event_month IS NULL OR event_type IS NULL OR
                 event_type NOT IN ('view','cart','purchase','remove_from_cart') OR
                 event_multiplicity IS NULL OR event_multiplicity < 1 OR
                 (session_event_eligible AND (user_session IS NULL OR product_id IS NULL OR NOT COALESCE(user_event_eligible,false))))""").fetchone()[0]
            if invalid:
                raise ValueError(f'Invalid eligible event records: {invalid}')
            frames.append(con.execute('SELECT * FROM session_counts').df())
            product_baseline = con.execute('''SELECT SUM(distinct_products) AS distinct_products,
                SUM(viewed_products) AS viewed_products, SUM(carted_products) AS carted_products,
                SUM(purchased_products) AS purchased_products FROM sessions''').df().iloc[0]
            # Partition by user so all of a user's events stay in one partition.
            print('Partitioning eligible events...', flush=True)
            con.execute(f"""COPY (SELECT *, CAST(hash(user_id) % {PARTITIONS} AS INTEGER) AS bucket
                FROM events WHERE user_event_eligible OR session_event_eligible)
                TO {sql_path(tmp/'buckets')} (FORMAT PARQUET, PARTITION_BY (bucket), COMPRESSION ZSTD)""")
            for folder in sorted((tmp/'buckets').glob('bucket=*')):
                print(f'Aggregating {folder.name}...', flush=True)
                con.execute(f'CREATE OR REPLACE TEMP VIEW partition_events AS SELECT * FROM read_parquet({sql_path(folder/"*.parquet")})')
                frames.append(con.execute('SELECT * FROM user_counts').df())
                products = con.execute('SELECT * FROM product_counts').df()
                overall_products = products.groupby(['grain','mask'],as_index=False)[COUNT_COLS].sum()
                overall_products['period'] = 'Overall'
                frames.extend([products, overall_products])
        finally:
            con.close()
    counts = aggregate_counts(frames)
    summary, steps, combos, paths = build_reports(counts, months)
    checks = validate(summary, combos, paths, months, previous, monthly, presence, reach, prep, product_baseline, invalid, month_baseline)
    checks.to_csv(REPORT_DIR/'07_validation.csv', index=False)
    if not checks.status.eq('PASS').all():
        print(checks[checks.status!='PASS'].to_string(index=False))
        raise ValueError('Funnel validation failed; analytical reports were not replaced.')
    definitions = pd.DataFrame([
        ('User','Distinct eligible user IDs; overall across all months, monthly within event month.'),
        ('Session','Eligible user-session pairs; monthly attributed to first observed session month.'),
        ('Session-Product','Eligible user-session-product triples; monthly attributed to first observed product-event month within that session.'),
        ('View-to-cart','Units with view and cart / units with view.'),
        ('Cart-to-purchase','Units with view, cart and purchase / units with view and cart.'),
        ('Overall conversion','Units with view, cart and purchase / units with view.'),
        ('Purchase rate','Units with any purchase / all eligible units.'),
        ('Cart without purchase','Units with cart but no purchase / all units with cart; presence proxy only.'),
        ('Purchase paths','Mutually exclusive purchase presence combinations, regardless of removal.'),
        ('Event counts','Raw counts use event_multiplicity; distinct counts count prepared rows. Presence is unaffected by exact copies.'),
        ('Limitations','No event ordering required. User and session levels need not involve the same product. No checkout or order ID. Zero denominators are undefined.')],columns=['metric','definition'])
    reports = {'07_funnel_summary':summary[summary.period=='Overall'], '07_monthly_funnel':summary[summary.period!='Overall'],
               '07_funnel_steps':steps,'07_event_combinations':combos,'07_purchase_paths':paths,'07_metric_definitions':definitions}
    for name, frame in reports.items():
        frame.to_csv(REPORT_DIR/f'{name}.csv', index=False, float_format='%.6f')
    print(summary[summary.period=='Overall'][['grain','eligible_units','view_units','view_cart_units','full_funnel_units','overall_conversion_pct']].to_string(index=False))
    print(f'Validation: {len(checks)}/{len(checks)} PASS. Reports saved to {REPORT_DIR}')


if __name__ == '__main__':
    main()
