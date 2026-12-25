import sys,pathlib,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
from adaptive_link import link_action,quality_ok,BUS_RATES,USB_RATES
class TestAdaptive(unittest.TestCase):
    def test_raw_at_minimum(self):
        zeros={"usb":[0]*20,"bus":[0]*20}
        raw={"usb":[0]*20,"bus":[1]*3+[0]*17}
        self.assertEqual(link_action(zeros,raw,1,len(BUS_RATES)-1),"continue")
        for bi in range(len(BUS_RATES)):
            self.assertEqual(link_action(zeros,raw,1,bi),"continue")
    def test_bus_final_loss_triggers_fallback(self):
        failures={"usb":[0]*20,"bus":[1,1]+[0]*18}
        self.assertEqual(link_action(failures,failures,1,1),"bus")
    def test_usb_raw_loss_still_triggers_fallback(self):
        zeros={"usb":[0]*20,"bus":[0]*20}
        raw={"usb":[1]*3+[0]*17,"bus":[0]*20}
        self.assertEqual(link_action(zeros,raw,1,1),"usb")
    def test_final_at_minimum(self):
        failures={"usb":[0]*20,"bus":[1,1]+[0]*18}
        self.assertEqual(link_action(failures,failures,1,len(BUS_RATES)-1),"requalify")
    def test_qualification_minimum(self):
        result={"ok":12,"sent":12,"raw_losses":4}
        self.assertFalse(quality_ok(result))
        self.assertTrue(quality_ok(result,True))
        self.assertFalse(quality_ok({**result,"ok":11},True))
