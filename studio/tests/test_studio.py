import copy
import io
import json
import pathlib
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
from studio_core import *

TOOL={"name":"inventory","description":"Read metadata","inputSchema":{"type":"object","properties":{"node":{"type":"integer","enum":[1,2]}},"required":["node"],"additionalProperties":False}}

def toolcall(name="inventory",args='{"node":1}',id="t1"):
    return {"role":"assistant","content":None,"tool_calls":[{"id":id,"type":"function","function":{"name":name,"arguments":args}}]}
class FakeProvider:
    key="secret-api-key"
    def __init__(self,*messages):self.messages=list(messages);self.requests=[]
    def completion(self,messages,tools):
        self.requests.append((copy.deepcopy(messages),copy.deepcopy(tools)))
        return self.messages.pop(0)
class FakeMCP:
    broken=False
    def __init__(self,result=None):
        self.calls=[]
        self.result=result or {"structuredContent":{"node":1,"temperature":35,"uid":"PRIVATE_UID","rom_hex":"DEADBEEF","password":"do_not_send"},"isError":False}
    def list_tools(self):return [TOOL]
    def call_tool(self,n,a):self.calls.append((n,a));return self.result
class MockResponse:
    def __init__(self,data):self.raw=io.BytesIO(json.dumps(data).encode())
    def read(self,n):return self.raw.read(n)
    def __enter__(self):return self
    def __exit__(self,*_):pass
class MockOpener:
    def __init__(self,body=None,error=None):self.body=body;self.error=error;self.requests=[]
    def open(self,request,timeout):
        self.requests.append((request,timeout))
        if self.error:raise self.error
        return MockResponse(self.body)
class StudioTests(unittest.TestCase):
    def test_provider_payload_real_format(self):
        opener=MockOpener({"choices":[{"message":toolcall()}]})
        client=Provider("http://localhost:11434/v1","test-model","sample",opener=opener)
        result=client.completion([{"role":"user","content":"Discover"}],as_provider_tools([TOOL]))
        self.assertEqual(result["tool_calls"][0]["id"],"t1")
        req,timeout=opener.requests[0]
        self.assertEqual(req.full_url,"http://localhost:11434/v1/chat/completions")
        self.assertEqual(req.get_header("Authorization"),"Bearer sample")
        data=json.loads(req.data);self.assertEqual(data["tools"][0]["function"]["name"],"inventory")
    def test_provider_reject_insecure_and_redirect(self):
        for url in ["http://external.example/v1","https://user:pass@example.org","https://example.org/v1?api_key=dummy","ftp://localhost"]:
            with self.assertRaises(ValueError):validate_endpoint(url)
        self.assertIsNone(NoRedirect().redirect_request(None,None,None,None,None,None))
    def test_provider_http_error_sanitized(self):
        err=urllib.error.HTTPError("https://example.org",401,"secret-api-key",{},None)
        client=Provider("https://example.org/v1","test-model","sample",opener=MockOpener(error=err))
        with self.assertRaisesRegex(StudioError,"401"):client.completion([],[])
    def test_provider_timeout(self):
        client=Provider("https://example.org/v1","test",opener=MockOpener(error=TimeoutError()))
        with self.assertRaisesRegex(StudioError,"timed out"):client.completion([],[])
    def test_two_model_rounds_and_redaction(self):
        mcp=FakeMCP()
        provider=FakeProvider(toolcall(),{"role":"assistant","content":"Temperature 35 C"})
        events=[]
        ai=Agent(provider,mcp,event=lambda *args:events.append(args))
        self.assertEqual(ai.turn("Read"),"Temperature 35 C")
        self.assertEqual(mcp.calls,[("inventory",{"node":1})])
        second=provider.requests[1][0]
        self.assertEqual(second[-1]["role"],"tool");self.assertEqual(second[-1]["tool_call_id"],"t1")
        wire=json.dumps(second)
        self.assertNotIn("PRIVATE_UID",wire);self.assertNotIn("DEADBEEF",wire);self.assertNotIn("do_not_send",wire)
        self.assertEqual([x[0] for x in events],["action","result"])
    def test_multi_turn(self):
        provider=FakeProvider(toolcall(),{"content":"First"},toolcall(args='{"node":2}'),{"content":"Second"})
        a=Agent(provider,FakeMCP())
        self.assertEqual(a.turn("First?"),"First");self.assertEqual(a.turn("Second?"),"Second")
        self.assertIn("First?",json.dumps(provider.requests[2]))
    def test_unknown_tool_refused_never_calls(self):
        mcp=FakeMCP();p=FakeProvider(toolcall(name="fake"),{"content":"Unknown"})
        self.assertEqual(Agent(p,mcp).turn("read"),"Unknown")
        self.assertEqual(mcp.calls,[]);self.assertEqual(p.requests[1][1],[])
    def test_out_of_scope_refused_never_calls(self):
        mcp=FakeMCP();p=FakeProvider(toolcall(args='{"node":99}'),{"content":"Refused"})
        Agent(p,mcp).turn("go");self.assertEqual(mcp.calls,[])
    def test_duplicate_tool_operation_does_not_repeat(self):
        mcp=FakeMCP();p=FakeProvider(toolcall(),toolcall(id="t2"),{"content":"Stopped"})
        Agent(p,mcp).turn("read");self.assertEqual(len(mcp.calls),1)
    def test_cancel_before_send(self):
        event=threading.Event();event.set();p=FakeProvider();m=FakeMCP()
        with self.assertRaises(Cancelled):Agent(p,m).turn("read",event)
        self.assertEqual(p.requests,[]);self.assertEqual(m.calls,[])
    def test_cancel_after_provider_before_action(self):
        event=threading.Event()
        class P(FakeProvider):
            def completion(self,m,t):event.set();return toolcall()
        m=FakeMCP()
        with self.assertRaises(Cancelled):Agent(P(),m).turn("read",event)
        self.assertEqual(m.calls,[])
    def test_nested_uncertain_stops_next_tool(self):
        m=FakeMCP({"structuredContent":{"error":{"state_uncertain":True}},"isError":False})
        p=FakeProvider(toolcall(),{"content":"Uncertain"})
        Agent(p,m).turn("read");self.assertEqual(p.requests[1][1],[])
    def test_secret_prompt_denied(self):
        with self.assertRaises(ValueError):Agent(FakeProvider(),FakeMCP()).turn("secret-api-key")
    def test_default_scope_metadata_only_and_explicit_active(self):
        with tempfile.TemporaryDirectory() as d:
            s=pathlib.Path(d)/"nlp_mcp_inventory.py";s.touch()
            kwargs={"python":sys.executable,"server":str(s),"port":"COM999","nodes":(1,2)}
            default=ScopeConfig(**kwargs).argv()
            self.assertNotIn("--allow-write",default);self.assertEqual(default[default.index("--transport")+1],"compact")
            with self.assertRaises(ValueError):ScopeConfig(**kwargs,i2c_nodes=(1,)).argv()
            active=ScopeConfig(**kwargs,i2c_nodes=(2,),bridge=1,gateway_uid="0000000000000001",verified_wiring=True,active_allowed=True,extra=(("--i2c-address",("2","39")),)).argv()
            self.assertIn("--gateway-uid",active);self.assertIn("--gateway",active);self.assertIn("--i2c-address",active)
            self.assertIn("--verified-wiring",active)
            with self.assertRaises(ValueError):
                ScopeConfig(**kwargs,active_allowed=True,verified_wiring=True,extra=(("--gpio-out",("2","8")),)).argv()
    def test_parse_scopes(self):
        self.assertEqual(parse_decimal_list("1, 2 3"),(1,2,3))
        self.assertEqual(parse_pairs("2:0x27,3:4"),((2,39),(3,4)))
        with self.assertRaises(ValueError):parse_pairs("2:xyz")
    def test_tool_error_no_retry(self):
        m=FakeMCP({"isError":True,"structuredContent":{"detail":"failed"}});p=FakeProvider(toolcall(),toolcall(id="t2"))
        with self.assertRaisesRegex(StudioError,"refused"):Agent(p,m).turn("read")
        self.assertEqual(len(m.calls),1)
    def test_stdio_MCP_real_subprocess_mock_no_serial(self):
        fixture="""import json,sys
for s in sys.stdin:
 r=json.loads(s)
 if 'id' not in r:continue
 m=r['method']
 result=({'protocolVersion':'2025-11-25','capabilities':{'tools':{}},'serverInfo':{'name':'fake','version':'1'}} if m=='initialize' else
  {'tools':[{'name':'inventory','description':'test','inputSchema':{'type':'object'}}]} if m=='tools/list' else
  {'structuredContent':{'mock':True},'isError':False})
 print(json.dumps({'jsonrpc':'2.0','id':r['id'],'result':result}),flush=True)
"""
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"nlp_mcp_inventory.py";p.write_text(fixture)
            with MCPClient([sys.executable,"-u",str(p)],timeout=3) as c:
                self.assertEqual(c.list_tools()[0]["name"],"inventory")
                self.assertEqual(c.call_tool("inventory",{})["structuredContent"],{"mock":True})
    def test_stdio_timeout(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"nlp_mcp_inventory.py";p.write_text("import sys,time\nfor line in sys.stdin: time.sleep(0.3)\n")
            with MCPClient([sys.executable,"-u",str(p)],timeout=.1) as c:
                with self.assertRaisesRegex(StudioError,"timed out"):c.list_tools()
                self.assertTrue(c.broken)
if __name__=="__main__":unittest.main()
