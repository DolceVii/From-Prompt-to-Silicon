import copy
import unittest
from nlp_inventory import Inventory, I2C_MASK
from nlp_mcp_inventory import Scope,MCPServer,VERSION
from nlp_io import Op, Bus, Mode
from test_inventory import FakeIO, SUPPORTED
from test_mcp_inventory import request, init

class Hardware(FakeIO):
    def __init__(self, *, batch=False, **kw):
        super().__init__(version=0x0900 if batch else 0x0800,features=0x3FF if batch else 0x1FF,**kw)
        self.batch_supported=batch
        self.modes={}
        self.values={}
        self.fail_write=False
        self.fail_xfer=False
    def supports_batch(self):
        self.calls.append(("negotiate",));return self.batch_supported
    def batch(self,op):
        self.calls.append(("batch",op))
        assert op==8
        m=bytearray(10)
        for p,v in self.modes.items():m[p//2]|=v<<(4*(p&1))
        return SUPPORTED.to_bytes(4,"big")+self.named.to_bytes(4,"big")+bytes(m)
    def call(self,op,a=0,b=0,c=0):
        if op==Op.MAP and a==3:
            self.calls.append(("mode_query",b));return self.modes.get(b,0)
        return super().call(op,a,b,c)
    def mode(self,p,mode,initial):
        self.calls.append(("mode",p,mode,initial));self.raw|=1<<p;self.modes[p]=int(mode);self.values[p]=initial
        return int(mode)
    def read(self,p):
        self.calls.append(("read",p));return self.values.get(p,0)
    def write(self,p,v):
        self.calls.append(("write",p,v))
        if self.fail_write:raise TimeoutError("write reply missing")
        self.values[p]=v;return v
    def release_pin(self,p):
        self.calls.append(("release_pin",p));self.raw&=~(1<<p);self.modes.pop(p,None);return 0
    def adc(self,p):
        self.calls.append(("adc",p));self.raw|=1<<p;self.modes[p]=6;return 512
    def i2c(self,a,data,read):
        self.calls.append(("i2c",a,data,read))
        if self.fail_xfer:raise TimeoutError("transfer reply missing")
        return bytes([0xFF]*read)
    def sequence(self,steps):
        self.calls.append(("sequence",steps))
        return bytes(self.values.get(s[1],0) for s in steps if s[0]==Op.READ)

class Tests(unittest.TestCase):
    def make(self, fake=None, **kw):
        self.fake=fake or Hardware()
        self.open_calls=0
        self.inv=Inventory(None,io_factory=lambda l,n:self.fake)
        self.scope=Scope([7,9],allow_write=True,wiring_verified=True,**kw)
        self.server=MCPServer(self.scope,self.factory);init(self.server)
        self.id=1
        return self.scope
    def factory(self):
        self.open_calls+=1;return self.inv
    def tool(self,name,args):
        self.id+=1
        r=self.server.handle(request(self.id,"tools/call",{"name":name,"arguments":args}))
        if "error" in r:return {"isError":True,"rpcError":r["error"]}
        return r["result"]

    def test_operator_no_scope_no_runtime_tools(self):
        self.make()
        self.assertEqual([x["name"] for x in self.scope.tools()],["inventory"])
        self.assertTrue(self.tool("gpio_write",{"node":7,"pin":4,"value":1})["isError"])
        self.assertEqual(self.open_calls,0)

    def test_hardware_scope_requires_operator_flags_and_valid_pins(self):
        for kwargs in ({},{"allow_write":True},{"wiring_verified":True}):
            with self.assertRaises(PermissionError):Scope([7],gpio_out=[(7,4)],**kwargs)
        for kwargs in ({"gpio_out":[(7,8)]},{"gpio_out":[(9,4)]},{"adc":[(7,4)]},{"gpio_in":[(7,4)],"gpio_out":[(7,4)]},
                       {"gpio_in":[(7,18)],"i2c_addresses":[(7,0x27)]}):
            with self.assertRaises(ValueError):Scope([7],allow_write=True,wiring_verified=True,**kwargs)

    def test_model_outside_exact_pair_before_open(self):
        self.make(gpio_out=[(7,4),(9,5)])
        for a in ({"node":7,"pin":5,"value":1},{"node":7,"pin":4,"value":2},{"node":7,"pin":4,"value":1,"allow_write":True}):
            self.assertTrue(self.tool("gpio_write",a)["isError"])
        self.assertEqual(self.open_calls,0)

    def test_gpio_initial_claim_write_release(self):
        self.make(gpio_out=[(7,4)])
        r=self.tool("gpio_write",{"node":7,"pin":4,"value":1})
        self.assertFalse(r["isError"])
        self.assertTrue(r["structuredContent"]["electrical_level_not_verified"])
        self.assertIn(("mode",4,Mode.OUT,1),self.fake.calls)
        self.assertFalse(self.tool("gpio_write",{"node":7,"pin":4,"value":0})["isError"])
        self.assertIn(("write",4,0),self.fake.calls)
        self.assertFalse(self.tool("gpio_release",{"node":7,"pin":4})["isError"])
        self.assertNotIn((7,4),self.scope.ops.owned)

    def test_input_and_adc_raw(self):
        self.make(gpio_in=[(7,4)],adc=[(7,14)])
        self.assertEqual(self.tool("gpio_read",{"node":7,"pin":4})["structuredContent"]["sample"],0)
        self.assertIn(("mode",4,Mode.IN,0),self.fake.calls)
        self.assertEqual(self.tool("adc_sample",{"node":7,"pin":14})["structuredContent"]["adc_raw"],512)
        self.assertIn(("release_pin",14),self.fake.calls)

    def test_no_takeover_existing_gpio_or_release(self):
        fake=Hardware(raw=1<<4);fake.modes[4]=3
        self.make(fake,gpio_out=[(7,4)])
        self.assertTrue(self.tool("gpio_write",{"node":7,"pin":4,"value":1})["isError"])
        self.assertTrue(self.tool("gpio_release",{"node":7,"pin":4})["isError"])
        self.assertNotIn("mode",[x[0] for x in fake.calls])
        self.assertNotIn("release_pin",[x[0] for x in fake.calls])

    def test_uncertain_write_stops_retry_and_cleanup(self):
        self.make(gpio_out=[(7,4)])
        self.tool("gpio_write",{"node":7,"pin":4,"value":1})
        self.fake.fail_write=True
        self.assertTrue(self.tool("gpio_write",{"node":7,"pin":4,"value":0})["isError"])
        before=len(self.fake.calls)
        self.assertTrue(self.tool("gpio_write",{"node":7,"pin":4,"value":0})["isError"])
        self.scope.close(self.inv)
        self.assertEqual(len(self.fake.calls),before)

    def test_sequence_requires_own_claim_and_scope(self):
        self.make(gpio_out=[(7,4)])
        a={"node":7,"steps":[{"op":"write","pin":4,"value":0}]}
        self.assertTrue(self.tool("gpio_sequence",a)["isError"])
        self.assertEqual(self.open_calls,0)
        self.tool("gpio_write",{"node":7,"pin":4,"value":1})
        self.assertFalse(self.tool("gpio_sequence",a)["isError"])
        changed=copy.deepcopy(a);changed["steps"].append({"op":"write","pin":5,"value":1})
        self.assertTrue(self.tool("gpio_sequence",changed)["isError"])
        self.assertEqual(len([x for x in self.fake.calls if x[0]=="sequence"]),1)

    def test_sequence_pulse_negotiation(self):
        for batch in (False,True):
            self.make(Hardware(batch=batch),gpio_out=[(7,4)])
            self.tool("gpio_write",{"node":7,"pin":4,"value":1})
            r=self.tool("gpio_sequence",{"node":7,"steps":[{"op":"pulse","pin":4,"us":20}]})
            self.assertEqual(r["isError"],not batch)
            if batch:self.assertEqual(self.fake.calls[-1],("sequence",[(33,4,0,20)]))

    def test_i2c_transfer_scope_bounds_conflict_cleanup(self):
        self.make(i2c_addresses=[(7,0x27)])
        a={"node":7,"address":0x27,"tx":[8,12,8],"read":0}
        for bad in ({**a,"address":0x28},{**a,"tx":[1]*13},{**a,"tx":[256]}):
            self.assertTrue(self.tool("i2c_transfer",bad)["isError"])
        self.assertEqual(self.open_calls,0)
        self.assertFalse(self.tool("i2c_transfer",a)["isError"])
        self.assertIn(("i2c",0x27,b"\x08\x0c\x08",0),self.fake.calls)
        self.assertEqual(self.fake.raw,0)
        fake=Hardware(raw=1<<18);self.make(fake,i2c_addresses=[(7,0x27)])
        self.assertTrue(self.tool("i2c_transfer",a)["isError"])
        self.assertNotIn("configure",[x[0] for x in fake.calls])

    def test_uncertain_i2c_blocks_new_request(self):
        self.make(i2c_addresses=[(7,0x27)])
        self.fake.fail_xfer=True;a={"node":7,"address":0x27,"tx":[8],"read":0}
        self.assertTrue(self.tool("i2c_transfer",a)["isError"])
        self.assertIn(("release",Bus.I2C),self.fake.calls)
        count=len(self.fake.calls)
        self.assertTrue(self.tool("i2c_transfer",a)["isError"])
        self.assertEqual(len(self.fake.calls),count)

    def test_uncertain_discovery_blocks_runtime_and_metadata_remains(self):
        fake=Hardware(release_error=TimeoutError("no release ack"))
        self.make(fake,i2c_nodes=[7],gpio_out=[(7,4)])
        r=self.tool("i2c_address_scan",{"node":7})["structuredContent"]["nodes"][0]["probes"][0]
        self.assertEqual(r["cleanup"],"release_uncertain")
        prior=self.open_calls
        self.assertTrue(self.tool("gpio_write",{"node":7,"pin":4,"value":1})["isError"])
        self.assertEqual(self.open_calls,prior)
        self.assertFalse(self.tool("inventory",{"nodes":[7]})["isError"])

    def test_inventory_batch_atomic_and_legacy_fallback(self):
        for batch in (False,True):
            fake=Hardware(batch=batch)
            self.make(fake)
            r=self.tool("inventory",{"nodes":[7]})["structuredContent"]["nodes"][0]["resources"]
            self.assertEqual(r["snapshot_atomic"],batch)
            self.assertEqual(r["transport"],"batch_resource_snapshot" if batch else "legacy_map")
            if batch:self.assertIn(("batch",8),fake.calls)
            else:self.assertEqual(r["metadata_remote_calls"],6)

    def test_session_close_releases_only_confirmed_pins(self):
        self.make(gpio_out=[(7,4),(7,5)])
        self.tool("gpio_write",{"node":7,"pin":4,"value":1})
        self.tool("gpio_write",{"node":7,"pin":5,"value":1})
        self.fake.modes[5]=7
        errors=self.scope.close(self.inv)
        self.assertIn(("release_pin",4),self.fake.calls)
        self.assertNotIn(("release_pin",5),self.fake.calls)
        self.assertEqual(len(errors),1)

if __name__=="__main__":unittest.main()
