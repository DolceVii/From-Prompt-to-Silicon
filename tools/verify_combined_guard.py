'''Build the native regression from the current combined firmware handlers.
Requires GCC/Clang, or MSVC cl from a developer command prompt.
This is a mock test. It does not open serial ports or program hardware.'''
import argparse,pathlib,shutil,subprocess,tempfile
ROOT=pathlib.Path(__file__).resolve().parents[1]

def generate(source):
    def section(a,b):
        return source[source.index(a):source.index(b,source.index(a))]
    # A change in the wire decoder or memory-job layout requires a review
    # of the native harness types before it can test that revision.
    for expected in (
        'typedef struct {uint8_t bytes[PHY_MAX_FRAME],used,need;uint16_t last;} decoder;',
        'typedef struct {uint8_t owner[NLP_UID_LEN],state,error,local_block,remote_block,attempts,waiting;uint16_t ticket,deadline,overall;uint32_t local_epoch,local_version,remote_epoch,remote_version,operation_id,original_local_version;} sm_copy_job;',
    ):
        if expected not in source:raise ValueError('Firmware type changed; review combined guard harness')
    helpers=(section('static void write16','/* D4/PD4')+
        section('static uint16_t crc','static uint8_t feed')+
        section('static uint8_t app_frame','/* Retain a computed response')+
        section('static uint8_t zero_uid(const uint8_t*a){','static uint8_t jitter')+
        section('static uint32_t sm_get32','/* One authority per block'))
    job=section('static void NLP_COMBINED_NOINLINE sm_job_ctl','\n#endif\n#ifdef NLP_COMBINED\nstatic void __attribute__((noinline)) handle_regular')
    raw=section(' if(op==TRACE_CTL&&local&&d->bytes[1]>=13){','\n#endif\n if(op==0x61')
    return helpers+job+'\nstatic void raw_handler(decoder*d,uint8_t from_usb){\n uint8_t op=TRACE_CTL,local=1;\n'+raw+'\n}\n'

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--cc');args=p.parse_args()
    cc=args.cc or shutil.which('gcc') or shutil.which('clang') or shutil.which('cl')
    if not cc:raise RuntimeError('No native C compiler found; run from a developer command prompt')
    with tempfile.TemporaryDirectory(prefix='nlp_combined_guard_') as folder:
        d=pathlib.Path(folder);(d/'combined_guard_generated.inc').write_text(generate((ROOT/'src/app/main.c').read_text()),encoding='utf-8')
        source=ROOT/'tests/test_combined_guard.c';include=ROOT/'src/app';exe=d/'test_guard.exe'
        if pathlib.Path(cc).stem.lower()=='cl':
            cmd=[cc,'/nologo','/std:c11','/W4','/WX','/wd4244','/wd4267','/wd4146','/wd4310','/wd4459','/TC','/I'+str(include),'/I'+str(d),str(source),'/Fo:'+str(d/'test_guard.obj'),'/Fe:'+str(exe)]
        else:
            cmd=[cc,'-std=c11','-Wall','-Wextra','-Werror','-I'+str(include),'-I'+str(d),str(source),'-o',str(exe)]
        subprocess.run(cmd,cwd=d,check=True)
        subprocess.run([str(exe)],cwd=d,check=True)
if __name__=='__main__':main()
