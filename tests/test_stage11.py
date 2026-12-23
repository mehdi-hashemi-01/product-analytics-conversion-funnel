"""Small deterministic tests. No project data required."""
from pathlib import Path
import runpy
import unittest
import pandas as pd

mod = runpy.run_path(str(Path(__file__).resolve().parents[1]/'scripts/11_analyze_category_brand.py'))


class TestStage11(unittest.TestCase):
    def test_components(self):
        # A: 10/100. B: 14/100. One common product, one entrant, one exit.
        m = pd.DataFrame([('a',mod['START'],80,8),('b',mod['START'],20,2),
                          ('a',mod['END'],60,12),('c',mod['END'],40,2)],
                         columns=['product_id','period','view_units','strict_full_units'])
        attrs = pd.DataFrame(dict(product_id=list('abc'),category=list('112'),brand=list('xyz')))
        mod['decompose'](m,attrs)
        s = mod['outputs']['mix_summary'].iloc[0]
        for col,val in dict(mix_pp=-3,within_pp=7,entry_pp=2,exit_pp=-2,change_pp=4).items():
            self.assertAlmostEqual(s[col],val)

    def test_exclusion(self):
        p = pd.DataFrame(dict(category=list('abcd'),category_count=1,price_band='(0, 5]',
                              view_units=1000,strict_full_units=[10,20,30,40]))
        a = mod['matrix'](p).set_index('category')
        self.assertAlmostEqual(a.loc['a','peer_pct'],3)
        self.assertAlmostEqual(a.loc['a','additional_paths'],20)
        self.assertTrue(mod['matrix'](p.iloc[:2]).empty)


if __name__ == '__main__':
    unittest.main()
