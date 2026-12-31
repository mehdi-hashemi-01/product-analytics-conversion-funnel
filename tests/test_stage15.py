"""Synthetic temporal and reconciliation checks; no project data is modified."""
from pathlib import Path
from tempfile import TemporaryDirectory
import runpy

import duckdb
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
analysis = runpy.run_path(str(ROOT/'scripts/15_analyze_customer_retention.py'))
settings = analysis['main'].__globals__


def fixture(path):
    rows = []
    def add(user,date,event='view',mult=1,price=5,eligible=True,value_ok=True):
        rows.append((user,pd.Timestamp(date),event,mult,float(price),eligible,value_ok))
    for day in pd.date_range('2019-10-01','2020-02-29'):
        add('calendar',day)
    add('a','2019-10-05')
    add('a','2019-10-10','purchase',mult=2)
    add('a','2019-10-11','purchase')
    add('a','2019-11-05')
    add('a','2019-12-10','purchase')
    add('a','2020-02-29')
    add('b','2020-02-01')
    add('b','2020-02-08')
    add('b','2020-02-29','purchase',value_ok=False)
    add('c','2020-01-30','purchase')
    add('c','2020-02-06','purchase')
    add('late','2020-02-29','purchase')
    add('same','2019-10-20','purchase',mult=3)
    add('same','2019-10-20 12:00','purchase')
    add('gap','2019-10-05')
    add('gap','2020-01-10')
    add('never','2019-12-12')
    add('d30','2020-01-30')
    add('d30','2020-02-29')
    add('ineligible','2019-10-01',eligible=False)
    add('b','2019-10-01',eligible=False)
    add('outside','2020-03-01','purchase')
    data = pd.DataFrame(rows,columns=['user_id','event_time','event_type','event_multiplicity',
                                    'price','user_event_eligible','purchase_value_eligible'])
    with duckdb.connect() as db:
        db.from_df(data).write_parquet(str(path))


def main():
    with TemporaryDirectory() as temp:
        work = Path(temp)
        fixture(work/'events.parquet')
        settings.update(EVENTS=work/'events.parquet',TABLES=work/'tables',PARTITIONS=3)
        analysis['main']()
        tables = work/'tables'
        assert len(list(tables.glob('15_*.csv')))==8
        assert pd.read_csv(tables/'15_validation.csv').status.eq('PASS').all()
        def load(name):
            return pd.read_csv(tables/f'15_{name}.csv')
        a,p,d,m,s = [load(x) for x in ['acquisition_cohorts','purchase_cohorts','daily_retention',
                                       'monthly_lifecycle','retention_by_buyer_status']]
        def cell(frame,cohort,age,key):
            return frame.loc[(frame.cohort==cohort)&(frame.age==age),key].iloc[0]
        assert cell(a,'2019-10',0,'cohort_users')==4
        assert cell(a,'2019-10',1,'active_users')==2
        assert cell(a,'2019-10',3,'active_users')==2
        assert cell(a,'2019-10',4,'active_users')==2
        assert cell(p,'2019-10',0,'cohort_users')==2
        assert cell(p,'2019-10',0,'new_repeat_buyers')==0
        assert cell(p,'2019-10',1,'buyers')==0
        assert cell(p,'2019-10',2,'new_repeat_buyers')==1
        assert cell(p,'2019-10',4,'cumulative_repeat_buyers')==1
        assert cell(p,'2019-10',4,'cumulative_repeat_pct')==50
        assert cell(p,'2020-01',1,'new_repeat_buyers')==1
        def day(kind,cohort,horizon,key):
            return d.loc[(d.cohort_type==kind)&(d.cohort==cohort)&(d.horizon_days==horizon),key].iloc[0]
        assert day('Activity','2020-02',7,'eligible_users')==1
        assert day('Activity','2020-02',7,'exact_day_users')==1
        assert day('Activity','2020-02',30,'eligible_users')==0
        assert np.isnan(day('Activity','2020-02',30,'within_window_pct'))
        assert day('Purchase','2019-10',1,'within_window_users')==1
        assert day('Purchase','2020-01',7,'exact_day_users')==1
        assert day('Activity','2020-01',30,'exact_day_users')==1
        assert day('Purchase','2020-02',1,'eligible_users')==0
        assert m.loc[m.month=='2020-01','reactivated_users'].iloc[0]==1
        assert m.loc[m.month=='2020-02','reactivated_users'].iloc[0]==1
        assert m.loc[m.month=='2020-02','new_users'].iloc[0]==2
        assert m.loc[m.month=='2019-10','purchase_events'].iloc[0]==7
        assert s.loc[s.month=='2020-02','next_month_return_pct'].isna().all()
        assert a.loc[a.cohort=='2020-02','age'].tolist()==[0]
        assert not list(work.glob('stage15_*'))
        plot = runpy.run_path(str(ROOT/'scripts/15_plot_customer_retention.py'))
        plot['main'].__globals__.update(TABLES=tables,OUT=work/'figures')
        plot['main']()
        assert len(list((work/'figures').glob('15_*.png')))==9
        print('Stage 15 synthetic tests passed.')


if __name__ == '__main__':
    main()
