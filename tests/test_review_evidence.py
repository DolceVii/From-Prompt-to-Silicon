from pathlib import Path
import importlib.util,json,unittest
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('review_analysis',ROOT/'tools/analyze_review_validation.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
class ReviewEvidence(unittest.TestCase):
 def test_summary_recomputed(self):
  d=json.loads(mod.F.read_text(encoding='utf-8'));s=mod.summarize(d)
  self.assertEqual(s,d['summary'])
  self.assertEqual(s['sram']['matched_transfers'],32)
  self.assertEqual(s['sram']['contentions'],24)
  self.assertEqual(s['sram']['retest_double_transfers'],32)
  self.assertEqual(s['ml']['pairs_complete'],20)
  self.assertEqual(s['ml']['pairs_discordant'],3)
  self.assertEqual(s['ml']['discordant']['ml']['first_losses'],15)
  self.assertEqual(s['ml']['discordant']['rule']['first_losses'],4)
  self.assertEqual(sum(x['final_losses'] for x in s['ml']['all'].values()),0)
if __name__=='__main__':unittest.main()

