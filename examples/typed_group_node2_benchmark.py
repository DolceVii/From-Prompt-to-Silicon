#!/usr/bin/env python3
"""Node2 only: offline model or verified-wiring, no flash. Exclusive serial use."""
import argparse,json,pathlib,statistics,sys,time
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from nlp_batch import BatchIO,BatchUncertain
from nlp_io import IO,Mode,Op

class CountedIO(BatchIO):
    def __init__(self,*args):
        super().__init__(*args);self.sent_count=self.response_count=0
    def _transmit(self,raw):
        self.sent_count+=1
        return super()._transmit(raw)
    def _result(self,*args,**kwargs):
        result=super()._result(*args,**kwargs)
        self.response_count+=1;return result
    def counters(self):return self.sent_count,self.response_count

def measure(io,fn,expected,logical_frames):
    begin=io.counters();t=time.perf_counter();observed=fn();ms=(time.perf_counter()-t)*1000
    end=io.counters()
    if observed!=expected:raise RuntimeError(f"Static sample mismatch: expected {expected:#04x} got {observed:#04x}")
    return {"ms":ms,"request_attempts":end[0]-begin[0],"correlated_results":end[1]-begin[1],"nominal_frames":logical_frames}

def summarise(records):
    ms=sorted(x["ms"] for x in records)
    return {"iterations":len(ms),"median_ms":statistics.median(ms),"p95_ms":ms[max(0,(95*len(ms)+99)//100-1)],"max_ms":max(ms),
            "request_attempts":sum(x["request_attempts"] for x in records),
            "correlated_results":sum(x["correlated_results"] for x in records),
            "nominal_frames":sum(x["nominal_frames"] for x in records)}

def benchmark(io,pins,n,led):
    res=io.resources()
    mask=sum(1<<p for p in pins);expected=mask&~(1<<4) if led else mask
    if not io.supports_group() or not io.supports_scalar():raise RuntimeError("Both typed op11 and op12 must be negotiated")
    if res["maps"]["free"]&mask!=mask:raise RuntimeError("Selected pins not all FREE; no claim attempted")
    owned=[];uncertain=False
    try:
        # Only explicitly confirmed disconnected inputs get a weak internal pullup.
        # D4 optional only for the already confirmed LED wiring.
        for p in pins:
            mode=Mode.OUT if p==4 else Mode.PULLUP
            if io.call(Op.MAP,3,p)!=0:raise RuntimeError("Pin no longer free")
            try:
                if io.mode(p,mode,0)!=int(mode):raise RuntimeError("Mode acknowledgement unexpected")
            except Exception:
                uncertain=True;raise
            owned.append((p,mode))
        def scalar():return sum(io.scalar_read(p)<<p for p in pins)
        def group():return io.group_read(0,mask)
        # Exclude first READY/ticket and warmup from steady-state comparison.
        scalar();group()
        samples={"scalar":[],"group":[]}
        for i in range(n):
            # alternate ordering to reduce bias
            jobs=(("scalar",scalar,2*len(pins)),("group",group,2))
            if i%2:jobs=jobs[::-1]
            for label,fn,frames in jobs:
                samples[label].append(measure(io,fn,expected,frames))
        return {"node":2,"pins":pins,"mask":hex(mask),"expected":hex(expected),
                "steady_nominal_frames":{"scalar":2*len(pins),"group":2},
                "timing":{k:summarise(v) for k,v in samples.items()},"raw":samples}
    except (TimeoutError,OSError,BatchUncertain):
        uncertain=True;raise
    finally:
        if uncertain:
            print("UNCERTAIN: stop automatic activity. Operator inspect claims before cleanup.",file=sys.stderr)
            print("Acknowledged owned pins:",owned,file=sys.stderr)
        else:
            for p,mode in reversed(owned):
                try:
                    if io.call(Op.MAP,3,p)!=int(mode):raise RuntimeError("Ownership/mode changed")
                    if io.release_pin(p)!=0:raise RuntimeError("Release acknowledgement unexpected")
                except Exception:
                    print("CLEANUP UNCERTAIN: stop; inspect remaining owned pins",owned,file=sys.stderr)
                    raise

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--offline",action="store_true");ap.add_argument("--port");ap.add_argument("--bridge",type=int)
    ap.add_argument("--samples",type=int,default=10)
    ap.add_argument("--confirm-disconnected-d2-d3-d5-d6-d7",action="store_true",help="All five pins physically disconnected; internal pull-ups safe")
    ap.add_argument("--confirm-d4-led",action="store_true",help="D4 LED/resistor wiring verified, safe to drive LOW; pin must be free")
    a=ap.parse_args()
    if a.offline:
        print(json.dumps({"five_pins":{"scalar":10,"group":2},"six_with_d4_led":{"scalar":12,"group":2},"note":"Frame model only, no serial access"}));return
    if not a.port or a.bridge not in (1,3) or not 1<=a.samples<=100 or not a.confirm_disconnected_d2_d3_d5_d6_d7:
        ap.error("Exclusive port/verified remote bridge, confirmed disconnected input pins, 1..100 samples required")
    pins=[2,3,5,6,7]
    if a.confirm_d4_led:pins.append(4);pins.sort()
    import serial
    with serial.Serial(port=None,baudrate=115200,timeout=.2,write_timeout=2) as link:
        link.dtr=False;link.rts=False;link.port=a.port;link.open();time.sleep(.8);link.reset_input_buffer()
        io=CountedIO(link,2,a.bridge)
        print(json.dumps(benchmark(io,pins,a.samples,a.confirm_d4_led),indent=2))
if __name__=="__main__":main()
