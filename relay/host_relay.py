"""Ελεγχόμενη εκτέλεση αναβάθμισης του κόμβου USB μέσω δύο βοηθών.
Απαιτεί ρητή επιλογή --execute και αποδοχή πιθανής φυσικής ανάκτησης ISP.
Οι εικόνες stage παραμένουν ιδιωτικές. Δεν αλλάζει ο φυσικός bootloader.
"""
from pathlib import Path
import argparse, sys, json, struct, time, types, hashlib, re
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
from nlp_agent import Agent
from nlp_upload import upload,to_image,nlp_mac
from nlp_batch import frame,parse
from nlp_io import IO,Op
try:
    from .relay_floor import resolve_floor
except ImportError:
    from relay_floor import resolve_floor

def require(c,msg):
    if not c:raise RuntimeError(msg)

def auth_message(m,n):
    t,w,s=m['target'],m['writer'],m['storage']
    return b'RLY2'+b''.join(bytes.fromhex(m['uids'][str(x)]) for x in (t,w,s))+struct.pack('>HHHHIHHIH',t,w,s,m['length'],m['crc'],m['counter'],m['fallback_length'],m['fallback_crc'],m['fallback_counter'])+bytes.fromhex(m['plan'])+struct.pack('>I',n)

def validate_meta(m):
    t,w,s=(m[x] for x in ('target','writer','storage'))
    require(len({t,w,s})==3 and all(type(x)==int and 1<=x<65534 for x in (t,w,s)),'Διπλό ή άκυρο ID.')
    us=[bytes.fromhex(m['uids'][str(n)]) for n in (t,w,s)]
    require(len(set(us))==3 and all(len(u)==8 for u in us),'Διπλά ή άκυρα UID.')
    require(all(m['mcus'][str(n)] in ('atmega328p','atmega328pb') for n in (t,w,s)),'Μη υποστηριζόμενος MCU.')
    require(2<=m['length']<=28672 and 2<=m['fallback_length']<=28672,'Μήκος εκτός εφαρμογής.')
    require(m['pages']==(m['length']+127)//128 and m['fallback_pages']==(m['fallback_length']+127)//128,'Λανθασμένος αριθμός σελίδων.')
    require(1<=m['remote_pages']<=m['pages'] and 1<=m['counter']<65534 and m['fallback_counter']==m['counter']+1,'Λανθασμένη κατανομή ή μετρητής.')
    resolve_floor(m['counter'],m['expected_floor'] if 'expected_floor' in m else None)
    if 'expected_floor' in m:require(type(m['expected_floor']) is int,'Μη έγκυρος αναμενόμενος μετρητής.')
    require(len(bytes.fromhex(m['plan']))==8 and len(auth_message(m,1))==62,'Μη έγκυρο σχέδιο.')
    return t,w,s

def validate_stage_floor(stage,m,requested=None):
    floor=resolve_floor(m['counter'],m.get('expected_floor'))
    if requested is not None:
        require(resolve_floor(m['counter'],requested)==floor,'Ο αναμενόμενος μετρητής CLI δεν συμφωνεί με το πακέτο.')
    header=stage/'generic_stage.h'
    if header.is_file():
        text=header.read_text(encoding='ascii')
        matches=re.findall(r'^#define EXPECTED_FLOOR ([0-9]+)\s*$',text,re.M)
        require(len(matches)==(1 if 'expected_floor' in m else 0),'Ασυμφωνία έκδοσης metadata και stage header.')
        if matches:
            require(int(matches[0])==floor,'Ασυμφωνία αναμενόμενου μετρητή και stage header.')
            plans=re.findall(r'static const uint8_t stage_plan\[8\] PROGMEM=\{([^}]+)\};',text)
            require(len(plans)==1,'Λείπει η ταυτότητα σχεδίου από το stage header.')
            require(bytes(int(x,16) for x in plans[0].split(','))==bytes.fromhex(m['plan']),'Ασυμφωνία plan digest και stage header.')
    else:require('expected_floor' not in m,'Λείπει το header του νέου ιδιωτικού stage.')
    return floor


class RelayHost:
    def __init__(self,port,m,key,stop):
        raise RuntimeError('Legacy relay runtime is disabled in this v27/v28 source release; no COM opened. Use the archived verified v17 release.')
        self.port=port;self.m=m;self.key=key;self.stop=stop;self.t,self.w,self.s=validate_meta(m);self.seq=0;self.tick=0x790000;self.a=Agent(port,allow_write=True);self.armed=False
    def close(self):self.a.close()
    def reconnect(self):self.close();time.sleep(5);self.a=Agent(self.port,allow_write=True)
    def check_stop(self):require(not self.stop.exists(),'Ζητήθηκε διακοπή πριν από την εξουσιοδότηση.')
    def directed(self):
        for n in (self.t,self.w,self.s):
            lines=self.a.lines(f'DESCRIBE {n}',4)
            ids=[p[1].upper() for l in lines if (p:=re.fullmatch(r'(?:NLP-BUS v\S+ )?NODE '+str(n)+r' UID ([0-9A-Fa-f]{16})',l))]
            require(ids==[self.m['uids'][str(n)].upper()],f'Δεν επαληθεύτηκε ταυτότητα κόμβου {n}.')
            require(any(f'MCU NODE {n} {self.m["mcus"][str(n)]} PHY 8000'==l for l in lines),f'Δεν επαληθεύτηκε MCU/PHY κόμβου {n}.')
        lines=self.a.lines('STATUS',3)
        require(any(f'NODE {self.t} UID {self.m["uids"][str(self.t)]}' in l for l in lines),'Το USB δεν βρίσκεται στον στόχο.')
    def feature(self,n):
        io=IO(self.a.connect(),n);require(io.version()==0x900,'Μη συμβατό API.');return io.call(Op.MAP,6)
    def new_ticket(self):self.tick+=4;return self.tick
    def request(self,n,k,t,suffix,timeout=10):
        require(n in (self.w,self.s) and k in (71,72,74) and len(suffix)==4,'Απαγορευμένη εντολή relay.')
        self.seq=(self.seq+1)&255;raw=frame(k,self.t,n,self.seq,struct.pack('>I',t)+suffix);s=self.a.connect()
        require(s.write(b'IO RAW '+raw.hex().upper().encode()+b'\n')==42,'Αποτυχία εγγραφής USB.')
        tx=False;match=None;end=time.monotonic()+timeout
        while time.monotonic()<end:
            line=s.readline().decode('ascii','replace').strip()
            if line in ('QUEUE FULL','IO INVALID','JOIN IN PROGRESS'):raise RuntimeError('Πύλη: '+line)
            if line==f'IO TX OK {self.seq}':tx=True
            if line.startswith('IO RX '):
                try:src,dst,k,q,payload=parse(bytes.fromhex(line[6:]))
                except (ValueError,TypeError):continue
                if (src,dst,k,q)==(n,self.t,73,self.seq) and int.from_bytes(payload[:4],'big')==t:match=payload[4:8]
            if tx and match is not None:return match
        raise TimeoutError('Δεν επιβεβαιώθηκε το συσχετισμένο πακέτο. Καμία τυφλή επανάληψη.')
    def check_marker(self,n,marker):
        r=self.request(n,72,self.new_ticket(),b'\x55\x00\x00\x00');require(r==bytes((0,n&255))+marker.to_bytes(2,'big'),'Απρόσμενο διαγνωστικό βοηθού.')
    def phase(self):
        r=self.request(self.w,72,self.new_ticket(),b'\x55\x03\x00\x00',8);require(r[0]==0,'Μη έγκυρη κατάσταση relay.');return r[1],int.from_bytes(r[2:4],'big',signed=True)
    def flash_helper(self,n,image,counter):
        require(n!=self.t and n in (self.w,self.s) and 1<=counter<65535,'Μη έγκυρη ενημέρωση βοηθού.')
        upload(types.SimpleNamespace(hex=str(image),key=str(self.key),uid=self.m['uids'][str(n)],bridge=self.t,target=n,counter=counter,fast=True,differential=True,pipeline_window=2,dry_run=False,serial_port=self.a.connect(),progress=lambda x:print(x,flush=True)))
        time.sleep(5);self.reconnect();self.directed()
    def execute(self,stage,wc,sc,restore):
        self.check_stop();require(self.key.stat().st_size==16,"Μη έγκυρο κλειδί.");self.directed();require(self.feature(self.t)&0x3ff==0x3ff,'Η πύλη δεν υποστηρίζει τις απαιτούμενες εντολές.')
        for n in (self.w,self.s):require(self.feature(n)&0x3ff==0x3ff,'Ο βοηθός δεν είναι συμβατός.')
        for role in ('storage','writer'):
            p=stage/(role+'.application.hex');require(hashlib.sha256(p.read_bytes()).hexdigest()==self.m[role+'_hex_sha256'],'Το HEX βοηθού δεν συμφωνεί με το σχέδιο.');require(len(to_image(p))<=28672,'Εικόνα εκτός εφαρμογής.')
        for role,n,c,marker in (('storage',self.s,sc,0x5912),('writer',self.w,wc,0x5913)):
            self.check_stop();p=stage/(role+'.application.hex');require(hashlib.sha256(p.read_bytes()).hexdigest()==self.m[role+'_hex_sha256'],'Το HEX βοηθού δεν συμφωνεί με το σχέδιο.');require(len(to_image(p))<=28672,'Εικόνα εκτός εφαρμογής.');self.flash_helper(n,p,c);self.check_marker(n,marker)
        require(self.phase()==(0,0),'Υπάρχει ενεργό ή προηγούμενο σχέδιο.');self.check_stop()
        self.request(self.w,72,self.new_ticket(),b'\x55\x01\x00\x00',5);print('Προέλεγχος εικόνας. Αναμονή χωρίς κυκλοφορία στον δίαυλο.',flush=True);time.sleep(300)
        require(self.phase()==(8,0),'Απέτυχε ο προέλεγχος εικόνας ή ο έλεγχος παλαιού μετρητή.')
        self.check_stop();t=self.new_ticket();n=int.from_bytes(self.request(self.w,72,t,b'\x55\x02\x00\x00',5),'big');require(n!=0,'Ακυρη πρόκληση.')
        key=self.key.read_bytes();require(len(key)==16,'Άκυρο κλειδί.');tag=nlp_mac(key,auth_message(self.m,n));del key
        require(self.request(self.w,71,t,tag[:4],5)==bytes((0,9,0,0)),'Απορρίφθηκε το πρώτο τμήμα της εξουσιοδότησης.');self.check_stop();self.armed=True
        try:require(self.request(self.w,74,t,tag[4:],5)==bytes((0,1,0,0)),'Απορρίφθηκε η ενεργοποίηση.')
        except TimeoutError:print('Η ενεργοποίηση ίσως έγινε. Δεν επαναλαμβάνεται.',flush=True)
        finally:del tag
        print('Εκτελείται η ενημέρωση. Μην διακόψετε τροφοδοσία, USB ή βοηθούς.',flush=True);time.sleep(750)
        for i in range(5):
            ls=self.a.lines('STATUS',3)
            if any('NLP-BUS' in x and f'NODE {self.t} UID {self.m["uids"][str(self.t)]}' in x for x in ls):break
            if any(f'EMERGENCY GATEWAY NODE {self.t} UID {self.m["uids"][str(self.t)]}' in x for x in ls):raise RuntimeError('Ενεργοποιήθηκε το εφεδρικό πρόγραμμα. Διατηρήστε τους βοηθούς για ανάκτηση.')
            time.sleep(150)
        else:raise RuntimeError('Η πύλη δεν επανεμφανίστηκε. Διατηρήστε τους βοηθούς και ετοιμάστε ISP αν απαιτείται.')
        require(self.feature(self.t)==0xffff,'Δεν επαληθεύτηκε το σύνολο δυνατοτήτων της v0.15.');self.directed();require(self.phase()==(3,0),'Δεν επαληθεύτηκε η τελική κατάσταση του writer.')
        self.armed=False;print('Επαληθεύτηκε η νέα εφαρμογή της πύλης, χωρίς αλλαγή USB ή ISP.',flush=True)
        if restore:
            for n,c in ((self.s,sc+1),(self.w,wc+1)):
                profile='pb_agent_8k' if self.m['mcus'][str(n)]=='atmega328pb' else 'agent_8k';img=ROOT/'firmware'/profile/'application.hex';meta=json.loads((img.parent/'manifest.json').read_text(encoding='utf-8'));require(hashlib.sha256(img.read_bytes()).hexdigest()==meta['hex_sha256'],'Αλλοιωμένη εικόνα έκδοσης.');self.flash_helper(n,img,c);require(self.feature(n)==0xffff,'Δεν επαληθεύτηκε ο βοηθός μετά την επαναφορά.')
            print('Επαναφέρθηκαν και οι δύο βοηθοί στη v0.15.',flush=True)

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--port');p.add_argument('--expected-floor',type=int,help='Επιβεβαίωση ακριβούς μετρητή στόχου στο πακέτο.');p.add_argument('--stage',type=Path,required=True);p.add_argument('--key-file',type=Path);p.add_argument('--writer-counter',type=int);p.add_argument('--storage-counter',type=int);p.add_argument('--execute',action='store_true');p.add_argument('--accept-isp-recovery-risk',action='store_true');p.add_argument('--restore-to-release',action='store_true');a=p.parse_args(argv)
    if a.execute:raise RuntimeError('Legacy relay runtime is disabled in this v27/v28 source release; no COM opened.')
    stage=a.stage.resolve();m=json.loads((stage/'metadata.json').read_text(encoding='utf-8'));validate_meta(m);floor=validate_stage_floor(stage,m,a.expected_floor)
    print(f'Αναμενόμενος μετρητής στόχου: {floor}. Κύρια εικόνα: {m["counter"]}. Εφεδρική: {m["fallback_counter"]}.')
    if not a.execute:
        print('Έλεγχος σχεδίου ΟΚ. Χωρίς --execute δεν ανοίγει η σειριακή θύρα.');return
    require(a.port is not None,'Απαιτείται --port μόνο με --execute.')
    require(a.accept_isp_recovery_risk,'Απαιτείται ρητή αποδοχή πιθανής ανάκτησης μέσω ISP.');require(a.key_file is not None and a.writer_counter is not None and a.storage_counter is not None and 1<=a.writer_counter<65534 and 1<=a.storage_counter<65534,'Απουσιάζει κλειδί ή μετρητής βοηθού.')
    h=RelayHost(a.port,m,a.key_file,stage/'stop.request')
    try:h.execute(stage,a.writer_counter,a.storage_counter,a.restore_to_release)
    except BaseException:
        if h.armed:print('Πιθανή εγγραφή σε εξέλιξη ή αποτυχία. Μην επανεκκινήσετε ή επαναφέρετε τους βοηθούς μέχρι να επαληθευτεί η πύλη.',flush=True)
        raise
    finally:h.close()
if __name__=='__main__':main()
