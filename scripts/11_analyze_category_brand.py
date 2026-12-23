"""Stage 11. Run from PyCharm after the Stage 10 reports are available."""
from pathlib import Path
import duckdb
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / 'reports/tables'
START, END = '2019-11', '2020-02'
MIN_VIEWS, MIN_PEER_VIEWS, MIN_PEER_CATEGORIES = 1000, 500, 3
C = ('raw_events total_views purchase_events view_units strict_cart_units strict_full_units '
     'cart_units candidate_units removal_units complete_7d_followup_units recovered_7d_units').split()
checks, outputs = [], {}


def check(label, ok):
    checks.append((label, 'PASS' if ok else 'FAIL'))
    if not ok:
        save_checks()
        raise ValueError(label + ' failed. Check inputs and rerun Stage 10.')


def save_checks():
    pd.DataFrame(checks, columns=['check_name', 'status']).to_csv(T/'11_validation.csv', index=False)


def pct(n, d):
    return 100 * n / d.replace(0, np.nan)


def aggregate(df, keys):
    g = df.groupby(keys, sort=True)
    a = g[C].sum()
    a['products'] = g.product_id.nunique()
    a = a.reset_index()
    for name, n, d in [
        ('conversion', 'strict_full_units', 'view_units'),
        ('view_to_cart', 'strict_cart_units', 'view_units'),
        ('cart_to_purchase', 'strict_full_units', 'strict_cart_units'),
        ('noncompletion', 'candidate_units', 'cart_units'),
        ('cart_removal', 'removal_units', 'cart_units'),
        ('recovery_7d', 'recovered_7d_units', 'complete_7d_followup_units')]:
        a[name+'_pct'] = pct(a[n], a[d])
    a['view_dropoff'] = a.view_units - a.strict_cart_units
    a['cart_dropoff'] = a.strict_cart_units - a.strict_full_units
    a['purchase_share_pct'] = pct(a.purchase_events, a.groupby(keys[:-1]).purchase_events.transform('sum')
        if len(keys)>1 else pd.Series(a.purchase_events.sum(), index=a.index))
    return a.sort_values('purchase_events', ascending=False)


def concentration(a, key):
    x = a[~a[key].isin(['[missing]', '[conflict]'])].sort_values(
        ['purchase_events', key], ascending=[False, True]).copy()
    x['position'] = np.arange(1, len(x)+1)
    x['catalog_pct'] = 100*x.position/max(1,len(x))
    total = x.purchase_events.sum()
    x['known_share_pct'] = x.purchase_events*100/total if total else np.nan
    x['cumulative_pct'] = x.known_share_pct.cumsum()
    x['first_80'] = (x.purchase_events.cumsum()-x.purchase_events)*5 < 4*total
    check(key+' Pareto', not total or np.isclose(x.cumulative_pct.iloc[-1], 100))
    return x


def matrix(df):
    # Estimate expected completions at each category's own distribution of view prices.
    b = df[(df.category_count==1) & (df.view_units>0)].groupby(
        ['category','price_band'])[['view_units','strict_full_units']].sum().reset_index()
    g = b.groupby('price_band')
    b['peer_views'] = g.view_units.transform('sum') - b.view_units
    b['peer_categories'] = g.category.transform('size') - 1
    valid = (b.peer_views>=MIN_PEER_VIEWS) & (b.peer_categories>=MIN_PEER_CATEGORIES)
    b['peer_rate_pct'] = pct(g.strict_full_units.transform('sum')-b.strict_full_units,b.peer_views).where(valid)
    b['expected'] = b.view_units*b.peer_rate_pct/100
    outputs['category_peer_bands'] = b
    a = b[valid].groupby('category')[['view_units','strict_full_units','expected']].sum().reset_index()
    a['all_views'] = a.category.map(b.groupby('category').view_units.sum())
    a['coverage_pct'] = pct(a.view_units,a.all_views)
    a = a[a.view_units>=MIN_VIEWS].copy()
    a['conversion_pct'] = pct(a.strict_full_units,a.view_units)
    a['peer_pct'] = pct(a.expected,a.view_units)
    a['gap_pp'] = a.conversion_pct-a.peer_pct
    a['additional_paths'] = (a.expected-a.strict_full_units).clip(lower=0)
    a['traffic_p75'] = a.view_units.quantile(.75)
    high = a.view_units>=a.traffic_p75
    good = a.gap_pp>=0
    a['segment'] = np.select([high & good, high, good],
        ['Stars','High-traffic underperformers','Hidden gems'],default='Low performers')
    check('matrix coverage and rates', (a.coverage_pct.between(0,100) & a.peer_pct.between(0,100)).all())
    return a.sort_values(['additional_paths','category'],ascending=[False,True])


def decompose(m, attrs):
    def month(t):
        return m[m.period==t].set_index('product_id')[['view_units','strict_full_units']]
    x = month(START).join(month(END), how='outer', lsuffix='_a', rsuffix='_b').fillna(0)
    x = x[(x.view_units_a+x.view_units_b)>0].copy()
    if min(x.view_units_a.sum(),x.view_units_b.sum())<=0:
        raise ValueError(f'Both {START} and {END} require views. Set START and END explicitly.')
    wa, wb = x.view_units_a/x.view_units_a.sum(), x.view_units_b/x.view_units_b.sum()
    ra, rb = pct(x.strict_full_units_a,x.view_units_a), pct(x.strict_full_units_b,x.view_units_b)
    x['rate_a_pct'], x['rate_b_pct'] = ra, rb
    x['mix_pp'] = ((wb-wa)*(ra+rb)/2).fillna(0)
    x['within_pp'] = ((rb-ra)*(wa+wb)/2).fillna(0)
    x['entry_pp'] = (wb*rb).where(wa==0,0)
    x['exit_pp'] = (-wa*ra).where(wb==0,0)
    effects = ['mix_pp','within_pp','entry_pp','exit_pp']
    x['change_pp'] = x[effects].sum(axis=1)
    check('product contributions', np.allclose(x.change_pp,wb*rb.fillna(0)-wa*ra.fillna(0),atol=1e-10,rtol=0))
    x = x.reset_index().merge(attrs, on='product_id', validate='1:1')
    outputs['product_mix'] = x
    for key in ['category','brand']:
        outputs[key+'_contributions'] = x.groupby(key)[effects+['change_pp']].sum().reset_index().sort_values('change_pp')
    start = 100*x.strict_full_units_a.sum()/x.view_units_a.sum()
    end = 100*x.strict_full_units_b.sum()/x.view_units_b.sum()
    s = dict(start=START,end=END,start_pct=start,end_pct=end,change_pp=end-start,**x[effects].sum().to_dict())
    check('aggregate decomposition', abs(x.change_pp.sum()-(end-start))<1e-9)
    outputs['mix_summary'] = pd.DataFrame([s])
    print(outputs['mix_summary'].to_string(index=False))


def main():
    (T/'11_validation.csv').unlink(missing_ok=True)
    v = pd.read_csv(T/'10_validation.csv')
    check('Stage 10 validation', len(v)>0 and v.status.eq('PASS').all())
    print('[1/4] Mapping products from eligible events...', flush=True)
    with duckdb.connect() as con:
        con.execute("SET threads=4")
        a = con.execute((ROOT/'sql/11_category_brand.sql').read_text(encoding='utf8'),
            [str(ROOT/'dataset/processed/events.parquet')]).df()
    outputs['product_mapping'] = a
    attrs = a[['product_id','category','brand']]
    p = pd.read_csv(T/'10_product_performance.csv',dtype={'product_id':str},keep_default_na=False,
                    usecols=['product_id','price_band','category_count']+C)
    m = pd.read_csv(T/'10_monthly_product_performance.csv',dtype={'product_id':str},keep_default_na=False,
                    usecols=['product_id','period']+C)
    check('product keys', set(p.product_id)==set(a.product_id)==set(m.product_id))
    check('unique keys', p.product_id.is_unique and not m.duplicated(['period','product_id']).any())
    p = p.merge(a,on=['product_id','category_count'],how='left',validate='1:1')
    check('mapping and source totals', p.source_events.eq(p.raw_events).all())
    m = m.merge(attrs,on='product_id',validate='m:1')
    check('monthly totals', np.array_equal(m.groupby('product_id')[C].sum().values,p.sort_values('product_id')[C].values))
    check('funnel and follow-up', ((m.strict_full_units<=m.strict_cart_units)&(m.strict_cart_units<=m.view_units)&
        (m.recovered_7d_units<=m.complete_7d_followup_units)&(m.complete_7d_followup_units<=m.candidate_units)).all())
    print('[2/4] Aggregating category and brand performance...')
    for key in ['category','brand']:
        r = aggregate(p,[key])
        outputs[key+'_performance'] = r
        outputs['monthly_'+key] = aggregate(m,['period',key]).sort_values(['period',key])
        outputs[key+'_pareto'] = concentration(r,key)
        check(key+' totals', (r[C].sum()==p[C].sum()).all())
        check(key+' monthly', outputs['monthly_'+key].groupby('period')[C].sum().equals(m.groupby('period')[C].sum()))
    outputs['brand_in_category'] = aggregate(p,['category','brand'])
    rows = []
    for label, subset in [('All',p),('Known',p[p.brand_count==1]),('Fully labeled',p[(p.brand_count==1)&(p.missing_brand_events==0)]),
                          ('Missing',p[p.brand_count==0]),('Conflict',p[p.brand_count>1])]:
        if len(subset):
            rows.append(aggregate(subset.assign(scope=label),['scope']))
    sens = pd.concat(rows,ignore_index=True)
    sens['purchase_share_pct'] = pct(sens.purchase_events,pd.Series(p.purchase_events.sum(),index=sens.index))
    outputs['brand_sensitivity'] = sens
    print('[3/4] Benchmarking categories and decomposing conversion...')
    outputs['category_opportunity'] = matrix(p)
    decompose(m,attrs)
    print('[4/4] Writing tables...')
    for name, frame in outputs.items():
        frame.to_csv(T/f'11_{name}.csv', index=False,float_format='%.14g')
    save_checks()
    print(f'{len(outputs)+1} CSV files. Validation: {len(checks)} PASS, 0 FAIL.')


if __name__ == '__main__':
    main()
