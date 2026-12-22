import io
import json
import subprocess
import sys
import unittest
from nlp_inventory import Inventory
from nlp_mcp_inventory import MCPServer, Scope, VERSION, run_stdin
from test_inventory import FakeIO

def request(i,method,params=None):
    msg={"jsonrpc":"2.0","id":i,"method":method}
    if params is not None:msg["params"]=params
    return msg

def init(server):
    ans=server.handle(request(1,"initialize",{"protocolVersion":VERSION,"capabilities":{},"clientInfo":{"name":"offline-test","version":"1"}}))
    assert ans["result"]["protocolVersion"]==VERSION
    assert server.handle({"jsonrpc":"2.0","method":"notifications/initialized"}) is None

class Tests(unittest.TestCase):
    def make(self, scope=None):
        self.open_calls=0
        self.fake=FakeIO(addrs=[0x27])
        self.inv=Inventory(None,io_factory=lambda l,n:self.fake)
        self.server=MCPServer(scope or Scope([7]),self.factory)
        return self.server

    def factory(self):
        self.open_calls+=1
        return self.inv

    def test_initialization_and_tools_list_never_open_serial(self):
        s=self.make(); init(s)
        ans=s.handle(request(2,"tools/list"))
        self.assertEqual(ans["result"]["tools"][0]["name"],"inventory")
        self.assertTrue(ans["result"]["tools"][0]["annotations"]["readOnlyHint"])
        self.assertEqual(self.open_calls,0)

    def test_preinit_rejected(self):
        s=self.make()
        self.assertIn("error",s.handle(request(1,"tools/list")))
        self.assertEqual(self.open_calls,0)

    def test_operator_scope_startup_requires_both_flags(self):
        for kwargs in ({},{"allow_write":True},{"wiring_verified":True}):
            with self.assertRaises(PermissionError):
                Scope([7],i2c_nodes=[7],**kwargs)

    def test_model_cannot_activate_scan_or_scope(self):
        s=self.make();init(s)
        ans=s.handle(request(2,"tools/call",{"name":"inventory","arguments":{"nodes":[5]}}))
        self.assertTrue(ans["result"]["isError"])
        ans=s.handle(request(3,"tools/call",{"name":"inventory","arguments":{"nodes":[7],"i2c_nodes":[7],"allow_write":True}}))
        self.assertTrue(ans["result"]["isError"])
        ans=s.handle(request(4,"tools/call",{"name":"i2c_address_scan","arguments":{"node":7}}))
        self.assertIn("error",ans)
        self.assertEqual(self.open_calls,0)

    def test_scoped_real_inventory_tool_mocked(self):
        s=self.make();init(s)
        ans=s.handle(request(2,"tools/call",{"name":"inventory","arguments":{"nodes":[7]}}))["result"]
        self.assertFalse(ans["isError"])
        self.assertEqual(ans["structuredContent"]["nodes"][0]["resources"]["metadata_remote_calls"],6)
        self.assertEqual(json.loads(ans["content"][0]["text"]),ans["structuredContent"])
        self.assertEqual(self.open_calls,1)
        self.assertEqual(len(self.fake.calls),6)
        action=ans["structuredContent"]["nodes"][0]["next_actions"][0]
        self.assertFalse(action["scope_authorized"])
        self.assertNotIn("tool_call",action)

    def test_scoped_scan_ack_and_duplicate_request_not_executed(self):
        s=self.make(Scope([7],i2c_nodes=[7],allow_write=True,wiring_verified=True));init(s)
        message=request(2,"tools/call",{"name":"i2c_address_scan","arguments":{"node":7}})
        ans=s.handle(message)["result"]
        self.assertFalse(ans["isError"])
        self.assertEqual(ans["structuredContent"]["nodes"][0]["probes"][0]["devices"][0]["identity"]["status"],"unverified")
        self.assertIn("error",s.handle(message))
        self.assertEqual(self.open_calls,1)
        action=ans["structuredContent"]["nodes"][0]["next_actions"][0]
        self.assertEqual(action["tool_call"],{"name":"i2c_address_scan","arguments":{"node":7}})

    def test_scoped_1wire_pair_validation(self):
        s=self.make(Scope([7,9],onewire=[(7,4),(9,5)],allow_write=True,wiring_verified=True));init(s)
        ans=s.handle(request(2,"tools/call",{"name":"onewire_rom_scan","arguments":{"node":7,"pin":5}}))
        self.assertTrue(ans["result"]["isError"])
        self.assertEqual(self.open_calls,0)

    def test_ndjson_framing_and_notification_no_response(self):
        s=self.make()
        source=io.StringIO("\n".join((json.dumps(request(1,"initialize",{"protocolVersion":VERSION,"capabilities":{},"clientInfo":{}})),
            json.dumps({"jsonrpc":"2.0","method":"notifications/initialized"}),
            json.dumps(request(2,"tools/list")),"not-json","")))
        target=io.StringIO()
        run_stdin(s,source,target)
        lines=[json.loads(line) for line in target.getvalue().splitlines()]
        self.assertEqual(len(lines),3)
        self.assertEqual(lines[-1]["error"]["code"],-32700)
        self.assertEqual(self.open_calls,0)

    def test_process_stdio_handshake_no_hardware(self):
        messages=[request(1,"initialize",{"protocolVersion":VERSION,"capabilities":{},"clientInfo":{"name":"test","version":"1"}}),
                  {"jsonrpc":"2.0","method":"notifications/initialized"},request(2,"tools/list")]
        p=subprocess.run([sys.executable,"nlp_mcp_inventory.py","--nodes","7","--port","INVALID_TEST_NO_OPEN"],
                         input="".join(json.dumps(m)+"\n" for m in messages),text=True,capture_output=True,timeout=10)
        self.assertEqual(p.returncode,0,p.stderr)
        results=[json.loads(line) for line in p.stdout.splitlines()]
        self.assertEqual(len(results),2)
        self.assertEqual(results[1]["result"]["tools"][0]["name"],"inventory")

if __name__=="__main__":unittest.main()
