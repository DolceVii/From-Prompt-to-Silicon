"""Operator-scoped bounded autonomous services via the existing v0.49 host API."""
import time
from periodic_host import PeriodicClient, led_spec, lcd_spec, rtc_spec
from nlp_inventory import _node, _pin

NAMES=frozenset(("periodic_status","periodic_led","periodic_lcd","periodic_rtc","periodic_stop"))
MAX_TTL=3600

class ScopedPeriodic:
    def __init__(self,nodes,led=(),lcd=(),rtc=(),now=time.monotonic):
        self.led=frozenset((_node(n),_pin(p)) for n,p in led)
        self.lcd=frozenset(_node(n) for n,a in lcd if lcd_spec(a,0,1))
        self.rtc=frozenset(_node(n) for n,a in rtc if rtc_spec(0x27,a,1,verified_rtc=True))
        self.nodes=frozenset(n for n,p in self.led)|self.lcd|self.rtc
        if not self.nodes<=set(nodes) or not self.rtc<=self.lcd:
            raise ValueError("Periodic scopes need startup node allowlist and explicit LCD scope for RTC")
        self.started={}
        self.now=now

    def tools(self,schema):
        out=[]
        if not self.nodes:return out
        def nodes(group):return {"type":"integer","enum":sorted(group)}
        def integer(lo,hi):return {"type":"integer","minimum":lo,"maximum":hi}
        def tool(name,desc,props,read=False):out.append(schema(name,desc,props,list(props),read))
        ttl=integer(1,MAX_TTL)
        tool("periodic_status","Inspect autonomous service mode/owner (no electrical read).",{"node":nodes(self.nodes)},True)
        tool("periodic_stop","Stop only this local MCP session's matching, unexpired confirmed service. Refuses takeover.",{"node":nodes(self.nodes)})
        if self.led:
            tool("periodic_led","Start bounded autonomous LED on an explicitly scoped output; continues without host traffic until TTL or stop.",{"node":nodes({n for n,p in self.led}),"pin":nodes({p for n,p in self.led}),"half_period_ms":integer(50,30000),"ttl_s":ttl})
        if self.lcd:
            tool("periodic_lcd","Start bounded autonomous HH:MM:SS on operator-confirmed PCF8574 LCD 0x27; start time is host supplied, not an RTC reading.",{"node":nodes(self.lcd),"seconds_since_midnight":integer(0,86399),"ttl_s":ttl})
        if self.rtc:
            tool("periodic_rtc","Start bounded autonomous clock on operator-confirmed PCF8574 LCD 0x27 and DS3231 RTC 0x68; no RTC time writes.",{"node":nodes(self.rtc),"ttl_s":ttl})
        return out

    def validate(self,name,a):
        expected={"periodic_status":{"node"},"periodic_stop":{"node"},"periodic_led":{"node","pin","half_period_ms","ttl_s"},"periodic_lcd":{"node","seconds_since_midnight","ttl_s"},"periodic_rtc":{"node","ttl_s"}}
        if not isinstance(a,dict) or set(a)!=expected[name]:raise ValueError("Invalid periodic arguments")
        n=_node(a["node"])
        if n not in self.nodes:raise PermissionError("Node outside periodic scope")
        if name=="periodic_status":return a
        if name=="periodic_stop":
            if n not in self.started or self.now()>=self.started[n][1]:raise PermissionError("No current confirmed session-owned service")
            return a
        ttl=a["ttl_s"]
        if type(ttl) is not int or not 1<=ttl<=MAX_TTL:raise ValueError("TTL must be 1..3600 seconds")
        if name=="periodic_led":
            if (n,_pin(a["pin"])) not in self.led:raise PermissionError("LED pair outside startup scope")
            led_spec(a["pin"],a["half_period_ms"],ttl)
        elif name=="periodic_lcd":
            if n not in self.lcd:raise PermissionError("LCD outside startup scope")
            lcd_spec(0x27,a["seconds_since_midnight"],ttl)
        elif name=="periodic_rtc":
            if n not in self.rtc:raise PermissionError("RTC outside startup scope")
        return a

    def start_pins(self,name,a):
        if name=="periodic_led":return {(a["node"],a["pin"])}
        if name in ("periodic_lcd","periodic_rtc"):return {(a["node"],18),(a["node"],19)}
        return set()

    def reserved(self,n):
        entry=self.started.get(n)
        if entry is None:return set()
        status,deadline=entry
        if self.now()>=deadline:
            self.started.pop(n,None)
            return set()
        if status["mode"]==1:return {(n,status["pin"])}
        return {(n,18),(n,19)}

    def direct_pins(self,name,a):
        n=a.get("node")
        if name in ("gpio_read","gpio_write","gpio_release","adc_sample","onewire_rom_scan"):
            return {(n,a["pin"])}
        if name=="gpio_sequence":return {(n,x["pin"]) for x in a["steps"] if x["op"]!="delay"}
        if name in ("i2c_transfer","i2c_address_scan"):return {(n,18),(n,19)}
        return set()

    def guard_direct(self,name,a):
        pins=self.direct_pins(name,a)
        if pins & self.reserved(a.get("node")):
            raise PermissionError("Pins reserved by this session's active autonomous service; stop or allow TTL expiry")

    def _deadline(self,deadline):
        if self.now()>=deadline:raise PermissionError("Session service TTL expired before stop commit")

    def call(self,inv,name,a,ops):
        n=a["node"]
        io=inv.client(n)
        pc=PeriodicClient(io,gateway=io.bridge,verified_identity=True,verified_wiring=True,allow_active=True)
        if name=="periodic_status":return {"node":n,**pc.status()}
        if self.start_pins(name,a)&set(ops.owned):raise PermissionError('Explicitly release the session GPIO claim before starting a service')
        if ops.node_uncertain(n):raise PermissionError("Prior uncertain operation; no new active operation")
        inv.invalidate(n)
        before=self.now()
        if name=="periodic_stop":
            expected,deadline=self.started[n]
            if before>=deadline:
                self.started.pop(n,None)
                raise PermissionError("Service changed/expired; no stop issued")
            try:result=pc.stop(expected=expected,before_commit=lambda:self._deadline(deadline))
            except Exception:
                if pc.attempted:ops.uncertain.add((n,"periodic"))
                self.started.pop(n,None)
                raise
            self.started.pop(n,None)
            return {"node":n,**result}
        try:
            if name=="periodic_led":result=pc.led(a["pin"],a["half_period_ms"],a["ttl_s"])
            elif name=="periodic_lcd":result=pc.lcd(0x27,a["seconds_since_midnight"],a["ttl_s"])
            else:result=pc.rtc(0x27,0x68,a["ttl_s"],verified_rtc=True)
        except Exception:
            if pc.attempted:ops.uncertain.add((n,"periodic"))
            raise
        self.started[n]=(result,before+a["ttl_s"])
        return {"node":n,**result,"ttl_s":a["ttl_s"],"continues_without_host":True,"electrical_output_not_verified":True}
