#!/usr/bin/env python3
"""Measure equivalent v0.8-style and v0.9 batch requests on verified nodes.

Requires explicit serial/hardware authorization. Does not program firmware.
Delay-only GPIO tests do not drive pins. Optional PCF8574 idle-write needs the
known documented backpack and writes 12 identical E=RW=0, backlight-on bytes.
"""
import argparse
import pathlib
import statistics
import sys
import time
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))

from nlp_io import IO, Bus, Op
from nlp_batch import BatchIO


def sample(label, operation, count):
    times=[]
    for _ in range(count):
        start=time.perf_counter()
        operation()
        times.append(1000*(time.perf_counter()-start))
    print(f"{label}: median {statistics.median(times):.1f} ms; "
          f"min {min(times):.1f}, max {max(times):.1f}; n={count}",flush=True)
    return times


def legacy_map(io):
    return io.maps(),io.version(),io.call(Op.MAP,6)


def measure(io,label,count):
    sample(label+" free mask",io.free,count)
    sample(label+" resource map",
           io.resources if isinstance(io,BatchIO) else lambda:legacy_map(io),count)
    def delay():
        if io.sequence([(32,0,0,10)]*8)!=b"":
            raise RuntimeError("Unexpected delay-only result")
    sample(label+" 8x10us delay-only sequence",delay,count)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port",required=True)
    parser.add_argument("--bridge",required=True,type=int)
    parser.add_argument("--node",required=True,type=int)
    parser.add_argument("--i2c-node",type=int)
    parser.add_argument("--i2c-address",type=lambda s:int(s,0),default=0x27)
    parser.add_argument("--pcf8574-idle-write",action="store_true")
    parser.add_argument("--mode",choices=("legacy","batch","both"),default="both")
    parser.add_argument("--samples",type=int,default=5)
    parser.add_argument("--allow-write",action="store_true")
    args=parser.parse_args()
    if not args.allow_write:
        parser.error("Use --allow-write only on verified wiring and exclusive serial access")
    if not 1<=args.samples<=100 or not all(1<=n<=65533 for n in (args.bridge,args.node)):
        parser.error("Invalid IDs or sample count")
    if args.i2c_node is not None and not 1<=args.i2c_node<=65533:
        parser.error("Invalid I2C node")
    if args.pcf8574_idle_write and args.i2c_node is None:
        parser.error("An explicit verified I2C node is required for the PCF8574 write")
    if not 8<=args.i2c_address<120:
        parser.error("Invalid I2C address")

    import serial
    with serial.Serial(port=None,baudrate=115200,timeout=.2,write_timeout=2) as link:
        link.dtr=False;link.rts=False;link.port=args.port;link.open()
        time.sleep(.8);link.reset_input_buffer()
        modes=("legacy","batch") if args.mode=="both" else (args.mode,)
        for mode in modes:
            io=BatchIO(link,args.node,args.bridge) if mode=="batch" else IO(link,args.node)
            if mode=="batch":
                if not io.supports_batch():
                    print("Batch unavailable on bridge/target; skipping acceleration measurement");continue
                io.resources() # negotiation warm-up excluded from repeated samples
            measure(io,mode,args.samples)
        if args.i2c_node is None:return
        io=IO(link,args.i2c_node)
        mask=(1<<18)|(1<<19)
        if io.maps()["free"]&mask!=mask:
            raise RuntimeError("I2C pins not free; will not steal another client's claim")
        io.configure(Bus.I2C)
        try:
            for mode in modes:
                sensor=BatchIO(link,args.i2c_node,args.bridge) if mode=="batch" else io
                if mode=="batch" and not sensor.supports_batch():
                    print("Batch unavailable on I2C target; skipping");continue
                initial=sensor.scan_i2c_fast()
                print(f"{mode} first scan acknowledgements:",[hex(a) for a in initial])
                sample(mode+" I2C scan",sensor.scan_i2c_fast,args.samples)
                if args.pcf8574_idle_write:
                    if args.i2c_address not in initial:
                        raise RuntimeError("Verified backpack address did not ACK")
                    def idle_write():
                        if sensor.i2c(args.i2c_address,b"\x08"*12)!=b"":
                            raise RuntimeError("Unexpected PCF8574 write reply")
                    sample(mode+" 12B PCF8574 idle write",idle_write,args.samples)
        finally:
            io.release_bus(Bus.I2C)


if __name__=="__main__":main()
