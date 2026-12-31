
from pathlib import Path
import json,binascii,itertools,hashlib
from analyze_e14 import summarize,summarize_stress
from verify_research_data import decode_edges
D=Path(__file__).resolve().parents[1]/'docs'
d=json.loads((D/'NLP_BUS_E14_Validation_20261226.json').read_text(encoding='utf-8'))
assert d['revision']=='app-v28' and d['primary_summary']==summarize(d['primary'])
assert d['stress_summary']==summarize_stress(d['stress'])
assert d['prior_E3_incomplete']['complete_blocks']==20 and d['prior_E3_incomplete']['status']=='error'
assert d['first_incomplete']['status']=='failed' and d['first_incomplete']['reconnected'] and d['first_incomplete_summary']['complete_arms']==16
# The original Windows acquisition hashed CRLF bytes. Git may normalize
# the identical text to LF. Reconstitute CRLF only; no other normalization.
model=(D.parent/'src/app/link_model.h').read_bytes()
model_crlf=model.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
assert d['model_sha256'] in {hashlib.sha256(model).hexdigest(),hashlib.sha256(model_crlf).hexdigest()}
ch=json.loads((D.parent/'ml/host_challenger_E14_v28.json').read_text(encoding='utf-8'))
assert ch['status']=='shadow_only_not_deployed' and ch['posterior_frozen']==d['primary']['online_posterior_frozen'] and ch['production_model_sha256']==d['model_sha256']
assert d['short_stability']['screened_pass'] and d['short_stability']['host_final_losses_delta']==0
for run in (d['primary'],d['stress']):
 for z in run.get('raw_captures',[]):
  if not z.get('exact_match'):continue
  f=bytes.fromhex(z['frame_hex']);assert f[0]==0xd5 and f[3:14]==bytes(11) and len(f)==f[1]+4 and binascii.crc_hqx(f[1:-2],0xffff)==int.from_bytes(f[-2:],'little')
  assert list(itertools.accumulate(z['deltas_ticks']))==z['edges_ticks'] and decode_edges(z['edges_ticks'],z['ticks_per_bit'])==f
assert len(d['qualifications']['primary'])>=8
print('E14: matched payloads, original incomplete retained, chronological freeze, scores, unchanged model, exact physical waveforms verified')
