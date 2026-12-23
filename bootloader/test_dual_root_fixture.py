"""Compile exact public root source with an obviously synthetic test key. No hardware/HEX."""
import argparse, pathlib, tempfile, subprocess, shutil
HERE=pathlib.Path(__file__).resolve().parent
def fixture(avr,mcu):
 with tempfile.TemporaryDirectory(prefix="nlp_fixture_") as d:
  root=pathlib.Path(d)
  for x in ("dual_root.c","nlp_mac.h"):shutil.copyfile(HERE/x,root/x)
  (root/"key.h").write_text("#ifndef FIXTURE_TEST_KEY\n#error fixture-only\n#endif\n#define NLP_KEY_BYTES {0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15}\n")
  cmd=[str(avr/"avr-gcc.exe"),"-mmcu="+mcu,"-Os","-flto","-mcall-prologues","-mrelax","-fno-ipa-cp","-fno-tree-scev-cprop","-fno-tree-ter","-fno-tree-fre","-fno-tree-coalesce-vars","-DFIXTURE_TEST_KEY","-DNLP_PHY_DIV=8","-DF_CPU=16000000UL","-ffunction-sections","-fdata-sections","-Wl,--gc-sections,--section-start=.text=0x7000","-o","root.fixture.elf","dual_root.c"]
  subprocess.run(cmd,cwd=root,check=True)
  out=subprocess.check_output([str(avr/"avr-size.exe"),"root.fixture.elf"],cwd=root,text=True);size,data,bss=map(int,out.splitlines()[-1].split()[:3]);assert size+data<=4096
  print(mcu,size+data,bss,"synthetic fixture only")
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--avr",required=True,type=pathlib.Path);a=p.parse_args();[fixture(a.avr.resolve(),m) for m in ("atmega328p","atmega328pb")]
