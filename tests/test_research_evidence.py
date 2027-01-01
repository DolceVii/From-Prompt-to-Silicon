"""Check published measurement data offline without serial access."""
import sys
import unittest
import json,shutil,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from verify_research_data import verify,decode_edges
class ResearchEvidence(unittest.TestCase):
    def test_published_evidence(self):
        result=verify(ROOT/'docs')
        self.assertTrue(result['verified'])
        self.assertEqual((result['waveforms'],result['host'],result['peer']),(14,23544,16974))
    def test_empty_capture_not_frame(self):
        self.assertEqual(decode_edges([],333),b'')
    def test_tampered_paired_values_and_sources(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            for f in (ROOT/'docs').glob('NLP_BUS_*'):
                if f.suffix in ('.json','.csv','.png'):shutil.copyfile(f,p/f.name)
            source=p/'NLP_BUS_Research_Results_20261226.json'
            d=json.loads(source.read_text(encoding='utf-8-sig'))
            original=json.dumps(d)
            d['E1_rtc_ablation']['differences_A_minus_B']['first_fail_rate']['pairs']=[0]*8
            source.write_text(json.dumps(d),encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'paired first_fail_rate'):verify(p)
            d=json.loads(original);d['sources_sha256']={k:'0'*64 for k in d['sources_sha256']}
            source.write_text(json.dumps(d),encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'manifest mismatch'):verify(p)
            source.write_text(original,encoding='utf-8')
            with (p/'NLP_BUS_Research_Trials_20261226.csv').open('ab') as f:f.write(b'bad')
            with self.assertRaisesRegex(ValueError,'Trial CSV SHA-256'):verify(p)
if __name__=='__main__':unittest.main()
