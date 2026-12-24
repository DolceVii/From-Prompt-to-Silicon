"""Temporary link-speed qualification. No permanent rate or bootloader changes."""
import argparse,json,random,struct,time,serial
from updater import Link,make_frame
PROBE=0x20
BUS_RATE=0x21
USB_RATE=0x22

def echo(link,uid,payload,timeout):
    link.serial.write(make_frame(PROBE,uid,payload));link.serial.flush()
    for op,src,data in link.listen(time.monotonic()+timeout):
        if op==PROBE|0x80 and src==uid and data==payload:return True
    return False

def check(link,uid,number,size,timeout,seed):
    rng=random.Random(seed);passed=0;t=time.monotonic()
    for i in range(number):
        payload=struct.pack('<HH',seed,i)+rng.randbytes(size-4)
        passed+=echo(link,uid,payload,timeout)
    return {'ok':passed,'sent':number,'seconds':round(time.monotonic()-t,3),'payload_bytes':size}

def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('--port',required=True);a.add_argument('--gateway',required=True);a.add_argument('--remote',nargs='+',required=True);a.add_argument('--out',required=True);args=a.parse_args()
    gateway=bytes.fromhex(args.gateway);remotes=[bytes.fromhex(x) for x in args.remote];results={'usb':[],'bus':[]}
    with serial.Serial(args.port,250000,timeout=.015,write_timeout=1) as s:
        time.sleep(2);l=Link(s);found=l.discover(3);assert all(found.get(u.hex())=='application' for u in [gateway]+remotes),found
        for baud,div in [(250000,7),(500000,3),(1000000,1),(2000000,0)]:
            data=bytes([div]);s.write(make_frame(USB_RATE,gateway,data));s.flush();ok=False
            for op,src,p in l.listen(time.monotonic()+.06):
                if op==USB_RATE|0x80 and src==gateway and p==data:ok=True;break
            time.sleep(.15);s.baudrate=baud;l.decoder.buf.clear();s.reset_input_buffer()
            res=check(l,gateway,30,64,.1,div+100);res.update(baud=baud,switch_ack=ok);results['usb'].append(res);print('USB',res,flush=True)
            time.sleep(12.1);s.baudrate=250000;l.decoder.buf.clear();s.reset_input_buffer();assert echo(l,gateway,b'recovery',.4),'USB fallback failed'
        for baud in (12000,24000,36000,48000,64000,80000,100000):
            ticks=round(16000000/baud);s.write(make_frame(BUS_RATE,bytes(11),struct.pack('<H',ticks)));s.flush();time.sleep(.35)
            row={'baud':round(16000000/ticks),'links':{}}
            for n,uid in enumerate(remotes):row['links'][uid.hex()]=check(l,uid,12,48,.24,1000+n)
            results['bus'].append(row);print('BUS',row,flush=True)
            time.sleep(12.2);found=l.discover(3);assert all(found.get(u.hex())=='application' for u in [gateway]+remotes),'BUS fallback failed '+str(found)
        print('Baseline restored:',l.discover(3),flush=True)
    from pathlib import Path
    Path(args.out).write_text(json.dumps(results,indent=2),encoding='utf-8')
if __name__=='__main__':main()
