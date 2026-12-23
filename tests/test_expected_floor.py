import unittest,tempfile, pathlib,struct,hashlib,copy,json,contextlib,io,os,subprocess,re
from unittest.mock import patch
from relay import build_stage as build,host_relay as host
from relay.relay_floor import resolve_floor
# Public synthetic data only. No private identity, credential, or stage.
ROLES=(101,102,103);UIDS=(b'FIXTURE1',b'FIXTURE2',b'FIXTURE3');MCUS=('atmega328pb','atmega328p','atmega328pb');COUNTER=101;FLOOR=97;KEY=bytes(range(16));PRIMARY=bytes((17*i+1)&255 for i in range(28546));BACKUP=bytes((13*i+1)&255 for i in range(3954));SPLIT=build.choose_split(224,31,MCUS[1],MCUS[2])
class Test(unittest.TestCase):
 def generated(self,out,floor=None,roles=ROLES,mcus=MCUS):
  return build.generate(out,roles,UIDS,PRIMARY,BACKUP,COUNTER,KEY,SPLIT,mcus,expected_floor=floor)
 def test_defaults_gap_and_digest(self):
  with tempfile.TemporaryDirectory() as d:
   root=pathlib.Path(d);a=root/'a';b=root/'b';c=root/'c';a.mkdir();b.mkdir();c.mkdir();ma=self.generated(a);mb=self.generated(b,FLOOR);mc=self.generated(c,COUNTER-1)
   self.assertEqual(ma['expected_floor'],COUNTER-1);self.assertEqual(mb['expected_floor'],FLOOR);self.assertEqual(ma['plan'],mc['plan']);self.assertNotEqual(ma['plan'],mb['plan']);self.assertEqual(mb['fallback_counter'],COUNTER+1)
   pc,pm,pr=build.signed_records(PRIMARY,COUNTER,UIDS[0],KEY);fc,fm,fr=build.signed_records(BACKUP,COUNTER+1,UIDS[0],KEY);prefix=struct.pack('>HHH',*ROLES)+b''.join(UIDS)+struct.pack('>HIHHIH',len(PRIMARY),pc,COUNTER,len(BACKUP),fc,COUNTER+1);digest=hashlib.sha256(prefix+struct.pack('>H',FLOOR)+pm+fm+b''.join(pr+fr)).digest()[:8]
   self.assertEqual(mb['plan'],digest.hex());self.assertNotEqual(host.auth_message(ma,5),host.auth_message(mb,5));self.assertEqual(len(host.auth_message(mb,5)),62)
   self.assertIn(f'#define EXPECTED_FLOOR {FLOOR}',(b/'generic_stage.h').read_text());self.assertIn('done(EXPECTED_FLOOR)',(b/'generic_relay.c').read_text());self.assertEqual(host.validate_stage_floor(b,mb,FLOOR),FLOOR)
   with self.assertRaises(RuntimeError):host.validate_stage_floor(b,mb,COUNTER-1)
   bad=copy.deepcopy(mb);bad['expected_floor']=FLOOR-1
   with self.assertRaises(RuntimeError):host.validate_stage_floor(b,bad)
   mismatch=copy.deepcopy(mb);mismatch['plan']=ma['plan']
   with self.assertRaises(RuntimeError):host.validate_stage_floor(b,mismatch)
   del bad['expected_floor']
   with self.assertRaises(RuntimeError):host.validate_stage_floor(b,bad)
 def test_floor_bounds(self):
  for x in (-1,COUNTER,COUNTER+1,65535,True,'97'):
   with self.assertRaises(ValueError):resolve_floor(COUNTER,x)
  self.assertEqual(resolve_floor(1,0),0);self.assertEqual(resolve_floor(65533,0),0);self.assertEqual(resolve_floor(COUNTER),COUNTER-1)
 def test_legacy_meta_dry_run(self):
  with tempfile.TemporaryDirectory() as d:
   a=pathlib.Path(d);m=self.generated(a);del m['expected_floor'];p=a/'generic_stage.h';p.write_text(re.sub(r'^#define EXPECTED_FLOOR .*\n','',p.read_text(),flags=re.M))
   (a/'metadata.json').write_text(json.dumps(m));host.validate_meta(m);self.assertEqual(host.validate_stage_floor(a,m),COUNTER-1)
   with patch.object(host,'RelayHost',side_effect=AssertionError('no serial')):
    with contextlib.redirect_stdout(io.StringIO()) as out:host.main(['--stage',str(a)])
    self.assertIn(str(COUNTER-1),out.getvalue())
 def test_new_meta_dry_run(self):
  with tempfile.TemporaryDirectory() as d:
   a=pathlib.Path(d);m=self.generated(a,FLOOR);(a/'metadata.json').write_text(json.dumps(m));host.validate_meta(m)
   with patch.object(host,'RelayHost',side_effect=AssertionError('no serial')):
    with contextlib.redirect_stdout(io.StringIO()) as out:host.main(['--stage',str(a),'--expected-floor',str(FLOOR)])
    self.assertIn(str(FLOOR),out.getvalue());self.assertIn(str(COUNTER),out.getvalue())
    with self.assertRaises(RuntimeError):host.main(['--stage',str(a),'--expected-floor',str(FLOOR-1)])
 def test_plan_only_no_key(self):
  with tempfile.TemporaryDirectory() as d:
   a=pathlib.Path(d)/'not-created';args=[]
   for role,n,u,m in zip(('target','writer','storage'),ROLES,UIDS,MCUS):args+=['--'+role+'-id',str(n),'--'+role+'-uid',u.hex(),'--'+role+'-mcu',m]
   args+=['--primary','fixture-input.hex','--counter',str(COUNTER),'--output',str(a),'--plan-only','--key-file','unused-nonexistent-fixture.key']
   with patch.object(build,'to_image',return_value=PRIMARY),patch.object(build,'build_fallback',return_value=BACKUP),patch.object(build,'generate',side_effect=AssertionError('plan must not sign')):
    with self.assertRaises(ValueError):build.main(args+['--expected-floor',str(COUNTER)])
    self.assertFalse(a.exists());
    with contextlib.redirect_stdout(io.StringIO()) as out:build.main(args+['--expected-floor',str(FLOOR)])
    self.assertIn(str(FLOOR),out.getvalue())
if __name__=='__main__':unittest.main(verbosity=2)
