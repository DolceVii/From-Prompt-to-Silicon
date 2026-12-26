import pathlib,sys,unittest,struct
from unittest.mock import patch
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import nlp_shared_mem as m
class HostSharedMemTests(unittest.TestCase):
    def call(self):
        with patch.object(m.secrets,'randbits',return_value=99):return m.start_copy(None,None,b'A'*11,b'B'*11,3,0,1,7,9)
    @staticmethod
    def st(ticket,state=2,status=0,operation=None):return {'ticket':ticket,'state':state,'status':status,'operation_id':(99 if ticket in (2,0) else 42) if operation is None else operation}
    def test_normal(self):
        with patch.object(m,'job_status',return_value=self.st(1)),patch.object(m,'job_request',return_value=self.st(2,1)):
            self.assertFalse(self.call()['ack_reconciled'])
    def test_lost_accepted(self):
        with patch.object(m,'job_status',side_effect=[self.st(1),self.st(2)]),patch.object(m,'job_request',side_effect=TimeoutError()) as send:
            self.assertTrue(self.call()['ack_reconciled']);self.assertEqual(send.call_count,1)
    def test_lost_not_accepted(self):
        with patch.object(m,'job_status',side_effect=[self.st(1),self.st(1)]),patch.object(m,'job_request',side_effect=[TimeoutError(),self.st(2,1)]) as send:
            self.assertEqual(self.call()['start_attempts'],2);self.assertEqual(send.call_count,2)
    def test_ambiguous_never_replay(self):
        with patch.object(m,'job_status',side_effect=[self.st(1),self.st(8)]),patch.object(m,'job_request',side_effect=TimeoutError()) as send:
            with self.assertRaises(RuntimeError):self.call()
            self.assertEqual(send.call_count,1)
    def test_wrap(self):
        with patch.object(m,'job_status',side_effect=[self.st(65535),self.st(0)]),patch.object(m,'job_request',side_effect=TimeoutError()):
            self.assertTrue(self.call()['ack_reconciled'])
    def test_cas_reconcile(self):
        with patch.object(m,'request',return_value={'status':m.CONFLICT,'attempts':2,'version':10}),patch.object(m,'read',return_value={'status':0,'version':10,'data':b'abc'}):
            r=m.cas(None,None,b'A'*11,5,7,0,9,b'abc');self.assertEqual(r['status'],m.OUTCOME_UNKNOWN);self.assertFalse(r['operation_verified']);self.assertTrue(r['state_verified'])
    def test_cas_stale(self):
        with patch.object(m,'request',return_value={'status':m.CONFLICT,'attempts':1,'version':10}),patch.object(m,'read') as rd:
            self.assertEqual(m.cas(None,None,b'A'*11,5,7,0,9,b'abc')['status'],m.CONFLICT)
            rd.assert_not_called()
    def test_same_ticket_different_operation_never_replay(self):
        with patch.object(m,'job_status',side_effect=[self.st(1),self.st(2,operation=100)]),patch.object(m,'job_request',side_effect=TimeoutError()) as send:
            with self.assertRaises(RuntimeError):self.call()
            self.assertEqual(send.call_count,1)
class WireIdentityTests(unittest.TestCase):
    def setUp(self):
        self.owner=b'A'*11
        class Link:
            def __init__(self,rows):self.rows=list(rows)
            def listen(self,deadline):return iter(self.rows.pop(0))
        self.Link=Link
    def response(self,op=123,ticket=5,action=0x83,epoch=7,version=10,status=0,data=b'',replay=0):
        p=bytes([action,status])+struct.pack('<H',ticket)+self.owner+struct.pack('<II',epoch,version)+bytes([len(data)])+data+struct.pack('<I',op)+bytes([replay])
        return (0xf0,self.owner,p)
    def test_same_ticket_stale_operation_ignored(self):
        l=self.Link([[self.response(op=122),self.response(op=123,replay=1)]])
        with patch.object(m,'send') as send:
            r=m.request(None,l,self.owner,3,5,b'',operation=123)
            self.assertTrue(r['replayed']);self.assertEqual(r['operation_id'],123);self.assertEqual(send.call_count,1)
    def test_legacy_response_no_implicit_downgrade(self):
        p=self.response()[2][:-5];l=self.Link([[(0xf0,self.owner,p)]])
        with patch.object(m,'send') as send:
            with self.assertRaises(TimeoutError):m.request(None,l,self.owner,3,5,b'',operation=123,retries=1)
    def test_retry_uses_identical_operation(self):
        l=self.Link([[],[self.response(op=123,replay=1)]])
        with patch.object(m,'send') as send:
            r=m.request(None,l,self.owner,3,5,b'',operation=123)
            self.assertEqual(send.call_args_list[0],send.call_args_list[1]);self.assertEqual(r['attempts'],2)
    def test_job_status_query_nonce(self):
        p=struct.pack('<4BHIII',0,2,0,1,3,10,9,99)
        l=self.Link([[(0xf2,self.owner,p+struct.pack('<I',1)),(0xf2,self.owner,p+struct.pack('<I',2))]])
        with patch.object(m,'send'):
            r=m.job_request(None,l,self.owner,b'\0\1',query=2)
            self.assertEqual(r['query_id'],2)
    def test_cas_wrong_epoch_or_version_rejected(self):
        with patch.object(m,'request',return_value={'status':0,'epoch':8,'version':10}):
            with self.assertRaises(ValueError):m.cas(None,None,self.owner,5,7,0,9,b'abc')
        with patch.object(m,'request',return_value={'status':0,'epoch':7,'version':11}):
            with self.assertRaises(ValueError):m.cas(None,None,self.owner,5,7,0,9,b'abc')
    def test_read_wrong_epoch_rejected(self):
        with patch.object(m,'request',return_value={'status':0,'epoch':8,'data':b'abc'}):
            with self.assertRaises(ValueError):m.read(None,None,self.owner,5,7,0,0,3)
class WaitCopyTests(unittest.TestCase):
    def test_wait_matches_identity(self):
        accepted={'status':0,'ticket':3,'operation_id':9,'state':1}
        done={**accepted,'state':2}
        self.assertEqual(m.wait_job(accepted,lambda:done,initial_quiet=0),done)
    def test_wait_rejects_stale_identity(self):
        accepted={'status':0,'ticket':3,'operation_id':9,'state':1}
        with self.assertRaises(RuntimeError):m.wait_job(accepted,lambda:{**accepted,'operation_id':10,'state':2},initial_quiet=0)
if __name__=='__main__':unittest.main()
