"""Run in PyCharm after Stage 10. Only aggregated reports persist."""
from pathlib import Path
from tempfile import TemporaryDirectory
from itertools import combinations
import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT/'reports/tables'
EVENTS = ROOT/'dataset/processed/events.parquet'
KEY = ['product_id','period']
N = ['views','carts','purchases']
BANDS = ['(0, 5]', '(5, 10]', '(10, 20]', '(20, 50]', '>50']
MIN_MONTH = 100
MIN_PRICE = 30
PARTS = 16
CHECKS = []


def check(name, passed):
    CHECKS.append((name,'PASS' if passed else 'FAIL'))
    if not passed:
        write_checks()
        raise ValueError(f'{name} failed. Verify the Stage 10 snapshot.')


def write_checks():
    pd.DataFrame(CHECKS,columns=['check_name','status']).to_csv(TABLES/'12_validation.csv',index=False)


def extract():
    sql = (ROOT/'sql/12_price_sensitivity.sql').read_text(encoding='utf8')
    with TemporaryDirectory(dir=ROOT/'dataset/processed') as temp, duckdb.connect() as db:
        work = Path(temp).as_posix().replace("'","''")
        db.execute("SET TimeZone='UTC'")
        db.execute("SET threads=4")
        db.execute("SET memory_limit='4GB'")
        db.execute("SET preserve_insertion_order=false")
        db.execute(f"SET temp_directory='{work}/spill'")
        source = EVENTS.as_posix().replace("'","''")
        db.execute(f"""
        COPY (SELECT user_id,user_session,CAST(product_id AS VARCHAR) AS product_id,
              event_time,event_type,price,price_eligible,hash(product_id)%{PARTS} AS bucket
              FROM read_parquet('{source}') WHERE session_event_eligible)
        TO '{work}/parts' (FORMAT PARQUET, PARTITION_BY (bucket))
        """)
        parts = sorted((Path(temp)/'parts').glob('bucket=*'))
        cells = []
        for i, folder in enumerate(parts,1):
            print(f'  Partition {i}/{len(parts)}',flush=True)
            cells.append(db.execute(sql,[(folder/'*.parquet').as_posix()]).df())
        if not cells:
            raise ValueError('No session-eligible events.')
        return pd.concat(cells,ignore_index=True)


def rates(d):
    d = d.copy()
    for name,num,den in [('conversion_pct','purchases','views'),('cart_pct','carts','views'),
                         ('completion_pct','purchases','carts')]:
        d[name] = 100*d[num]/d[den].replace(0,np.nan)
    return d


def pool(d,keys):
    return rates(d.groupby(keys,observed=True)[N].sum().reset_index())


def monthly(d):
    # Discrete median, one vote for each viewed session-product.
    x = d.sort_values(KEY+['exposure']).copy()
    g = x.groupby(KEY)
    mid = x[g.views.cumsum()*2>=g.views.transform('sum')].drop_duplicates(KEY)
    out = pool(x,KEY).merge(mid[KEY+['exposure']],on=KEY,validate='1:1')
    out = out.rename(columns={'exposure':'median_price'})
    out['price_levels'] = g.size().reindex(pd.MultiIndex.from_frame(out[KEY])).to_numpy()
    return out.sort_values(KEY)


def changes(m):
    a = m[m.views>=MIN_MONTH].copy()
    b = a.groupby('product_id')[['period','median_price','views','conversion_pct','cart_pct']].shift()
    x = a.join(b.add_prefix('prior_'))
    x = x[(pd.to_datetime(x.prior_period,format='%Y-%m')+pd.offsets.MonthBegin(1))==
          pd.to_datetime(x.period,format='%Y-%m')].copy()
    x['price_change_pct'] = 100*(x.median_price/x.prior_median_price-1)
    x['delta_pp'] = x.conversion_pct-x.prior_conversion_pct
    x['cart_delta_pp'] = x.cart_pct-x.prior_cart_pct
    x['weight'] = np.minimum(x.views,x.prior_views)
    v = x.price_change_pct.round(8)
    x['direction'] = np.select([v<=-5,v>=5],['Decrease','Increase'],default='Stable')
    return x


def summarize(x,keys):
    cols = keys+['pairs','products','matched_weight','price_change_pct','delta_pp','cart_delta_pp','median_delta_pp']
    rows = []
    for k,g in x.groupby(keys[0] if len(keys)==1 else keys):
        labels = list(k) if isinstance(k,tuple) else [k]
        values = [np.average(g[c],weights=g.weight) for c in cols[-4:-1]]
        rows.append(labels+[len(g),g.product_id.nunique(),g.weight.sum(),*values,g.delta_pp.median()])
    return pd.DataFrame(rows,columns=cols)


def matched_prices(d,minimum):
    # Use the two most frequent supported prices. Resolve frequency ties by lower price.
    x = d[d.views>=minimum].sort_values(KEY+['views','exposure'],ascending=[True,True,False,True])
    x = rates(x.groupby(KEY).head(2).sort_values(KEY+['exposure']))
    x['rank'] = x.groupby(KEY).cumcount()
    z = x[x['rank']==0].merge(x[x['rank']==1],on=KEY,suffixes=('_low','_high'),validate='1:1')
    z['price_change_pct'] = 100*(z.exposure_high/z.exposure_low-1)
    z = z[z.price_change_pct.round(8)>=5].copy()
    z['weight'] = np.minimum(z.views_low,z.views_high)
    z['delta_pp'] = z.conversion_pct_high-z.conversion_pct_low
    z['cart_delta_pp'] = z.cart_pct_high-z.cart_pct_low
    z['gap'] = pd.cut(z.price_change_pct.round(8),[5,10,20,np.inf],right=False,
                      labels=['5 to <10%','10 to <20%','20%+']).astype(object)
    return z.drop(columns=['rank_low','rank_high'])


def decompose(d):
    # Compare higher minus lower. Unsupported products remain explicit.
    z = pool(d,['band','product_id'])
    rows = []
    for low,high in combinations(BANDS,2):
        a,b = [z[z.band==k].set_index('product_id') for k in (low,high)]
        if a.empty or b.empty:
            continue
        x = a.join(b,how='outer',lsuffix='_a',rsuffix='_b')
        wa,wb = x.views_a.fillna(0)/a.views.sum(),x.views_b.fillna(0)/b.views.sum()
        ra,rb = x.conversion_pct_a,x.conversion_pct_b
        common = (wa>0)&(wb>0)
        mix = ((wb-wa)*(ra+rb)/2).sum()
        within = ((rb-ra)*(wa+wb)/2).sum()
        only_high = (wb*rb)[wa==0].sum()
        only_low = -(wa*ra)[wb==0].sum()
        gap = 100*(b.purchases.sum()/b.views.sum()-a.purchases.sum()/a.views.sum())
        check(f'Gap {low} to {high}',abs(gap-mix-within-only_high-only_low)<1e-8)
        rows.append([low,high,int(common.sum()),100*wa[common].sum(),100*wb[common].sum(),
                     gap,within,mix,only_high,only_low,mix+only_high+only_low])
    return pd.DataFrame(rows,columns='low high common_products low_overlap_pct high_overlap_pct gap_pp within_pp shared_mix_pp high_only_pp low_only_pp composition_pp'.split())


def bridge(base,m):
    # Reconcile the entire Stage 11 decline, including unclassified traffic.
    start,end = '2019-11','2020-02'
    rows = []
    cols = ['price_group','products','start_views','end_views','start_pct','end_pct','contribution_pp','within_pp','mix_and_turnover_pp']
    if not {start,end}.issubset(set(base.period)):
        return pd.DataFrame(columns=cols)
    full = base[base.view_units>0].merge(m[KEY+['median_price','views']],how='left',on=KEY,validate='1:1')
    a,b = [full[full.period==k].set_index('product_id') for k in (start,end)]
    if a.empty or b.empty:
        return pd.DataFrame(columns=cols)
    x = a.join(b,how='outer',lsuffix='_a',rsuffix='_b')
    va,vb = x.view_units_a.fillna(0),x.view_units_b.fillna(0)
    wa,wb = va/va.sum(),vb/vb.sum()
    ra,rb = 100*x.strict_full_units_a/va,100*x.strict_full_units_b/vb
    diff = (100*(x.median_price_b/x.median_price_a-1)).round(8)
    enough = (x.views_a>=MIN_MONTH)&(x.views_b>=MIN_MONTH)
    groups = np.select([va==0,vb==0,~enough,diff>=5,diff<=-5],
        ['February only','November only','Limited data','Increase','Decrease'],default='Stable')
    within = ((rb-ra)*(wa+wb)/2).fillna(0)
    contribution = wb*rb.fillna(0)-wa*ra.fillna(0)
    for label in sorted(set(groups)):
        idx = groups==label
        sa,sb = va[idx].sum(),vb[idx].sum()
        delta = contribution[idx].sum()
        w = within[idx].sum()
        rows.append([label,idx.sum(),sa,sb,100*x.strict_full_units_a[idx].sum()/sa if sa else np.nan,
                     100*x.strict_full_units_b[idx].sum()/sb if sb else np.nan,delta,w,delta-w])
    out = pd.DataFrame(rows,columns=cols)
    check('Stage 11 period change',abs(out.contribution_pp.sum()-100*(b.strict_full_units.sum()/vb.sum()-a.strict_full_units.sum()/va.sum()))<1e-8)
    return out


def main():
    TABLES.mkdir(parents=True,exist_ok=True)
    (TABLES/'12_validation.csv').unlink(missing_ok=True)
    val = pd.read_csv(TABLES/'10_validation.csv')
    check('Stage 10 validation',len(val)>0 and val.status.eq('PASS').all())
    base = pd.read_csv(TABLES/'10_monthly_product_performance.csv',dtype={'product_id':str},
                       keep_default_na=False,usecols=KEY+['view_units','strict_cart_units','strict_full_units'])
    print('[1/4] Reading first view prices and ordered paths...',flush=True)
    raw = extract()
    print('[2/4] Reconciling every product and month...')
    ref = base[base.view_units>0].sort_values(KEY)
    obs = pool(raw,KEY).sort_values(KEY)
    check('Product-month keys',np.array_equal(ref[KEY].values,obs[KEY].values))
    for src,col in zip(['view_units','strict_cart_units','strict_full_units'],N):
        check('Reconcile '+src,np.array_equal(ref[src].values,obs[col].values))
    check('Ordered bounds',((raw.purchases<=raw.carts)&(raw.carts<=raw.views)).all())
    d = raw[raw.quality=='Positive'].copy()
    check('Positive group integrity',(d.exposure>0).all())
    if d.empty:
        print('No positive prices. Only the coverage table is informative.')
    d['band'] = pd.cut(d.exposure,[0,5,10,20,50,np.inf],labels=BANDS).astype(object)
    bands = pool(d,['band']).set_index('band').reindex(BANDS).reset_index()
    check('Band totals',bands[N].sum().eq(d[N].sum()).all())
    print('[3/4] Measuring matched price differences and product mix...')
    m = monthly(d)
    check('Monthly totals',m[N].sum().eq(d[N].sum()).all())
    pairs = changes(m)
    check('Unique product transitions',not pairs.duplicated(KEY).any())
    z = matched_prices(d,MIN_PRICE)
    check('Same-month support',((z.views_low>=MIN_PRICE)&(z.views_high>=MIN_PRICE)&
          (z.exposure_high>z.exposure_low)).all() and not z.duplicated(KEY).any())
    sensitivity = []
    for limit in sorted({10,MIN_PRICE,50,100}):
        matched = z if limit==MIN_PRICE else matched_prices(d,limit)
        sensitivity.append([limit,len(matched),matched.product_id.nunique(),
            np.average(matched.delta_pp,weights=matched.weight) if len(matched) else np.nan])
    summary = pd.DataFrame(sensitivity,columns=['min_views','pairs','products','delta_pp'])
    quality = pool(raw,['quality'])
    quality['view_share_pct'] = 100*quality.views/quality.views.sum()
    reports = dict(nov_feb_bridge=bridge(base,m),price_quality=quality,price_bands=bands,monthly_bands=pool(d,['period','band']),
        product_month=m,price_changes=pairs,change_summary=summarize(pairs,['direction']),
        monthly_changes=summarize(pairs,['period','direction']),matched_prices=z,
        matched_summary=summarize(z,['gap']),support_sensitivity=summary,band_decomposition=decompose(d))
    print('[4/4] Writing reports...')
    for name,frame in reports.items():
        frame.to_csv(TABLES/f'12_{name}.csv',index=False,float_format='%.14g')
    write_checks()
    print(quality.to_string(index=False))
    print(summary.to_string(index=False))
    print(f'{len(CHECKS)} PASS, 0 FAIL. {len(reports)+1} CSV reports.')


if __name__=='__main__':
    main()
