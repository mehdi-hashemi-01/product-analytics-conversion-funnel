"""Run directly in PyCharm. Never writes to the real dataset or reports."""
from pathlib import Path
import tempfile
import runpy
import duckdb
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
a = runpy.run_path(str(ROOT/'scripts/13_analyze_user_segmentation.py'))
settings = a['main'].__globals__


def fixture(path,n=2400):
    rows = []
    def add(u,t,e='view',p='p',s='s',price=5,m=1):
        rows.append((str(u),pd.Timestamp(t),e,p,s,price,m,True,s is not None,price>=0))
    for day in pd.date_range('2019-10-01','2020-02-29'):
        add('calendar',day)
    add('new','2020-02-04','purchase')
    add('missing','2019-10-02','purchase',s=None,price=-1)
    add('missing','2020-02-03','purchase',s=None)
    add('boundary','2020-01-31 23:59','cart')
    add('boundary','2020-02-01','purchase')
    rng = np.random.default_rng(42)
    for i in range(n):
        k = i%8
        add(i,'2019-10-03')
        if k==1:
            add(i,'2019-10-04')
            add(i,'2019-10-05')
        if k==2:
            add(i,'2019-12-01','cart')
        if k in [3,4]:
            add(i,'2020-01-29','cart')
        if k==4:
            add(i,'2020-01-21','cart')
        if k>=5:
            add(i,'2019-12-01','purchase',price=100 if k==7 else 5,m=2)
        if k==6:
            add(i,'2020-01-12','purchase')
        if rng.random() < .40:
            add(i,'2020-02-05','view')
            if rng.random()<.7:
                add(i,'2020-02-06','cart')
                if rng.random()<.1:
                    add(i,'2020-02-06','purchase')
                if rng.random()<(k+1)/11:
                    add(i,'2020-02-07','purchase')
    for day,e,p in [(1,'view','p'),(2,'cart','p'),(2,'purchase','p'),(3,'purchase','q')]:
        add('tie',f'2020-02-0{day}',e,p)
    add('tie','2020-01-30')
    frame = pd.DataFrame(rows,columns='user_id event_time event_type product_id user_session price event_multiplicity user_event_eligible session_event_eligible purchase_value_eligible'.split())
    with duckdb.connect() as con:
        con.from_df(frame).write_parquet(str(path))


def test_pipeline():
    with tempfile.TemporaryDirectory() as work:
        path = Path(work)/'events.parquet'
        fixture(path)
        settings.update(EVENTS=path,TABLES=Path(work),PARTITIONS=3)
        with duckdb.connect() as db:
            coverage = a['profile'](db,Path(work).as_posix().replace("'","''"))
            reports = a['reports'](db,coverage,a['score'](db))
            assert db.sql("select count(*) from scored where user_id='new'").fetchone()[0]==0
            assert db.sql("select paths,finished,buyer from scored where user_id='tie'").fetchone()==(0,0,1)
            assert db.sql("select buyer,carts,purchase_days from scored where user_id='boundary'").fetchone()==(1,0,0)
            assert db.sql("select value_band,buyer,sessions from scored where user_id='missing'").fetchone()==('Partial value',1,0)
            assert db.sql("select purchase_days,purchases from scored where user_id='5'").fetchone()==(1,2)
            assert db.sql("select segment from scored where user_id='4'").fetchone()[0]=='High-intent non-buyers'
            assert len(reports['segments'])==8
            assert np.isclose(reports['segments'].user_share_pct.sum(),100)
            assert (reports['opportunity'].scenario_buyers.dropna()>=0).all()
        print('Stage 13 synthetic tests passed.')


if __name__=='__main__':
    test_pipeline()
