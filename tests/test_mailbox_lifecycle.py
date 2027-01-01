import argparse,contextlib,io,json,os,pathlib,subprocess,sys,tempfile,threading,time,types,unittest
from unittest.mock import patch
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import adaptive_link as controller
import mailbox_io,nlpctl
UID='11'*11
U=bytes.fromhex(UID)
def request(action=1):return {'uid':UID,'action':action,'arg':1}
class TestMailboxLifecycle(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory()
  self.base=pathlib.Path(self.tmp.name);self.build=self.base/'build';self.build.mkdir()
  self.req=self.build/'requests';self.req.mkdir();self.res=self.build/'responses';self.res.mkdir()
  self.session='session-test';self.start=time.time()-2;self.calls=[]
 def tearDown(self):self.tmp.cleanup()
 def fake_gpio(self,link,uid,action,arg):
  self.calls.append((uid,action,arg));return {'status':0,'value':1}
 def enqueue(self,name,body,mtime=None):
  p=self.req/(name+'.json');mailbox_io.write_json(p,body)
  if mtime is not None:os.utime(p,(mtime,mtime))
 def service(self):
  with patch.object(controller,'ROOT',self.base),patch.object(controller,'gpio_request',self.fake_gpio):
   controller.service_requests(None,[U],self.session,self.start)
 def response(self,name):return mailbox_io.read_json(self.res/(name+'.json'))
 def modern(self,**kwargs):return dict(request(),_mailbox_session=self.session,_mailbox_deadline=time.monotonic()+12,**kwargs)
 def test_valid_modern(self):
  self.enqueue('ok',self.modern());self.service();self.assertEqual(self.response('ok')['status'],0);self.assertEqual(len(self.calls),1)
 def test_expired(self):
  x=self.modern();x['_mailbox_deadline']=time.monotonic()-1
  self.enqueue('x',x);self.service();self.assertIn('expired',self.response('x')['error']);self.assertFalse(self.calls)
 def test_wrong_session(self):
  x=self.modern();x['_mailbox_session']='previous'
  self.enqueue('x',x);self.service();self.assertIn('different',self.response('x')['error']);self.assertFalse(self.calls)
 def test_partial_or_malformed_envelopes(self):
  for i,val in enumerate([None,True,'1234',float('nan'),float('inf'),time.monotonic()+3600]):
   x=self.modern();x['_mailbox_deadline']=val;self.enqueue(str(i),x);self.service();self.assertIn('invalid deadline',self.response(str(i))['error'])
  self.assertFalse(self.calls)
 def test_legacy_fresh(self):
  self.enqueue('ok',request());self.service();self.assertEqual(self.response('ok')['status'],0);self.assertEqual(len(self.calls),1)
 def test_legacy_previous_session(self):
  self.enqueue('x',request(),self.start-1);self.service();self.assertIn('stale',self.response('x')['error']);self.assertFalse(self.calls)
 def test_legacy_expired_same_session(self):
  self.start=time.time()-60;self.enqueue('x',request(),time.time()-31);self.service();self.assertIn('stale',self.response('x')['error']);self.assertFalse(self.calls)
 def test_freshness_checked_at_claim_not_queue_time(self):
  x=self.modern();x['_mailbox_deadline']=time.monotonic()+.001;self.enqueue('x',x);time.sleep(.02);self.service();self.assertFalse(self.calls)
 def state(self):
  mailbox_io.write_json(self.build/'adaptive_state.json',{'status':'active','session_id':self.session})
 def test_actual_cli_process(self):
  self.state()
  # Copy the CLI and its dependency into a temporary installation.
  # This checks paths resolved from the installed script.
  d=self.base/'tools';d.mkdir()
  for name in ['nlpctl.py','mailbox_io.py']:(d/name).write_bytes((ROOT/'tools'/name).read_bytes())
  p=subprocess.Popen([sys.executable,str(d/'nlpctl.py'),'--uid',UID,'on'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
  try:
   end=time.monotonic()+5
   while not list(self.req.glob('*.json')) and time.monotonic()<end:time.sleep(.01)
   self.assertTrue(list(self.req.glob('*.json')))
   body=mailbox_io.read_json(next(self.req.glob('*.json')));self.assertEqual(body['_mailbox_session'],self.session);self.assertGreater(body['_mailbox_deadline'],time.monotonic())
   self.service();stdout,stderr=p.communicate(timeout=5);self.assertEqual(p.returncode,0,stderr);self.assertEqual(json.loads(stdout)['status'],0);self.assertEqual(len(self.calls),1)
  finally:
   if p.poll() is None:p.kill();p.wait()
 def test_missing_current_session(self):
  mailbox_io.write_json(self.build/'adaptive_state.json',{'status':'active'})
  with patch.object(nlpctl,'ROOT',self.base),patch.object(sys,'argv',['nlpctl.py','--uid',UID,'on']):
   with self.assertRaisesRegex(RuntimeError,'session identity unavailable'):nlpctl.main()
  self.assertFalse(list(self.req.glob('*.json')))
 def test_reply_at_timeout(self):
  self.state();real=nlpctl.write_json
  queued=[]
  def write(p,b):real(p,b);queued.append(p)
  now=iter([10,10,23])
  def monotonic():
   t=next(now)
   if t==23:
    p=queued[0];p.rename(p.with_suffix('.work'));p.with_suffix('.work').unlink()
    real(self.res/p.name,{'status':0,'value':1})
   return t
  with patch.object(nlpctl,'ROOT',self.base),patch.object(sys,'argv',['nlpctl.py','--uid',UID,'on']),patch.object(nlpctl.time,'monotonic',side_effect=monotonic),patch.object(nlpctl,'write_json',write):
   output=io.StringIO()
   with contextlib.redirect_stdout(output):nlpctl.main()
  self.assertEqual(json.loads(output.getvalue())['status'],0)
  self.assertEqual(len(queued),1)
 def test_abandoned_client_file(self):
  self.state()
  d=self.base/'tools';d.mkdir()
  for name in ['nlpctl.py','mailbox_io.py']:(d/name).write_bytes((ROOT/'tools'/name).read_bytes())
  p=subprocess.Popen([sys.executable,str(d/'nlpctl.py'),'--uid',UID,'on'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
  try:
   end=time.monotonic()+5
   while not list(self.req.glob('*.json')) and time.monotonic()<end:time.sleep(.01)
   file=next(self.req.glob('*.json'))
   p.kill();p.communicate(timeout=5)
   self.assertTrue(file.exists())
   self.session='replacement-session'
   self.service()
   self.assertFalse(self.calls);self.assertIn('different',self.response(file.stem)['error'])
  finally:
   if p.poll() is None:p.kill();p.wait()
 def test_invalid_blink_interval(self):
  with patch.object(nlpctl,'ROOT',self.base),patch.object(sys,'argv',['nlpctl.py','--uid',UID,'blink','--interval-ms','19']):
   with self.assertRaisesRegex(ValueError,r'^Interval must be 20-10000 ms$'):nlpctl.main()
  self.assertFalse(list(self.req.glob('*.json')))
 def test_cli_timeout_cancel(self):
  self.state();clock=iter([10,10,23])
  with patch.object(nlpctl,'ROOT',self.base),patch.object(sys,'argv',['nlpctl.py','--uid',UID,'on']),patch.object(nlpctl.time,'monotonic',side_effect=lambda:next(clock)):
   with self.assertRaisesRegex(TimeoutError,'before claim; queued request cancelled'):nlpctl.main()
  self.assertFalse(list(self.req.glob('*.json')));self.assertFalse(self.calls)
 def test_cli_timeout_claimed(self):
  self.state();clock=iter([10,10,23]);real=nlpctl.write_json
  def write_claim(p,b):
   real(p,b);p.rename(p.with_suffix('.work'))
  with patch.object(nlpctl,'ROOT',self.base),patch.object(sys,'argv',['nlpctl.py','--uid',UID,'on']),patch.object(nlpctl.time,'monotonic',side_effect=lambda:next(clock)),patch.object(nlpctl,'write_json',write_claim):
   with self.assertRaisesRegex(TimeoutError,'outcome unknown'):nlpctl.main()
  self.assertTrue(list(self.req.glob('*.work')))
  self.service();self.service();self.assertFalse(self.calls)
if __name__=='__main__':unittest.main(verbosity=2)
