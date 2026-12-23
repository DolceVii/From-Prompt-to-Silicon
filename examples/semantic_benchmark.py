#!/usr/bin/env python3
"""Compare wire semantic modes on one actual gateway/target. No firmware upload."""
import argparse, pathlib, sys, time
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from nlp_batch import BatchIO, compact, compact_stream
from nlp_io import IO, Bus, Op
from examples.batch_lcd_clock import lcd_batches
from examples.batch_benchmark import sample


def lcd_block(values):
    bits=[]
    for value in values:
        for nibble in (value>>4,value&15):
            bits.append(sum(((nibble>>i)&1)<<p for i,p in enumerate((7,6,5,3))))
    return dict(port=0,mask=0xE8,strobe=11,width_us=2,gap_us=50,values=bits)


def lcd_strobe_batches(row,col,chars):
    if not chars:return []
    first=[lcd_block([0x80+row*0x40+col]),(Op.WRITE,12,0,1),lcd_block(map(ord,chars[:7])),(Op.WRITE,12,0,0)]
    result=[first]
    for i in range(7,len(chars),11):
        result.append([(Op.WRITE,12,0,1),lcd_block(map(ord,chars[i:i+11])),(Op.WRITE,12,0,0)])
    for s in result:compact_stream(s)
    return result


def frame_count(data):return 4+(len(data)+3)//4


def offline():
    print('I2C <=3 responders: 8/6/2; dense: 8/6/6; resources: 9/7/7 (batch/basic/compact)')
    for n in (1,2,8,16):
        chars='0'*n
        old=[compact(s) for s in lcd_batches(0,0,chars)]
        new=[compact_stream(s) for s in lcd_strobe_batches(0,0,chars)]
        print(f'LCD address + {n} chars: {sum(map(frame_count,old))} -> {sum(map(frame_count,new))} frames; {len(old)} -> {len(new)} transactions')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--offline',action='store_true');p.add_argument('--port');p.add_argument('--bridge',type=int);p.add_argument('--node',type=int)
    p.add_argument('--i2c-node',type=int);p.add_argument('--lcd-node',type=int);p.add_argument('--samples',type=int,default=5)
    p.add_argument('--lcd-text',default='12');p.add_argument('--allow-write',action='store_true')
    args=p.parse_args()
    if args.offline:offline();return
    if not args.port or not args.bridge or not args.node or not 1<=args.samples<=100:p.error('Port, verified bridge/node, bounded sample count required')
    if (args.i2c_node or args.lcd_node) and not args.allow_write:p.error('Active I2C probe/LCD write requires --allow-write and verified wiring')
    if not 1<=len(args.lcd_text)<=16 or any(not 32<=ord(c)<=126 for c in args.lcd_text):p.error('LCD text must contain 1..16 ASCII visible characters')
    import serial
    with serial.Serial(port=None,baudrate=115200,timeout=.2,write_timeout=2) as link:
        link.dtr=False;link.rts=False;link.port=args.port;link.open();time.sleep(.8);link.reset_input_buffer()
        io=BatchIO(link,args.node,args.bridge)
        for mode in ('batch','basic','compact'):
            io.set_semantic_mode(mode);io.resources();sample(mode+' map',io.resources,args.samples)
        if args.i2c_node:
            io=BatchIO(link,args.i2c_node,args.bridge);pins=(1<<18)|(1<<19);owned=False
            maps=io.maps()
            if maps['free']&pins==pins:io.configure(Bus.I2C);owned=True
            else:
                res=io.resources()
                if any(res['pins'][i]['mode']!='I2C' for i in (18,19)):raise RuntimeError('I2C pins not free or confirmed existing I2C claim')
            try:
                expected=None
                for mode in ('batch','basic','compact'):
                    io.set_semantic_mode(mode);initial=io.scan_i2c_fast()
                    if expected is not None and initial!=expected:raise RuntimeError('Device set changed during comparison')
                    expected=initial
                    def probe():
                        if io.scan_i2c_fast()!=expected:raise RuntimeError('Device set changed')
                    print(mode,'addresses',initial);sample(mode+' scan',probe,args.samples)
            finally:
                if owned:io.release_bus(Bus.I2C)
        if args.lcd_node:
            io=BatchIO(link,args.lcd_node,args.bridge)
            if not io.supports_strobe():raise RuntimeError('Strobe not negotiated')
            res=io.resources()
            if any(res['pins'][n]['mode']!='OUTPUT' for n in (3,5,6,7,11,12)):raise RuntimeError('Expected preconfigured LCD outputs not present')
            io.write(11,0);io.write(12,0)
            def old():
                for steps in lcd_batches(0,0,args.lcd_text):io.sequence(steps)
            def new():
                for steps in lcd_strobe_batches(0,0,args.lcd_text):io.strobe_sequence(steps)
            old();sample('batch LCD',old,args.samples);new();sample('strobe LCD',new,args.samples)

if __name__=='__main__':main()
