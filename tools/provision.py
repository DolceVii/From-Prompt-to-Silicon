"""Αρχική προετοιμασία per-node Stage 0. Καμία εγγραφή χωρίς την εντολή install.
Ο πηγαίος κώδικας, το firmware και τα keys δεν κοινοποιούνται στον προγραμματιστή εκτός PC.
"""
import argparse, hashlib, pathlib, secrets, subprocess, sys, time, os
import serial
ROOT=pathlib.Path(__file__).resolve().parents[1]
AVRDUDE=pathlib.Path(os.environ.get('NLP_AVRDUDE_HOME',str(pathlib.Path.home()/'AppData/Local/Arduino15/packages/arduino/tools/avrdude/8.0.0-arduino1')))
MCUS={1:('atmega328pb','m328pb',bytes.fromhex('1e9516')),2:('atmega328p','m328p',bytes.fromhex('1e950f')),3:('atmega328pb','m328pb',bytes.fromhex('1e9516'))}
MEMS={'flash':32768,'eeprom':1024,'signature':3,'lfuse':1,'hfuse':1,'efuse':1,'lock':1}

def directory(node):
    d=ROOT/'private'/f'node{node}'
    d.mkdir(parents=True,exist_ok=True)
    return d

def command(node,port,workspace,args):
    cmd=[str(AVRDUDE/'bin/avrdude.exe'),'-C',str(AVRDUDE/'etc/avrdude.conf'),
         '-p',MCUS[node][1],'-c','stk500v1','-P',port,'-b','19200','-A']+args
    subprocess.run(cmd,cwd=workspace,check=True)
def direct_eeprom(node, port, expected=None):
    """Use STK500 UNIVERSAL SPI EEPROM byte addresses; avoid ArduinoISP page address aliasing."""
    with serial.Serial(port,19200,timeout=2) as ser:
        time.sleep(2);ser.reset_input_buffer()
        def cmd(data,n=0):
            ser.write(bytes(data)+b'\x20');r=ser.read(n+2)
            if len(r)!=n+2 or r[0]!=0x14 or r[-1]!=0x10:
                raise RuntimeError('invalid STK500 reply')
            return r[1:-1]
        cmd([0x30]);cmd([0x50])
        try:
            signature=bytes(cmd([0x56,0x30,0,i,0],1)[0] for i in range(3))
            if signature!=MCUS[node][2]:raise RuntimeError('wrong MCU')
            def read(i):return cmd([0x56,0xa0,i>>8,i&255,0],1)[0]
            actual=bytes(read(i) for i in range(MEMS['eeprom']))
            if expected is not None:
                if len(expected)!=MEMS['eeprom']:raise ValueError('invalid EEPROM image')
                for i,v in enumerate(expected):
                    if actual[i]!=v:
                        cmd([0x56,0xc0,i>>8,i&255,v],1);time.sleep(.012)
                        if read(i)!=v:raise RuntimeError(f'EEPROM byte 0x{i:04x} mismatch')
                actual=bytes(read(i) for i in range(MEMS['eeprom']))
                if actual!=expected:raise RuntimeError('EEPROM full byte-address verification failed')
            return actual
        finally:cmd([0x51])
def read_snapshot(node,port,d,name):
    args=[]
    for mem in MEMS:
        if mem!='eeprom':args+=['-U',f'{mem}:r:{name}_{mem}.bin:r']
    command(node,port,d,args)
    (d/f'{name}_eeprom.bin').write_bytes(direct_eeprom(node,port))
    data={mem:(d/f'{name}_{mem}.bin').read_bytes() for mem in MEMS}
    for mem,size in MEMS.items():
        if len(data[mem])!=size:raise RuntimeError(f'{mem}: {len(data[mem])} instead of {size}')
    if data['signature']!=MCUS[node][2]:raise RuntimeError('wrong MCU')
    return data
def target_boot_fuse(data, allow_change=False):
    """Only known 16 MHz AVR layout; preserve all non-boot fuse bits."""
    if data['lfuse']!=b'\xff':raise RuntimeError('unsupported clock fuse; no write')
    old=data['hfuse'][0]
    if old==0xd8:return 0xd8
    if allow_change and (old&0xf8)==0xd8:return old&0xf8
    raise RuntimeError('unexpected boot fuse layout; use --configure-boot-fuses only on a verified 16 MHz compatible board')

def preflight(node,port,d,allow_change=False):
    backup=d/'recovery'
    backup.mkdir(exist_ok=True)
    # Νέα διαδρομή ανά πραγματική ανάγνωση, όχι overwrite.
    if (backup/'before1_flash.bin').exists():raise RuntimeError('backup already exists; preserve it and verify node identity manually')
    a=read_snapshot(node,port,backup,'before1')
    b=read_snapshot(node,port,backup,'before2')
    if a!=b:raise RuntimeError('two independent reads differ')
    target_boot_fuse(a,allow_change)
    hashes='\n'.join(f'{mem}: {hashlib.sha256(raw).hexdigest()}' for mem,raw in a.items())
    (backup/'verified.txt').write_text(hashes+'\n',encoding='utf-8')
    print('Independent backup verified.')

def initial_eeprom(uid):
    if uid is not None and len(uid)!=10:raise ValueError('UID length')
    e=bytearray(b'\xff'*1024)
    if uid is not None:e[:10]=uid
    rec=bytes(4)+b'\xff'*4+b'\xa5'
    for i in range(4):e[32+9*i:32+9*(i+1)]=rec
    return bytes(e)

def prepare(node,d):
    key_path=d/'key.bin'
    if not key_path.exists():
        with key_path.open('xb') as f:f.write(secrets.token_bytes(16))
    key=key_path.read_bytes()
    if len(key)!=16 or key==bytes(16):raise RuntimeError('invalid per-device key')
    uid=None
    if node==2:
        p=d/'uid.bin'
        if not p.exists():
            with p.open('xb') as f:f.write(secrets.token_bytes(10))
        uid=p.read_bytes()
        if len(uid)!=10 or uid in (bytes(10),b'\xff'*10):raise RuntimeError('bad UID')
    (d/'eeprom_initial.bin').write_bytes(initial_eeprom(uid))
    header=d/'private_key.h'
    if header.exists():raise RuntimeError('unexpected existing private header')
    try:
        with header.open('x',encoding='ascii') as f:
            f.write('#define NLP_KEY_BYTES {'+','.join(f'0x{x:02x}' for x in key)+'}\n')
        subprocess.run(['powershell','-NoProfile','-ExecutionPolicy','Bypass','-File',str(ROOT/'build_boot.ps1'),
                        '-Mcu',MCUS[node][0],'-PrivateKeyHeader',str(header),
                        '-OutputDir',str(d)],cwd=ROOT,check=True)
    finally:
        if header.exists():header.unlink()
    print('Private root prepared; no chip write.')
    if uid:print('Provisioned UID:',(b'\x02'+uid).hex())

def expected_root(path):
    out=bytearray(b'\xff'*32768);eof=False;seen=set()
    for line in pathlib.Path(path).read_text(encoding='ascii').splitlines():
        if not line:continue
        if not line.startswith(':'):raise ValueError('bad root HEX')
        b=bytes.fromhex(line[1:]);n=b[0];addr=int.from_bytes(b[1:3],'big');typ=b[3]
        if len(b)!=n+5 or sum(b)&255 or eof:raise ValueError('bad root record')
        if typ==0:
            if addr<0x7000 or addr+n>0x8000:raise ValueError('root outside BLS')
            for i,v in enumerate(b[4:-1]):
                if addr+i in seen:raise ValueError('overlap')
                seen.add(addr+i);out[addr+i]=v
        elif typ==1:eof=True
        elif typ==3:
            if n!=4 or ((int.from_bytes(b[4:6],'big')<<4)+int.from_bytes(b[6:8],'big'))!=0x7000:raise ValueError('root reset record')
        else:raise ValueError('unsupported root record')
    if not eof or 0x7000 not in seen:raise ValueError('missing root reset')
    return bytes(out)
def install(node,port,d,allow_change=False):
    backup=d/'recovery'
    if not (backup/'verified.txt').exists():raise RuntimeError('no verified backup')
    before={m:(backup/f'before1_{m}.bin').read_bytes() for m in MEMS}
    now=read_snapshot(node,port,backup,'immediate')
    if before!=now:raise RuntimeError('target differs from verified backup')
    target_hfuse=target_boot_fuse(before,allow_change)
    image=f'root_{MCUS[node][0]}.hex'
    if not (d/image).exists() or not (d/'eeprom_initial.bin').exists():raise RuntimeError('root not prepared')
    # Μόνο η ρητή install εντολή φτάνει εδώ. Επαναληπτική επιβεβαίωση flash/EEPROM πριν lock.
    # First erase and install Flash, then program EEPROM in a separate ISP session.
    command(node,port,d,['-e','-U',f'flash:w:{image}:i'])
    direct_eeprom(node,port,(d/'eeprom_initial.bin').read_bytes())
    command(node,port,d,['-U',f'flash:v:{image}:i'])
    if before['hfuse'][0]!=target_hfuse:
        command(node,port,d,['-U',f'hfuse:w:0x{target_hfuse:02x}:m'])
    r=read_snapshot(node,port,backup,'installed')
    if r['lfuse']!=before['lfuse'] or r['hfuse']!=bytes([target_hfuse]) or r['efuse']!=before['efuse']:
        raise RuntimeError('fuses changed; stop')
    if r['flash']!=expected_root(d/image):raise RuntimeError('Flash readback not identical')
    if r['eeprom']!=(d/'eeprom_initial.bin').read_bytes():raise RuntimeError('EEPROM verification failed')
    # Stage0 προστατεύεται από SPM και LPM εφαρμογής· ISP παραμένει για έσχατη ανάκτηση.
    command(node,port,d,['-U','lock:w:0xcf:m'])
    command(node,port,backup,['-U','lock:r:final_lock.bin:r'])
    if (backup/'final_lock.bin').read_bytes()[0]&0x3f!=0x0f:raise RuntimeError('lock not verified')
    print('Initial root and EEPROM verified; normal OTA now possible. Stage1 and app still to install via OTA.')

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--node',type=int,choices=[1,2,3],required=True)
    a.add_argument('--port')
    a.add_argument('action',choices=['prepare','backup','install'])
    a.add_argument('--confirm-node',type=int)
    a.add_argument('--configure-boot-fuses',action='store_true',help='Opt in to the 4 KiB boot section and BOOTRST on a verified compatible 16 MHz AVR')
    args=a.parse_args();d=directory(args.node)
    if args.action=='prepare':prepare(args.node,d)
    else:
        if not args.port:raise SystemExit('--port required')
        if args.action=='backup':preflight(args.node,args.port,d,args.configure_boot_fuses)
        else:
            if args.confirm_node!=args.node:raise SystemExit('explicit matching --confirm-node required')
            install(args.node,args.port,d,args.configure_boot_fuses)
if __name__=='__main__':main()
