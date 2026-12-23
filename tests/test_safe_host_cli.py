import unittest,sys,tempfile,pathlib,io,json
from unittest.mock import patch
from contextlib import redirect_stdout
from nlp_compact_usb import CompactLink,CompactUnavailable,wire,SYNC,fnv,correlation
from nlp_safe_session import GuardedSession
from nlp_compact_cli import run,main as safe_main
from nlp_mcp_inventory import LocalSerial
from native_gateway_model import NativeGateway
from test_compact_host import Clock
import nlp_agent
class Tests(unittest.TestCase):
 def link(self):
    raw=NativeGateway(1,2);link=CompactLink(raw,now=Clock(),hello_seq=1);link.establish(timeout=2,expected_gateway=1,expected_uid='0000000000000001');return raw,link
 def test_ack_and_response_overflow_fail_closed(self):
    raw,link=self.link();before=len(raw.sent)
    for i in range(64):link.acks[(72,i,2,i)]=True
    with self.assertRaises(CompactUnavailable):link._track(wire(72,1,2,65))
    self.assertEqual(len(raw.sent),before)
    with self.assertRaises(CompactUnavailable):link.write(b'DISCOVER\n')
    raw,link=self.link()
    for i in range(256):link._line('synthetic')
    with self.assertRaises(CompactUnavailable):link._line('overflow')
 def test_no_destructive_or_unscoped_default(self):
    raw,link=self.link();g=GuardedSession(link,1,allowed_nodes=[2]);n=len(raw.sent)
    for command in (b'SET 2 IO 33816835\n',b'IDENTIFY 2\n',b'CLEAR\n',b'CONFIG 2 ADD LED GPIO_OUT 4\n',b'FW RAW '+wire(30,1,2,8).hex().encode()+b'\n',b'IO RAW '+wire(69,1,2,7,b'\0\0\0\1\0\1\0\0').hex().encode()+b'\n',b'SET 3 IO 16777216\n'):
     with self.assertRaises((PermissionError,ValueError)):g.write(command)
    self.assertEqual(len(raw.sent),n)
    with self.assertRaises(PermissionError):LocalSerial('NOT-A-PORT',1,transport='compact',allowed_nodes=[2],active=True)
 def test_cli_no_port_open_without_permission(self):
    def forbidden(*a,**k):raise AssertionError('serial must not open')
    with self.assertRaises(SystemExit),redirect_stdout(io.StringIO()):safe_main(['--port','NOT-A-PORT','--transport','compact','--gateway','1','--node','2','--pin','4','gpio-read'],serial_factory=forbidden)
 def test_safe_cli_inventory_gpio_lcd(self):
    for action,opts in [('inventory',{}),('gpio-read',dict(pin=4)),('i2c-lcd',dict(address=0x27,text='TEST',row=1,initialize=True))]:
        raw=NativeGateway(2,1)
        with patch('examples.dual_lcd_clock.time.sleep'):
            out=run(raw,transport='compact',gateway=2,gateway_uid='0000000000000002',node=3,action=action,allow_write=action!='inventory',verified_wiring=True,**opts)
        self.assertTrue(raw.closed);self.assertEqual(raw.models[3].rawmask(),0)
        if action=='inventory':self.assertEqual(raw.models[3].active_actions,0)
        if action=='gpio-read':self.assertEqual(out['sample'],0)
        if action=='i2c-lcd':self.assertTrue(out['acknowledged']);self.assertFalse(out['visible_display_verified']);self.assertTrue(raw.models[3].i2c_log)
 def test_agent_cli_plan_and_mock_deploy_remote(self):
    root=pathlib.Path(__file__).resolve().parents[1];base=nlp_agent.ROOT;calls=[]
    def factory(*args,**kwargs):
        raw=NativeGateway(1,2);raw.open=lambda:None;calls.append(raw);return raw
    def upload_mock(args):
        # No key path read, no upload. Verify remote path and exact opaque routing only.
        self.assertEqual(args.bridge,1);self.assertEqual(args.target,2);self.assertIsInstance(args.serial_port,GuardedSession)
        f=wire(30,1,2,44,bytes.fromhex('0102030405060708'));args.serial_port.write(b'FW RAW '+f.hex().encode()+b'\n');lines=[args.serial_port.readline() for _ in range(30)];self.assertIn(b'FW TX OK 44\n',lines)
    try:
     with tempfile.TemporaryDirectory() as td:
      import hashlib
      from nlp_upload import hex_record
      root=pathlib.Path(td);bundle=root/'firmware'/'size_compact_peer_agent_8k';bundle.mkdir(parents=True)
      image=(hex_record(0,0,b'\x00\x00')+'\n'+hex_record(0,1,b'')+'\n').encode('ascii');(bundle/'application.hex').write_bytes(image)
      manifest=dict(profile='size_compact_peer_agent_8k',mcu='atmega328p',clock_hz=16000000,phy_bps=8000,drivers=['IO_RAW'],hex_sha256=hashlib.sha256(image).hexdigest(),elf_sha256='0'*64,flash=2,static_sram=0,image_bytes=2);(bundle/'manifest.json').write_text(json.dumps(manifest))
      planfile=pathlib.Path(td)/'plan.json';common=['nlp_agent','--port','MOCK-NOT-A-DEVICE','--transport','compact','--gateway','1','--gateway-uid','0000000000000001','--image-root',str(root)]
      with patch('serial.Serial',side_effect=factory),patch('nlp_agent.time.sleep'),patch('nlp_client.time.monotonic',side_effect=Clock()),patch.object(sys,'argv',common+['prepare','2','size_compact_peer_agent_8k','1','--out',str(planfile)]),redirect_stdout(io.StringIO()):nlp_agent.main()
      receipt=json.loads(planfile.read_text());self.assertEqual(receipt['plan']['transport'],'compact');self.assertEqual(receipt['approval_sha256'],nlp_agent.plan_hash(receipt['plan']))
      n=len(calls);bad=common.copy();bad[bad.index('compact')]='legacy'
      with patch('serial.Serial',side_effect=factory),patch.object(sys,'argv',bad+['deploy','--plan',str(planfile),'--approve',receipt['approval_sha256'],'--key','NOT-A-KEY']),self.assertRaises(ValueError):nlp_agent.main()
      self.assertEqual(len(calls),n)
      with patch('serial.Serial',side_effect=factory),patch('nlp_agent.time.sleep'),patch('nlp_client.time.monotonic',side_effect=Clock()),patch('nlp_agent.upload',side_effect=upload_mock),patch.object(sys,'argv',common+['deploy','--plan',str(planfile),'--approve',receipt['approval_sha256'],'--key','NOT-A-KEY']),redirect_stdout(io.StringIO()):nlp_agent.main()
      self.assertEqual(calls[-1].models[2].ota[-1][:3],(1,30,44));self.assertTrue(calls[-1].closed)
    finally:nlp_agent.ROOT=base
if __name__=='__main__':unittest.main()
