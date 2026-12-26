"""Επαλήθευση δημοσιευμένων NLP-BUS μετρήσεων, μόνο ανάγνωση.
Δεν κάνει σύνδεση COM, προγραμματισμό, ή πρόσβαση σε ιδιωτικά UID/κλειδιά.
MIT, Georgios Kourtidis, 2026.
"""
import argparse
import bisect
import binascii
import hashlib
import itertools
import json
from pathlib import Path


def need(ok, message):
    if not ok:
        raise ValueError(message)


def decode_edges(edges, ticks):
    """Πραγματικές ακμές Timer1 → bytes, χωρίς ανασύνθεση ιδανικού σήματος."""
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


def verify(data_dir):
    p = Path(data_dir)
    def load(name):
        return json.loads((p/name).read_text(encoding='utf-8-sig'))
    data = load('NLP_BUS_Research_Results_20261226.json')
    pulse = load('NLP_BUS_Waveforms_Recovery_20261226.json')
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
    return {'verified':True,'waveforms':wave_count,'fragments':len(pulse['fragments']),'host':23544,'peer':16974,'first_recovered':348,'sram_checks':504,'rtc_samples':499,'retry_rtt_ms':b['attempts'][0]['host_rtt_ms']}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir',type=Path,default=Path(__file__).resolve().parents[1]/'docs')
    print(json.dumps(verify(parser.parse_args().data_dir),ensure_ascii=False,indent=2))
