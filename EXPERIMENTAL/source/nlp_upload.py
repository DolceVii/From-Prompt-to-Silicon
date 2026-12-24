"""Pure Intel HEX/CRC compatibility module. OTA, keys, signing and deployment excluded."""
import pathlib,binascii
LIMIT=0x7000
def crc16(data):return binascii.crc_hqx(data,0xFFFF)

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


def upload(*args,**kwargs):raise PermissionError("OTA deployment not included in this experimental source package")
