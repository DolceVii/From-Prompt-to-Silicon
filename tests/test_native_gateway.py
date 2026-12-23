import unittest
from unittest.mock import patch
from nlp_compact_usb import CompactLink,CompactUnavailable,wire,SYNC,parse,fnv
from nlp_safe_session import GuardedSession,open_guarded
from nlp_agent import Agent
from nlp_batch import BatchIO
from nlp_io import IO,Op,Bus,Mode
from nlp_inventory import Inventory
from nlp_mcp_inventory import Scope
from examples.dual_lcd_clock import I2CLCD
from native_gateway_model import NativeGateway,MASK
from test_compact_host import Clock
class Tests(unittest.TestCase):
 def make(self,g,mcu,active=False,ota=False,scope=None):
    raw=NativeGateway(g,mcu);link=CompactLink(raw,now=Clock(),hello_seq=20);d=link.establish(timeout=2,expected_gateway=g,expected_uid=f'{g:016X}');self.assertEqual(d.mcu,'atmega328p' if mcu==1 else 'atmega328pb');self.assertEqual(d.features,0xfffff)
    return raw,link,GuardedSession(link,g,allowed_nodes=scope or (1,2,3),allow_write=active,verified_wiring=active,allow_ota=ota)
 def test_native_parser_all_gateway_mcu_inventory_gpio_lcd(self):
    for m in (1,2):
     for gateway in (1,2,3):
      raw,link,guard=self.make(gateway,m)
      with patch('nlp_client.time.monotonic',side_effect=Clock()):
        d=Agent(connection=guard).discover(seconds=3)
      self.assertEqual(d['bridge'],gateway);self.assertEqual([x['node'] for x in d['nodes']],[1,2,3]);self.assertFalse(d['warnings'])
      inv=Inventory(guard,io_factory=lambda ser,n:BatchIO(ser,n,gateway));info=inv.observe([1,2,3],fresh=True)
      self.assertEqual(len(info['nodes']),3)
      for n in (1,2,3):self.assertEqual(inv.client(n).maps(),{'free':MASK,'raw_claimed':0,'named_claimed':0})
      self.assertTrue(all(x.active_actions==0 for x in raw.models.values()))
      for t in (gateway,gateway%3+1):
       with self.assertRaises(PermissionError):inv.client(t).mode(4,Mode.OUT,1)
      self.assertTrue(all(x.active_actions==0 for x in raw.models.values()));guard.close()
      raw,link,guard=self.make(gateway,m,active=True)
      # Both own USB node and a remote peer are reachable, identical host API.
      for target in (gateway,gateway%3+1):
       b=BatchIO(guard,target,gateway);b.mode(4,Mode.IN);raw.models[target].values[4]=1
       self.assertEqual(b.read(4),1);self.assertEqual(b.group_read(0,1<<4),1<<4);b.release_pin(4)
       b.configure(Bus.I2C);lcd=I2CLCD(b,0x27)
       with patch('examples.dual_lcd_clock.time.sleep'):
        lcd.initialize();lcd.put(0,0,'AI talks');lcd.put(1,0,'to chip')
       self.assertTrue(raw.models[target].i2c_log);self.assertTrue(all(1<=len(x)<=12 for x in raw.models[target].i2c_log))
       encoded=b''.join(lcd.encode(ord(c),1) for c in 'AI talks');self.assertIn(encoded,b''.join(raw.models[target].i2c_log));self.assertEqual(len(b.i2c(0x27,read=1)),1)
       b.release_bus(Bus.I2C);self.assertEqual(b.maps(),{'free':MASK,'raw_claimed':0,'named_claimed':0})
      guard.close()
 def test_scope_and_ota_routing(self):
    raw,link,guard=self.make(1,1,active=True,ota=True,scope=(2,));inv=Inventory(guard,io_factory=lambda s,n:BatchIO(s,n,1));scope=Scope([2],gpio_in=[(2,4)],i2c_addresses=[(2,0x27)],allow_write=True,wiring_verified=True)
    self.assertEqual(scope.call(lambda:inv,'gpio_read',{'node':2,'pin':4})['sample'],0)
    n=len(raw.sent)
    with self.assertRaises(PermissionError):scope.call(lambda:inv,'gpio_read',{'node':2,'pin':5})
    with self.assertRaises(PermissionError):scope.call(lambda:inv,'i2c_transfer',{'node':2,'address':0x50,'tx':[8],'read':0})
    with self.assertRaises(PermissionError):IO(guard,1).mode(4,Mode.OUT,1)
    self.assertEqual(len(raw.sent),n)
    scope.call(lambda:inv,'i2c_transfer',{'node':2,'address':0x27,'tx':[0x08,0x0c,0x08],'read':0});scope.close(inv)
    self.assertEqual(raw.models[2].i2c_log[-1],bytes((8,12,8)));self.assertEqual(raw.models[2].rawmask(),0)
    request=wire(30,1,2,65,bytes.fromhex('0102030405060708'));guard.write(b'FW RAW '+request.hex().encode()+b'\n');lines=[guard.readline() for _ in range(50)]
    self.assertIn(b'FW TX OK 65\n',lines);self.assertTrue(any(x.startswith(b'FW RX ') for x in lines));self.assertEqual(raw.models[2].ota[-1],(1,30,65,bytes.fromhex('0102030405060708')))
    n=len(raw.sent)
    for f in (wire(30,1,1,1),wire(30,1,3,1),wire(30,2,2,1)):
      with self.assertRaises(PermissionError):guard.write(b'FW RAW '+f.hex().encode()+b'\n')
    self.assertEqual(len(raw.sent),n)
 def test_faults_and_corrupt_native_inputs(self):
    raw,link,guard=self.make(3,2)
    n=len(raw.events);bad=bytearray(SYNC+wire(51,3,2,7,fnv('IO').to_bytes(4,'big')+bytes((2,4,1,3))));bad[-1]^=1;raw.write(bytes(bad));self.assertEqual(len(raw.events),n)
    raw.push(wire(21,3,3,1,bytes.fromhex('0000000000000009')))
    with self.assertRaises(CompactUnavailable):
      for _ in range(30):link.readline()
    sent=len(raw.sent)
    with self.assertRaises(CompactUnavailable):link.write(b'DISCOVER\n')
    self.assertEqual(len(raw.sent),sent)
    raw=NativeGateway(2,1);link=CompactLink(raw,now=Clock(),hello_seq=1)
    with self.assertRaises(CompactUnavailable):link.establish(timeout=2,expected_gateway=2,expected_uid='0000000000000003')
    self.assertEqual(len(raw.events),0)
if __name__=='__main__':unittest.main()
