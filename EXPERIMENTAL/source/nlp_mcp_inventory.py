#!/usr/bin/env python3
"""Minimal MCP stdio tools adapter, protocol 2025-11-25. Local transport only."""
import argparse
import copy
import re
import json
import sys
import time
from nlp_inventory import Inventory, execute, _node, _pin, TOOL_SCHEMA
from nlp_mcp_scope_ops import ScopedOps, OPS
from nlp_mcp_periodic import ScopedPeriodic, NAMES
from nlp_peer import peer_id, read_observation, discover_peer_bridge, PeerHealthTracker, read_directory_hint

VERSION = "2025-11-25"
MAX_REQUESTS = 10000
MAX_LINE = 128 * 1024


def schema(name, description, properties, required, read_only):
    return {"name": name, "description": description,
            "inputSchema": {"type": "object", "properties": properties,
                            "required": required, "additionalProperties": False},
            "annotations": {"readOnlyHint": read_only, "openWorldHint": True}}


class Scope:
    def __init__(self, nodes, *, i2c_nodes=(), onewire=(), gpio_in=(), gpio_out=(), adc=(),
                 i2c_addresses=(), allow_write=False, wiring_verified=False, peer_pairs=(), periodic_led=(), periodic_lcd=(), periodic_rtc=(), advisory_nodes=()):
        self.nodes = [_node(n) for n in nodes]
        if not 1 <= len(self.nodes) <= 64 or len(set(self.nodes)) != len(self.nodes):
            raise ValueError("Scope must contain 1..64 distinct nodes")
        self.peer_health=PeerHealthTracker()
        self.peer_pairs=frozenset((peer_id(n),peer_id(p)) for n,p in peer_pairs)
        if any(n==p or n not in self.nodes or p not in self.nodes for n,p in self.peer_pairs):raise ValueError("Peer observation pair outside startup scope")
        self.i2c = frozenset(_node(n) for n in i2c_nodes)
        self.ow = frozenset((_node(n), _pin(p)) for n,p in onewire)
        if not self.i2c <= set(self.nodes) or any(n not in self.nodes for n,p in self.ow):
            raise ValueError("All active scope nodes must be in the startup allowlist")
        if any(n in self.i2c and p in (18,19) for n,p in self.ow):
            raise ValueError("Startup I2C/1-Wire scopes overlap")
        self.ops=ScopedOps(self.nodes,gpio_in=gpio_in,gpio_out=gpio_out,adc=adc,
                           i2c_addresses=i2c_addresses,i2c_scan=self.i2c,onewire=self.ow)
        self.advisory_nodes=frozenset(_node(n) for n in advisory_nodes)
        if not self.advisory_nodes<=set(self.nodes):raise ValueError('Advisory node outside startup allowlist')
        self.advisory_uncertain=set()
        self.periodic=ScopedPeriodic(self.nodes,periodic_led,periodic_lcd,periodic_rtc)
        if (self.i2c or self.ow or self.ops.enabled or self.periodic.nodes) and not (allow_write is True and wiring_verified is True):
            raise PermissionError("Active tools require startup --allow-write AND --verified-wiring")
        self.active = bool(self.i2c or self.ow or self.ops.enabled or self.periodic.nodes)

    def tools(self):
        node_props = {"type":"integer","enum":self.nodes}
        tools=[schema("inventory", "Read node resource ownership and feature/API maps; not an electrical wiring scan.",
                     {"nodes":{"type":"array","minItems":1,"maxItems":len(self.nodes),"uniqueItems":True,
                               "items":node_props}, "fresh":{"type":"boolean","default":False},
                      "detailed_modes":{"type":"boolean","default":False}}, ["nodes"], True)]
        if self.peer_pairs:
            tools.append(schema("peer_observation","Read last autonomous observation from a provisioned node; no new electrical read or write.",{"node":node_props,"peer":node_props},["node","peer"],True))
            tools.append(schema("peer_directory_hint","Read negotiated passive UID fingerprint cache, not authenticated UID or actual wiring.",{"node":node_props,"peer":node_props},["node","peer"],True))
        if self.i2c:
            tools.append(schema("i2c_address_scan",
                "Scan ACK addresses on an operator-scoped A4/A5 bus; no model identity or device payload writes. May claim/release pins.",
                {"node":{"type":"integer","enum":sorted(self.i2c)}},["node"],False))
        if self.ow:
            tools.append(schema("onewire_rom_scan",
                "Discover CRC-validated ROM/family codes on operator-scoped known-safe 1-Wire pin; no temperature or arbitrary payload writes.",
                {"node":{"type":"integer","enum":sorted({n for n,p in self.ow})},
                 "pin":{"type":"integer","enum":sorted({p for n,p in self.ow})},
                 "max_devices":{"type":"integer","minimum":1,"maximum":64,"default":16}},
                 ["node","pin"],False))
        if self.advisory_nodes:
            tools.append(schema("tinyml_advisory","Experimental fixed on-chip classifier. Four explicit signed int8 input values; no sensor reads, GPIO, configuration, memory or actuation. Class 0/1 is advisory only, not a physical observation or control instruction.",
                {"node":{"type":"integer","enum":sorted(self.advisory_nodes)},"values":{"type":"array","minItems":4,"maxItems":4,"items":{"type":"integer","minimum":-128,"maximum":127}}},["node","values"],True))
        return tools+self.ops.tools(schema)+self.periodic.tools(schema)

    def _checked_args(self, name, args):
        if not isinstance(args,dict):
            raise ValueError("Tool arguments must be an object")
        a=copy.deepcopy(args)
        if name=="inventory":
            if set(a)-{"nodes","fresh","detailed_modes"} or not isinstance(a.get("nodes"),list):
                raise ValueError("Invalid metadata inventory arguments")
            if any(_node(n) not in self.nodes for n in a["nodes"]):
                raise PermissionError("Node outside operator allowlist")
            if not 1 <= len(a["nodes"]) <= len(self.nodes) or len(set(a["nodes"]))!=len(a["nodes"]):
                raise ValueError("Provide 1..scope-size distinct nodes")
            if any(type(a[k]) is not bool for k in ("fresh","detailed_modes") if k in a):
                raise ValueError("Expected boolean")
            return a
        if name=="i2c_address_scan":
            if set(a)!={"node"} or _node(a["node"]) not in self.i2c:
                raise PermissionError("I2C node outside operator-scoped wiring")
            return {"nodes":[a["node"]],"i2c_nodes":[a["node"]]}
        if name=="onewire_rom_scan":
            if not {"node","pin"}<=set(a) or set(a)-{"node","pin","max_devices"}:
                raise ValueError("Invalid 1-Wire arguments")
            if (_node(a["node"]), _pin(a["pin"])) not in self.ow:
                raise PermissionError("1-Wire node/pin pair outside operator-scoped wiring")
            m=a.get("max_devices",16)
            if type(m) is not int or not 1<=m<=64:
                raise ValueError("max_devices must be 1..64")
            return {"nodes":[a["node"]],"onewire_candidates":[[a["node"],a["pin"]]],
                    "max_onewire_devices":m}
        raise ValueError("Unknown tool")

    def call(self, inv_factory, name, args):
        if name in ("peer_observation","peer_directory_hint"):
            if not isinstance(args,dict) or set(args)!={"node","peer"} or (peer_id(args["node"]),peer_id(args["peer"])) not in self.peer_pairs:raise PermissionError("Peer pair outside startup scope")
            inv=inv_factory();node=args["node"];io=inv.client(node)
            if name=="peer_directory_hint":return read_directory_hint(io,node,args["peer"])
            return self.peer_health.observe(read_observation(io,node,args["peer"]))
        if name=="tinyml_advisory":
            if not isinstance(args,dict) or set(args)!={"node","values"}:raise ValueError("Invalid advisory arguments")
            n=_node(args["node"]);v=args["values"]
            if n not in self.advisory_nodes:raise PermissionError("Node outside advisory scope")
            if n in self.advisory_uncertain or self.ops.node_uncertain(n):raise PermissionError("Prior uncertain operation; no automatic retry")
            if not isinstance(v,list) or len(v)!=4 or any(type(x) is not int or not -128<=x<=127 for x in v):raise ValueError("Exactly four signed int8 values required")
            io=inv_factory().client(n)
            if not callable(getattr(io,"tinyml_predict",None)):raise RuntimeError("Target has no negotiated TinyML API")
            try:
                # The verified helper checks the bridge/target API and feature bit26 before batch open.
                c=io.tinyml_predict(v)
                if type(c) is not int or c not in (0,1):raise RuntimeError("Invalid advisory result")
            except Exception:
                self.advisory_uncertain.add(n)
                self.ops.uncertain.add((n,'advisory'))
                raise
            return {"node":n,"class":c,"advisory_only":True,"inputs":"caller_supplied_int8","sensor_read":False,"hardware_control":False,"model":"experimental_fixed_classifier"}
        if name in NAMES:
            validated=self.periodic.validate(name,args)
            if name!="periodic_status" and self.ops.node_uncertain(validated["node"]):raise PermissionError("Prior uncertain operation")
            if self.periodic.start_pins(name,validated)&set(self.ops.owned):raise PermissionError("Release conflicting session GPIO claim first")
            return self.periodic.call(inv_factory(),name,validated,self.ops)
        if name in OPS:
            validated=self.ops.validate(name,args)
            self.periodic.guard_direct(name,validated)
            return self.ops.call(inv_factory(),name,validated)
        validated=self._checked_args(name,args)
        active=name!="inventory"
        if active:self.periodic.guard_direct(name,args)
        if active and any(self.ops.node_uncertain(n) for n in validated["nodes"]):
            raise PermissionError("Prior uncertain operation on node; inspect and recover before probing")
        # Connection is created only after applying every operator-scope restriction.
        inv=inv_factory()
        result=execute(inv, validated, allow_write=active and self.active,
                       wiring_verified=active and self.active)
        # Adapt standalone inventory recommendations to the actual scoped MCP tool names.
        for rec in result["nodes"]:
            n=rec["node"]
            if any(e.get("state_uncertain") for e in rec["errors"]+[e for p in rec["probes"] for e in p["errors"]]):
                self.ops.uncertain.add((n,"probe"))
            for action in rec["next_actions"]:
                kind=action.get("interface")
                if kind=="i2c":
                    action.pop("future_scan",None)
                    if n in self.i2c:
                        action["scope_authorized"]=True
                        action["tool_call"]={"name":"i2c_address_scan","arguments":{"node":n}}
                    else:
                        action["scope_authorized"]=False
                        action["requires_operator_startup_scope"]=True
                elif kind=="onewire":
                    action.pop("future_scan",None)
                    pins=sorted(p for node,p in self.ow if node==n)
                    action["scope_authorized"]=bool(pins)
                    action["tool_calls"]=[{"name":"onewire_rom_scan","arguments":{"node":n,"pin":p}} for p in pins]
                    if not pins:action["requires_operator_startup_scope"]=True
        return result

    def close(self,inv):
        if inv is not None:
            return self.ops.close(inv)
        return []


def rpc_error(id, code, message):
    return {"jsonrpc":"2.0","id":id,"error":{"code":code,"message":message}}


def rpc_result(id, result):
    return {"jsonrpc":"2.0","id":id,"result":result}


class MCPServer:
    def __init__(self, scope, inv_factory):
        self.scope=scope
        self.inv_factory=inv_factory
        self.state="new"
        self.ids=set()

    def handle(self, msg):
        # No notifications receive a response. No outbound commands are sent to the client.
        if not isinstance(msg,dict) or msg.get("jsonrpc")!="2.0" or not isinstance(msg.get("method"),str):
            return rpc_error(None,-32600,"Invalid request")
        method=msg["method"]
        if "id" not in msg:
            if method=="notifications/initialized" and self.state=="initializing":
                self.state="ready"
            return None
        id=msg["id"]
        if type(id) not in (int,str):
            return rpc_error(None,-32600,"Request id must be string or integer")
        if id in self.ids:
            return rpc_error(id,-32600,"Request id already used; no duplicate execution")
        if len(self.ids)>=MAX_REQUESTS:
            return rpc_error(id,-32000,"Session request limit; restart local server")
        self.ids.add(id)
        params=msg.get("params",{})
        if not isinstance(params,dict):
            return rpc_error(id,-32602,"Params must be an object")
        if method=="ping":
            return rpc_result(id,{})
        if method=="initialize":
            if self.state!="new":
                return rpc_error(id,-32600,"Already initialized")
            if not isinstance(params.get("protocolVersion"),str) or not isinstance(params.get("capabilities"),dict) or not isinstance(params.get("clientInfo"),dict):
                return rpc_error(id,-32602,"Initialize requires protocolVersion, capabilities and clientInfo")
            self.state="initializing"
            return rpc_result(id,{"protocolVersion":VERSION, "capabilities":{"tools":{"listChanged":False}},
                "serverInfo":{"name":"nlp-bus-inventory","version":"0.9.0-experimental"},
                "instructions":"AI decisions stay on the host. Inventory is ownership evidence; ACK is not device identity. Operator-scoped active tools only."})
        if self.state!="ready":
            return rpc_error(id,-32000,"Send initialize, then notifications/initialized")
        if method=="tools/list":
            if params.get("cursor") is not None:
                return rpc_error(id,-32602,"No additional page")
            return rpc_result(id,{"tools":self.scope.tools()})
        if method=="tools/call":
            name=params.get("name")
            if not isinstance(name,str) or name not in {t["name"] for t in self.scope.tools()}:
                return rpc_error(id,-32602,"Unknown or operator-disabled tool")
            try:
                result=self.scope.call(self.inv_factory,name,params.get("arguments",{}))
                out={"content":[{"type":"text","text":json.dumps(result,ensure_ascii=True,separators=(",",":"))}],
                     "structuredContent":result, "isError":False}
            except (ValueError, PermissionError, OSError, RuntimeError, TypeError) as exc:
                result={"code":"tool_refused_or_failed","detail":str(exc),
                        "automatic_retry_allowed":False}
                out={"content":[{"type":"text","text":json.dumps(result,ensure_ascii=True)}],
                     "structuredContent":result,"isError":True}
            return rpc_result(id,out)
        return rpc_error(id,-32601,"Method not found")


class LocalSerial:
    def __init__(self, port, gateway=None, peer_scope=(), transport="legacy", gateway_uid=None, allowed_nodes=(), active=False, advisory_nodes=()):
        self.port=port;self.gateway=gateway;self.link=None;self.inv=None;self.peer_scope=tuple(peer_scope);self.transport=transport
        self.gateway_uid=gateway_uid;self.allowed_nodes=tuple(allowed_nodes);self.active=active;self.advisory_nodes=tuple(advisory_nodes)
        if gateway_uid is not None and (type(gateway_uid) is not str or not re.fullmatch(r"[0-9A-Fa-f]{16}",gateway_uid)):raise ValueError("Invalid gateway UID")
        if transport=="compact" and active and (gateway is None or gateway_uid is None or not self.allowed_nodes):raise PermissionError("Active compact scope requires verified gateway ID, UID and node scope")
        if self.advisory_nodes and (transport!="compact" or gateway is None or gateway_uid is None or not set(self.advisory_nodes)<=set(self.allowed_nodes)):raise PermissionError("Advisory scope requires compact verified gateway and allowed nodes")
        if transport not in ("legacy","compact"):raise ValueError("Explicit transport required")
        if gateway is not None:_node(gateway)
    def inventory(self):
        if self.inv is None:
            import serial
            link=serial.Serial(port=None,baudrate=115200,timeout=.2,write_timeout=2)
            try:
                link.dtr=False;link.rts=False;link.port=self.port
                link.open();time.sleep(.8);link.reset_input_buffer()
                if self.transport=="compact":
                    from nlp_compact_usb import select_transport
                    link,self.gateway=select_transport(link,"compact",expected_gateway=self.gateway,expected_uid=self.gateway_uid,timeout=8)
                if self.peer_scope:
                    from nlp_agent import Agent
                    actual=discover_peer_bridge(Agent(connection=link),self.peer_scope)
                    if self.gateway is not None and actual!=self.gateway:raise ValueError("Specified gateway differs from discovered USB identity")
                    self.gateway=actual
                if self.transport=="compact" and self.allowed_nodes:
                    from nlp_safe_session import GuardedSession
                    link=GuardedSession(link,self.gateway,allowed_nodes=self.allowed_nodes,allow_write=self.active,verified_wiring=self.active,advisory_nodes=self.advisory_nodes)
            except Exception:
                link.close();raise
            self.link=link
            if self.gateway is None:
                self.inv=Inventory(link)
            else:
                try:
                    from nlp_batch import BatchIO
                except ImportError:
                    # No v0.9 runtime module installed; explicitly report legacy transport.
                    self.inv=Inventory(link)
                else:
                    self.inv=Inventory(link,io_factory=lambda serial,node:BatchIO(serial,node,self.gateway))
        return self.inv
    def close(self):
        if self.link is not None: self.link.close()


def run_stdin(server, stdin, stdout):
    while True:
        line=stdin.readline(MAX_LINE+1)
        if not line: return
        if len(line)>MAX_LINE:
            # Stop rather than consume an unbounded line; no hardware action.
            stdout.write(json.dumps(rpc_error(None,-32600,"Request too large"))+"\n");stdout.flush()
            return
        try:
            msg=json.loads(line)
            answer=server.handle(msg)
        except json.JSONDecodeError:
            answer=rpc_error(None,-32700,"Invalid JSON")
        if answer is not None:
            stdout.write(json.dumps(answer,ensure_ascii=True,separators=(",",":"))+"\n")
            stdout.flush()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port",help="Gateway serial port; exclusive access")
    parser.add_argument("--nodes",type=int,nargs="+",required=True)
    parser.add_argument("--gateway",type=int,help="Verified USB gateway node ID; negotiate v0.9 batch or v0.8 fallback")
    parser.add_argument("--transport",choices=("legacy","compact"),default="legacy",help="Explicit USB protocol; no automatic downgrade")
    parser.add_argument("--gateway-uid",help="Verified 16-hex UID; mandatory for active compact tools")
    parser.add_argument("--i2c-node",type=int,action="append",default=[])
    parser.add_argument("--gpio-in",type=int,nargs=2,action="append",default=[],metavar=("NODE","PIN"))
    parser.add_argument("--gpio-out",type=int,nargs=2,action="append",default=[],metavar=("NODE","PIN"))
    parser.add_argument("--adc",type=int,nargs=2,action="append",default=[],metavar=("NODE","PIN"))
    parser.add_argument("--i2c-address",nargs=2,action="append",default=[],metavar=("NODE","ADDR"),
                        help="Verified device/datasheet and payload scope, decimal or 0xNN")
    parser.add_argument("--onewire",type=int,action="append",nargs=2,default=[],metavar=("NODE","PIN"))
    parser.add_argument("--advisory-node",type=int,action="append",default=[],help="Pure experimental inference, no active wiring scope")
    parser.add_argument("--periodic-led",type=int,nargs=2,action="append",default=[],metavar=("NODE","PIN"))
    parser.add_argument("--periodic-lcd",nargs=2,action="append",default=[],metavar=("NODE","ADDR"))
    parser.add_argument("--periodic-rtc",nargs=2,action="append",default=[],metavar=("NODE","ADDR"))
    parser.add_argument("--peer-pair",type=int,nargs=2,action="append",default=[],metavar=("NODE","PEER"))
    parser.add_argument("--allow-write",action="store_true")
    parser.add_argument("--verified-wiring",action="store_true")
    parser.add_argument("--list-tools-only",action="store_true",help="Print scoped descriptors without opening serial")
    a=parser.parse_args()
    try:
        scope=Scope(a.nodes,i2c_nodes=a.i2c_node,onewire=a.onewire,gpio_in=a.gpio_in,
                    gpio_out=a.gpio_out,adc=a.adc,i2c_addresses=[(int(n),int(v,0)) for n,v in a.i2c_address],
                    allow_write=a.allow_write,wiring_verified=a.verified_wiring,peer_pairs=a.peer_pair,periodic_led=a.periodic_led,periodic_lcd=[(int(n),int(v,0)) for n,v in a.periodic_lcd],periodic_rtc=[(int(n),int(v,0)) for n,v in a.periodic_rtc],advisory_nodes=a.advisory_node)
        if (scope.periodic.nodes or scope.advisory_nodes) and a.transport!="compact":raise PermissionError("Periodic/advisory tools require compact UID-verified transport")
        if a.gateway is not None:_node(a.gateway)
    except (ValueError,PermissionError) as exc:
        parser.error(str(exc))
    if a.list_tools_only:
        print(json.dumps({"tools":scope.tools()},ensure_ascii=True,indent=2));return
    if not a.port:parser.error("--port required")
    try:local=LocalSerial(a.port,a.gateway,{n for pair in scope.peer_pairs for n in pair},a.transport,gateway_uid=a.gateway_uid,allowed_nodes=scope.nodes,active=scope.active,advisory_nodes=scope.advisory_nodes)
    except (ValueError,PermissionError) as exc:parser.error(str(exc))
    try: run_stdin(MCPServer(scope,local.inventory),sys.stdin,sys.stdout)
    finally:
        try:
            for err in scope.close(local.inv):print("GPIO cleanup uncertain: "+err,file=sys.stderr)
        finally:local.close()

if __name__=="__main__":main()
