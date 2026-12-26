"""Δημοσιευμένα πραγματικά δεδομένα: offline έλεγχος, χωρίς COM."""
import sys
import unittest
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
if __name__=='__main__':unittest.main()
