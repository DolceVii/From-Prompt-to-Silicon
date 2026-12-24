#!/usr/bin/env python3
"""NLP-BUS host SDK. The MCU executes drivers, not an AI model."""
import argparse, contextlib, hashlib, json, pathlib, re, threading, time
from types import SimpleNamespace
from nlp_client import parse_capability, collect
from nlp_build import PROFILES, ROOT, digest, enabled, build, mcu_for, phy_div, FLASH_LIMIT, RAM_LIMIT
from nlp_upload import to_image, upload
UID_RE=re.compile(r'^(?:NLP-BUS v\S+ )?NODE (\d+) UID ([0-9A-Fa-f]{16})$')
MCU_RE=re.compile(r'^MCU NODE (\d+) (atmega328p[b]?) PHY (1000|2000|4000|8000|12000|16000)$')
# Previously verified physical units; fallback only for this installation during v0.5 migration.
LEGACY_MCU={}  # No bench-specific UID overrides in this package.
MARKER_RE=re.compile(r'^(?:READY NODE|DESCRIBE DONE NODE) (\d+) COUNT (\d+) PROFILE ([0-3])$')
NAME_RE=re.compile(r'[A-Z0-9_-]{1,16}')
UNIT_RE=re.compile(r'[!-~]{0,4}')
def checked_node(n):
    if type(n)!=int or not 1<=n<=65533:raise ValueError('Node ID 1..65533 required')
    return n
def checked_name(s):
    if not isinstance(s,str) or not NAME_RE.fullmatch(s.upper()):raise ValueError('Invalid capability name')
    return s.upper()
def plan_hash(plan):return hashlib.sha256(json.dumps(plan,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def profile_bundle(profile):
    if profile not in PROFILES:raise ValueError('Unknown profile')
    folder=ROOT/'firmware'/profile
    manifest=json.loads((folder/'manifest.json').read_text())
    hx=folder/'application.hex'
    required={'profile','mcu','clock_hz','phy_bps','drivers','hex_sha256','elf_sha256','flash','static_sram','image_bytes'}
    if (not isinstance(manifest,dict) or not required<=manifest.keys()
            or any(type(manifest[k]) is not int for k in ('clock_hz','phy_bps','flash','static_sram','image_bytes'))
            or not isinstance(manifest['elf_sha256'],str) or not re.fullmatch(r'[0-9a-f]{64}',manifest['elf_sha256'])):
        raise ValueError('Invalid profile manifest schema; rebuild with nlp_build.py')
    # Public releases contain the checked application HEX, not the debug ELF.
    # An ELF present in a local build must still match its manifest digest.
    if (manifest['profile']!=profile or manifest['mcu']!=mcu_for(profile) or manifest['clock_hz']!=16000000 or manifest.get('phy_bps')!=1000*phy_div(profile) or manifest['drivers']!=enabled(profile)
            or digest(hx)!=manifest['hex_sha256'] or ((folder/'application.elf').exists() and digest(folder/'application.elf')!=manifest['elf_sha256'])
            or not 0<manifest['flash']<=FLASH_LIMIT or not 0<=manifest['static_sram']<=RAM_LIMIT or len(to_image(hx))!=manifest['image_bytes']):
        raise ValueError('Invalid or altered profile bundle; rebuild with nlp_build.py')
    return manifest,hx
def compatible(caps,profile):
    ds,tw=PROFILES[profile]
    manifest,_=profile_bundle(profile)
    pins=set(manifest.get('reserved_pins',[]))
    return [c['name'] for c in caps if c['pin'] in pins or (c['driver']=='TMP102' and pins&{18,19}) or c['driver'] not in enabled(profile) or (tw and c['driver']!='TMP102' and c['pin'] in (18,19))]
class Agent:
    def __init__(self, port=None, allow_write=False, connection=None):
        self.port=port;self.allow_write=allow_write;self.serial=connection;self.lock=threading.RLock()
        self.bridge=None;self.nodes={};self.caps={};self.hardware={}
    def connect(self):
        if self.serial is None:
            if not self.port:raise RuntimeError('No serial port configured')
            import serial
            self.serial=serial.Serial(self.port,115200,timeout=.25,write_timeout=2)
            time.sleep(4);self.serial.reset_input_buffer()
        return self.serial
    def close(self):
        if self.serial is not None:self.serial.close();self.serial=None
    def lines(self,cmd,seconds):
        out=[];t=cmd.split()
        match=None
        if t and t[0] in ('GET','SET') and len(t)>=3:
            match=(f'ANSWER NODE {t[1]} {t[2]} ',f'ERROR NODE {t[1]} {t[2]} ')
        elif t and t[0]=='CONFIG' and len(t)>=2:
            match=(f'CONFIG OK NODE {t[1]}',f'CONFIG FAILED NODE {t[1]}')
        for line in collect(self.connect(),cmd,seconds):
            out.append(line)
            if match and (line.startswith(match) or line.startswith(('REQUEST BUSY','JOIN IN PROGRESS','NO CONFIRMATION','NO CONFIG CONFIRMATION','INVALID '))):break
        return out
    def discover(self,seconds=22):
        if not 3<=seconds<=120:raise ValueError('Discovery timeout 3..120 s')
        with self.lock:
            self.nodes={};self.caps={};self.bridge=None;self.hardware={}
            lines=self.lines('DISCOVER',seconds)
            seen={};local=None;expected={};profiles={};local_ids=set()
            for line in lines:
                m=UID_RE.fullmatch(line)
                if m:
                    node,uid=int(m[1]),m[2].upper()
                    if not 1<=node<=65533:continue
                    if node in seen and seen[node]!=uid:raise RuntimeError('Node ID collision during discovery')
                    seen[node]=uid
                    if line.startswith('NLP-BUS'):local=node;local_ids.add(node)
                hw=MCU_RE.fullmatch(line)
                if hw:self.hardware[int(hw[1])]=(hw[2],int(hw[3]))
                marker=MARKER_RE.fullmatch(line)
                if marker:
                    n,count,profile=map(int,marker.groups());expected[n]=count;profiles[n]=profile
                cap=parse_capability(line)
                if cap:self.caps[(cap['node'],cap['name'])]=cap
            if local is None:raise RuntimeError('No gateway status; check port and join')
            if len(local_ids)>1:raise RuntimeError('Conflicting local USB identities')
            if len(set(seen.values()))!=len(seen):raise RuntimeError('Duplicate UID')
            self.bridge=local; self.nodes=seen
            for n,u in seen.items():
                if n not in self.hardware and u in LEGACY_MCU:self.hardware[n]=(LEGACY_MCU[u],1000)
            warnings=[l for l in lines if 'INCOMPLETE' in l or 'QUEUE FULL' in l]
            for n,count in expected.items():
                if n in seen and len(self.for_node(n))!=count:warnings.append(f'INCOMPLETE NODE {n}: expected {count}, received {len(self.for_node(n))}')
            return {'bridge':local,'nodes':[dict(node=n,uid=u,capabilities=self.for_node(n),**({'mcu':self.hardware[n][0],'phy_bps':self.hardware[n][1]} if n in self.hardware else {}),**({'profile':('basic','onewire','i2c','mixed')[profiles[n]]} if n in profiles else {})) for n,u in sorted(seen.items())],
                    'warnings':warnings}
    def for_node(self,node):
        return sorted([c for (n,_),c in self.caps.items() if n==node],key=lambda c:c['name'])
    def cap(self,node,name):
        k=checked_node(node),checked_name(name)
        if k not in self.caps:raise ValueError('Capability not discovered; call discover first')
        if k[0] not in self.nodes:raise ValueError('Node UID not discovered')
        return self.caps[k]
    def _value(self,node,name,command,expected=None):
        replies=self.lines(command,10)
        prefix=f'ANSWER NODE {node} {name} '
        err=f'ERROR NODE {node} {name} '
        for line in replies:
            if line.startswith(err):raise RuntimeError(line)
            if line.startswith(prefix):
                raw=line[len(prefix):];c=self.cap(node,name)
                value={'ON':True,'OFF':False}.get(raw) if c['type']=='BOOL' else int(raw) if c['type']=='INT32' else float(raw)
                if value is None:raise RuntimeError('Invalid response')
                if expected is not None and value!=expected:raise RuntimeError('Readback differs from requested value')
                return {'node':node,'name':name,'value':value,'unit':c['unit'],'raw':raw}
        raise TimeoutError('No matching answer: '+str(replies[-6:]))
    def read(self,node,name):
        with self.lock:
            c=self.cap(node,name);return self._value(node,c['name'],f"GET {node} {c['name']}")
    def write(self,node,name,value):
        if not self.allow_write:raise PermissionError('Restart gateway with --allow-write to permit physical writes')
        with self.lock:
            c=self.cap(node,name);name=c['name']
            if 'SET' not in c['access']:raise ValueError('Read-only capability')
            if c['type']=='BOOL':
                if type(value)!=bool:raise ValueError('Boolean required')
                wire=int(value)
            elif c['driver']=='PWM':
                if type(value)!=int or not 0<=value<=255:raise ValueError('PWM integer 0..255 required')
                wire=value
            else:raise ValueError('Unsupported write type')
            return self._value(node,name,f'SET {node} {name} {wire}',value)
    def configure(self,node,name,driver,resource,unit=''):
        if not self.allow_write:raise PermissionError('Configuration requires --allow-write')
        node=checked_node(node);name=checked_name(name)
        if node not in self.nodes:raise ValueError('Discover UID first')
        if driver not in enabled('mixed'):raise ValueError('Unknown driver')
        if not isinstance(unit,str) or not UNIT_RE.fullmatch(unit) or any(x.isspace() for x in unit):raise ValueError('Unit: 0..4 ASCII excluding whitespace')
        if type(resource)!=int:raise ValueError('Integer pin/address required')
        if driver=='TMP102':
            if not 0x48<=resource<=0x4b:raise ValueError('TMP102 I2C address 72..75')
            resource|=128
        elif not 2<=resource<=19 or resource in (8,13):raise ValueError('Invalid/reserved pin')
        cmd=f'CONFIG {node} ADD {name} {driver} {resource}'+(' '+unit.upper() if unit else '')
        with self.lock:
            lines=self.lines(cmd,15)
            if f'CONFIG OK NODE {node}' not in lines:raise RuntimeError('Configuration not confirmed: '+str(lines[-6:]))
            self.caps.pop((node,name),None)
            for line in self.lines(f'DESCRIBE {node}',20):
                c=parse_capability(line)
                if c and c['node']==node:self.caps[(node,c['name'])]=c
            cap=self.caps.get((node,name))
            if not cap or cap['driver']!=driver or cap['pin']!=resource:raise RuntimeError('CONFIG ACK received but descriptor not verified')
            return cap
    def prepare(self,node,profile,counter,fast=False,differential=False):
        raise PermissionError("OTA preparation and deployment excluded from this package")
        node=checked_node(node)
        if type(counter)!=int or not 1<=counter<=65534:raise ValueError('Specify verified monotonic FW counter from provisioning records')
        manifest,_=profile_bundle(profile)
        with self.lock:
            result=self.discover()
            if result['warnings']:raise RuntimeError('Incomplete discovery; retry before OTA')
            if node not in self.nodes or node==self.bridge:raise ValueError('Target needs UID and must differ from gateway')
            if self.hardware.get(node)!=(manifest['mcu'],manifest['phy_bps']):raise ValueError('Target MCU or PHY unknown/mismatched; verify with ISP or v0.6 discovery')
            if self.hardware.get(self.bridge,(None,None))[1]!=manifest['phy_bps']:raise ValueError('Bridge PHY mismatch')
            conflict=compatible(self.for_node(node),profile)
            if conflict:raise ValueError('Profile incompatible with known capabilities: '+str(conflict))
            plan={'schema':1,'node':node,'uid':self.nodes[node],'bridge':self.bridge,'bridge_uid':self.nodes[self.bridge],'profile':profile,'mcu':manifest['mcu'],'counter':counter,'hex_sha256':manifest['hex_sha256'],'flash':manifest['flash'],'static_sram':manifest['static_sram'],'known_capabilities':self.for_node(node)}
            if fast or differential:plan['fast_ota']=True
            if differential:plan['differential_ota']=True
            plan['phy_bps']=manifest['phy_bps']
            return {'plan':plan,'approval_sha256':plan_hash(plan),'warning':'Review hardware, counter and capabilities. No A/B rollback. Local operator approval required.'}
    def deploy(self,plan,approval,key):
        raise PermissionError("OTA preparation and deployment excluded from this package")
        if not self.allow_write:raise PermissionError('Local deployment requires explicit write permission')
        if plan_hash(plan)!=approval:raise ValueError('Plan digest mismatch')
        manifest,hx=profile_bundle(plan['profile'])
        if plan.get('mcu')!=manifest['mcu'] or manifest['hex_sha256']!=plan['hex_sha256']:raise ValueError('Image changed since approval')
        with self.lock:
            current=self.discover()
            if current['warnings'] or self.bridge!=plan['bridge'] or self.nodes.get(self.bridge)!=plan['bridge_uid'] or self.nodes.get(plan['node'])!=plan['uid']:raise RuntimeError('Gateway or target UID changed / discovery incomplete')
            if self.hardware.get(plan['node'])!=(manifest['mcu'],manifest['phy_bps']) or self.hardware.get(self.bridge,(None,None))[1]!=manifest['phy_bps']:raise RuntimeError('MCU/PHY mismatch')
            if self.for_node(plan['node'])!=plan['known_capabilities']:raise RuntimeError('Capabilities changed; prepare new plan')
            if compatible(self.for_node(plan['node']),plan['profile']):raise RuntimeError('Incompatible profile')
            # Same serial connection; no extra USB reset between validation and upload.
            upload(SimpleNamespace(hex=str(hx),key=str(key),uid=plan['uid'],counter=plan['counter'],bridge=plan['bridge'],target=plan['node'],dry_run=False,fast=bool(plan.get("fast_ota")),differential=bool(plan.get("differential_ota")),port=self.port,serial_port=self.connect(),progress=getattr(self,"progress",print)))
            time.sleep(3)
            matches=[]
            for _ in range(3):
                after=self.discover(30)
                matches=[n for n in after['nodes'] if n['uid']==plan['uid']]
                if len(matches)==1 and matches[0]['capabilities']==plan['known_capabilities']:break
                time.sleep(2)
            if len(matches)!=1:raise RuntimeError('Image ACK received but target did not rejoin; follow recovery steps')
            if matches[0]['capabilities']!=plan['known_capabilities'] and [{k:v for k,v in c.items() if k!='node'} for c in matches[0]['capabilities']]!=[{k:v for k,v in c.items() if k!='node'} for c in plan['known_capabilities']]:
                raise RuntimeError('Rejoin confirmed but capabilities changed; inspect hardware')
            return {'verified_image_ack':True,'rejoined':matches[0],'warning':'Functional hardware test still required'}
def main():
    global ROOT
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--port',required=True)
    p.add_argument('--transport',choices=('legacy','compact'),default='legacy',help='Explicit transport, never auto-detect or downgrade')
    p.add_argument('--gateway',type=int);p.add_argument('--gateway-uid');p.add_argument('--image-root',type=pathlib.Path,help='Verified local application bundle directory')
    sub=p.add_subparsers(dest='cmd',required=True);sub.add_parser('discover')
    a=sub.add_parser('prepare');a.add_argument('node',type=int);a.add_argument('profile',choices=PROFILES);a.add_argument('counter',type=int);a.add_argument('--out',required=True);a.add_argument('--fast',action='store_true');a.add_argument('--differential',action='store_true')
    a=sub.add_parser('deploy');a.add_argument('--plan',required=True);a.add_argument('--approve',required=True);a.add_argument('--key',required=True)
    args=p.parse_args();agent=None;raw=None;receipt=None
    if args.cmd!='discover':p.error('OTA preparation and deployment excluded')
    if args.gateway is not None:checked_node(args.gateway)
    if args.gateway_uid is not None and not re.fullmatch(r"[0-9A-Fa-f]{16}",args.gateway_uid):p.error("Invalid gateway UID")
    if args.image_root is not None:
        ROOT=args.image_root.resolve()
        if not (ROOT/'firmware').is_dir():p.error('Image root must contain verified firmware profiles')
    try:
        if args.cmd=='deploy':
            receipt=json.loads(pathlib.Path(args.plan).read_text());plan=receipt['plan']
            if plan_hash(plan)!=args.approve:raise ValueError('Plan digest mismatch before opening serial')
            if plan.get('transport','legacy')!=args.transport:raise ValueError('Approved plan transport mismatch')
            if args.gateway is not None and args.gateway!=plan['bridge'] or args.gateway_uid is not None and args.gateway_uid.upper()!=plan['bridge_uid'].upper():raise ValueError('Approved gateway identity mismatch')
        if args.transport=='compact':
            import serial
            from nlp_compact_usb import select_transport
            from nlp_safe_session import GuardedSession
            expected_gateway=plan['bridge'] if receipt else args.gateway;expected_uid=plan['bridge_uid'] if receipt else args.gateway_uid
            raw=serial.Serial(port=None,baudrate=115200,timeout=.25,write_timeout=2);raw.dtr=False;raw.rts=False;raw.port=args.port;raw.open();time.sleep(.8);raw.reset_input_buffer()
            link,bridge=select_transport(raw,'compact',expected_gateway=expected_gateway,expected_uid=expected_uid)
            if receipt:link=GuardedSession(link,bridge,allowed_nodes=[plan['node']],allow_ota=True)
            agent=Agent(args.port,allow_write=args.cmd=='deploy',connection=link)
        else:agent=Agent(args.port,allow_write=args.cmd=='deploy')
        if args.cmd=='discover':
            result=agent.discover()
            if args.gateway is not None and result['bridge']!=args.gateway or args.gateway_uid is not None and agent.nodes.get(agent.bridge)!=args.gateway_uid.upper():raise RuntimeError('Discovered gateway differs from requested identity')
        elif args.cmd=='prepare':
            result=agent.prepare(args.node,args.profile,args.counter,args.fast,args.differential)
            if args.gateway is not None and result['plan']['bridge']!=args.gateway or args.gateway_uid is not None and result['plan']['bridge_uid']!=args.gateway_uid.upper():raise RuntimeError('Prepared gateway identity differs from requested')
            result['plan']['transport']=args.transport;result['approval_sha256']=plan_hash(result['plan'])
            pathlib.Path(args.out).write_text(json.dumps(result,indent=2)+'\n')
        else:result=agent.deploy(receipt['plan'],args.approve,args.key)
        print(json.dumps(result,indent=2))
    finally:
        if agent is not None:agent.close()
        elif raw is not None:raw.close()
if __name__=='__main__':main()
