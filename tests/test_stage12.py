"""Run directly in PyCharm. Tests use synthetic inputs in temporary storage."""
from pathlib import Path
import runpy
import tempfile
import duckdb
import pandas as pd
import numpy as np

root = Path(__file__).resolve().parents[1]
a = runpy.run_path(str(root/'scripts/12_analyze_price_sensitivity.py'))
with tempfile.TemporaryDirectory() as work, duckdb.connect() as db:
    path = (Path(work)/'fixture.parquet').as_posix()
    db.execute("""COPY (SELECT 'u' user_id, s user_session, '001' product_id,
        TIMESTAMP '2019-11-01' + t*INTERVAL 1 SECOND event_time,
        e event_type, p price, true price_eligible
        FROM (VALUES ('a',1,'cart',7),('a',2,'view',4),('a',3,'view',9),
          ('a',4,'cart',7),('a',5,'purchase',9),
          ('b',1,'view',4),('b',1,'view',5),('b',2,'cart',5),('b',2,'purchase',5),
          ('c',1,'view',0),('c',1,'cart',4),('c',2,'purchase',4),
          ('d',1,'view',NULL),('d',2,'view',6)) x(s,t,e,p)) TO '""" + path.replace("'","''") + "' (FORMAT PARQUET)")
    z = db.execute((root/'sql/12_price_sensitivity.sql').read_text(),[path]).df().set_index('quality')
    assert z.loc['Positive','exposure']==4 and z.purchases.sum()==1
    assert z.loc['Ambiguous','carts']==1 and z.loc['Ambiguous','purchases']==0
    assert z.loc['Zero','carts']==0 and z.loc['Invalid','views']==1
d = pd.DataFrame([['x','2019-11',5,100,40,20],['x','2019-11',6,100,30,10],
                  ['x','2019-12',6,200,40,10],['x','2020-02',8,100,20,5],
                  ['y','2019-11',3,100,10,5],['z','2020-02',30,100,40,10]],
                 columns=a['KEY']+['exposure']+a['N'])
m = a['monthly'](d)
assert m.median_price.iloc[0]==5
assert a['changes'](m).direction.tolist()==['Increase']
assert a['matched_prices'](d,30).delta_pp.tolist()==[-10]
d['band'] = pd.cut(d.exposure,[0,5,10,20,50,np.inf],labels=a['BANDS']).astype(object)
r = a['decompose'](d)
assert np.allclose(r.gap_pp,r.within_pp+r.composition_pp)
assert r.common_products.min()==0
base = m.rename(columns={'views':'view_units','purchases':'strict_full_units'})[a['KEY']+['view_units','strict_full_units']]
b = a['bridge'](base,m)
assert set(b.price_group)=={'Increase','November only','February only'}
assert np.isclose(b.contribution_pp.sum(),100*(15/200-35/300))
assert np.isclose(b.within_pp.sum(),-10*(2/3+1/2)/2)
print('Passed first-view, tie, median, month, matching, band and bridge checks.')
