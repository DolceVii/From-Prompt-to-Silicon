import threading
import time
import unittest
from nlp_inventory import Inventory
from nlp_mcp_inventory import Scope
from nlp_intent_scheduler import Policy,IntentScheduler,ScheduledMCPScope,QueueFull
from nlp_batch import BatchUncertain
from test_inventory import FakeIO
from test_mcp_scope_ops import Hardware
from test_mcp_inventory import init,request

class GateInventory(Inventory):
    def __init__(self,fakes):
        super().__init__(None,io_factory=lambda l,n:fakes[n]);self.order=[];self.entered=threading.Event();self.gate=threading.Event();self.thread_ids=set();self.active=0;self.peak=0
    def observe(self,nodes,**kwargs):
        self.active+=1;self.peak=max(self.peak,self.active);self.thread_ids.add(threading.get_ident());self.order.append(nodes[0]);self.entered.set()
        try:
            if len(self.order)==1 and not self.gate.wait(3):raise RuntimeError('test gate failed')
            return super().observe(nodes,**kwargs)
        finally:self.active-=1

class SchedulerTests(unittest.TestCase):
    def make(self,policies,inv=None,**kw):
        self.inv=inv or Inventory(None,io_factory=lambda l,n:FakeIO())
        self.opens=0
        def factory():self.opens+=1;return self.inv
        sched=IntentScheduler(policies,factory,**kw);self.addCleanup(lambda:sched.close(4))
        return sched
    @staticmethod
    def policy(nodes,**kw):return Policy(Scope(nodes,**kw))
    def test_round_robin_and_serial_worker(self):
        inv=GateInventory({1:FakeIO(),2:FakeIO()});s=self.make({'a':self.policy([1]),'b':self.policy([2])},inv)
        a,b=s.bind('a'),s.bind('b');a.submit('a1','inventory',{'nodes':[1],'fresh':True});self.assertTrue(inv.entered.wait(1))
        for rid in ('a2','a3'):a.submit(rid,'inventory',{'nodes':[1],'fresh':True})
        for rid in ('b1','b2'):b.submit(rid,'inventory',{'nodes':[2],'fresh':True})
        inv.gate.set();self.assertEqual(a.status('a3',2)['status'],'completed');self.assertEqual(b.status('b2',2)['status'],'completed')
        self.assertEqual(inv.order,[1,2,1,2,1]);self.assertEqual(inv.peak,1);self.assertEqual(len(inv.thread_ids),1);self.assertEqual(self.opens,1)
    def test_concurrent_submissions_ids_isolated(self):
        s=self.make({'a':self.policy([1]),'b':self.policy([2])},max_queue=32,per_agent=16);a,b=s.bind('a'),s.bind('b')
        barrier=threading.Barrier(3);errors=[]
        def submit(endpoint,node):
            try:
                barrier.wait()
                for i in range(10):endpoint.submit(f'job{i}','inventory',{'nodes':[node],'fresh':True})
            except Exception as exc:errors.append(exc)
        t1=threading.Thread(target=submit,args=(a,1));t2=threading.Thread(target=submit,args=(b,2));t1.start();t2.start();barrier.wait();t1.join();t2.join();self.assertEqual(errors,[])
        for i in range(10):
            self.assertEqual(a.status(f'job{i}',2)['result']['nodes'][0]['node'],1);self.assertEqual(b.status(f'job{i}',2)['result']['nodes'][0]['node'],2)
        with self.assertRaises(ValueError):a.submit('job0','inventory',{'nodes':[1]})
    def test_queue_saturation_deadline_cancel(self):
        inv=GateInventory({1:FakeIO(),2:FakeIO()});s=self.make({'a':self.policy([1]),'b':self.policy([2])},inv,max_queue=2,per_agent=2)
        a,b=s.bind('a'),s.bind('b');a.submit('run','inventory',{'nodes':[1]},.05);self.assertTrue(inv.entered.wait(1))
        a.submit('expire','inventory',{'nodes':[1]},.05);b.submit('cancel','inventory',{'nodes':[2]})
        with self.assertRaises(QueueFull):b.submit('saturated','inventory',{'nodes':[2]})
        self.assertEqual(b.cancel('cancel')['status'],'cancelled_before_start');self.assertFalse(a.cancel('run')['cancel_effective'])
        time.sleep(.08);self.assertEqual(a.status('run')['status'],'running');inv.gate.set()
        self.assertEqual(a.status('run',1)['status'],'completed_after_deadline');self.assertEqual(a.status('expire',1)['status'],'expired_before_start')
        self.assertEqual(inv.order,[1]);self.assertFalse(a.status('expire')['execution_started'])
        b.submit('saturated','inventory',{'nodes':[2]});self.assertEqual(b.status('saturated',1)['status'],'completed')
    def test_scope_and_overlap_rejected_without_open(self):
        p=self.policy([1],gpio_out=[(1,4)],allow_write=True,wiring_verified=True)
        with self.assertRaises(PermissionError):IntentScheduler({'a':p,'b':self.policy([1],gpio_in=[(1,4)],allow_write=True,wiring_verified=True)},lambda:None)
        p=self.policy([1],gpio_out=[(1,4)],allow_write=True,wiring_verified=True)
        s=self.make({'a':p,'b':self.policy([2])});a,b=s.bind('a'),s.bind('b')
        with self.assertRaises(PermissionError):a.submit('wrong','inventory',{'nodes':[2]})
        with self.assertRaises(PermissionError):b.submit('wrong','gpio_write',{'node':1,'pin':4,'value':1})
        a.submit('badpin','gpio_write',{'node':1,'pin':5,'value':1});self.assertEqual(a.status('badpin',1)['status'],'refused_or_failed');self.assertEqual(self.opens,0)
        with self.assertRaises(PermissionError):b.subscribe('no','resources',2,2)
    def test_uncertain_cross_agent_no_retry_or_blind_cleanup(self):
        h=Hardware(batch=False);inv=Inventory(None,io_factory=lambda l,n:h)
        s=self.make({'a':self.policy([1],gpio_out=[(1,4)],allow_write=True,wiring_verified=True),'b':self.policy([1],gpio_out=[(1,5)],allow_write=True,wiring_verified=True)},inv)
        a,b=s.bind('a'),s.bind('b');a.submit('on','gpio_write',{'node':1,'pin':4,'value':1});self.assertEqual(a.status('on',1)['status'],'completed')
        b.submit('on','gpio_write',{'node':1,'pin':5,'value':1});self.assertEqual(b.status('on',1)['status'],'completed');h.fail_write=True
        a.submit('maybe','gpio_write',{'node':1,'pin':4,'value':0});r=a.status('maybe',1);self.assertEqual(r['status'],'uncertain');self.assertFalse(r['automatic_retry_allowed'])
        before=len(h.calls);b.submit('blocked','gpio_write',{'node':1,'pin':5,'value':0});self.assertEqual(b.status('blocked',1)['status'],'uncertain');self.assertEqual(len(h.calls),before)
        self.assertTrue(s.close(1)['closed']);self.assertEqual(len(h.calls),before);self.assertTrue(s.cleanup_errors)
    def test_clean_close_releases_owned_and_never_uses_serial_concurrently(self):
        h=Hardware();inv=Inventory(None,io_factory=lambda l,n:h);s=self.make({'a':self.policy([1],gpio_out=[(1,4)],allow_write=True,wiring_verified=True)},inv);a=s.bind('a')
        a.submit('set','gpio_write',{'node':1,'pin':4,'value':1});self.assertEqual(a.status('set',1)['status'],'completed');self.assertTrue(s.close(1)['closed']);self.assertIn(('release_pin',4),h.calls)
    def test_close_inflight_cannot_reuse_connection(self):
        inv=GateInventory({1:FakeIO()});s=self.make({'a':self.policy([1])},inv);a=s.bind('a');a.submit('x','inventory',{'nodes':[1]});self.assertTrue(inv.entered.wait(1));a.submit('y','inventory',{'nodes':[1]})
        self.assertFalse(s.close(0)['closed']);self.assertEqual(a.status('y')['status'],'cancelled_before_start');inv.gate.set();self.assertTrue(s.close(1)['closed']);self.assertEqual(a.status('x')['status'],'completed')
    def test_mcp_bound_endpoint_async_status_no_identity_argument(self):
        s=self.make({'a':self.policy([1]),'b':self.policy([2])});server=ScheduledMCPScope(s.bind('a')).server();init(server)
        def call(i,name,args):return server.handle(request(i,'tools/call',{'name':name,'arguments':args}))['result']
        accepted=call(2,'intent_submit',{'request_id':'q','tool':'inventory','arguments':{'nodes':[1]}})['structuredContent'];self.assertIn(accepted['status'],('queued','running'))
        done=call(3,'intent_status',{'request_id':'q','wait_s':1})['structuredContent'];self.assertEqual(done['status'],'completed')
        self.assertTrue(call(4,'intent_submit',{'request_id':'forged','tool':'inventory','arguments':{'nodes':[2]}})['isError'])
        self.assertTrue(call(5,'intent_submit',{'request_id':'forged','tool':'inventory','arguments':{'nodes':[1]},'agent':'b'})['isError'])
    def test_running_hardware_write_cannot_cancel_late_ack(self):
        class GateHardware(Hardware):
            def __init__(self):super().__init__();self.entered=threading.Event();self.gate=threading.Event()
            def write(self,p,v):
                self.entered.set()
                if not self.gate.wait(3):raise TimeoutError("mock gate timeout")
                return super().write(p,v)
        h=GateHardware();inv=Inventory(None,io_factory=lambda l,n:h)
        s=self.make({'a':self.policy([1],gpio_out=[(1,4)],allow_write=True,wiring_verified=True)},inv);a=s.bind('a')
        a.submit('initial','gpio_write',{'node':1,'pin':4,'value':1});self.assertEqual(a.status('initial',1)['status'],'completed')
        a.submit('change','gpio_write',{'node':1,'pin':4,'value':0},.05);self.assertTrue(h.entered.wait(1));self.assertFalse(a.cancel('change')['cancel_effective'])
        a.submit('queued','gpio_write',{'node':1,'pin':4,'value':1});self.assertEqual(a.cancel('queued')['status'],'cancelled_before_start')
        time.sleep(.08);h.gate.set();r=a.status('change',1);self.assertEqual(r['status'],'completed_after_deadline');self.assertEqual(r['result']['commanded_level'],0)
        self.assertEqual([x for x in h.calls if x[0]=='write'],[('write',4,0)])
        with self.assertRaises(ValueError):a.submit('change','gpio_write',{'node':1,'pin':4,'value':0})
    def test_batch_uncertain_cannot_create_new_execution(self):
        class Lost(Hardware):
            def write(self,p,v):self.calls.append(('write',p,v));raise BatchUncertain('same-ticket outcome unavailable')
        h=Lost();inv=Inventory(None,io_factory=lambda l,n:h)
        s=self.make({'a':self.policy([1],gpio_out=[(1,4)],allow_write=True,wiring_verified=True)},inv);a=s.bind('a')
        a.submit('initial','gpio_write',{'node':1,'pin':4,'value':1});self.assertEqual(a.status('initial',1)['status'],'completed')
        a.submit('lost','gpio_write',{'node':1,'pin':4,'value':0});self.assertEqual(a.status('lost',1)['status'],'uncertain')
        a.submit('new-id','gpio_write',{'node':1,'pin':4,'value':0});self.assertEqual(a.status('new-id',1)['status'],'uncertain');self.assertEqual([x for x in h.calls if x[0]=='write'],[('write',4,0)])
    def test_mcp_hides_unapproved_polling(self):
        s=self.make({'a':self.policy([1]),'b':Policy(Scope([2]),poll_resources={2})})
        self.assertNotIn('observe_subscribe',[t['name'] for t in ScheduledMCPScope(s.bind('a')).tools()])
        spec=next(t['inputSchema'] for t in ScheduledMCPScope(s.bind('b')).tools() if t['name']=='observe_subscribe')
        self.assertEqual(spec['properties']['kind']['enum'],['resources']);self.assertEqual(spec['properties']['node']['enum'],[2])
    def _poll_now(self,s,agent,sid):
        with s.cv:s.subs[agent][sid].next_due=time.monotonic();s.cv.notify_all()
    def _events(self,session,n):
        deadline=time.monotonic()+2
        while time.monotonic()<deadline:
            events=session.events()['events']
            if len(events)>=n:return events
            time.sleep(.005)
        self.fail(f'Expected {n} events, got {events}')
    def test_resource_events_no_cache_and_no_fake_removal(self):
        h=FakeIO();inv=Inventory(None,io_factory=lambda l,n:h);p=Policy(Scope([1]),poll_resources={1});s=self.make({'a':p},inv);a=s.bind('a')
        a.subscribe('watch','resources',1,2);e=self._events(a,1)[0];self.assertEqual(e['kind'],'baseline');self.assertTrue(e['not_mcu_unsolicited'])
        h.raw=1<<4;self._poll_now(s,'a','watch');self.assertEqual(self._events(a,2)[1]['kind'],'changed')
        h.unavailable=True;self._poll_now(s,'a','watch');e=self._events(a,3)[2];self.assertTrue(e['absence_not_established']);self.assertEqual(e['kind'],'unavailable')
        h.unavailable=False;self._poll_now(s,'a','watch');e=self._events(a,4)[3];self.assertEqual(e['kind'],'recovered');self.assertTrue(e['observation_gap']);a.unsubscribe('watch')
    def test_scoped_i2c_empty_ack_then_address_then_failure_pauses(self):
        h=FakeIO(addrs=[]);inv=Inventory(None,io_factory=lambda l,n:h);p=Policy(Scope([1],i2c_nodes=[1],allow_write=True,wiring_verified=True),poll_i2c={1});s=self.make({'a':p},inv);a=s.bind('a')
        with self.assertRaises(ValueError):a.subscribe('fast','i2c_addresses',1,2)
        a.subscribe('i2c','i2c_addresses',1,10);e=self._events(a,1)[0];self.assertEqual(e['observation']['ack_addresses'],[]);self.assertEqual(e['observation']['identity'],'not_established')
        h.addrs=[0x27];self._poll_now(s,'a','i2c');e=self._events(a,2)[1];self.assertEqual(e['after']['ack_addresses'],[0x27]);self.assertEqual(e['after']['identity'],'not_established');self.assertEqual(h.active_mask,0)
        h.scan_error=TimeoutError('no reply');self._poll_now(s,'a','i2c');e=self._events(a,4);self.assertEqual(e[-1]['kind'],'poll_paused');self.assertEqual(e[-2]['kind'],'unavailable')
        before=len(h.calls);a.unsubscribe('i2c')
        with self.assertRaises(PermissionError):a.subscribe('bypass','i2c_addresses',1,10)
        self.assertEqual(len(h.calls),before)
    def test_event_cursor_overflow(self):
        h=FakeIO();p=Policy(Scope([1]),poll_resources={1});s=self.make({'a':p},Inventory(None,io_factory=lambda l,n:h),event_limit=2);a=s.bind('a');a.subscribe('x','resources',1,2);self._events(a,1)
        h.raw=1<<4;self._poll_now(s,'a','x');self._events(a,2)
        h.raw=1<<5;self._poll_now(s,'a','x');deadline=time.monotonic()+2
        while a.events()['latest_event_id']<3 and time.monotonic()<deadline:time.sleep(.005)
        e=a.events();self.assertTrue(e['cursor_gap']);self.assertEqual([x['event_id'] for x in e['events']],[2,3]);self.assertEqual(e['next_after'],3)

if __name__=='__main__':unittest.main()
