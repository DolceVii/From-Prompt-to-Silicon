
"""Offline verification of actual E09 traces and compiler budget arithmetic."""
from pathlib import Path
import json,binascii,hashlib,itertools,subprocess
from verify_research_data import decode_edges
D=Path(__file__).resolve().parents[1]/'docs'
d=json.loads((D/'NLP_BUS_E09_Validation_20261226.json').read_text(encoding='utf-8'))
assert len(d['ota'])==3 and sum(x['pages_verified'] for x in d['ota'])==621
for rev in (26,27):
 b=d['compiler_stack_audit'][str(rev)]
 assert b['conservative_bound_bytes']==b['main_bytes']+b['isr_bytes'] and b['conservative_unused_ram']==2048-b['static_ram']-b['conservative_bound_bytes']
 assert len(b['validated_jump_tables'])==1 and len(b['validated_jump_tables'][0]['targets_byte'])==7
 x=d['matched_stress'][f'v{rev}'];s=x['summary']
 assert sum(z['sent'] for z in x['blocks'])==s['echo_sent'] and sum(z['ok'] for z in x['blocks'])==s['echo_ok']==72
 assert s['min_stack']==min(z['stack'] for y in x['snapshots'] for z in y['rows'] if z['node']==3)
 for z in x['captures']:
  if not z.get('matched'):continue
  f=bytes.fromhex(z['frame_hex']);assert f[0]==0xd5 and f[3:14]==bytes(11) and len(f)==f[1]+4 and binascii.crc_hqx(f[1:-2],0xffff)==int.from_bytes(f[-2:],'little')
  if z['kind']=='decoded':
   assert len(f)==162 and hashlib.sha256(f).hexdigest()==z['sha256']
  else:
   assert list(itertools.accumulate(z['deltas_ticks']))==z['edges_ticks'] and decode_edges(z['edges_ticks'],z['ticks_per_bit'])==f
 for z in x['full_edge_cap']:
  if z.get('verified_prefix_bytes',0):
   assert z['count']==104 and z['state']==3 and len(z['deltas_ticks'])==104
   f=decode_edges(list(itertools.accumulate(z['deltas_ticks'])),z['ticks_per_bit']);expected=bytes([0xd5,158,0x20])+bytes(11)+bytes([0x55])*146
   assert len(f)-1==z['verified_prefix_bytes'] and f[:-1]==expected[:len(f)-1]
 # Cap captures explicitly retain prefix only, no full CRC claim.
# v29 legitimately replaced the v27 application HEX. Verify the exact
# historical Git object when the current binary differs.
expected=d['compiler_stack_audit']['27']['hex_sha256']
firmware_path='firmware/app_trace_atmega328pb.hex'
firmware=(D.parent/firmware_path).read_bytes()
if hashlib.sha256(firmware).hexdigest()!=expected:
 try:
  firmware=subprocess.check_output(['git','show','1a711284fe56b06b89653f3c29f314be32d6fabe:'+firmware_path],cwd=D.parent,stderr=subprocess.PIPE)
 except (OSError,subprocess.CalledProcessError) as exc:
  raise RuntimeError('Historical v27 HEX requires full Git history; see REPRODUCIBILITY.md') from exc
assert hashlib.sha256(firmware).hexdigest()==expected
assert all(x['uptime_discontinuity'] for x in d['planned_ota_restart_observation']) and d['postcheck']['independent_complete']
assert d['short_stability']['screened_pass'] and d['short_stability']['host_final_losses_delta']==0
print('E09: matching HEX, stack budget, 621 OTA pages and exact physical trace data verified')
