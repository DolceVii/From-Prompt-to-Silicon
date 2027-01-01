import json,pathlib,struct,subprocess,sys,tempfile,time,unittest
from unittest.mock import patch
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import adaptive_link as controller
from updater import Link,Decoder,make_frame

UID=bytes.fromhex('11'*11)
OTHER=bytes.fromhex('22'*11)
def caps(count=2):
    return struct.pack('<8B5H',0,1,2,count,2,6,3,0,26496,2048,1546,500,333)
def page(index,*,status=0,name=b'gpio.d4'):
    return struct.pack('<7BHHB',status,index,index+1,index+1,3,0x30,15,4,0,len(name))+name
class SerialMock:
    def __init__(self,mode='stale'):
        self.mode=mode;self.buffer=b'';self.writes=[]
    @property
    def in_waiting(self):return len(self.buffer)
    def write(self,raw):
        [(op,uid,payload)]=Decoder().feed(raw)
        self.writes.append((op,uid,payload))
        if op==0x50:self.buffer+=make_frame(0xd0,UID,caps())
        elif op==0x51:
            i=payload[0]
            if i==0:self.buffer+=make_frame(0xd1,UID,page(0))
            elif self.mode=='stale':
                # Delayed duplicate page 0 and valid page 1 arrive together.
                self.buffer+=make_frame(0xd1,UID,page(0))+make_frame(0xd1,UID,page(1,name=b'lcd.16x2'))
            elif self.mode=='foreign':
                self.buffer+=make_frame(0xd1,OTHER,page(1))+make_frame(0xd1,UID,page(0))+make_frame(0xd1,UID,page(1,name=b'lcd.16x2'))
            elif self.mode=='short':
                self.buffer+=make_frame(0xd1,UID,b'\x00')+make_frame(0xd1,UID,page(1,name=b'lcd.16x2'))
            elif self.mode=='wrong':self.buffer+=make_frame(0xd1,UID,page(0))
            elif self.mode=='malformed':self.buffer+=make_frame(0xd1,UID,b'\x00\x01')
            elif self.mode=='refused':self.buffer+=make_frame(0xd1,UID,page(1,status=1))
        return len(raw)
    def flush(self):pass
    def read(self,n):
        data,self.buffer=self.buffer[:n],self.buffer[n:]
        return data

class TestResourceDiscovery(unittest.TestCase):
    def describe(self,mode):
        serial=SerialMock(mode)
        node=controller.describe_request(Link(serial),UID)
        return node,serial
    def test_delayed_duplicate_page(self):
        node,serial=self.describe('stale')
        self.assertEqual([r['name'] for r in node['resources']],['gpio.d4','lcd.16x2'])
        self.assertEqual(len(serial.writes),3)
    def test_foreign_uid_and_wrong_page_are_ignored(self):
        node,serial=self.describe('foreign')
        self.assertEqual([r['name'] for r in node['resources']],['gpio.d4','lcd.16x2'])
        self.assertEqual(len(serial.writes),3)
    def test_unidentifiable_short_reply_does_not_hide_valid_page(self):
        node,serial=self.describe('short')
        self.assertEqual(node['resources'][1]['name'],'lcd.16x2')
        self.assertEqual(len(serial.writes),3)
    def test_only_wrong_pages_timeout_after_three_attempts(self):
        serial=SerialMock('wrong')
        # Deterministic accelerated clock; no physical serial use.
        ticks=iter(range(1000))
        with patch.object(controller.time,'monotonic',side_effect=lambda:next(ticks)*.1):
            with self.assertRaisesRegex(TimeoutError,'No valid descriptor response'):
                controller.describe_request(Link(serial),UID)
        self.assertEqual([p for op,_,p in serial.writes if op==0x51].count(b'\x01'),3)
    def test_actual_agent_inventory_cli_with_mailbox_and_duplicate_page(self):
        with tempfile.TemporaryDirectory() as d:
            base=pathlib.Path(d)
            tools=base/'tools';tools.mkdir()
            for f in ('nlp_agent.py','nlpctl.py','mailbox_io.py'):
                (tools/f).write_bytes((ROOT/'tools'/f).read_bytes())
            build=base/'build';build.mkdir()
            from mailbox_io import write_json
            session='resource-discovery-test';started=time.time()-1
            write_json(build/'adaptive_state.json',{'status':'active','session_id':session,'nodes':[UID.hex()],'expected_nodes':[UID.hex()],'port':'mock','usb_baud':500000,'bus_baud':48000})
            p=subprocess.Popen([sys.executable,str(tools/'nlp_agent.py'),'inventory'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
            try:
                deadline=time.monotonic()+5
                while not list((build/'requests').glob('*.json')) and time.monotonic()<deadline:time.sleep(.01)
                self.assertTrue(list((build/'requests').glob('*.json')))
                serial=SerialMock('stale')
                with patch.object(controller,'ROOT',base):
                    controller.service_requests(Link(serial),[UID],session,started)
                stdout,stderr=p.communicate(timeout=5)
                self.assertEqual(p.returncode,0,stderr)
                result=json.loads(stdout)
                self.assertEqual([x['name'] for x in result['nodes'][0]['resources']],['gpio.d4','lcd.16x2'])
                self.assertEqual(len(serial.writes),3)
            finally:
                if p.poll() is None:p.kill();p.wait()
    def test_matched_malformed_page_still_fails(self):
        with self.assertRaisesRegex(ValueError,'Invalid resource descriptor'):
            self.describe('malformed')
    def test_matched_refusal_still_fails(self):
        with self.assertRaisesRegex(ValueError,'Invalid resource page'):
            self.describe('refused')
if __name__=='__main__':unittest.main(verbosity=2)
