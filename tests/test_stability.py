import sys, pathlib, unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
from stability_probe import counter_deltas, summarize
class TestStability(unittest.TestCase):
    def test_wrap(self):
        self.assertEqual(counter_deltas([65530,65535,0,20]),(26,False))
    def test_reset(self):
        self.assertTrue(counter_deltas([1500,2])[1])
    def test_lcd_failure(self):
        def row(t,ready):
            return {"time":t,"controller":{"bus_baud":24000,"usb_baud":500000,"pid":1},"nodes":{str(i):{"descriptor":{"stack_gap_snapshot":737},"gpio":{"mode":2},"peer":{"active":1,"sent":t,"completed":t,"failed":0,"retries":0},"lcd":{"ready":ready if i==2 else 1,"clock":1,"error":0 if ready or i!=2 else 3,"updates":t}} for i in range(3)}}
        a=summarize([row(0,1),row(60,0)],60)
        self.assertFalse(a["screened_pass"])
        self.assertEqual(a["nodes"]["2"]["lcd_failed_samples"],1)
        self.assertTrue(summarize([row(0,1),row(60,1)],60)["screened_pass"])
