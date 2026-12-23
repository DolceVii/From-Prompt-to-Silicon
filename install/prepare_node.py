"""Offline preparation for a NEW ATmega328P/PB only. Never accesses a COM port or an existing chip."""
from pathlib import Path
import argparse,hashlib,subprocess,secrets,struct,re,json,shutil,sys,os
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from nlp_upload import to_image,load_hex,hex_record
PROFILES={'atmega328p':('size_compact_peer_agent_12k',27964,'0e8b937d37d87404e7e21ef08f4a9c9ffb0398b33799fedb8f5ecdeffcd59834','1E950F'),'atmega328pb':('pb_size_compact_peer_agent_12k',28294,'aa30549c9aafc595e4d199c36e53f61d2d9a49c9327c9a323ac16a03065eeb40','1E9516')}
FLAGS=['-Os','-flto','-mcall-prologues','-mrelax','-fno-ipa-cp','-fno-tree-scev-cprop','-fno-tree-ter','-fno-tree-fre','-fno-tree-coalesce-vars','-DNLP_PHY_DIV=8','-DF_CPU=16000000UL','-ffunction-sections','-fdata-sections','-nostartfiles','-Wl,--gc-sections,--section-start=.text=0x7000,-u,__do_copy_data,-u,__do_clear_bss,-e,__vectors']
def require(c,m):
 if not c:raise ValueError(m)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--mcu',required=True,choices=PROFILES);p.add_argument('--node',required=True,type=int,choices=(1,2,3));p.add_argument('--avr-bin',required=True,type=Path);p.add_argument('--key-file',required=True,type=Path,help='private 16-byte cohort key from keygen');p.add_argument('--out',required=True,type=Path,help='new private directory outside the package/tree');p.add_argument('--new-node-only',action='store_true',required=True);a=p.parse_args()
 out=a.out.resolve();require(not out.exists() and ROOT not in out.parents and out!=ROOT,'Output must be new and outside package');require(not any(x.lower().startswith(('onedrive','dropbox','google drive','icloud')) for x in out.parts),'No synchronized private output');require(not any((x/'.git').exists() for x in out.parents),'Do not use a Git working tree for private output')
 key=a.key_file.read_bytes();require(len(key)==16 and key not in (b'\0'*16,b'\xff'*16),'Invalid cohort key')
 profile,n,sha,signature=PROFILES[a.mcu];app=to_image(ROOT/'firmware'/profile/'application.hex');require(len(app)==n and hashlib.sha256(app).hexdigest()==sha,'Public 12k application mismatch')
 avr=a.avr_bin.resolve();suffix='.exe' if os.name=='nt' else '';tools={x:avr/(x+suffix) for x in ('avr-gcc','avr-objdump','avr-objcopy','avr-size')};require(all(x.is_file() for x in tools.values()),'Required AVR tools missing')
 out.mkdir(parents=True,exist_ok=False)
 for f in ('pack8_verify_fix_fixed12.c','nlp_mac_halfloop.h','polling_start.S'):shutil.copyfile(ROOT/'bootloader'/f,out/f)
 (out/'key.h').write_text('#pragma once\n#define NLP_KEY_BYTES {'+','.join('0x%02x'%i for i in key)+'}\n',encoding='ascii')
 def run(x,*args):
  v=subprocess.run([str(tools[x]),*args],cwd=out,capture_output=True,text=True);require(v.returncode==0,f'{x} failed; check AVR toolchain; no hardware access');return v.stdout
 run('avr-gcc','-mmcu='+a.mcu,*FLAGS,'-o','root.elf','pack8_verify_fix_fixed12.c','polling_start.S');size=run('avr-size','root.elf').splitlines()[-1].split();text,data,bss=map(int,size[:3]);require(text+data==3982 and bss==203,'Unexpected root size: use reviewed AVR toolchain');dis=run('avr-objdump','-d','root.elf');proc=re.search(r'<process>:\n(.*?)(?=\n\s*\n)',dis,re.S);eq=re.search(r'<pageEqual(?:\.constprop\.\d+)?>:\n(.*?)(?=\n\s*\n)',dis,re.S);require(proc and eq and 'lpm' in eq.group(1) and len(re.findall(r'(?:r?call|r?jmp).*<pageEqual(?:\.constprop\.\d+)?>',proc.group(1)))>=2,'Flash verification code not preserved');run('avr-objcopy','-O','ihex','-R','.eeprom','root.elf','root.hex')
 boot=load_hex(out/'root.hex');require(min(boot)==0x7000 and max(boot)<0x8000 and len(boot)==3982,'Boot region invalid');root=bytes(boot.get(i,255) for i in range(0x7000,0x8000));require(root[text:text+16]==key,'Root key consistency check failed');flash=app.ljust(0x7000,b'\xff')+root;require(len(flash)==32768,'Flash length')
 # Initial EEPROM for a new node ONLY. Existing node state/counter must never be replaced with this image.
 uid=secrets.token_bytes(8)
 while uid in (b'\0'*8,b'\xff'*8):uid=secrets.token_bytes(8)
 ee=bytearray(b'\xff'*1024);struct.pack_into('<HH',ee,0,0x4e31,a.node);struct.pack_into('<I',ee,64,0x4e4c5032);ee[68:76]=uid;ee[96:99]=bytes((0xb2,0,0xa5));struct.pack_into('<H',ee,100,0);struct.pack_into('<I',ee,104,0);ee[112:128]=key;struct.pack_into('<HH',ee,960,0,0xffff);ee[964]=0xa5
 (out/'flash.bin').write_bytes(flash);(out/'eeprom.bin').write_bytes(ee);(out/'PRIVATE_IDENTITY.txt').write_text(f'Node {a.node}\nUID {uid.hex().upper()}\nMCU {a.mcu}\nSignature {signature}\nExpected tested fuses FF/D8/FD; lock EF after verified programming.\n',encoding='ascii');require((out/'flash.bin').read_bytes()==flash and (out/'eeprom.bin').read_bytes()==ee,'Output readback mismatch');print('Prepared new-node private Flash and EEPROM. No serial port or ISP accessed. Follow manual verification before programming; never use this on an existing node.')
if __name__=='__main__':
 try:main()
 except Exception as e:raise SystemExit(str(e))
