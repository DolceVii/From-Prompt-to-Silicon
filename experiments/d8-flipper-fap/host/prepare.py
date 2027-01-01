"""Prepare authenticated test-file frames offline. No serial or execution API."""
import argparse,binascii,hashlib,hmac,json,pathlib,secrets,struct
OP=0x78;UID=b'FAPTEST-RX1';DOMAIN=b'D8FAP1';CHUNK=80;MAX=262144

def frame(payload):
    body=bytes([OP])+UID+payload
    if not 12<=len(body)<=158:raise ValueError('frame size')
    data=bytes([len(body)])+body
    return b'\xd5'+data+struct.pack('<H',binascii.crc_hqx(data,0xffff))

def signed(pair,payload):
    return frame(payload+hmac.digest(pair[:32],DOMAIN+payload,'sha256'))

def frames(data,pair):
    if len(pair)!=48:raise ValueError('pair must be 48 bytes')
    if not 4<=len(data)<=MAX or data[:4]!=b'\x7fELF':raise ValueError('expected bounded ELF-format FAP')
    nonce=pair[32:]
    yield signed(pair,b'\x01'+nonce+struct.pack('<I',len(data))+hashlib.sha256(data).digest())
    for off in range(0,len(data),CHUNK):
        part=data[off:off+CHUNK]
        yield signed(pair,b'\x02'+nonce+struct.pack('<IB',off,len(part))+part)
    yield signed(pair,b'\x03'+nonce)

def prepare(source,out,rounds=3):
    source=pathlib.Path(source);out=pathlib.Path(out)
    if source.suffix.lower()!='.fap' or not 1<=rounds<=5:raise ValueError('expected .fap file and 1-5 rounds')
    if source.stat().st_size>MAX:raise ValueError('FAP too large')
    data=source.read_bytes();pair=secrets.token_bytes(48);encoded=b''.join(frames(data,pair))
    out.mkdir(exist_ok=False)
    # Pair is a local, single-transfer secret. Never share it or store it in a repository.
    (out/'pair.bin').write_bytes(pair);(out/'frames.bin').write_bytes(encoded*rounds)
    info={'file_bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'rounds':rounds,'frames_per_round':(len(data)+CHUNK-1)//CHUNK+2,'transport':'offline only'}
    (out/'manifest.json').write_text(json.dumps(info,indent=2)+'\n',encoding='utf-8');return info

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('fap');p.add_argument('output');p.add_argument('--rounds',type=int,default=3);a=p.parse_args();print(json.dumps(prepare(a.fap,a.output,a.rounds)))
if __name__=='__main__':main()
