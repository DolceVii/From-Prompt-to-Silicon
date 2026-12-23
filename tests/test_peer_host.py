import unittest
from nlp_peer import decode_peer,decode_observation,read_observation,configure_policy,discover_peer_bridge,PeerHealthTracker,PEER_REQUEST,PEER_RESULT
from nlp_batch import frame
from nlp_io import Op
from nlp_mcp_inventory import Scope
from nlp_inventory import Inventory
from test_mcp_scope_ops import Hardware
from nlp_agent import Agent

class FakePeer:
    node=1
    def __init__(self):self.features=0x3ff7f;self.calls=[];self.word=0x221
    def version(self):return 0x900
    def call(self,op,a,b=0,c=0):
        self.calls.append((op,a,b,c));return self.features if a==6 else self.word

def wire(kind,source=1,target=2,seq=7,ticket=100,op=0,pin=2,field=0):
    return frame(kind,source,target,seq,ticket.to_bytes(4,"big")+bytes((op,pin))+field.to_bytes(2,"big"))

class Tests(unittest.TestCase):
    def test_exact_vectors(self):
        for kind,op,field in [(77,0,0),(78,0,12),(77,1,12),(78,1,0),(78,1,1),(78,1,256)]:
            v=decode_peer(wire(kind,op=op,field=field));self.assertEqual((v["kind"],v["op"],v["field"]),(kind,op,field))
    def test_reject_malformed_wire(self):
        for kwargs in ({"source":4},{"target":1},{"ticket":0},{"pin":8},{"op":3},{"field":1},{"op":1,"field":0}):
            with self.assertRaises(ValueError):decode_peer(wire(77,**kwargs))
        for op,field in [(0,0),(1,2),(1,257),(1,512),(1,65535)]:
            with self.assertRaises(ValueError):decode_peer(wire(78,op=op,field=field))
        damaged=bytearray(wire(77));damaged[13]^=1
        with self.assertRaises(ValueError):decode_peer(bytes(damaged))
    def test_map_strict_and_old_no_send(self):
        io=FakePeer();r=read_observation(io,1,2);self.assertEqual(r["sample"],1)
        self.assertEqual(io.calls,[(Op.MAP,6,0,0),(Op.MAP,7,2,0)])
        for word in (0x201,0x211,0x232,0x280,0x8_20,0xffff):
            with self.assertRaises(ValueError):decode_observation(word,1,2)
        for mask in (0xffff,-1,False):
            io=FakePeer();io.features=mask
            with self.assertRaises(ValueError):read_observation(io,1,2)
            self.assertEqual(io.calls,[(Op.MAP,6,0,0)])
    def test_mcp_scope_before_connection(self):
        scope=Scope([1,2,3],peer_pairs=[(1,2)]);self.assertIn("peer_observation",[x["name"] for x in scope.tools()])
        def no_open():raise AssertionError("Unauthorized connection")
        for a in ({"node":1,"peer":3},{"node":2,"peer":1},{"node":True,"peer":2},{"node":1,"peer":2,"write":1}):
            with self.assertRaises((ValueError,PermissionError)):scope.call(no_open,"peer_observation",a)
        io=FakePeer();inv=Inventory(None,io_factory=lambda l,n:io)
        self.assertEqual(scope.call(lambda:inv,"peer_observation",{"node":1,"peer":2})["state"],"sampled")
        self.assertNotIn("peer_observation",[t["name"] for t in Scope([1,2]).tools()])

    def test_inventory_partial_feature_truth(self):
        hw=Hardware(batch=True);hw.features=0x3ff7f
        inv=Inventory(None,io_factory=lambda l,n:hw)
        r=inv.observe([2])["nodes"][0]
        self.assertEqual(r["status"],"observed")
        self.assertFalse(r["resources"]["software_uart_available"])
        self.assertTrue(r["resources"]["peer_semantic_readonly"])
        self.assertNotIn("uart",r["resources"]["known_base_features"])
        hw.features=0x1ff7f
        r=inv.observe([2],fresh=True)["nodes"][0]
        self.assertNotEqual(r["status"],"observed")

    def test_explicit_policy_only_no_implicit_claim(self):
        class PolicyIO(FakePeer):
            bridge=1
            def call(self,op,a,b=0,c=0):
                self.calls.append((op,a,b,c))
                return self.features if op==Op.MAP else c
        io=PolicyIO()
        with self.assertRaises(PermissionError):configure_policy(io,1,1,True)
        with self.assertRaises(PermissionError):configure_policy(io,1,1,True,operator_authorized=True)
        with self.assertRaises(PermissionError):configure_policy(io,1,2,True,operator_authorized=True,verified_safe_input=True)
        self.assertEqual(io.calls,[])
        self.assertTrue(configure_policy(io,1,1,True,operator_authorized=True,verified_safe_input=True))
        self.assertFalse(configure_policy(io,1,1,False,operator_authorized=True))
        self.assertEqual(io.calls,[(Op.MAP,6,0,0),(Op.PEER_POLICY,0,0,1),(Op.MAP,6,0,0),(Op.PEER_POLICY,0,0,0)])

    def test_discovered_usb_any_id_and_policy_route(self):
        class Discover(Agent):
            def __init__(self,local):super().__init__();self.local=local
            def lines(self,command,seconds):
                return [(("NLP-BUS v0.9 " if i==self.local else "")+f"NODE {i} UID {i:016x}") for i in (1,2,3)]
        for gateway in (1,2,3):
            self.assertEqual(discover_peer_bridge(Discover(gateway),[1,2,3]),gateway)
            for dst in (1,2,3):
                io=FakePeer();io.node=dst;io.bridge=gateway
                peer=dst%3+1
                self.assertEqual(read_observation(io,dst,peer)["state"],"sampled")
                self.assertEqual(io.calls[-1],(Op.MAP,7,peer,0))
        class Conflicting(Discover):
            def lines(self,c,s):return ["NLP-BUS v0.9 NODE 1 UID 0000000000000001","NLP-BUS v0.9 NODE 2 UID 0000000000000002"]
        with self.assertRaises(RuntimeError):discover_peer_bridge(Conflicting(1),[1,2])

    def test_conservative_health_staleness_and_recovery(self):
        t=[0.0];tracker=PeerHealthTracker(now=lambda:t[0])
        def obs(state):return tracker.observe({"node":1,"peer":2,"state":state})
        self.assertEqual(obs("sampled")["health"],"unknown")  # old static sample not freshness proof
        obs("pending");t[0]=0.1;self.assertEqual(obs("sampled")["health"],"online")
        t[0]=6.0;self.assertEqual(obs("sampled")["health"],"stale")
        self.assertEqual(obs("timeout")["health"],"stale")
        self.assertEqual(obs("pending")["health"],"stale")
        t[0]=6.5;self.assertEqual(obs("capable")["health"],"online")
        self.assertEqual(obs("disarmed")["health"],"unknown")
        self.assertFalse(obs("never")["automatic_hardware_action"])
