import sys,pathlib,unittest
from unittest.mock import patch
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
import maintenance as m
from updater import BEGIN,PAGE,FINISH,RUN,make_manifest,APP,REGIONS
A=b'a'*11;B=b'b'*11
IMAGE=bytes([0xff])*(REGIONS[APP][1]-REGIONS[APP][0]);KEY=b'K'*16
class FakeLink:
    def __init__(self):self.direct=[]
    def require(self,*a,**kw):self.direct.append((a,kw));return b'ack'
class FakeLease:
    instances=[]
    def __init__(self,link,nodes):
        self.held=list(nodes);self.calls=[];self.excluded=[];self.reacquired=[];self.renewed=0;self.released=False
        self.instances.append(self)
    def __enter__(self):return self
    def __exit__(self,*a):self.released=True
    def renew(self,force=False):self.renewed+=1
    def exclude_boot_target(self,u):self.excluded.append(u);self.held.remove(u)
    def reacquire_after_run(self,u):self.reacquired.append(u);self.held.append(u)
    def require(self,*a,**kw):self.calls.append((a,kw));return b'ack'
class ActualWrapperTests(unittest.TestCase):
    def cases(self,uid,run,found=None):
        link=FakeLink();found=found or {A.hex():'application',B.hex():'application'}
        apps=[u for u in (A,B) if found.get(u.hex())=='application']
        manifest=make_manifest(KEY,uid,APP,1,1,IMAGE)
        with patch.object(m,'auto_inventory',return_value=(A,apps,found)) as inv,patch.object(m,'snapshot_target',return_value={'saved':True}) as snap,patch.object(m,'restore_target') as restore,patch.object(m,'Maintenance',FakeLease),patch.object(m.time,'sleep'):
            result=m.run_coordinated_upload(link,uid,manifest,IMAGE,KEY,run,expected=(A,B),progress=lambda x:None)
            return result,link,FakeLease.instances[-1],snap,restore
    def test_remote_run(self):
        r,l,mgr,snap,restore=self.cases(B,True)
        self.assertEqual(len(l.direct),0);self.assertEqual(len(mgr.calls),210)
        self.assertEqual(mgr.calls[0][0][0],BEGIN);self.assertEqual(mgr.calls[-1][0][0],RUN)
        self.assertEqual(sum(call[0][0]==PAGE for call in mgr.calls),207)
        self.assertEqual(mgr.excluded,[B]);self.assertEqual(mgr.reacquired,[B]);self.assertTrue(mgr.released)
        restore.assert_called_once_with(l,B,{'saved':True});self.assertTrue(r['runtime_restored'])
    def test_local_run(self):
        r,l,mgr,snap,restore=self.cases(A,True)
        self.assertEqual(len(mgr.calls),0);self.assertEqual(sum(call[0][0]==PAGE for call in l.direct),207)
        self.assertEqual(mgr.excluded,[A]);self.assertEqual(mgr.reacquired,[A]);self.assertTrue(mgr.released)
        restore.assert_called_once_with(l,A,{'saved':True})
    def test_local_no_run(self):
        r,l,mgr,snap,restore=self.cases(A,False)
        self.assertEqual(l.direct[-1][0][0],FINISH);self.assertEqual(mgr.held,[])
        restore.assert_not_called();snap.assert_not_called();self.assertFalse(r['runtime_restored'])
    def test_remote_no_run(self):
        r,l,mgr,snap,restore=self.cases(B,False)
        self.assertEqual(mgr.calls[-1][0][0],FINISH);self.assertEqual(mgr.held,[A])
        restore.assert_not_called();snap.assert_not_called()

import unittest
from maintenance import Maintenance,TTL_MS
A=b'a'*11;B=b'b'*11
class Fake:
    def __init__(self):self.t=0;self.owners={};self.calls=[];self.fail_acquire=None;self.fail_release=None;self.require_attempts=0
    def clock(self):return self.t
    def sleep(self,s):self.t+=s
    def control(self,link,uid,action,token,ttl):
        self.calls.append((uid,action,token,ttl))
        if action==1:
            if uid==self.fail_acquire:raise TimeoutError()
            if uid in self.owners and self.owners[uid]!=token:raise RuntimeError('busy')
            self.owners[uid]=token
        elif action==2:
            if uid==self.fail_release:raise TimeoutError()
            if self.owners.get(uid)==token:self.owners.pop(uid)
        return {'active':uid in self.owners,'token':self.owners.get(uid,0),'remaining_ms':ttl}
    def require(self,*a,**kw):
        self.require_attempts+=1;self.t+=kw['timeout']
        if self.require_attempts<3:raise TimeoutError()
        return 'ok'
def manager(f):return Maintenance(f,[A,B,A],token=7,control_fn=f.control,clock=f.clock,sleep=f.sleep)
class LeaseTests(unittest.TestCase):
    def test_enter_renew_release(self):
        f=Fake()
        with manager(f) as m:
            self.assertEqual(f.owners,{A:7,B:7})
            self.assertEqual(len(f.calls),4)
            m.renew();self.assertEqual(len(f.calls),4)
            f.t+=6;m.renew();self.assertEqual(len(f.calls),6)
        self.assertEqual(f.owners,{})
    def test_partial_acquire_release(self):
        f=Fake();f.fail_acquire=B
        with self.assertRaises(TimeoutError):
            with manager(f):pass
        self.assertEqual(f.owners,{})
    def test_boot_exclusion_reacquire(self):
        f=Fake()
        with manager(f) as m:
            m.exclude_boot_target(B);f.owners.pop(B);f.t+=6;m.renew()
            self.assertEqual(f.owners,{A:7})
            m.reacquire_after_run(B);self.assertEqual(f.owners,{A:7,B:7})
        self.assertEqual(f.owners,{})
    def test_bound_and_retry(self):
        f=Fake()
        with manager(f) as m:
            self.assertEqual(m.require(3,A,timeout=3,retries=3),'ok')
            with self.assertRaises(ValueError):m.require(4,A,timeout=30)
        self.assertEqual(f.require_attempts,3)
    def test_release_failure_reported(self):
        f=Fake();f.fail_release=B
        with self.assertRaises(RuntimeError):
            with manager(f):pass
        self.assertEqual(f.owners,{B:7})

if __name__=='__main__':unittest.main()
