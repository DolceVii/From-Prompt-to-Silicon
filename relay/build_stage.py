"""Δημιουργία ιδιωτικού πακέτου relay για συγκεκριμένο δίκτυο NLP-BUS.
Δεν ανοίγει θύρα USB, δεν προγραμματίζει συσκευή και δεν εκτυπώνει κλειδιά.
Η προεπιλογή --plan-only δεν διαβάζει καν το κλειδί.
"""
from pathlib import Path
import argparse, subprocess, sys, shutil, struct, json, hashlib, binascii
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
from nlp_upload import to_image,nlp_mac,crc16
try:
    from .relay_floor import resolve_floor
except ImportError:
    from relay_floor import resolve_floor

FILES=('generic_relay.c','generic_relay_base.inc','relay_sender.c','relay_store.c','relay_journal.c','nlp_mac.h')
MCUS=('atmega328p','atmega328pb')
APP_LIMIT=28672
RECORD_BYTES=140

def require(condition,message):
    if not condition:raise ValueError(message)

def choose_split(primary_pages,fallback_pages,writer_mcu,store_mcu):
    # Συντηρητικά περιθώρια βασισμένα στα μετρημένα μεγέθη του δοκιμαστικού relay.
    w=11542 if writer_mcu=='atmega328pb' else 11466;s=5684
    opts=[]
    for remote in range(1,primary_pages+1):
        left=APP_LIMIT-w-1024-(primary_pages-remote+fallback_pages)*RECORD_BYTES
        right=APP_LIMIT-s-1024-remote*RECORD_BYTES
        if min(left,right)>=0:opts.append((min(left,right),-remote,remote))
    require(bool(opts),'Η εικόνα δεν χωρά με τοπικό εφεδρικό πρόγραμμα και δύο βοηθούς.')
    return max(opts)[2]

def signed_records(image,counter,uid,key):
    crc=binascii.crc32(image)&0xffffffff
    manifest=nlp_mac(key,uid+struct.pack('>HHI',counter,len(image),crc))
    records=[]
    for i in range((len(image)+127)//128):
        page=image[i*128:i*128+128].ljust(128,b'\xff')
        tag=nlp_mac(key,uid+struct.pack('>HH',counter,i)+page)
        raw=struct.pack('>H',i)+page+tag
        records.append(raw+struct.pack('>H',crc16(raw)))
    return crc,manifest,records

def generate(root,roles,uids,primary,backup,counter,key,split,mcus,expected_floor=None):
    require(len(set(roles))==len(set(uids))==3,'Χρειάζονται τρεις διαφορετικές ταυτότητες.')
    require(all(1<=n<65534 for n in roles) and all(len(u)==8 for u in uids),'Μη έγκυρα ID/UID.')
    floor=resolve_floor(counter,expected_floor)
    require(2<=len(primary)<=APP_LIMIT and 2<=len(backup)<=APP_LIMIT,'Εικόνα εκτός τμήματος εφαρμογής.')
    t,w,s=roles;tu,wu,su=uids
    pc,pm,pr=signed_records(primary,counter,tu,key);fc,fm,fr=signed_records(backup,counter+1,tu,key)
    require(1<=split<=len(pr),'Μη έγκυρη κατανομή σελίδων.')
    bind=struct.pack('>HHH',t,w,s)+tu+wu+su+struct.pack('>HIHHIH',len(primary),pc,counter,len(backup),fc,counter+1)+struct.pack('>H',floor)+pm+fm
    digest=hashlib.sha256(bind+b''.join(pr+fr)).digest()[:8]
    for name in FILES:shutil.copyfile(HERE/name,root/name)
    def csv(v):return ','.join('0x%02x'%x for x in v)
    header=f'''#define TARGET_ID {t}\n#define WRITER_ID {w}\n#define STORAGE_ID {s}\n#define PRIMARY_LENGTH {len(primary)}\n#define PRIMARY_CRC 0x{pc:08x}UL\n#define PRIMARY_COUNTER {counter}\n#define EXPECTED_FLOOR {floor}\n#define PRIMARY_PAGES {len(pr)}\n#define FALLBACK_LENGTH {len(backup)}\n#define FALLBACK_CRC 0x{fc:08x}UL\n#define FALLBACK_COUNTER {counter+1}\n#define FALLBACK_PAGES {len(fr)}\n#define REMOTE_PAGES {split}\n#define PLAN_SHORT 0x{digest[:4].hex()}UL\n'''
    for name,x in [('stage_target_uid',tu),('stage_writer_uid',wu),('stage_storage_uid',su),('stage_plan',digest),('stage_primary_manifest',pm),('stage_fallback_manifest',fm)]:
        header+=f'static const uint8_t {name}[8] PROGMEM={{{csv(x)}}};\n'
    for role,data in ((1,b''.join(pr[split:]+fr)),(2,b''.join(pr[:split]))):
        header+=f'#if ROLE=={role}\nstatic const uint8_t stage_records[{len(data)}] PROGMEM={{\n'+'\n'.join(csv(data[i:i+24])+',' for i in range(0,len(data),24))+'\n};\n#endif\n'
    (root/'generic_stage.h').write_text(header,encoding='ascii')
    meta={'target':t,'writer':w,'storage':s,'uids':{str(n):u.hex().upper() for n,u in zip(roles,uids)},'mcus':dict(zip(map(str,roles),mcus)),'length':len(primary),'crc':pc,'counter':counter,'expected_floor':floor,'pages':len(pr),'fallback_length':len(backup),'fallback_crc':fc,'fallback_counter':counter+1,'fallback_pages':len(fr),'remote_pages':split,'plan':digest.hex()}
    return meta

def executable(tool,bin_dir):
    return str(Path(bin_dir)/tool) if bin_dir else tool

def run(cmd,cwd):
    subprocess.run(cmd,cwd=cwd,check=True)

def compile_role(root,role,node,mcu,bin_dir):
    name='writer' if role==1 else 'storage'
    run([executable('avr-gcc',bin_dir),'-mmcu='+mcu,'-DPEER_NODE='+str(node),'-DROLE='+str(role),'-DF_CPU=16000000UL','-Os','-std=gnu11','-ffunction-sections','-fdata-sections','-mcall-prologues','-mrelax','-Wl,--gc-sections','-o',name+'.elf','generic_relay.c','relay_store.c','relay_sender.c','relay_journal.c'],root)
    size=subprocess.check_output([executable('avr-size',bin_dir),name+'.elf'],cwd=root,text=True).splitlines()[-1].split()
    text,data,bss=map(int,size[:3]);require(text+data<=APP_LIMIT and data+bss<=1536,'Το πρόγραμμα βοηθού δεν χωρά στη μνήμη.')
    run([executable('avr-objcopy',bin_dir),'-O','ihex','-R','.eeprom',name+'.elf',name+'.application.hex'],root)
    hx=root/(name+'.application.hex');require(len(to_image(hx))<=APP_LIMIT,'HEX εκτός τμήματος εφαρμογής.')
    return hashlib.sha256(hx.read_bytes()).hexdigest(),text+data,data+bss

def build_fallback(root,mcu,bin_dir):
    shutil.copyfile(HERE/'emergency_gateway.c',root/'emergency_gateway.c')
    shutil.copyfile(HERE/'nlp_mac.h',root/'nlp_mac.h')
    run([executable('avr-gcc',bin_dir),'-mmcu='+mcu,'-DF_CPU=16000000UL','-Os','-std=gnu11','-ffunction-sections','-fdata-sections','-mcall-prologues','-mrelax','-Wl,--gc-sections','-o','emergency.elf','emergency_gateway.c'],root)
    run([executable('avr-objcopy',bin_dir),'-O','ihex','-R','.eeprom','emergency.elf','emergency.application.hex'],root)
    return to_image(root/'emergency.application.hex')

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    for role in ('target','writer','storage'):
        p.add_argument('--'+role+'-id',type=int,required=True);p.add_argument('--'+role+'-uid',required=True);p.add_argument('--'+role+'-mcu',choices=MCUS,required=True)
    p.add_argument('--primary',type=Path,required=True);p.add_argument('--counter',type=int,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--expected-floor',type=int,help='Ακριβής υφιστάμενος μετρητής στόχου (προεπιλογή counter-1).');p.add_argument('--avr-bin');p.add_argument('--key-file',type=Path);p.add_argument('--remote-pages',type=int);p.add_argument('--plan-only',action='store_true')
    a=p.parse_args(argv);roles=(a.target_id,a.writer_id,a.storage_id);uids=tuple(bytes.fromhex(u) for u in (a.target_uid,a.writer_uid,a.storage_uid));mcus=(a.target_mcu,a.writer_mcu,a.storage_mcu)
    require(len(set(roles))==len(set(uids))==3 and all(1<=n<65534 for n in roles) and all(len(u)==8 for u in uids),'Μη έγκυρες ή διπλές ταυτότητες.')
    floor=resolve_floor(a.counter,a.expected_floor)
    primary=to_image(a.primary);require(2<=len(primary)<=APP_LIMIT,'Μη έγκυρο HEX εφαρμογής.')
    out=a.output.resolve();require(out!=ROOT and ROOT not in out.parents,'Ο ιδιωτικός φάκελος πρέπει να βρίσκεται εκτός του αποθετηρίου Git.')
    require(not out.exists(),'Ο φάκελος εξόδου πρέπει να είναι νέος.')
    out.mkdir(parents=True)
    backup=build_fallback(out,mcus[0],a.avr_bin)
    pn=(len(primary)+127)//128;fn=(len(backup)+127)//128
    split=a.remote_pages or choose_split(pn,fn,mcus[1],mcus[2])
    require(1<=split<=pn,'Μη έγκυρος αριθμός απομακρυσμένων σελίδων.')
    print(f'Κύρια εικόνα: {pn} σελίδες, απομακρυσμένες: {split}, τοπικές: {pn-split}, εφεδρικές: {fn}.')
    print(f'Αναμενόμενος μετρητής στόχου: {floor}. Κύρια εικόνα: {a.counter}. Εφεδρική: {a.counter+1}.')
    if a.plan_only:return
    require(a.key_file is not None,'Απαιτείται το τοπικό κλειδί --key-file.')
    key=a.key_file.read_bytes();require(len(key)==16,'Το κλειδί πρέπει να είναι 16 byte.')
    try:meta=generate(out,roles,uids,primary,backup,a.counter,key,split,mcus,expected_floor=floor)
    finally:del key
    for role,node,mcu in ((1,roles[1],mcus[1]),(2,roles[2],mcus[2])):
        name='writer' if role==1 else 'storage';sha,flash,sram=compile_role(out,role,node,mcu,a.avr_bin);meta[name+'_hex_sha256']=sha
        print(f'{name}: flash {flash}/{APP_LIMIT}, στατική SRAM {sram}/2048.')
    (out/'metadata.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
    print('Το ιδιωτικό πακέτο είναι έτοιμο. Μην το αναρτήσετε στο GitHub.')
if __name__=='__main__':main()
