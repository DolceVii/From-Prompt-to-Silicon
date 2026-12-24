"""Pure host feature extraction, no serial, inference, API or hardware control."""
import argparse
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
import json
from pathlib import Path

MODEL_ID = "nlpbus-health-120-v1"
NODES = {"1","2","3"}
COUNT_FIELDS = {"uid","mcu","marker","cap"}
FEATURES = ("median_ms","max_ms","count_over100ms","count_over500ms")
MAX_AGE_SECONDS = 300

def number(v):
    if type(v) not in (int,float,Decimal):
        raise ValueError("Numeric sample required (not boolean or text)")
    d=Decimal(str(v))
    if not d.is_finite() or d<=0:
        raise ValueError("Timing must be finite and positive")
    return d

def count(v,hi=120):
    if type(v) is not int or not 0<=v<=hi:
        raise ValueError("Invalid count")
    return v

def normalize(median_ms,max_ms,over100,over500):
    m,x=number(median_ms),number(max_ms)
    c100,c500=count(over100),count(over500)
    if m>x or c500>c100 or (x>100)!=(c100>0) or (x>500)!=(c500>0):
        raise ValueError("Inconsistent timing summary")
    if (m>100 and c100<60) or (m<=100 and c100>60) or (m>500 and c500<60) or (m<=500 and c500>60):
        raise ValueError("Median/count inconsistency")
    def rounded_shift(d, divisor, offset):
        # Clamp before integer conversion to avoid huge Decimal allocations.
        if d>=divisor*(offset+128):return 128
        if d<=divisor*(offset-129):return -129
        scaled=d/divisor
        return int(scaled.to_integral_value(rounding=ROUND_HALF_UP))-offset
    unbounded=[rounded_shift(m,1,64),rounded_shift(x,4,24),2*c100-64,8*c500-64]
    return [max(-128,min(127,v)) for v in unbounded], [not -128<=v<=127 for v in unbounded]

def aggregate(read_ms):
    if not isinstance(read_ms,dict) or set(read_ms)!=NODES:
        raise ValueError("All three node arrays required")
    values=[]
    for n in sorted(NODES):
        seq=read_ms[n]
        if not isinstance(seq,list) or len(seq)!=40:
            raise ValueError("Exactly 40 samples per node required")
        values.extend(map(number,seq))
    values.sort()
    return (values[59]+values[60])/2,values[-1],sum(v>100 for v in values),sum(v>500 for v in values)

def time_value(v):
    if not isinstance(v,str):
        raise ValueError("Explicit ISO-8601 time required")
    try:t=datetime.fromisoformat(v)
    except ValueError:raise ValueError("Malformed observation time") from None
    if t.tzinfo is None or t.utcoffset() is None:raise ValueError("Explicit time zone required")
    return t

def discovery_complete(d):
    if not isinstance(d,dict) or set(d)!={"counts","seen_nodes","ok"}:
        raise ValueError("Malformed discovery record")
    c=d["counts"]; seen=d["seen_nodes"]; ok=d["ok"]
    if not isinstance(c,dict) or set(c)!=COUNT_FIELDS or any(type(v) is not int or not 0<=v<=120 for v in c.values()):
        raise ValueError("Malformed discovery counts")
    if not isinstance(seen,list) or any(type(x) is not int or x not in (1,2,3) for x in seen) or len(set(seen))!=len(seen) or type(ok) is not bool:
        raise ValueError("Malformed discovery nodes/flag")
    return ok and set(seen)=={1,2,3} and all(c[k]==3 for k in COUNT_FIELDS)

def evaluate(sample,*,now=None,replay=False):
    if not isinstance(sample,dict):raise ValueError("Object required")
    base={"model_id","observed_at","source","context","discovery"}
    variant=set(sample)-base
    if not base<=set(sample) or variant not in ({"read_ms"},{"timing_summary","samples_per_node"}):
        raise ValueError("Exact sample schema required")
    if sample["model_id"]!=MODEL_ID or sample["context"]!="unloaded_120_reads":
        raise ValueError("Wrong model/feature identity or unsupported mixed workload")
    if sample["source"] not in ("caller_declared_measured","synthetic"):
        raise ValueError("Explicit provenance required")
    observed=time_value(sample["observed_at"])
    now=datetime.now(timezone.utc) if now is None else now
    if not isinstance(now,datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Reference time must be timezone aware")
    seconds=(now-observed).total_seconds()
    if not 0<=seconds<=MAX_AGE_SECONDS:
        raise ValueError("Stale or future sample")
    result={"model_id":MODEL_ID,"source":sample["source"],"mode":"historical_replay" if replay else "fresh_sample","advisory_only":True,"hardware_control":False,"diagnosis":False,"age_seconds":seconds}
    if not discovery_complete(sample["discovery"]):
        return {**result,"status":"discovery_incomplete","features":None,"signed_int8":None,"inference_allowed":False}
    if variant=={"read_ms"}:
        m,x,c,d=aggregate(sample["read_ms"]); provenance="raw_120"
    else:
        s=sample["timing_summary"]; counts=sample["samples_per_node"]
        if not isinstance(s,dict) or set(s)!=set(FEATURES) or not isinstance(counts,dict) or set(counts)!=NODES or any(type(n) is not int or n!=40 for n in counts.values()):
            raise ValueError("Exact timing summary and explicit per-node counts required")
        m,x,c,d=(s[k] for k in FEATURES);provenance="reported_summary_not_raw_verified"
    vec,sat=normalize(m,x,c,d)
    return {**result,"status":"features_ready","feature_provenance":provenance,
            "features":{"median_ms":str(number(m)),"max_ms":str(number(x)),"count_over100ms":c,"count_over500ms":d},
            "signed_int8":vec,"saturation":sat,
            "inference_allowed":False,"candidate_model_only":True,
            "note":"Do not submit to old synthetic OP14. This is a candidate vector, not inference or diagnosis."}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("sample",type=Path,help="Explicit sanitized JSON object")
    p.add_argument("--as-of",help="Historical replay reference time, never a current report")
    a=p.parse_args(argv)
    try:
        if a.sample.stat().st_size>65536:raise ValueError("Sample file too large")
        def no_duplicates(pairs):
            obj={}
            for k,v in pairs:
                if k in obj:raise ValueError("Duplicate JSON key")
                obj[k]=v
            return obj
        sample=json.loads(a.sample.read_text(encoding="utf-8-sig"),parse_float=Decimal,object_pairs_hook=no_duplicates)
        result=evaluate(sample,now=time_value(a.as_of) if a.as_of else None,replay=bool(a.as_of))
        print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
    except (ValueError,OSError,InvalidOperation,OverflowError) as e:
        p.exit(2,"Rejected sample: "+str(e)+"\n")
if __name__=="__main__":main()
