#!/usr/bin/env python3
"""NLP-BUS serial client: dynamic capability discovery and machine-readable AI tools."""
import argparse
import json
import re
import time

CAP = re.compile(r"^CAPABILITY NODE (\d+) ([A-Z0-9_-]+) DRIVER (\S+) PIN (\d+) TYPE (\S+) ACCESS (GET(?: SET)?) UNIT (\S+)$")
RESPONSE = re.compile(r"^(ANSWER|ERROR) NODE (\d+) ([A-Z0-9_-]+) (.+)$")

def parse_capability(line):
    m = CAP.fullmatch(line.strip())
    if not m:
        return None
    node,name,driver,pin,kind,access,unit = m.groups()
    return dict(node=int(node),name=name,driver=driver,pin=int(pin),type=kind,
                access=access.split(),unit=None if unit=="-" else unit)

def tools_from_capabilities(capabilities):
    """JSON schema independent of device names; execution is via GET/SET."""
    result = []
    for c in sorted(capabilities,key=lambda c:(c["node"],c["name"])):
        key=f'{c["node"]}_{c["name"]}'.lower()
        result.append(dict(name="get_"+key,description=f'Read {c["name"]} on node {c["node"]} ({c["type"]}, {c["unit"] or "unitless"})',
            parameters={"type":"object","properties":{},"additionalProperties":False},
            bus_command=f'GET {c["node"]} {c["name"]}'))
        if "SET" in c["access"]:
            schema={"type":"boolean"} if c["type"]=="BOOL" else {"type":"integer"}
            if c["driver"]=="PWM":schema.update(minimum=0,maximum=255)
            result.append(dict(name="set_"+key,description=f'Set {c["name"]} on node {c["node"]}',
                parameters={"type":"object","properties":{"value":schema},"required":["value"],"additionalProperties":False},
                bus_command=f'SET {c["node"]} {c["name"]} {{value}}'))
    return result

def collect(port, command, seconds):
    port.write((command+"\n").encode("ascii"))
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        line=port.readline().decode("ascii",errors="replace").strip()
        if line:yield line

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port",required=True)
    p.add_argument("--seconds",type=float,default=20,help="Discovery / command collection time")
    p.add_argument("command",choices=["discover","tools","raw"])
    p.add_argument("args",nargs="*")
    a=p.parse_args()
    import serial
    with serial.Serial(a.port,115200,timeout=.25) as port:
        time.sleep(4);port.reset_input_buffer()
        if a.command=="raw":
            for line in collect(port," ".join(a.args),a.seconds):print(line)
        else:
            found={}
            for line in collect(port,"DISCOVER",a.seconds):
                c=parse_capability(line)
                if c:found[(c["node"],c["name"])]=c
            caps=list(found.values())
            print(json.dumps(caps if a.command=="discover" else tools_from_capabilities(caps),indent=2))
if __name__=="__main__":main()
