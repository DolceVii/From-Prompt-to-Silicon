
"""Conservative stack bound for the exact LTO-linked 328PB app image.
Uses the compiler's .su (includes return address on AVR), and direct call/tail
targets in objdump. Rejects dynamic frames, indirect calls and unreviewed
computed jumps. Library routines without .su must have no SP writes; count
all PUSH instructions plus 2 return-address bytes, including internal labels.
Tail calls are added rather than subtracted (conservative).
"""
import argparse,json,re,pathlib,functools,bisect
def ihex_bytes(path):
 data={};base=0
 for line in pathlib.Path(path).read_text(encoding='ascii').splitlines():
  b=bytes.fromhex(line[1:]);assert line.startswith(':') and (sum(b)&255)==0
  n,addr,t=b[0],int.from_bytes(b[1:3],'big'),b[3];assert len(b)==n+5
  if t==0:data.update({base+addr+i:v for i,v in enumerate(b[4:-1])})
  elif t==4:base=int.from_bytes(b[4:6],'big')<<16
  elif t==2:base=int.from_bytes(b[4:6],'big')<<4
  elif t==1:break
  else:raise ValueError(t)
 return data

def analyze(dis,su,program):
 frames={}
 for x in su.splitlines():
  f,n,kind=x.split('\t');assert kind=='static',x;frames[f.rsplit(':',1)[1]]=int(n)
 blocks={};cur=None;targets={}
 for l in dis.splitlines():
  m=re.match(r'^([0-9a-f]+) <([^>]+)>:',l)
  if m:cur=m[2];blocks[cur]=[];targets[int(m[1],16)]=cur;continue
  if cur:blocks[cur].append(l)
 def lookup(name):
  if name in frames:return frames[name]
  if name=='timer1_read':return frames['timer1_read_atomic']
  c=[k for k in frames if name.startswith(k+'.')]
  if len(c)==1:return frames[c[0]]
  # libavr arithmetic and memcpy family: no SP writes or dynamic stack.
  rows=blocks[name]
  assert not any(re.search(r'\b(?:out\s+0x3[d-e]|sts\s+0x00(?:5[d-e])|spm|icall|eicall)\b',l,re.I) for l in rows),name
  assert name.startswith(('__','mem','_exit')),name
  return 2+sum(bool(re.search(r'\bpush\s',l)) for l in rows)
 graph={};tables=[]
 for k,rows in blocks.items():
  g=set()
  for l in rows:
   if re.search(r'\b(?:icall|eicall|ijmp|eijmp)\b',l):
    assert k=='__tablejump2__' and 'ijmp' in l,(k,l)
   m=re.search(r'\b(?:rcall|call|rjmp|jmp)\s+[^;]+;\s*0x([\da-f]+)\s+<([^>]+)>',l)
   if not m:
    assert not re.search(r'\b(?:rcall|call|rjmp|jmp)\s',l),(k,l)
    continue
   addr=int(m[1],16);ks=sorted(targets);nm=targets[ks[bisect.bisect_right(ks,addr)-1]]
   # RCALL .+0 for stack allocation accounted by .su, no call.
   if nm==k:continue
   if nm=='__tablejump2__':
    # Verified pattern: bounds CPI r30,7; base subtraction of a word
    # address and JMP to the AVR libc table helper. All 7 words in
    # the exact HEX must land inside the caller.
    at=rows.index(l);pre='\n'.join(rows[max(0,at-8):at])
    cpi=re.search(r'cpi\s+r30, 0x([\da-f]+)',pre,re.I)
    lo=re.findall(r'subi\s+r30, 0x([\da-f]+)',pre,re.I)
    hi=re.findall(r'sbci\s+r31, 0x([\da-f]+)',pre,re.I)
    assert cpi and lo and hi,k
    count=int(cpi[1],16);base=((-((int(hi[-1],16)<<8)|int(lo[-1],16)))&65535)*2
    assert count==7
    targets_table=[2*(program[base+2*i]+256*program[base+2*i+1]) for i in range(count)]
    start=next(x for x,v in targets.items() if v==k);finish=ks[bisect.bisect_right(ks,start)]
    assert all(start<=x<finish for x in targets_table),(k,targets_table)
    tables.append({'caller':k,'byte_address':base,'targets_byte':targets_table})
   if nm in blocks:g.add(nm)
   else:raise ValueError((k,nm))
  graph[k]=g
 @functools.lru_cache(None)
 def path(k):
  v=lookup(k);rows=[path(x) for x in graph[k]];n,p=max(rows,default=(0,[]));return v+n,[k]+p
 n,p=path('main');ivs=[(path(k),k) for k in graph if re.fullmatch(r'__vector_\d+',k)]
 (i,ip),ik=max(ivs);return {'main_bytes':n,'main_path':p,'isr_bytes':i,'isr_path':ip,'conservative_bound_bytes':n+i,'frames':{k:lookup(k) for k in set(p+ip+['main','handle'])},'all_isr_frames':{k:path(k)[0] for _,k in ivs},'validated_jump_tables':tables,'compiler_frame_main':lookup('main'),'compiler_frame_handle':lookup('handle'),'compiler_frame_service_tick':lookup('service_tick') if 'service_tick' in blocks else None}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('dis');p.add_argument('su');p.add_argument('hex');a=p.parse_args()
 print(json.dumps(analyze(pathlib.Path(a.dis).read_text(encoding='utf-8-sig'),pathlib.Path(a.su).read_text(encoding='utf-8-sig'),ihex_bytes(a.hex)),indent=2))
