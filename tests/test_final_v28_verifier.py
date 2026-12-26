import copy,importlib.util,json,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('final_v28_verifier',ROOT/'tools/verify_final_v28_data.py')
v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)

class CounterWrapTests(unittest.TestCase):
 def test_uint16_wrap(self):
  self.assertEqual(v.checked_delta([65533,65535,0,4],v.COUNTER16_MOD),7)

 def test_uint16_backward_rejected(self):
  with self.assertRaises(AssertionError):
   v.checked_delta([100,99],v.COUNTER16_MOD)

 def test_uint16_out_of_range_rejected(self):
  with self.assertRaises(AssertionError):
   v.checked_delta([65536,1],v.COUNTER16_MOD)

 def test_full_verifier_with_synthetic_peer_and_lcd_wraps(self):
  # Copy public data in memory: preserve every real delta, but shift the
  # initial uint16 counters close to rollover. No measured file is altered.
  original=json.loads((ROOT/'docs/NLP_BUS_v28_Final_150min_20261226.json').read_text(encoding='utf-8'))
  shifted=copy.deepcopy(original)
  samples=shifted['samples']
  for name in ('Node1','Node2','Node3'):
   for field in ('sent','completed','failed','retries'):
    start=samples[0]['nodes'][name]['peer_counters'][field]
    for row in samples:
     n=row['nodes'][name]['peer_counters']
     n[field]=(n[field]-start+65530)%v.COUNTER16_MOD
   if name!='Node1':
    start=samples[0]['nodes'][name]['lcd_updates']
    for row in samples:
     n=row['nodes'][name]
     n['lcd_updates']=(n['lcd_updates']-start+65530)%v.COUNTER16_MOD
    self.assertLess(samples[-1]['nodes'][name]['lcd_updates'],65530)
   self.assertLess(samples[-1]['nodes'][name]['peer_counters']['completed'],65530)
  self.assertEqual(v.verify(original),v.verify(shifted))

if __name__=='__main__':unittest.main()
