import json,pathlib,subprocess,sys,tempfile,time,unittest
from unittest.mock import patch
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import adaptive_link as controller
import mailbox_io
UID='11'*11
U=bytes.fromhex(UID)
class HeaderTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory()
  self.base=pathlib.Path(self.tmp.name)
  self.build=self.base/'build'; self.build.mkdir()
  self.req=self.build/'requests';self.req.mkdir()
  self.res=self.build/'responses';self.res.mkdir()
  d=self.base/'tools';d.mkdir()
  for name in ('nlpctl.py','mailbox_io.py'):(d/name).write_bytes((ROOT/'tools'/name).read_bytes())
  self.cli=d/'nlpctl.py';self.session='header-test'
  mailbox_io.write_json(self.build/'adaptive_state.json',{'status':'active','session_id':self.session})
  self.calls=[]
 def tearDown(self):self.tmp.cleanup()
 def fake_lcd(self,link,uid,payload):
  self.calls.append((uid,payload));return {'status':0,'clock':1}
 def service(self):
  with patch.object(controller,'ROOT',self.base),patch.object(controller,'lcd_request',self.fake_lcd):
   controller.service_requests(None,[U],self.session,time.time()-5)
 def test_actual_cli(self):
  p=subprocess.Popen([sys.executable,str(self.cli),'--uid',UID,'lcd-rtc-header','--line1','NLP-BUS v31'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
  try:
   end=time.monotonic()+5
   while not list(self.req.glob('*.json')) and time.monotonic()<end:time.sleep(.01)
   self.assertTrue(list(self.req.glob('*.json')))
   self.service();o,e=p.communicate(timeout=5)
   self.assertEqual(p.returncode,0,e);self.assertEqual(json.loads(o)['clock'],1)
   self.assertEqual(self.calls,[(U,b'\x04NLP-BUS v31     ')])
  finally:
   if p.poll() is None:p.kill();p.wait()
 def test_bad_header_no_mailbox(self):
  for args in (['--line1','A'*17],['--line1','bad\n'],['--line1','é'],['--line2','wrong']):
   p=subprocess.run([sys.executable,str(self.cli),'--uid',UID,'lcd-rtc-header',*args],capture_output=True,timeout=5)
   self.assertNotEqual(p.returncode,0);self.assertFalse(list(self.req.glob('*.json')))
 def test_bad_direct_request(self):
  for i,payload in enumerate((b'\x04',b'\x04'+b'A'*17,b'\x04'+b'\x00'*16)):
   mailbox_io.write_json(self.req/f'{i}.json',{'uid':UID,'type':'lcd','payload':payload.hex(),'_mailbox_session':self.session,'_mailbox_deadline':time.monotonic()+10})
  self.service()
  self.assertFalse(self.calls)
  for i in range(3):self.assertIn('error',mailbox_io.read_json(self.res/f'{i}.json'))
if __name__=='__main__':unittest.main()
