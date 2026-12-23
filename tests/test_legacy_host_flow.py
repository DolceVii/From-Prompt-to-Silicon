import unittest
from unittest.mock import patch
from legacy_gateway_model import LegacyModel
from nlp_safe_session import open_guarded
from nlp_batch import BatchIO
from nlp_io import Mode,Bus
from nlp_inventory import Inventory
from examples.dual_lcd_clock import I2CLCD
from nlp_compact_usb import wire
from test_compact_host import Clock
class Tests(unittest.TestCase):
 def test_v17_legacy_envelope_all_pairs(self):
    for gateway in (1,2,3):
     for target in (1,2,3):
      if gateway==target:continue
      raw=LegacyModel(gateway)
      with patch('nlp_client.time.monotonic',side_effect=Clock()):g=open_guarded(raw,transport='legacy',expected_gateway=gateway,expected_uid=f'{gateway:016X}',allowed_nodes=[target],allow_write=True,verified_wiring=True,allow_ota=True)
      i=Inventory(g,io_factory=lambda ser,n:BatchIO(ser,n,gateway));info=i.observe([target],fresh=True);self.assertEqual(len(info['nodes']),1)
      b=i.client(target);b.mode(4,Mode.IN);raw.models[target].values[4]=1;self.assertEqual(b.read(4),1);b.release_pin(4)
      b.configure(Bus.I2C);lcd=I2CLCD(b,0x27);lcd.put(0,0,'TEST');b.release_bus(Bus.I2C);self.assertTrue(raw.models[target].i2c_log);self.assertEqual(raw.models[target].rawmask(),0)
      f=wire(30,gateway,target,44);g.write(b'FW RAW '+f.hex().encode()+b'\n');self.assertIn(b'FW TX OK 44\n',[g.readline() for _ in range(10)]);self.assertEqual(raw.models[target].ota[-1][:3],(gateway,30,44));g.close()
if __name__=='__main__':unittest.main()
