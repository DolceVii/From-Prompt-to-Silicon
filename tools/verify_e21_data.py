"""Recompute the anonymized E21 matched memory-recovery experiment."""
import json, statistics, sys
from pathlib import Path
DEFAULT=Path(__file__).resolve().parents[1]/'docs/NLP_BUS_E21_Recovery_20261226.json'
def verify(path=DEFAULT):
    d=json.loads(Path(path).read_text(encoding='utf-8'))
    assert d['status']=='complete' and d['reconnected'] and d['post_rates']==[500000,48000]
    assert d['rates']==[500000,48000] and len(d['pairs'])==24
    assert [p['pair'] for p in d['pairs']]==list(range(24))
    assert len(d['restored_pool'])==4 and all(x['exact_bytes'] and x['same_epoch'] for x in d['restored_pool'])
    assert {(x['node'],x['block']) for x in d['restored_pool']}=={(1,0),(1,1),(2,0),(2,1)}
    out={}
    for fault,n in ((True,16),(False,8)):
        pairs=[p for p in d['pairs'] if p['fault']==fault]
        assert len(pairs)==n and sum(p['order'][0]=='single' for p in pairs)==n//2
        for p in pairs:
            assert p['node'] in (1,2) and p['block'] in (0,1) and len(p['payload_sha256'])==64
            assert [x['mode'] for x in p['runs']]==p['order'] and set(p['order'])=={'single','recovery'}
            for x in p['runs']:
                assert x['exact_bytes'] and x['version_delta']==1 and x['dropped_ack']==int(fault)
                assert x['confirmed']==(not fault or x['mode']=='recovery')
                assert x['status']==(0 if x['confirmed'] else None)
                assert x['elapsed_ms']>0 and x['attempts']>=1
                if x['mode']=='recovery' and fault:assert x['replayed_ack'] and x['attempts']>=2
        for mode in ('single','recovery'):
            rows=[x for p in pairs for x in p['runs'] if x['mode']==mode]
            out[f"{'fault' if fault else 'sham'}_{mode}"]={'n':len(rows),'confirmed':sum(x['confirmed'] for x in rows),'exact_once':sum(x['exact_bytes'] and x['version_delta']==1 for x in rows),'median_ms':round(statistics.median(x['elapsed_ms'] for x in rows),3),'max_ms':max(x['elapsed_ms'] for x in rows)}
    assert len(d['health'])==6 and all(len(g)==3 for g in d['health'])
    for g in d['health']:
        assert [x['node'] for x in g]==[1,2,3]
        assert all(x['quality']==(1 if x['node']==1 else 2) and x['gpio_mode']==2 and (x['node']==1 or x['lcd_ready']==1) and x['watermark_B']>=200 for x in g)
    out['minimum_observed_watermark_B']={str(n):min(x['watermark_B'] for g in d['health'] for x in g if x['node']==n) for n in (1,2,3)}
    return out
IDENTITY=DEFAULT.with_name('NLP_BUS_E21b_Identity_20261226.json')
def verify_identity(path=IDENTITY):
    d=json.loads(Path(path).read_text(encoding='utf-8'))
    assert d['status']=='complete' and d['reconnected'] and d['post_rates']==[500000,48000]
    assert d['rates']==[500000,48000] and len(d['pairs'])==16
    assert [p['pair'] for p in d['pairs']]==list(range(16))
    assert len(d['restored_pool'])==4 and all(x['exact_bytes'] and x['same_epoch'] for x in d['restored_pool'])
    assert {(x['node'],x['block']) for x in d['restored_pool']}=={(1,0),(1,1),(2,0),(2,1)}
    assert sum(p['order'][0]=='same_id' for p in d['pairs'])==8
    for p in d['pairs']:
        assert p['node'] in (1,2) and p['block'] in (0,1) and p['fault'] and len(p['payload_sha256'])==64
        assert [x['mode'] for x in p['runs']]==p['order'] and set(p['order'])=={'same_id','new_id'}
        for x in p['runs']:
            assert x['exact_bytes'] and x['version_delta']==1 and x['attempts']==2 and x['dropped_ack']==1 and x['elapsed_ms']>0
            same=x['mode']=='same_id'
            assert x['status']==(0 if same else 3) and x['confirmed']==same and x['replayed_ack']==same
    assert len(d['health'])==4
    for g in d['health']:
        assert [x['node'] for x in g]==[1,2,3]
        assert all(x['quality']==(1 if x['node']==1 else 2) and x['gpio_mode']==2 and (x['node']==1 or x['lcd_ready']==1) and x['watermark_B']>=200 for x in g)
    return {m:{'n':len(v),'confirmed':sum(x['confirmed'] for x in v),'conflicts':sum(x['status']==3 for x in v),'exact_once':sum(x['version_delta']==1 and x['exact_bytes'] for x in v),'median_ms':round(statistics.median(x['elapsed_ms'] for x in v),3),'max_ms':max(x['elapsed_ms'] for x in v)} for m in ('new_id','same_id') if (v:=[x for p in d['pairs'] for x in p['runs'] if x['mode']==m])}
if __name__=='__main__':
    print(json.dumps({'E21':verify(Path(sys.argv[1]) if len(sys.argv)>1 else DEFAULT),'E21b':verify_identity(Path(sys.argv[2]) if len(sys.argv)>2 else IDENTITY)},indent=2))
