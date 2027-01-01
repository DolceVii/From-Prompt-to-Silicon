"""Επαλήθευση δημοσιευμένων NLP-BUS μετρήσεων, μόνο ανάγνωση.
Δεν κάνει σύνδεση COM, προγραμματισμό, ή πρόσβαση σε ιδιωτικά UID/κλειδιά.
MIT, Georgios Kourtidis, 2026.
"""
import argparse
import bisect
import binascii
import csv
import math
import random
import statistics
import zipfile
from collections import defaultdict
import hashlib
import itertools
import json
from pathlib import Path


def need(ok, message):
    if not ok:
        raise ValueError(message)


def decode_edges(edges, ticks):
    """Decode captured Timer1 edges directly into bytes without reconstructing an ideal signal."""
    def level(t):
        return 1 - (bisect.bisect_right(edges, t) & 1)
    out = []
    min_start = 0
    for ix, t in enumerate(edges):
        if ix % 2 or t < min_start:
            continue
        if level(t + .5*ticks) or not level(t + 9.5*ticks):
            continue
        out.append(sum(level(t+(1.5+i)*ticks) << i for i in range(8)))
        min_start = t + 9.7*ticks
        if len(out) == 2 and not 12 <= out[1] <= 158:
            break
        if len(out) >= 2 and len(out) == out[1]+4:
            break
    return bytes(out)


def verify_trials(p,data,source_archive=None):
    """Recalculate published trial counts, RTT, goodput and paired contrasts."""
    manifest=json.loads((p/'NLP_BUS_Research_Trial_Manifest_20261226.json').read_text(encoding='utf-8'))
    raw=p/'NLP_BUS_Research_Trials_20261226.csv'
    need(hashlib.sha256(raw.read_bytes()).hexdigest()==manifest['csv_sha256'],'Trial CSV SHA-256')
    need(data['sources_sha256']==manifest['archived_analysis_sha256'],'Archive analysis manifest mismatch')
    archive_verified=False
    if source_archive is not None:
        with zipfile.ZipFile(source_archive) as z:
            for name,digest in {**manifest['archived_analysis_sha256'],**manifest['archived_trial_sha256']}.items():
                need(hashlib.sha256(z.read('build/stability/'+name)).hexdigest()==digest,'Archived source SHA-256: '+name)
        archive_verified=True
    with raw.open(encoding='utf-8',newline='') as f:rows=list(csv.DictReader(f))
    need(len(rows)==manifest['rows']==10900,'Trial row count')
    seen=set();blocks=defaultdict(list)
    for row in rows:
        ident=(row['experiment'],row['block'],row['node'],row['sequence'])
        need(ident not in seen and row['node'] in ('Node1','Node2','Node3'),'Trial identity')
        seen.add(ident)
        need(row['first_ok'] in ('0','1') and row['final_ok'] in ('0','1') and row['complete'] in ('0','1'),'Trial flag')
        need(int(row['first_ok'])<=int(row['final_ok']) and int(row['retries'])>=0 and math.isfinite(float(row['rtt_ms'])) and float(row['rtt_ms'])>=0,'Trial outcome')
        blocks[(row['experiment'],int(row['block']))].append(row)
    def close(a,b):return math.isclose(a,b,abs_tol=1e-8,rel_tol=1e-9)
    def measures(rows):
        ms=sorted(float(r['rtt_ms']) for r in rows)
        duration=sum(float(v) for v in {r['block']:r['block_duration_s'] for r in rows}.values())
        return {'trials':len(rows),'first_failures':sum(r['first_ok']=='0' for r in rows),'final_failures':sum(r['final_ok']=='0' for r in rows),'retries':sum(int(r['retries']) for r in rows),'rtt_median_ms':statistics.median(ms),'rtt_p95_ms':ms[int(.95*(len(ms)-1))],'goodput_request_payload_bytes_s':sum(int(r['final_ok'])*int(r['payload_bytes']) for r in rows)/duration}
    for exp,key,expected in [('E1','E1_rtc_ablation',16),('E2R','E2R_load',24),('E3','E3_ml_policy',20),('E4','E4_peer_ablation',16)]:
        h=data[key];complete={num:b for (e,num),b in blocks.items() if e==exp and b[0]['complete']=='1'}
        need(len(complete)==expected,exp+' complete blocks')
        for arm,out in h['summary'].items():
            subset=[r for b in complete.values() for r in b if r['arm']==arm]
            for metric,value in measures(subset).items():need(close(value,out[metric]),exp+' '+arm+' '+metric)
        if exp in ('E1','E4'):
            pairs=defaultdict(dict);order=defaultdict(list)
            for i,b in sorted(complete.items()):
                pair=int(b[0]['pair']);arm=b[0]['arm'];m=measures(b);pairs[pair][arm]=m;order[pair].append(arm)
            need(len(pairs)==8 and all(set(x)=={'A','B'} for x in pairs.values()),exp+' paired structure')
            per_pair=[]
            for metric,num,den in [('first_fail_rate','first_failures','trials'),('terminal_fail_rate','final_failures','trials'),('latency_median_ms','rtt_median_ms',None),('latency_p95_ms','rtt_p95_ms',None),('goodput_Bps','goodput_request_payload_bytes_s',None)]:
                def v(m):return m[num]/m[den] if den else m[num]
                ds=[v(a['A'])-v(a['B']) for _,a in sorted(pairs.items())];record=h['differences_A_minus_B'][metric]
                need(len(record['pairs'])==len(ds) and all(close(a,b) for a,b in zip(ds,record['pairs'])) and close(statistics.mean(ds),record['mean']) and close(statistics.median(ds),record['median']),exp+' paired '+metric)
                if metric=='first_fail_rate':
                    per_pair=ds;period=[ds[i]*(1 if order[n][0]=='A' else -1) for i,n in enumerate(sorted(pairs))]
                    perms=[abs(statistics.mean(v*(1 if i in pos else -1) for i,v in enumerate(period))) for pos in itertools.combinations(range(8),4)]
                    pval=sum(v>=abs(statistics.mean(ds))-1e-12 for v in perms)/len(perms)
                    need(close(pval,h['first_failure_restricted_randomization']['two_sided_p']),exp+' exact randomization')
                    rng=random.Random(20261225 if exp=='E1' else 20261226)
                    boot=sorted(statistics.mean(rng.choices(ds,k=len(ds))) for _ in range(10000))
                    need(all(close(a,b) for a,b in zip((boot[250],boot[9749]),record['bootstrap_95_percentile'])),exp+' first-failure interval')
    return {'trial_rows':len(rows),'trial_aggregates_verified':True,'private_archive_verified':archive_verified}

def verify_v25(p):
    d=json.loads((p/'NLP_BUS_Correction_Validation_20261226.json').read_text(encoding='utf-8'))
    need(len(d['ota'])==3 and all(r['verified'] and r['pages_verified']==207 and r['version']==25 for r in d['ota']),'v25 OTA')
    need(d['shared_memory']['status']=='complete' and len(d['shared_memory']['copies'])==4 and all(x['data_exact'] and x['operation_id_matched'] and x['version_delta']==1 for x in d['shared_memory']['copies']) and d['shared_memory']['stale_cas_rejected']==4,'v25 shared SRAM')
    need(d['cpu_matched_inference']['status']=='complete' and len(d['cpu_matched_inference']['observations'])==9 and all(x['same_prediction'] for x in d['cpu_matched_inference']['observations']),'v25 CPU matched inference')
    t=d['trace'];need(len(t['decoded'])==8 and len(t['raw_edge_regression'])==3,'v25 trace counts')
    for z in t['decoded']+t['raw_edge_regression']:
        f=bytes.fromhex(z['frame_hex']);need(z['exact_match'] and f[0]==0xd5 and f[3:14]==bytes(11) and len(f)==f[1]+4 and binascii.crc_hqx(f[1:-2],0xffff)==int.from_bytes(f[-2:],'little'),'v25 exact broadcast CRC')
        if 'edges_ticks' in z:
            need(list(itertools.accumulate(z['deltas_ticks']))==z['edges_ticks'] and len(z['edges_ticks'])==z['count'] and decode_edges(z['edges_ticks'],z['ticks_per_bit'])==f,'v25 independent edge decode')
    short=d['short_stability'];need(short['screened_pass'] and short['valid']==short['samples']==6 and sum(short['total_received_delta'].values())==258 and sum(short['total_raw_losses_delta'].values())==5 and short['host_final_losses_delta']==0 and short['peer_completed_delta']==188 and short['min_stack_gap']>=short['acceptance_limits']['min_stack_gap'],'v25 short regression')
    need(not d['initial_short_stability']['screened_pass'] and d['initial_short_stability']['duration_s']<d['initial_short_stability']['requested_duration_s'],'v25 incomplete first duration retained')
    return {'v25_ota_pages':621,'v25_peer_copies':4,'v25_decoded_packets':8,'v25_waveforms':3,'v25_cpu_pairs':9}

def verify(data_dir,source_archive=None):
    p = Path(data_dir)
    def load(name):
        return json.loads((p/name).read_text(encoding='utf-8-sig'))
    data = load('NLP_BUS_Research_Results_20261226.json')
    pulse = load('NLP_BUS_Waveforms_Recovery_20261226.json')
    trial_result=verify_trials(p,data,source_archive)
    correction_result=verify_v25(p)
    f = data['final_integrated_150min']
    need(f['status']=='complete' and f['samples']==f['valid_samples']==499, 'RTC qualification')
    need(sum(f['controller_received_delta'].values())==23544, 'Host total')
    need(sum(f['controller_raw_losses_delta'].values())==348 and not any(f['controller_final_losses_delta'].values()), 'Recovery totals')
    need(sum(n['peer_completed_delta'] for n in f['nodes'].values())==16974, 'Peer total')
    need(sum(n.get('shared_memory_matches',0) or 0 for n in f['nodes'].values())==504, 'SRAM checks')
    need(all(not n['clock_reset_detected'] and n['peer_failed_delta']==0 for n in f['nodes'].values()), 'Observed resets / terminal peer losses')
    for key,a,b,af,bf in [('E1_rtc_ablation',26,10,1,0),('E4_peer_ablation',29,13,0,0)]:
        h=data[key];s=h['summary'];need(h['paired_blocks']==8 and h['complete_blocks']==16, key+' blocks')
        need((s['A']['first_failures'],s['B']['first_failures'],s['A']['final_failures'],s['B']['final_failures'])==(a,b,af,bf),key+' outcomes')
        need(s['A']['trials']==s['B']['trials']==1600 and abs((a-b)/1600-.01)<1e-10,key+' difference')
        need(h['first_failure_restricted_randomization']['allocations']==70,key+' balanced allocation')
    need(data['shared_memory']['peer_copies']==24 and data['shared_memory']['races_passed']==5,'SRAM direct copies/CAS')
    need(data['queue_code_ablation']['variants'][-1]['all_three_accepted']==8646, 'Queue test')
    wave_count=0
    for z in pulse['verified_broadcasts']:
        need(list(itertools.accumulate(z['deltas_ticks']))==z['edges_ticks'] and z['count']==len(z['edges_ticks']), 'Raw edge record')
        frame=bytes.fromhex(z['frame_hex']);need(frame==decode_edges(z['edges_ticks'],z['ticks_per_bit']), 'Independent pulse decode')
        need(len(frame)==frame[1]+4 and frame[0]==0xd5 and frame[3:14]==bytes(11), 'Broadcast framing')
        need(binascii.crc_hqx(frame[1:-2],0xffff)==int.from_bytes(frame[-2:],'little'), 'Broadcast CRC')
        need(z['word'].encode()==frame[14:-2], 'Payload')
        wave_count+=1
    need(wave_count==14,'Verified new broadcasts')
    need(all(not x['crc_ok'] and len(x['edges_ticks'])<=15 for x in pulse['fragments']), 'Unqualified fragments')
    trials=pulse['response_trials']
    for subset in trials.values():
        for row in subset:
            for a in row['attempts']:
                if a['exact_response']:
                    payload=bytes.fromhex(a['observed_response_payload_hex'])
                    need(len(payload)==row['payload_size'] and hashlib.sha256(payload).hexdigest()==a['observed_payload_sha256'],'Observed payload/hash')
                    need(a['capture']['count']==row['payload_size']+16 and a['capture']['host_crc_ok'],'Decoded response')
    a=trials['52k'][-1];b=trials['return48k'][0];need(a['seq']==b['seq'] and a['payload_size']==b['payload_size']==48,'Same transaction ID/size')
    need(len(a['attempts'])==2 and all(not x['host_ok'] and not x['capture']['count'] for x in a['attempts']),'52k double timeout')
    need(b['attempts'][0]['host_ok'] and b['attempts'][0]['exact_response'] and b['attempts'][0]['capture']['count']==64,'48k requalified response')
    need([v['pulses'] for v in pulse['rtc_auto']]==[2,8,8],'Measured diagnostic pulse counts')
    rtc=data['RTC_source_suppression'];need(len(rtc['events'])==len(rtc['clock_states'])==130 and rtc['summary']['echo_probes']==260 and rtc['summary']['first_failures']==16 and rtc['summary']['final_failures']==0,'RTC suppression original experiment')
    need(rtc['summary']['phases']['locked']['locked_triplets']==48 and rtc['summary']['phases']['resumed']['locked_triplets']==49,'RTC suppression lock counts')
    need(hashlib.sha256((p/'NLP_BUS_RTC_Suppression_20261225.png').read_bytes()).hexdigest()=='4c22c81c51c61b1f257e652316f5be329818de5a5bb67ec39d33d86c31226b50','Original RTC chart identical')
    need(sum(x['pages_verified'] for x in data['ota_verified_routes']['shared_memory_candidate_install_20261226.json'])==414,'OTA pages')
    return {'verified':True,**trial_result,**correction_result,'waveforms':wave_count,'fragments':len(pulse['fragments']),'host':23544,'peer':16974,'first_recovered':348,'sram_checks':504,'rtc_samples':499,'retry_rtt_ms':b['attempts'][0]['host_rtt_ms']}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir',type=Path,default=Path(__file__).resolve().parents[1]/'docs')
    parser.add_argument('--source-archive',type=Path,help='Optional authorized private evidence ZIP; verifies original source hashes')
    args=parser.parse_args()
    print(json.dumps(verify(args.data_dir,args.source_archive),ensure_ascii=False,indent=2))
