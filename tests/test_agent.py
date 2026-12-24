import sys,pathlib,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'tools'))
from nlp_agent import resolve
class TestCapabilityAgent(unittest.TestCase):
    def setUp(self):
        self.inv={'nodes':[{'uid':'a','resources':[{'name':'lcd.16x2','available':True,'ready':False,'actions':15,'parameter0':0}]},{'uid':'b','resources':[{'name':'lcd.16x2','available':True,'ready':True,'actions':15,'parameter0':2}]},{'uid':'c','resources':[{'name':'lcd.16x2','available':True,'ready':True,'actions':15,'parameter0':1}]}]}
    def test_select_by_live_parameter(self):
        self.assertEqual(resolve(self.inv,{'resource':'lcd.16x2','action':'text','parameter0':2})[0]['uid'],'b')
    def test_no_guessing(self):
        with self.assertRaises(ValueError):resolve(self.inv,{'resource':'lcd.16x2','action':'text'})
        with self.assertRaises(ValueError):resolve(self.inv,{'resource':'lcd.16x2','action':'text','uid':'a'})
    def test_explicit_config(self):
        self.assertEqual(resolve(self.inv,{'resource':'lcd.16x2','action':'configure','uid':'a'})[0]['uid'],'a')
if __name__=='__main__':unittest.main()
