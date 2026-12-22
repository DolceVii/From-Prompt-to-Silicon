#!/usr/bin/env python3
"""NLP-BUS v0.2 — key provisioning, Intel HEX merge, experimental bus updater."""
import argparse
from contextlib import nullcontext
import binascii
import pathlib
import secrets
import struct
import time
import zlib
from nlp_ota_pipeline import PipelineTransport

LIMIT = 0x7000
ENTER, BEGIN, AUTH_LO, AUTH_HI, DATA, PAGE_LO, PAGE_HI, FINISH, ACK, ERROR = range(30, 40)
ENTER_LO, ENTER_HI = 42,43
BURST, QUERY = 44,45
BURST_MASK=(1<<22)-1
MASK=0xFFFFFFFF

def xtea(a,b,k):
    total=0
    for _ in range(32):
        a=(a+((((b<<4)^(b>>5))+b)^(total+k[total&3])))&MASK
        total=(total+0x9E3779B9)&MASK
        b=(b+((((a<<4)^(a>>5))+a)^(total+k[(total>>11)&3])))&MASK
    return a,b

def nlp_mac(key,data):
    if len(key)!=16: raise ValueError("16-byte key required")
    k=struct.unpack(">4I",key);a,b=xtea(0x4E4C5032,len(data),k)
    for i in range(0,len(data),8):
        x,y=struct.unpack(">2I",data[i:i+8].ljust(8,b"\0"))
        a,b=xtea(a^x,b^y,k)
    return struct.pack(">2I",a,b)

def crc16(data): return binascii.crc_hqx(data,0xFFFF)

def packet(kind,src,dst,seq,arg=0,aux=0,value=b"\0"*4):
    assert isinstance(value,bytes) and len(value)==4
    b=struct.pack(">HBBHBHH",src,2,kind,dst,seq,arg,aux)+value
    assert len(b)==15
    return b+struct.pack(">H",crc16(b))

def valid(b): return len(b)==17 and b[2]==2 and crc16(b[:15])==int.from_bytes(b[15:17],"big")

def load_hex(path):
    addresses={};base=0;ended=False
    for number,line in enumerate(pathlib.Path(path).read_text().splitlines(),1):
        line=line.strip()
        if not line: continue
        if ended or not line.startswith(":"): raise ValueError(f"{path}:{number}: invalid record")
        b=bytes.fromhex(line[1:])
        if len(b)<5 or len(b)!=b[0]+5 or sum(b)&255: raise ValueError(f"{path}:{number}: invalid checksum")
        count=b[0];offset=int.from_bytes(b[1:3],"big");kind=b[3];data=b[4:4+count]
        if kind==0:
            for i,v in enumerate(data):
                a=base+offset+i
                if a in addresses and addresses[a]!=v: raise ValueError("Conflicting HEX records")
                addresses[a]=v
        elif kind==1:
            if count!=0: raise ValueError("Invalid EOF")
            ended=True
        elif kind in (2,4):
            if count!=2: raise ValueError("Invalid base")
            base=int.from_bytes(data,"big")<<(4 if kind==2 else 16)
        elif kind not in (3,5): raise ValueError(f"Unknown record: {kind}")
    if not ended or not addresses: raise ValueError("Missing EOF or empty HEX")
    return addresses

def to_image(path):
    a=load_hex(path)
    if min(a)!=0 or max(a)>=LIMIT: raise ValueError("Application must lie inside 0x0000–0x6FFF")
    img=bytearray(b"\xff"*(max(a)+1))
    for k,v in a.items(): img[k]=v
    if len(img)<2 or img[:2]==b"\xff\xff": raise ValueError("Empty reset vector")
    return bytes(img)

def hex_record(addr,kind,data=b""):
    b=bytes([len(data)])+addr.to_bytes(2,"big")+bytes([kind])+data
    return ":"+(b+bytes([(-sum(b))&255])).hex().upper()

def merge(args):
    a=load_hex(args.app); b=load_hex(args.boot)
    if min(a)!=0 or max(a)>=LIMIT or min(b)!=LIMIT or max(b)>=0x8000: raise ValueError("Application/bootloader ranges invalid")
    a.update(b);out=[]
    for base in range(0,0x8000,16):
        if any(i in a for i in range(base,base+16)):
            out.append(hex_record(base,0,bytes(a.get(i,255) for i in range(base,base+16))))
    out.append(hex_record(0,1))
    pathlib.Path(args.out).write_text("\n".join(out)+"\n")
    print("Combined ISP HEX:",args.out)

def keygen(args):
    out=pathlib.Path(args.out);out.mkdir(parents=True,exist_ok=True)
    keyfile=out/"nlp.key";header=out/"key.h"
    if keyfile.exists() or header.exists(): raise ValueError("Refusing to overwrite an existing key")
    key=secrets.token_bytes(16)
    with keyfile.open("xb") as f:f.write(key)
    try: keyfile.chmod(0o600)
    except OSError: pass
    header.write_text("#pragma once\n#define NLP_KEY_BYTES {"+",".join(f"0x{x:02X}" for x in key)+"}\n")
    print("Created private key files. Back them up securely; do not share or commit them.")

class Rejected(RuntimeError):
    def __init__(self,kind,code):
        self.code=code;super().__init__(f"Target rejected kind {kind}: error {code}")

def upload(args):
    progress=getattr(args,"progress",print)
    img=to_image(args.hex);key=pathlib.Path(args.key).read_bytes();uid=bytes.fromhex(args.uid)
    if len(uid)!=8 or len(key)!=16 or not (1<=args.counter<=65534): raise ValueError("Invalid UID, key or counter")
    if not (1<=args.bridge<=65533 and 1<=args.target<=65533 and args.bridge!=args.target): raise ValueError("Distinct bridge and target required")
    differential=bool(getattr(args,"differential",False))
    pipeline_window=int(getattr(args,"pipeline_window",0))
    if not 0<=pipeline_window<=4:raise ValueError("pipeline window must be 0..4")
    fast=bool(getattr(args,"fast",False)) or differential or bool(pipeline_window)
    crc=zlib.crc32(img)&0xFFFFFFFF;pages=(len(img)+127)//128
    manifest=uid+struct.pack(">HHI",args.counter,len(img),crc)
    tag=nlp_mac(key,manifest)
    progress(f"Image: {len(img)} bytes, {pages} pages, CRC32 {crc:08X}; prototype update can take many minutes.")
    if args.dry_run:return
    serial_port=getattr(args,"serial_port",None)
    if serial_port is None:
        import serial
        connection=serial.Serial(args.port,115200,timeout=.25,write_timeout=2)
    else:
        connection=nullcontext(serial_port)
    seq=0
    with connection as port:
        if serial_port is None:
            time.sleep(3)  # USB may reset Arduino
            if pipeline_window:port.reset_input_buffer() # clean startup banner, exclusive serial user
        transport=PipelineTransport(port,pipeline_window) if pipeline_window else None
        if transport:progress(f"Experimental admission-gated OTA window={pipeline_window}; keep gateway exclusive")
        def send(kind,arg=0,aux=0,value=b"\0"*4):
            nonlocal seq
            seq=(seq+1)&255
            raw=packet(kind,args.bridge,args.target,seq,arg,aux,value)
            if transport:
                def match(b):
                    return valid(b) and int.from_bytes(b[:2],"big")==args.target and int.from_bytes(b[4:6],"big")==args.bridge and b[6]==seq and b[7]==kind and b[3] in (ACK,ERROR)
                b=transport.send_control(raw,match,finish=kind==FINISH,progress=progress)
                if b[3]==ERROR:raise Rejected(kind,b[8])
                return b
            for attempt in range(4):
                port.write(b"FW RAW "+raw.hex().upper().encode()+b"\n")
                end=time.monotonic()+(2 if kind==FINISH else 5)
                while time.monotonic()<end:
                    line=port.readline().decode("ascii",errors="replace").strip()
                    if not line.startswith("FW RX "): continue
                    try:b=bytes.fromhex(line[6:])
                    except ValueError:continue
                    if not valid(b) or int.from_bytes(b[:2],"big")!=args.target or int.from_bytes(b[4:6],"big")!=args.bridge or b[6]!=seq or b[7]!=kind: continue
                    if b[3]==ERROR: raise Rejected(kind,b[8])
                    if b[3]==ACK:return b
                if attempt<3: progress(f"Retry kind={kind} seq={seq}, attempt={attempt+2}")
            raise TimeoutError(f"No ACK from node {args.target}, kind={kind}. Keep power on and repeat with the same counter if recovery is needed.")
        def burst(arg,chunk):
            nonlocal seq
            seq=(seq+1)&255
            chunk=chunk.ljust(6,b"\xff")
            raw=packet(BURST,args.bridge,args.target,seq,arg,int.from_bytes(chunk[:2],"big"),chunk[2:])
            cmd=b"FW RAW "+raw.hex().upper().encode()+b"\n"
            for attempt in range(4):
                port.write(cmd)
                end=time.monotonic()+1.5
                while time.monotonic()<end:
                    line=port.readline().decode("ascii",errors="replace").strip()
                    if line==f"FW TX OK {seq}":return
                    if line.startswith("FW INVALID"):raise RuntimeError("Bridge firmware does not support Fast OTA")
                if attempt<3:progress(f"Bridge TX retry seq={seq}, attempt={attempt+2}")
            raise TimeoutError("Bridge did not confirm transmission; keep power on")
        def pipeline_bursts(page,data,missing):
            nonlocal seq
            raws=[]
            for slot in range(22):
                if missing & (1<<slot):
                    seq=(seq+1)&255
                    chunk=data[slot*6:slot*6+6].ljust(6,b"\xff")
                    raws.append(packet(BURST,args.bridge,args.target,seq,page*128+slot*6,int.from_bytes(chunk[:2],"big"),chunk[2:]))
            transport.send_bursts(raws)
        reply=send(ENTER)
        if reply[8]==1:
            enter_tag=nlp_mac(key,uid+reply[11:15]+struct.pack(">H",args.bridge)+b"ENTR")
            send(ENTER_LO,value=enter_tag[:4]);send(ENTER_HI,value=enter_tag[4:])
        time.sleep(.6)
        if fast:
            # Read-only bootloader capability probe before invalidating the old application.
            send(QUERY,0xFFFF)
            progress("Fast OTA capability confirmed")
            if differential:
                send(QUERY,0xFFFE)
                progress("Differential OTA capability confirmed")
        send(BEGIN,len(img),args.counter,crc.to_bytes(4,"big"))
        send(AUTH_LO,value=tag[:4]);send(AUTH_HI,value=tag[4:])
        skipped=0
        def query_page(page,crc_hint=None):
            b=send(QUERY,page if crc_hint is None else 0x8000|page,0 if crc_hint is None else crc_hint)
            if transport and int.from_bytes(b[9:11],"big")!=page:raise RuntimeError("Unexpected page counter in QUERY response: stop, keep power on")
            return int.from_bytes(b[11:15],"big")
        def commit_page(page,tag):
            send(PAGE_LO,page,value=tag[:4]);b=send(PAGE_HI,page,value=tag[4:])
            if transport and int.from_bytes(b[9:11],"big")!=page+1:raise RuntimeError("Page commit counter mismatch: stop, keep power on")
        def fill(page,data,bitmap):
            for attempt in range(4):
                if bitmap & ~BURST_MASK:raise RuntimeError("Invalid page bitmap")
                missing=BURST_MASK^bitmap
                if not missing:return
                if attempt:progress(f"Page {page+1}: retransmitting {missing.bit_count()} missing chunks")
                if transport:pipeline_bursts(page,data,missing)
                else:
                    for slot in range(22):
                        if missing & (1<<slot):burst(page*128+slot*6,data[slot*6:slot*6+6])
                bitmap=query_page(page)
            if bitmap!=BURST_MASK:raise TimeoutError(f"Page {page+1}: incomplete after retries")
        for page in range(pages):
            data=img[page*128:(page+1)*128].ljust(128,b"\xff")
            same=False
            if fast:
                bitmap=query_page(page,crc16(data) if differential else None)
                same=differential and bitmap==BURST_MASK
                fill(page,data,bitmap)
            else:
                for offset in range(0,128,4):send(DATA,page*128+offset,value=data[offset:offset+4])
            tag=nlp_mac(key,uid+struct.pack(">HH",args.counter,page)+data)
            try:
                commit_page(page,tag)
            except Rejected as exc:
                if not same or exc.code!=3:raise
                # A CRC16 match is only a hint. Failed MAC requires full data transfer.
                same=False
                fill(page,data,query_page(page))
                commit_page(page,tag)
            skipped+=int(same)
            progress(f"Verified page {page+1}/{pages}"+(" (unchanged)" if same else ""))
        if differential:progress(f"Differential OTA: {skipped}/{pages} unchanged pages")
        finish_reply=send(FINISH,args.counter)
        if transport and int.from_bytes(finish_reply[9:11],"big")!=pages:raise RuntimeError("Final page counter mismatch; keep power on and verify target")
        if transport:progress(f"Pipeline peak outstanding gateway frames: {transport.peak_pending}")
        progress("Target acknowledged final image verification; wait for its rejoin.")

def main():
    parser=argparse.ArgumentParser(description=__doc__);cmd=parser.add_subparsers(dest="command",required=True)
    k=cmd.add_parser("keygen");k.add_argument("--out",required=True);k.set_defaults(run=keygen)
    m=cmd.add_parser("merge");m.add_argument("--app",required=True);m.add_argument("--boot",required=True);m.add_argument("--out",required=True);m.set_defaults(run=merge)
    u=cmd.add_parser("upload")
    for f in ("port","uid","key","hex"):u.add_argument("--"+f,required=True)
    for f in ("bridge","target","counter"):u.add_argument("--"+f,required=True,type=int)
    u.add_argument("--fast",action="store_true");u.add_argument("--differential",action="store_true");u.add_argument("--dry-run",action="store_true");u.set_defaults(run=upload)
    u.add_argument("--pipeline-window",type=int,choices=range(5),default=0,help="EXPERIMENTAL: 0 legacy (default), 1 admission gated serial, 2..4 bounded pending frames; implies --fast")
    a=parser.parse_args();a.run(a)
if __name__=="__main__":main()
