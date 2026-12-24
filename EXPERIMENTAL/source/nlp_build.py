#!/usr/bin/env python3
"""Build a certified-size ATmega328P application from a local trusted source tree."""
import argparse, hashlib, json, os, pathlib, shutil, subprocess, tempfile
from nlp_upload import to_image
ROOT=pathlib.Path(__file__).resolve().parent
PROFILES={'basic':(0,0),'onewire':(1,0),'i2c':(0,1),'mixed':(1,1),'pb_basic':(0,0),'pb_onewire':(1,0),'pb_i2c':(0,1),'pb_mixed':(1,1)}
PROFILES.update({'edge':(0,0),'pb_edge':(0,0)})
PROFILES.update({p+'_2k':v for p,v in list(PROFILES.items())})
for speed in (4,8,16):
    for kind in ('basic','pb_basic'):
        PROFILES[f'{kind}_{speed}k']=PROFILES[kind]
PROFILES.update({"universal_8k":(0,0),"pb_universal_8k":(0,0),"agent_8k":(0,0),"pb_agent_8k":(0,0),"peer_agent_8k":(0,0),"pb_peer_agent_8k":(0,0),"compact_peer_agent_8k":(0,0),"pb_compact_peer_agent_8k":(0,0),"helper_compact_peer_agent_8k":(0,0),"pb_helper_compact_peer_agent_8k":(0,0),"size_compact_peer_agent_8k":(0,0),"pb_size_compact_peer_agent_8k":(0,0),"size_helper_compact_peer_agent_8k":(0,0),"pb_size_helper_compact_peer_agent_8k":(0,0)})
PROFILES.update({p.replace('_8k','_12k'):PROFILES[p] for p in ('size_compact_peer_agent_8k','pb_size_compact_peer_agent_8k')})
BASE_PROFILES=dict(PROFILES)
CUSTOM={}
def is_edge(profile):return CUSTOM.get(profile,profile).removesuffix('_2k').endswith('edge')
def phy_div(profile):
    import re
    m=re.search(r'_(2|4|8|12|16)k$',CUSTOM.get(profile,profile))
    return int(m[1]) if m else 1
def register_custom(profile,base):
    import re
    if not re.fullmatch(r'custom_[0-9a-f]{12}',profile) or base not in BASE_PROFILES:raise ValueError('Invalid custom profile')
    CUSTOM[profile]=base;PROFILES[profile]=BASE_PROFILES[base]
def load_custom():
    for path in (ROOT/'firmware').glob('custom_*/manifest.json'):
        try:register_custom(path.parent.name,json.loads(path.read_text())['base_profile'])
        except (ValueError,KeyError,OSError):pass
FLASH_LIMIT=28672
RAM_LIMIT=1536 # at least 512 bytes reserved for stack/runtime; not a measured stack watermark
COMMON=['GPIO_OUT','GPIO_IN','GPIO_PULLUP','PWM','ADC']
def mcu_for(profile):return 'atmega328pb' if CUSTOM.get(profile,profile).startswith('pb_') else 'atmega328p'
def enabled(profile):
    ds,i2c=PROFILES[profile]
    if "agent" in profile:return ["IO_RAW"]
    return COMMON+(['DS18B20'] if ds else [])+(['TMP102'] if i2c else [])+(['IO_RAW'] if 'universal' in profile else [])
def digest(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def build(profile,avr,core,out=None,sketch=None,libraries=(),reserved_pins=(),blink_ms=0,peer_local_id=0,peer_mask=0,peer_pin=0,peer_interval_ms=500):
    if blink_ms not in (0,500,1000,2000):raise ValueError('Blink interval must be 0, 500, 1000 or 2000 ms')
    if profile not in PROFILES:raise ValueError('Unknown profile')
    avr=pathlib.Path(avr).resolve();core=pathlib.Path(core).resolve()
    out=pathlib.Path(out or ROOT/'firmware'/profile).resolve();out.mkdir(parents=True,exist_ok=True)
    ds,i2c=PROFILES[profile]; mcu=mcu_for(profile); libs=[core/'libraries/EEPROM/src']
    libraries=set(libraries)
    if not libraries<= {'Wire','SPI','SoftwareSerial'}:raise ValueError('Unsupported Arduino library')
    agent="agent" in profile
    peer="peer_agent" in profile
    compact="compact_peer_agent" in profile
    if compact:
        if peer_local_id or peer_mask or peer_interval_ms not in (250,500,1000,2000,5000) or peer_pin not in (2,3,4,5,6,7,9,10,11,12,14,15,16,17,18,19):raise ValueError("Compact common image uses actual joined ID; explicit safe sample pin required")
    elif peer:
        if peer_interval_ms not in (250,500,1000,2000,5000) or peer_local_id not in (1,2,3) or type(peer_mask) is not int or not peer_mask or peer_mask&~0x0E or peer_mask&(1<<peer_local_id) or peer_pin not in (2,3,4,5,6,7,9,10,11,12,14,15,16,17,18,19):raise ValueError("Explicit provisioned peer role and sample pin required")
    elif peer_local_id or peer_mask or peer_pin:raise ValueError("Peer provision requires peer profile")
    raw="universal" in profile or agent
    if agent and blink_ms:raise ValueError("Agent profile prohibits demo blink")
    if raw:libraries.update(("Wire","SPI"))
    if raw and (not peer or compact):libraries.add("SoftwareSerial")
    if i2c:libraries.add('Wire')
    libs += [(ROOT/'WireController/src' if lib=='Wire' and os.environ.get('NLP_MASTER_ONLY')=='1' else core/'libraries'/lib/'src') for lib in sorted(libraries)]
    for lib in libs:
        if not lib.is_dir():raise ValueError('Library missing: '+str(lib))
    def exe(name):
        p=avr/(name+('.exe' if os.name=='nt' else ''))
        if not p.is_file():raise ValueError('Missing compiler tool: '+str(p))
        return str(p)
    def run(name,*args):
        r=subprocess.run([exe(name),*map(str,args)],capture_output=True,text=True,check=False)
        if r.returncode:raise RuntimeError(r.stdout+r.stderr)
        return r.stdout
    with tempfile.TemporaryDirectory(prefix='nlp-build-') as name:
        work=pathlib.Path(name)
        flags=['-g','-Os','-mcall-prologues','-mrelax','-ffunction-sections','-fdata-sections','-flto',f'-mmcu={mcu}','-DF_CPU=16000000L','-DARDUINO=10819','-DARDUINO_AVR_UNO','-DARDUINO_ARCH_AVR',f'-DNLP_ENABLE_DS18B20={ds}',f'-DNLP_ENABLE_TMP102={i2c}',f'-DNLP_PHY_DIV={phy_div(profile)}',f'-DNLP_DEMO_BLINK_MS={blink_ms}',f'-DNLP_EDGE={int(is_edge(profile))}']+[f'-I{p}' for p in [core/'cores/arduino',core/'variants/standard',*libs]]
        flags+=os.environ.get('NLP_SWEEP_FLAGS','').split()
        flags+=[f"-DNLP_RAW={int(raw)}",f"-DNLP_AGENT={int(agent)}",f"-DNLP_PEER={int(peer)}",f"-DNLP_COMPACT_USB={int(compact)}",f"-DNLP_SIZE_OPT={int('size_' in profile)}",f"-DNLP_HELPER={int('helper_compact' in profile)}",f"-DNLP_PEER_ID={peer_local_id}",f"-DNLP_PEER_MASK={peer_mask}",f"-DNLP_PEER_PIN={peer_pin}",f"-DNLP_PEER_INTERVAL_MS={peer_interval_ms}"]
        if mcu=='atmega328pb':
            # Arduino AVR standard Nano variant uses legacy TWI names, map only TWI0.
            flags += ['-DTWBR=TWBR0','-DTWSR=TWSR0','-DTWAR=TWAR0','-DTWDR=TWDR0','-DTWCR=TWCR0','-DTWI_vect=TWI0_vect','-DSPCR=SPCR0','-DSPSR=SPSR0','-DSPDR=SPDR0']
        sources=list((core/'cores/arduino').glob('*'))
        for lib in libs:sources+=list(lib.glob('*.cpp'))+list((lib/'utility').glob('*.c'))
        objects=[]
        for i,p in enumerate(sources):
            if p.suffix not in ('.c','.cpp','.S'):continue
            obj=work/f'{i}.o'
            extra=['-std=gnu++11','-fno-exceptions','-fno-threadsafe-statics'] if p.suffix=='.cpp' else ['-std=gnu11'] if p.suffix=='.c' else ['-x','assembler-with-cpp']
            run('avr-g++' if p.suffix=='.cpp' else 'avr-gcc',*flags,*extra,'-c',p,'-o',obj);objects.append(obj)
        archive=work/'core.a';run('avr-gcc-ar','rcs',archive,*objects)
        extra_objects=[]
        if sketch:
            flags+=['-DNLP_USER_SKETCH=1',f'-DNLP_RESERVED_PINS={sum(1<<int(pin) for pin in set(reserved_pins))}UL']
            if 'SPI' in libraries:flags+=['-DNLP_SKETCH_SPI=1']
            wrapper=work/'user.cpp'
            wrapper.write_text('#include <Arduino.h>\n#define setup nlp_user_setup\n#define loop nlp_user_loop\n#include "'+pathlib.Path(sketch).resolve().as_posix()+'"\n')
            user=work/'user.o'
            run('avr-g++',*flags,'-std=gnu++11','-fno-exceptions','-fno-threadsafe-statics','-c',wrapper,'-o',user)
            extra_objects.append(user)
        app=work/'app.o';elf=work/'application.elf';hx=work/'application.hex';mapfile=work/'application.map'
        run('avr-g++',*flags,'-std=gnu++11','-fno-exceptions','-fno-threadsafe-statics','-x','c++','-c',ROOT/'NLP_BUS_v041/NLP_BUS_v041.ino','-o',app)
        run('avr-gcc','-Os',*os.environ.get('NLP_SWEEP_FLAGS','').split(),'-g','-mcall-prologues','-mrelax','-flto','-fuse-linker-plugin','-Wl,--gc-sections',f'-Wl,-Map,{mapfile}',f'-mmcu={mcu}','-o',elf,app,*extra_objects,archive,'-lm')
        size=run('avr-size',elf);text,data,bss=map(int,size.splitlines()[1].split()[:3])
        run('avr-objcopy','-O','ihex','-R','.eeprom',elf,hx)
        flash=text+data;ram=data+bss
        if flash>FLASH_LIMIT or ram>RAM_LIMIT:raise RuntimeError(f'Profile exceeds bounds: flash={flash}, static SRAM={ram}')
        image=to_image(hx)
        manifest={'profile':profile,'mcu':mcu,'clock_hz':16000000,'phy_bps':1000*phy_div(profile),'blink_ms':blink_ms,'edge':is_edge(profile),'libraries':sorted(libraries),'drivers':enabled(profile),'flash':flash,'flash_limit':FLASH_LIMIT,'flash_free':FLASH_LIMIT-flash,'static_sram':ram,'sram_total':2048,'sram_remaining':2048-ram,'static_sram_limit':RAM_LIMIT,'image_bytes':len(image),'hex_sha256':digest(hx),'elf_sha256':digest(elf)}
        if compact:manifest['usb_transport']='binary_v22'
        manifest['controller_only_wire']=os.environ.get('NLP_MASTER_ONLY')=='1'
        if 'size_' in profile:manifest['size_optimization']='v27_exact_compact'
        if compact and 'helper_' not in profile:manifest['experimental_periodic_service']='v31_one_slot_ttl_local_clock';manifest['feature_mask']=0xeefffff;manifest['tinyml_health_advisory']='nlpbus-health-120-v1';manifest['tinyml_synthetic_proof']=True;manifest['metadata_peer']=True;manifest['rtc_proof']=True;manifest['bench_only']=True
        if peer:manifest['peer_provision']={'local_id':'runtime_joined_1_to_3' if compact else peer_local_id,'allowed_mask':'other_cohort_IDs' if compact else peer_mask,'sample_pin':peer_pin,'policy_authorized_sources':'local_or_provisioned_peer','interval_ms':peer_interval_ms,'default_armed':False,'read_only':True}
        for p in [elf,hx,mapfile]:shutil.copy2(p,out/p.name)
        (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
        return manifest
load_custom()
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('profile',choices=PROFILES);p.add_argument('--avr',required=True);p.add_argument('--core',required=True);p.add_argument('--out');p.add_argument('--blink-ms',type=int,choices=(0,500,1000,2000),default=0);p.add_argument('--peer-local-id',type=int,default=0);p.add_argument('--peer-mask',type=lambda x:int(x,0),default=0);p.add_argument('--peer-pin',type=int,default=0);p.add_argument('--peer-interval-ms',type=int,default=500);a=p.parse_args()
    print(json.dumps(build(a.profile,a.avr,a.core,out=a.out,blink_ms=a.blink_ms,peer_local_id=a.peer_local_id,peer_mask=a.peer_mask,peer_pin=a.peer_pin,peer_interval_ms=a.peer_interval_ms),indent=2))

