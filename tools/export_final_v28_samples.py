"""Re-export the final v28 public series from authorized private captures.
No UID, session ID, PID, wall-clock timestamp or raw memory bytes are exported.
"""
import argparse,json,hashlib
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('archive_dir',type=Path);p.add_argument('--node-map',type=Path,required=True,help='Private directory with node1/2/3/installed.json; never published');a=p.parse_args()
D=Path(__file__).resolve().parents[1]/'docs'
for line in (a.archive_dir/'SHA256SUMS.txt').read_text().splitlines():
 h,n=line.split(None,1);assert hashlib.sha256((a.archive_dir/n.strip()).read_bytes()).hexdigest()==h,n
mapping={json.loads((a.node_map/f'node{i}/installed.json').read_text(encoding='utf-8-sig'))['uid']:f'Node{i}' for i in (1,2,3)}
raw=[json.loads(line) for line in (a.archive_dir/'health_private.jsonl').read_text(encoding='utf-8-sig').splitlines()]
path=D/'NLP_BUS_v28_Final_150min_20261226.json';d=json.loads(path.read_text(encoding='utf-8'));assert len(raw)==len(d['samples'])==151
base=raw[0]['controller'];t0=raw[0]['monotonic'];sessions={};pids={}
for i,(r,z) in enumerate(zip(raw,d['samples'])):
 c=r['controller'];assert set(r['nodes'])==set(mapping) and abs((r['monotonic']-t0)-z['elapsed_s'])<.01
 z['session_alias']=sessions.setdefault(c['session_id'],len(sessions)+1)
 z['process_alias']=pids.setdefault(c['pid'],len(pids)+1)
 z['controller_active']=c['status']=='active'
 z['host_counters']={field:{k:v-base[field].get(k,0) for k,v in c[field].items()} for field in ('total_received','total_lost','total_raw_losses','total_recovered')}
 for u,n in r['nodes'].items():
  v=z['nodes'][mapping[u]]
  v['uptime_ms32']=n['rtc']['local_ms']
  v['observed_elapsed_s']=round(n['observed_monotonic']-t0,6)
  v['peer_counters']={k:n['peer'][k] for k in ('sent','completed','failed','retries')}
  v['gpio_mode']=n['gpio']['mode']
  v['lcd_clock']=n.get('lcd',{}).get('clock')
  v['lcd_updates']=n.get('lcd',{}).get('updates')
d['public_sample_schema']=2
d['public_sample_provenance']={'source':'private health_private.jsonl, SHA-256 verified against archived manifest','fields':'Allowlisted originals, relative monotonic observation times and host counts; session and process identifiers replaced with ordinal aliases; firmware uptime is a raw unsigned 32-bit counter. Not an MCUSR reset cause capture.','archive_sha256':hashlib.sha256((a.archive_dir/'health_private.jsonl').read_bytes()).hexdigest()}
path.write_text(json.dumps(d,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
print('151 public sample rows enriched from verified archive')

