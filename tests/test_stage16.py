"""Small independent examples; run from the project root using unittest."""
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("stage16", ROOT/"scripts/16_analyze_customer_lifetime_value.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def fixture(path, missing_day=False):
    rows = []
    def add(date, user, event, price=0., n=1, eligible=True, valid=True):
        rows.append(dict(event_date=pd.Timestamp(date), user_id=user,
                         event_type=event, price=price, event_multiplicity=n,
                         user_event_eligible=eligible, purchase_value_eligible=valid))
    # Every expected UTC date has a valid view; user 100 never buys.
    for date in pd.date_range("2019-10-01","2020-02-29"):
        if missing_day and date == pd.Timestamp("2020-01-16"):
            continue
        add(date, 100, "view", 1, valid=False)
    add("2019-10-02", 1, "purchase", 10, 2)
    add("2019-10-02", 1, "purchase", 5)
    add("2019-11-30", 1, "purchase", 20)
    add("2019-12-01", 1, "purchase", 30)  # label, not Dec features
    add("2019-12-28", 1, "purchase", 40)  # included (28th UTC day)
    add("2019-12-29", 1, "purchase", 50)  # excluded from Dec label
    add("2020-01-31", 1, "purchase", 60)
    add("2020-02-01", 1, "purchase", 100)
    add("2020-02-28", 1, "purchase", 200)
    add("2020-02-29", 1, "purchase", 300) # excluded from Feb label, included March features
    add("2019-11-20", 2, "purchase", 0)
    add("2019-12-15", 2, "purchase", 0)
    add("2020-01-20", 2, "purchase", 0)
    add("2020-02-10", 2, "purchase", 0)
    add("2019-11-04", 3, "purchase", 7)
    add("2019-11-04", 3, "purchase", None, 2, valid=False)
    add("2020-01-08", 3, "purchase", 8)
    add("2020-02-08", 3, "purchase", None, valid=False)
    add("2019-11-15", 4, "purchase", None, valid=False)
    add("2020-01-15", 4, "purchase", None, valid=False)
    add("2019-10-01", 5, "purchase", 999)  # old buyer outside scoring lookback
    add("2020-02-15", 6, "purchase", 999, 1, eligible=False)
    pd.DataFrame(rows).to_parquet(path, index=False)


class TestStage16(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory()
        cls.base = Path(cls.temp.name)
        cls.events = cls.base/"events.parquet"
        fixture(cls.events)
        cls.frames, cls.validation = m.run(cls.events, cls.base/"reports", strict_population=False, min_train=2)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_validate_and_report_count(self):
        self.assertTrue(self.validation.status.eq("PASS").all())
        self.assertEqual(len(list((self.base/"reports").glob("16_*.csv"))), 13)

    def test_historical_totals_and_multiplicity(self):
        s = self.frames["historical_summary"].iloc[0]
        self.assertEqual(s.active_users, 6)
        self.assertEqual(s.buyers, 5)
        self.assertAlmostEqual(s.recorded_value, 1839.)
        self.assertAlmostEqual(s.distinct_raw_value_difference, 10.)
        self.assertEqual(s.forecast_eligible_buyers, 4)
        self.assertEqual(s.buyers_outside_forecast_lookback, 1)

    def test_value_coverage_and_segments(self):
        g = self.frames["value_segments"].set_index("value_group")
        self.assertEqual(g.loc["Zero value","buyers"], 1)
        self.assertEqual(g.loc["Partial value","buyers"], 1)
        self.assertEqual(g.loc["No eligible value","buyers"], 1)
        self.assertEqual(g.buyers.sum(), 5)
        self.assertAlmostEqual(g.loc["Partial value","recorded_value"], 15.)

    def test_cutoff_and_exact_horizon(self):
        support = self.frames["snapshot_support"].set_index("role")
        feb = support.loc["holdout"]
        self.assertEqual(feb.observed_future_buyers, 3)
        self.assertEqual(feb.observed_future_recorded_value, 300.)
        self.assertTrue(pd.isna(support.loc["score","observed_future_recorded_value"]))
        dec = self.frames["snapshot_support"].iloc[0]
        self.assertEqual(dec.observed_future_recorded_value, 70.)

    def test_global_baseline_and_forecast(self):
        result = self.frames["forecast_validation"]
        self.assertEqual(set(result.model), {"Segment model", "Global baseline"})
        self.assertTrue(result.mae.ge(0).all())
        future = self.frames["future_value"]
        self.assertTrue(future.predicted_buyer_rate_pct.between(0,100).all())
        self.assertEqual(future.users.sum(), 4)
        self.assertTrue(future.predicted_recorded_value.ge(0).all())
        self.assertTrue((future.scenario_extra_buyers <= future.users-future.predicted_buyers+1e-8).all())

    def test_tied_thresholds(self):
        f = pd.DataFrame(dict(recorded_value=[5,5,0,9,0], priced_events=[1,1,1,1,0],
                              purchase_events=[1,1,1,2,1]))
        self.assertEqual(list(m.value_groups(f,5,5)),
                         ["High value","High value","Zero value","Partial value","No eligible value"])

    def test_missing_date_rejected(self):
        f = self.base/"gap.parquet"
        fixture(f, missing_day=True)
        with self.assertRaisesRegex(ValueError, "uninterrupted"):
            m.run(f, self.base/"gap_reports", strict_population=False)

    def test_concentration(self):
        g = self.frames["value_concentration"]
        self.assertTrue(g.recorded_value.is_monotonic_increasing)
        self.assertAlmostEqual(g.value_share_pct.iloc[-1], 100.)

    def test_snapshot_feature_cutoff_and_score_no_label(self):
        db=m.duckdb.connect()
        checks=[]
        try:
            m.read_source(db,self.events,checks)
            db.execute("CREATE TEMP TABLE cutoffs(cutoff DATE, role VARCHAR)")
            db.executemany("INSERT INTO cutoffs VALUES (?, ?)",m.CUTS)
            db.execute(m.SQL.read_text(encoding="utf-8"))
            row=db.execute("""SELECT recorded_value,purchase_days,recency_days FROM snapshot_profiles
                WHERE cutoff=DATE '2019-12-01' AND user_id=1""").fetchone()
            self.assertEqual(row,(45.,2,1))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM snapshot_outcomes WHERE cutoff=DATE '2020-03-01'").fetchone()[0],0)
            row=db.execute("""SELECT recorded_value FROM snapshot_profiles
                WHERE cutoff=DATE '2020-03-01' AND user_id=1""").fetchone()
            self.assertEqual(row[0],660.)
        finally:
            db.close()

    def test_known_dataset_population_guard(self):
        out=self.base/"population_guard"
        with self.assertRaisesRegex(RuntimeError,"validation failed"):
            m.run(self.events,out,strict_population=True,min_train=2)
        val=pd.read_csv(out/"16_validation.csv")
        self.assertTrue(val.status.eq("FAIL").any())
        self.assertEqual(len(list(out.glob("16_*.csv"))),1)

    def test_png_outputs(self):
        plot_spec=importlib.util.spec_from_file_location("plot16", ROOT/"scripts/16_plot_customer_lifetime_value.py")
        plot=importlib.util.module_from_spec(plot_spec)
        plot_spec.loader.exec_module(plot)
        plot.plot_all(self.base/"reports", self.base/"figures")
        files=list((self.base/"figures").glob("16_*.png"))
        self.assertEqual(len(files), 9)
        for file in files:
            self.assertGreater(file.stat().st_size, 1000)

    def test_global_fallback(self):
        train = pd.DataFrame({"user_id":[1], "recency_group":["1–14"],"frequency_group":["1"],
                              "value_group":["High value"], "future_buyer":[1.],
                              "future_value":[12.], "future_priced_events":[1],"future_purchase_events":[1]})
        model=m.learned_groups(train)
        row = train.drop(columns=["future_buyer","future_value","future_priced_events","future_purchase_events"])
        out=m.predict(row,model,100)
        self.assertEqual(out.prediction_level.iloc[0],"Global")
        self.assertEqual(out.mean_future_value.iloc[0],12.)

if __name__ == "__main__":
    unittest.main()
