import sys, pathlib, unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
from stability_probe import counter_deltas, summarize, final_sample_due
class TestStability(unittest.TestCase):
    def test_collect_final_sample_after_deadline(self):
        self.assertFalse(final_sample_due(80,90))
        self.assertTrue(final_sample_due(90,90))
    def test_wrap(self):
        self.assertEqual(counter_deltas([65530,65535,0,20]),(26,False))
    def test_reset(self):
        self.assertTrue(counter_deltas([1500,2])[1])
    def test_lcd_failure(self):
        def row(t,ready):
            return {"time":t,"controller":{"bus_baud":24000,"usb_baud":500000,"pid":1,"status":"active","session_id":"test","total_lost":{"usb":0,"bus":0}},"nodes":{str(i):{"descriptor":{"stack_gap_snapshot":737},"stack":{"untouched_watermark":737},"rtc":{"local_ms":t*1000,"quality":2},"observed_monotonic":t,"gpio":{"mode":2},"peer":{"active":1,"sent":t,"completed":t,"failed":0,"retries":0},"lcd":{"ready":ready if i==2 else 1,"clock":1,"error":0 if ready or i!=2 else 3,"updates":t}} for i in range(3)}}
        a=summarize([row(0,1),row(60,0)],60)
        self.assertFalse(a["screened_pass"])
        self.assertEqual(a["nodes"]["2"]["lcd_failed_samples"],1)
        self.assertTrue(summarize([row(0,1),row(60,1)],60)["screened_pass"])

    def test_terminal_loss_and_counter_discontinuity(self):
        def row(t,loss,session='test',complete=True,generation=1):
            c={'status':'active','pid':1,'session_id':session,'generation':generation,'lost':{'bus':loss},'bus_baud':48000,'usb_baud':500000}
            if complete:c['total_lost']={'usb':0,'bus':loss}
            return {'time':t,'controller':c,'nodes':{str(i):{'descriptor':{'stack_gap_snapshot':737},'stack':{'untouched_watermark':737},'rtc':{'local_ms':t*1000,'quality':2},'observed_monotonic':t,'gpio':{'mode':2},'peer':{'active':1,'sent':t,'completed':t,'failed':0,'retries':0}} for i in range(3)}}
        for n in (1,12):
            result=summarize([row(0,0),row(60,n)],60)
            self.assertFalse(result['screened_pass'])
            self.assertEqual(result['host_final_losses_delta'],n)
        self.assertFalse(summarize([row(0,0),row(60,0,session='restart')],60)['screened_pass'])
        self.assertFalse(summarize([row(0,1),row(60,0)],60)['screened_pass'])
        self.assertFalse(summarize([row(0,0),row(60,0,complete=False)],60)['screened_pass'])
        self.assertTrue(summarize([row(0,0),row(60,0,generation=2)],60)['screened_pass'])
        a,b=row(0,0),row(60,0);b['nodes']['0']['rtc']['local_ms']=100
        self.assertFalse(summarize([a,b],60)['screened_pass'])
        b=row(60,0);del b['nodes']['0']['stack']
        self.assertFalse(summarize([a,b],60)['screened_pass'])
        b=row(60,0);b['nodes']['0']['rtc']['quality']=4
        self.assertFalse(summarize([a,b],60,require_rtc=True)['screened_pass'])
