"""Small end-to-end fixture for temporal boundaries, ordering, and reconciliation."""
from pathlib import Path
from tempfile import TemporaryDirectory
import runpy
import duckdb
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
analysis = runpy.run_path(str(ROOT/'scripts/14_analyze_new_returning_users.py'))
settings = analysis['main'].__globals__


def fixture(path):
    rows=[]
    def add(u,t,e='view',p='p',s='s',m=1,price=5,eligible=True,value_ok=True):
        rows.append((u,pd.Timestamp(t),e,p,s,price,m,eligible,eligible and s is not None,value_ok))
    for day in pd.date_range('2019-10-01','2020-02-29'):
        add('calendar',day)
    add('repeat','2019-10-08','purchase',m=2)
    add('repeat','2019-11-03','view')
    add('repeat','2019-11-03 01:00','cart')
    add('repeat','2019-11-03 02:00','purchase')
    add('repeat','2020-02-03','purchase')
    add('new','2020-02-04','purchase')
    add('first','2019-11-03','view')
    add('first','2020-02-01','purchase',s=None,value_ok=False)
    add('tie','2020-02-03','view')
    add('tie','2020-02-03 01:00','cart')
    add('tie','2020-02-03 01:00','purchase')
    add('tie','2020-02-03 02:00','purchase',p='other')
    add('boundary','2020-01-31 23:58','view')
    add('boundary','2020-01-31 23:59','cart')
    add('boundary','2020-02-01','purchase')
    # A cart before the view does not count, but the later cart must be considered.
    add('order','2019-11-07','cart')
    add('order','2019-11-07 01:00','view')
    add('order','2019-11-07 02:00','cart')
    add('order','2019-11-07 03:00','purchase')
    add('order','2020-02-03','view')
    add('order','2020-02-03 01:00','cart')
    add('order','2020-02-03 02:00','purchase')
    add('new','2019-10-02',eligible=False)
    for i,month in enumerate(['2019-11','2019-12','2020-01','2020-02']):
        add('new_'+str(i),month+'-10','view')
        add('new_'+str(i),month+'-10 01:00','cart')
        if i%2==0:
            add('new_'+str(i),month+'-10 02:00','purchase')
    frame=pd.DataFrame(rows,columns='user_id event_time event_type product_id user_session price event_multiplicity user_event_eligible session_event_eligible purchase_value_eligible'.split())
    with duckdb.connect() as db:
        db.from_df(frame).write_parquet(str(path))


def test_pipeline():
    with TemporaryDirectory() as temp:
        work=Path(temp)
        fixture(work/'events.parquet')
        tables=work/'tables'
        tables.mkdir()
        settings.update(EVENTS=work/'events.parquet',TABLES=tables,PARTITIONS=3)
        settings['checks'].clear()
        with duckdb.connect() as db:
            coverage=analysis['build_monthly_users'](db,work)
            reports=analysis['make_reports'](db,coverage)
            q=lambda user,month,cols: db.execute(f"SELECT {cols} FROM monthly_users WHERE user_id='{user}' AND month=DATE '{month}-01'").fetchone()
            assert q('new','2020-02','user_type,first_buyer')==('New',1)
            assert q('repeat','2019-11','buyer_history,first_buyer,paths')==('Returning / prior buyer',0,1)
            assert q('repeat','2019-10','next_month_return,purchase_events')==(1,2)
            assert q('calendar','2020-02','next_month_return')==(None,)
            assert q('first','2020-02','buyer_history,buyer,first_buyer,sessions,valued_events')==('Returning / no prior purchase',1,1,0,0)
            assert q('tie','2020-02','paths,finished,buyer')==(0,0,1)
            assert q('boundary','2020-01','carts,finished,paths')==(1,0,0)
            assert q('boundary','2020-02','carts,finished,paths,buyer')==(0,0,0,1)
            assert q('order','2019-11','adds,paths')==(1,1)
            assert q('first','2019-11','next_month_return')==(0,)
        for name,frame in reports.items():
            frame.to_csv(tables/f'14_{name}.csv',index=False)
        analysis['write_checks']()
        plot=runpy.run_path(str(ROOT/'scripts/14_plot_new_returning_users.py'))
        plot['main'].__globals__.update(TABLES=tables,OUT=work/'figures')
        plot['main']()
        assert len(list((work/'figures').glob('14_*.png')))==9
        monthly=reports['monthly_users']
        assert monthly.loc[(monthly.month=='2019-10')&(monthly.user_type=='Returning'),'buyer_pct'].isna().all()
        assert monthly.loc[monthly.month=='2020-02','next_month_return_pct'].isna().all()
        d=reports['decomposition']
        d=d[(d.user_type=='Combined')&d.supported]
        assert len(d)>0 and np.allclose(d.total_pp,d.observed_change_pp)
        assert not reports['decomposition'].loc[reports['decomposition'].start_month=='2019-10','supported'].any()
        # Exercise the disk-backed main entry point as well as the individual functions.
        analysis['main']()
        assert len(list(tables.glob('14_*.csv')))==11
        assert pd.read_csv(tables/'14_validation.csv').status.eq('PASS').all()
        assert not list(work.glob('stage14_*'))
        print('Stage 14 synthetic tests passed.')


if __name__=='__main__':
    test_pipeline()
