"""Operator-scoped hardware MCP actions; no model-supplied authorization."""
from nlp_inventory import _node, _pin, _mask, I2C_PINS, I2C_MASK, FULL_V08_FEATURES, API_V08, API_V09
from nlp_io import Op, Bus, Mode

OPS = frozenset(("gpio_read","gpio_write","gpio_release","gpio_sequence","adc_sample","i2c_transfer"))


def addr(a):
    if type(a) is not int or not 8<=a<=119:raise ValueError("I2C address must be integer 8..119")
    return a


def val(v,low,high):
    if type(v) is not int or not low<=v<=high:raise ValueError(f"Value outside {low}..{high}")
    return v


def pairs(items, check):
    return frozenset((_node(n),check(p)) for n,p in items)


def require_adc(p):
    p=_pin(p)
    if p<14:raise ValueError("ADC scope must use A0..A5")
    return p


class ScopedOps:
    def __init__(self,nodes,*,gpio_in=(),gpio_out=(),adc=(),i2c_addresses=(),i2c_scan=(),onewire=()):
        self.gpio_in=pairs(gpio_in,_pin);self.gpio_out=pairs(gpio_out,_pin)
        self.adc=pairs(adc,require_adc);self.i2c=pairs(i2c_addresses,addr)
        for group in (self.gpio_in,self.gpio_out,self.adc,self.i2c):
            if any(n not in nodes for n,p in group):raise ValueError("Hardware operation scope must be on startup node allowlist")
        if (self.gpio_in&self.gpio_out) or (self.gpio_in&self.adc) or (self.gpio_out&self.adc):
            raise ValueError("GPIO input/output/ADC scopes overlap")
        i2c_pins={(n,p) for n in set(i2c_scan)|{n for n,a in self.i2c} for p in I2C_PINS}
        all_pins=self.gpio_in|self.gpio_out|self.adc|set(onewire)
        if i2c_pins&all_pins or (self.gpio_in|self.gpio_out|self.adc)&set(onewire):
            raise ValueError("Protocol operation scopes overlap")
        self.owned={}
        self.uncertain=set()
        self.io_verified=set()

    @property
    def enabled(self):
        return bool(self.gpio_in or self.gpio_out or self.adc or self.i2c)

    def tools(self,schema):
        out=[]
        def prop(group,k):
            return {"type":"integer","enum":sorted({v[k] for v in group})}
        def pinprops(group):
            return {"node":prop(group,0),"pin":prop(group,1)}
        if self.gpio_in:
            out.append(schema("gpio_read","Read approved input (claim FREE pin as high impedance input for this session; no pull-up).",
                              pinprops(self.gpio_in),["node","pin"],False))
        if self.gpio_out:
            out.append(schema("gpio_write","Set approved output. Initially claims only FREE pin; persists until explicit release or server close.",
                              {**pinprops(self.gpio_out),"value":{"type":"integer","enum":[0,1]}},["node","pin","value"],False))
        if self.gpio_in or self.gpio_out:
            out.append(schema("gpio_release","Release this session's own GPIO claim to input; never releases preexisting/uncertain claims.",
                              pinprops(self.gpio_in|self.gpio_out),["node","pin"],False))
        if self.gpio_in or self.gpio_out:
            item={"oneOf":[{"type":"object","properties":{"op":{"const":"read"},"pin":{"type":"integer","minimum":2,"maximum":19}},"required":["op","pin"],"additionalProperties":False},
                            {"type":"object","properties":{"op":{"const":"write"},"pin":{"type":"integer","minimum":2,"maximum":19},"value":{"type":"integer","enum":[0,1]}},"required":["op","pin","value"],"additionalProperties":False},
                            {"type":"object","properties":{"op":{"const":"delay"},"us":{"type":"integer","minimum":1,"maximum":2000}},"required":["op","us"],"additionalProperties":False},
                            {"type":"object","properties":{"op":{"const":"pulse"},"pin":{"type":"integer","minimum":2,"maximum":19},"us":{"type":"integer","minimum":1,"maximum":255}},"required":["op","pin","us"],"additionalProperties":False}]}
            out.append(schema("gpio_sequence","Bounded local GPIO operations on session-owned scoped pins. Claim with gpio_read/write first. Pulse only on negotiated v0.9, v0.8 max eight steps. No arbitrary code.",
                              {"node":prop(self.gpio_in|self.gpio_out,0),"steps":{"type":"array","minItems":1,"maxItems":32,"items":item}},["node","steps"],False))
        if self.adc:
            out.append(schema("adc_sample","Claim an approved free A0..A5 pin, sample raw 10-bit ADC count, then release; no inferred voltage calibration.",
                              pinprops(self.adc),["node","pin"],False))
        if self.i2c:
            out.append(schema("i2c_transfer","Execute bounded explicit bytes against a startup-approved 7-bit I2C address at 100 kHz. Max 12 payload/read bytes combined; temporarily claims and releases A4/A5. No address/model inference.",
                              {"node":prop(self.i2c,0),"address":prop(self.i2c,1),
                               "tx":{"type":"array","items":{"type":"integer","minimum":0,"maximum":255},"maxItems":12},
                               "read":{"type":"integer","minimum":0,"maximum":12}},["node","address","tx","read"],False))
        return out

    def node_uncertain(self,n):
        return any(pair[0]==n for pair in self.uncertain)

    def validate(self,name,a):
        if not isinstance(a,dict):raise ValueError("Arguments must be an object")
        expected={"gpio_read":{"node","pin"},"gpio_write":{"node","pin","value"},"gpio_release":{"node","pin"},
                  "gpio_sequence":{"node","steps"},"adc_sample":{"node","pin"},"i2c_transfer":{"node","address","tx","read"}}
        if name not in expected or set(a)!=expected[name]:raise ValueError("Invalid hardware operation arguments")
        n=_node(a["node"])
        if self.node_uncertain(n) and name!="gpio_release":
            raise PermissionError("Node has an uncertain prior operation; inspect metadata and require operator recovery before new actions")
        if name=="i2c_transfer":
            if (n,addr(a["address"])) not in self.i2c:raise PermissionError("I2C node/address outside startup scope")
            tx,read=a["tx"],val(a["read"],0,12)
            if not isinstance(tx,list) or len(tx)+read>12 or not len(tx)+read:raise ValueError("I2C transfer requires 1..12 total bytes")
            for x in tx:val(x,0,255)
        elif name=="gpio_sequence":
            steps=a["steps"];encoded_bytes=0;total_us=0;pins=set()
            if not isinstance(steps,list) or not 1<=len(steps)<=32:raise ValueError("1..32 steps")
            for step in steps:
                if not isinstance(step,dict):raise ValueError("Sequence step must be object")
                kind=step.get("op")
                if kind=="delay":
                    if set(step)!={"op","us"}:raise ValueError("Invalid delay step")
                    total_us+=val(step["us"],1,2000);encoded_bytes+=3;continue
                if kind=="read":
                    if set(step)!={"op","pin"}:raise ValueError("Invalid read step")
                    group=self.gpio_in
                    encoded_bytes+=1
                elif kind=="write":
                    if set(step)!={"op","pin","value"}:raise ValueError("Invalid write step")
                    val(step["value"],0,1);group=self.gpio_out;encoded_bytes+=1
                elif kind=="pulse":
                    if set(step)!={"op","pin","us"}:raise ValueError("Invalid pulse step")
                    total_us+=val(step["us"],1,255);group=self.gpio_out;encoded_bytes+=3
                else:raise ValueError("Unsupported sequence step")
                pair=(n,_pin(step["pin"]));pins.add(pair)
                if pair not in group:raise PermissionError("Sequence contains unapproved pin/direction")
                if pair not in self.owned or pair in self.uncertain:raise PermissionError("Sequence needs owned, confirmed pin")
            if not pins or encoded_bytes>32 or total_us>8000:raise ValueError("Sequence exceeds bounded encoded bytes/delay or has no I/O")
        else:
            p=_pin(a["pin"]);pair=(n,p)
            group={"gpio_read":self.gpio_in,"gpio_write":self.gpio_out,"gpio_release":self.gpio_in|self.gpio_out,"adc_sample":self.adc}[name]
            if pair not in group:raise PermissionError("GPIO/ADC node/pin outside startup scope")
            if name=="gpio_write":val(a["value"],0,1)
            if name=="gpio_release" and (pair not in self.owned or pair in self.uncertain):
                raise PermissionError("Only confirmed session-owned claims may be released")
        return a

    def _client(self,inv,n):
        io=inv.client(n)
        if n not in self.io_verified:
            if io.version() not in (API_V08,API_V09) or io.call(Op.MAP,6)&FULL_V08_FEATURES!=FULL_V08_FEATURES:
                raise RuntimeError("Unknown IO API/features; operation refused")
            self.io_verified.add(n)
        return io

    def _free(self,io,mask):
        if _mask(io.call(Op.MAP,5))&mask!=mask or _mask(io.call(Op.MAP,0))&mask!=mask:
            raise PermissionError("Pins are unavailable or unsupported; no takeover")

    def _owned(self,io,pair):
        n,p=pair
        mode=self.owned.get(pair)
        if mode is None or pair in self.uncertain:raise PermissionError("No confirmed session claim")
        try:
            if not _mask(io.call(Op.MAP,1))&(1<<p) or _mask(io.call(Op.MAP,2))&(1<<p) or io.call(Op.MAP,3,p)!=mode:
                raise RuntimeError("Ownership/mode changed; stop and inspect resources")
        except Exception:
            self.uncertain.add(pair);raise
        return mode

    def _owned_many(self, io, pairs):
        """Check every distinct owned pin using one fresh target snapshot when supported.

        Only metadata traffic changes. Requested GPIO ordering, multiplicity,
        batch payload and side effects remain unchanged. No cache/read fallback
        after an uncertain snapshot. Old targets retain exact per-pin checks.
        """
        pairs = tuple(dict.fromkeys(pairs))
        for pair in pairs:
            if self.owned.get(pair) is None or pair in self.uncertain:
                raise PermissionError("No confirmed session claim")
        probe = getattr(io, "supports_compact_resources", None)
        if len(pairs) < 3 or not callable(probe) or not probe():
            for pair in pairs:self._owned(io,pair)
            return
        try:
            # Operation 8 uses negotiated OP10 compact resource query and the
            # existing strict decoder. It always reads fresh target metadata.
            payload = io.batch(8)
            if type(payload) is not bytes or len(payload)!=18:
                raise RuntimeError("Invalid compact ownership snapshot length")
            supported = _mask(int.from_bytes(payload[:4], "big"))
            named = _mask(int.from_bytes(payload[4:8], "big"))
            modes = [(payload[8+p//2]>>(4*(p&1)))&15 for p in range(20)]
            raw = sum(1<<p for p,mode in enumerate(modes) if mode)
            if (supported!=0xFDEFC or any(mode>10 for mode in modes)
                    or raw&named or (raw&~supported)&~(1<<13)
                    or (modes[13] not in (0,8))):
                raise RuntimeError("Invalid compact ownership snapshot")
            for pair in pairs:
                _,p=pair;m=1<<p
                if not supported&m or not raw&m or named&m or modes[p]!=self.owned[pair]:
                    raise RuntimeError("Ownership/mode changed; stop and inspect resources")
        except Exception:
            self.uncertain.update(pairs)
            raise

    def _claim(self,io,pair,mode,initial):
        if pair in self.uncertain:raise PermissionError("Prior operation uncertain; operator inspection required")
        if pair in self.owned:
            if self._owned(io,pair)!=mode:raise PermissionError("Direction conflict")
            return False
        self._free(io,1<<pair[1])
        try:
            if io.mode(pair[1],mode,initial)!=mode:raise RuntimeError("Unexpected GPIO mode acknowledgement")
        except Exception:
            self.uncertain.add(pair);raise
        self.owned[pair]=mode
        return True

    def call(self, inv,name,a):
        n=a["node"];io=self._client(inv,n);inv.invalidate(n)
        if name=="gpio_sequence":
            steps=[];used=set()
            batch=bool(callable(getattr(io,"supports_batch",None)) and io.supports_batch())
            if not batch and (len(a["steps"])>8 or any(x["op"]=="pulse" for x in a["steps"])):
                raise ValueError("v0.8 fallback only supports <=8 steps without pulse opcode")
            for st in a["steps"]:
                kind=st["op"]
                if kind=="delay":steps.append((32,0,st["us"]>>8,st["us"]&255));continue
                p=st["pin"];pair=(n,p)
                used.add(pair)
                if kind=="read":steps.append((Op.READ,p,0,0))
                elif kind=="write":steps.append((Op.WRITE,p,0,st["value"]))
                elif kind=="pulse":steps.append((33,p,0,st["us"]))
            self._owned_many(io, ((n,step[1]) for step in steps if step[0]!=32))
            transport="batch" if batch else "legacy"
            # Preserve requested order and sampling multiplicity: only ascending,
            # unique reads in one group may collapse. The same scope/ownership
            # checks above still run for every pin; no mode/claim is implicit.
            pins=[step[1] for step in steps]
            grouped=(len(pins)>1 and all(step[0]==Op.READ for step in steps)
                     and sorted(set(pins))==pins and pins[0]//8==pins[-1]//8
                     and callable(getattr(io,"supports_group",None)) and io.supports_group())
            try:
                if grouped:
                    group=pins[0]//8;mask=sum(1<<(p%8) for p in pins)
                    value=io.group_read(group,mask)
                    if type(value) is not int or not 0<=value<=255 or value&~mask:
                        raise RuntimeError("Unexpected group readback")
                    result=bytes((value>>(p%8))&1 for p in pins);transport="typed_group"
                else:result=bytes(io.sequence(steps))
                if len(result)!=sum(s[0]==Op.READ for s in steps) or any(v not in (0,1) for v in result):
                    raise RuntimeError("Unexpected sequence readback")
            except Exception:
                self.uncertain.update(used);raise
            return {"node":n,"status":"acknowledged","transport":transport,"reads":list(result),"steps":len(steps)}
        if name=="i2c_transfer":
            key=(n,"i2c")
            if key in self.uncertain:raise PermissionError("I2C outcome/ownership uncertain; inspect before retry")
            self._free(io,I2C_MASK)
            try:io.configure(Bus.I2C)
            except Exception:self.uncertain.add(key);raise
            try:
                data=bytes(io.i2c(a["address"],bytes(a["tx"]),a["read"]))
                if len(data)!=a["read"]:raise RuntimeError("Unexpected transfer result length")
            except Exception:
                self.uncertain.add(key);raise
            finally:
                try:io.release_bus(Bus.I2C)
                except Exception:self.uncertain.add(key);raise
            return {"node":n,"address":a["address"],"status":"acknowledged","rx":list(data),
                    "written":len(a["tx"]),"cleanup":"release_acknowledged","identity":"operator_declared_not_discovered"}
        p=a["pin"];pair=(n,p)
        if pair in self.uncertain:raise PermissionError("Prior operation uncertain; operator inspection required")
        if name=="adc_sample":
            self._free(io,1<<p)
            try:v=io.adc(p)
            except Exception:self.uncertain.add(pair);raise
            try:io.release_pin(p)
            except Exception:self.uncertain.add(pair);raise
            if type(v) is not int or not 0<=v<=1023:raise RuntimeError("ADC sample outside raw range")
            return {"node":n,"pin":p,"adc_raw":v,"unit":"counts","cleanup":"release_acknowledged"}
        if name=="gpio_release":
            self._owned(io,pair)
            try:io.release_pin(p)
            except Exception:self.uncertain.add(pair);raise
            self.owned.pop(pair,None)
            return {"node":n,"pin":p,"status":"released"}
        if name=="gpio_read":
            self._claim(io,pair,Mode.IN,0)
            try:v=io.read(p)
            except Exception:self.uncertain.add(pair);raise
            if v not in (0,1):self.uncertain.add(pair);raise RuntimeError("Invalid GPIO sample")
            return {"node":n,"pin":p,"sample":v,"mode":"input","session_claim":True}
        new=self._claim(io,pair,Mode.OUT,a["value"])
        if not new:
            try:
                if io.write(p,a["value"])!=a["value"]:raise RuntimeError("Unexpected write acknowledgement")
            except Exception:self.uncertain.add(pair);raise
        return {"node":n,"pin":p,"commanded_level":a["value"],"status":"acknowledged","mode":"output",
                "session_claim":True,"electrical_level_not_verified":True}

    def close(self,inv):
        errors=[]
        for pair in list(self.owned):
            if pair in self.uncertain:continue
            n,p=pair
            try:self.call(inv,"gpio_release",{"node":n,"pin":p})
            except Exception as exc:errors.append(str(exc))
        return errors
