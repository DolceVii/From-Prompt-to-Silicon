"""Reproduce the fixed Analyzer V1.7 D8 experiment on an owned test bus."""
import argparse,hashlib,json,pathlib,sys,time,io,contextlib
from prepare import frames
from send import split_wire
EXPECTED='ada0d0fd346cb019642fc7dee25ef3184ddf9b23cffbdb4549fed6c97d3009f5'

def validate_session(session,payload):
    data=payload.read_bytes()
    if len(data)!=15768 or hashlib.sha256(data).hexdigest()!=EXPECTED:
        raise ValueError('Only the exact recorded Analyzer V1.7 fixture is accepted')
    info=json.loads((session/'manifest.json').read_text())
    pair=(session/'pair.bin').read_bytes()
    wire=(session/'frames.bin').read_bytes()
    one=list(frames(data,pair)); parsed,n,digest,rounds=split_wire(wire)
    if (n,digest,rounds,len(one),len(parsed))!=(15768,EXPECTED,3,200,600):
        raise ValueError('Unexpected recorded experiment parameters')
    if parsed!=one*3 or info.get('sha256')!=digest or info.get('file_bytes')!=n or info.get('rounds')!=rounds or info.get('frames_per_round')!=len(one):
        raise ValueError('Private session validation failed')
    return one

def send_rounds(s,one,renew,clock=time.monotonic,pause=time.sleep,report=print):
    sent=0; last=0.0; start=clock()
    for r in range(3):
        for f in one:
            if clock()-last>=2.8 or sent==0:
                renew();last=clock();pause(.03)
            if s.write(f)!=len(f):raise RuntimeError('Partial USB write')
            s.flush();sent+=1;pause(.12)
            if s.in_waiting:s.read(min(s.in_waiting,4096))
        report(f'Round {r+1} queued (not a receiver ACK)')
    return {'sent_frames':sent,'completed_rounds':3,'seconds':round(clock()-start,3),'receiver_ack':False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('session',type=pathlib.Path);p.add_argument('payload',type=pathlib.Path)
    p.add_argument('--project',type=pathlib.Path,help='Existing matching NLP-BUS checkout')
    p.add_argument('--port');p.add_argument('--gateway');p.add_argument('--remote',action='append')
    p.add_argument('--confirm-d8',action='store_true',help='Owned isolated bus, receiver armed, controller stopped')
    a=p.parse_args();one=validate_session(a.session,a.payload)
    print('Validated fixed 15768-byte Analyzer fixture, 3 rounds of 200 frames. No keys displayed.')
    if not a.confirm_d8:print('Dry-run only. No serial port opened.');return
    if not (a.project and a.port and a.gateway and a.remote and len(a.remote)==2):
        p.error('Explicit project, port, gateway and two remote UIDs required')
    nodes=[bytes.fromhex(a.gateway)]+[bytes.fromhex(x) for x in a.remote]
    if len(set(nodes))!=3 or any(len(u)!=11 or u[0] not in (1,2) for u in nodes):p.error('Invalid distinct node UIDs')
    state=json.loads((a.project/'build/adaptive_state.json').read_text())
    if (state.get('status'),state.get('bus_baud'),state.get('usb_baud'))!=('stopped',12000,250000):
        raise RuntimeError('Controller must already be stopped at baseline 12/250')
    sys.path.insert(0,str(a.project/'tools'))
    import serial
    from updater import Link
    from adaptive_link import configure,baseline,send,RENEW
    with serial.Serial(a.port,250000,timeout=.025,write_timeout=2) as s:
        l=Link(s);time.sleep(1.5)
        try:
            found=l.discover(3)
            if not all(found.get(u.hex())=='application' for u in nodes):raise RuntimeError('Requested nodes not found')
            with contextlib.redirect_stdout(io.StringIO()):
                ok=configure(s,l,nodes[0],nodes[1:],48000,500000,found=found)
            if not all(ok):raise RuntimeError('Rate qualification failed')
            result=send_rounds(s,one,lambda:send(s,RENEW))
            print(json.dumps(result,indent=2))
        finally:baseline(s,l,wait=True)
    print('Baseline restore routine completed. Verify the isolated result independently; no receiver ACK or launch.')
if __name__=='__main__':main()
