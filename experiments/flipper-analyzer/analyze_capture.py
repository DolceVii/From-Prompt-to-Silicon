"""Verify recorded NLP-BUS frames and export a non-identifying measurement table.

Usage: python analyze_capture.py ID input.csv output-dir
Raw frames are never reproduced or published. Relative tick times, opcodes,
lengths, CRC results and RTC pair measurements are derived from supplied bytes.
"""
import argparse,csv,json,pathlib,collections,struct

def crc16(data):
    crc=0xffff
    for b in data:
        crc^=b<<8
        for _ in range(8):
            crc=((crc<<1)^0x1021)&0xffff if crc&0x8000 else (crc<<1)&0xffff
    return crc

def analyze(run, input_file, output_dir):
    output_dir=pathlib.Path(output_dir);output_dir.mkdir(parents=True,exist_ok=True)
    total=valid=errors=0; hist=collections.Counter(); rates=collections.Counter()
    pending={};pairs=0;info_ids=set();first_tick=None;last_tick=None;first_epoch=None
    pairtemps=[];reject=0
    with open(input_file,newline='',encoding='utf-8-sig') as source, (
        output_dir/f'{run}_frames.csv').open('w',newline='',encoding='utf-8') as target:
        reader=csv.DictReader(source)
        writer=csv.writer(target)
        writer.writerow(['elapsed_device_ms','rate_bps','length_bytes','opcode','crc_valid','rtc_pair','rtc_elapsed_ms','rtc_temperature_c'])
        for row in reader:
            t=int(row['device_tick_ms']); n=int(row['length']); rate=int(row.get('rate_bps') or 12000); b=bytes.fromhex(row['frame_hex'])
            if first_tick is None:first_tick=t
            last_tick=t; total+=1
            shape=(len(b)==n and 16<=n<=162 and b[0]==0xd5 and b[1]+4==n and 12<=b[1]<=158)
            ok=shape and crc16(b[1:-2])==int.from_bytes(b[-2:],'little')
            matched=False;rt='';temp=''
            opcode=f'0x{b[2]:02X}' if len(b)>2 else ''
            if ok:
                valid+=1;hist[opcode]+=1;rates[rate]+=1;p=b[14:-2]
                if b[2]==0x81 and len(p)==3 and p[0]==0x10:info_ids.add(b[3:14])
                if b[2]==0x62 and len(p)==13 and not any(b[3:14]):pending[(p[:11],p[11:13])]=t
                elif b[2]==0x63 and len(p)==22 and not any(b[3:14]):
                    key=(p[:11],p[11:13]); prev=pending.pop(key,None)
                    sec,ms,q,flag=struct.unpack('<IHhB',p[13:])
                    if prev is not None and (t-prev)&0xffffffff<2000 and sec<3155760000 and ms<1000 and flag<=1:
                        matched=True;pairs+=1;epoch=sec*1000+ms
                        if first_epoch is None:first_epoch=epoch
                        rt=epoch-first_epoch
                        if flag and -160<=q<=340:temp=q/4;pairtemps.append(temp)
                    else:reject+=1
            else:errors+=1
            writer.writerow([(t-first_tick)&0xffffffff,rate,n,opcode,int(ok),int(matched),rt,temp])
    summary=dict(run=run,records=total,crc_valid=valid,crc_invalid=errors,observed_span_s=round(((last_tick-first_tick)&0xffffffff)/1000,3) if total else 0,
        verified_info_responders=len(info_ids),rates_bps=dict(rates),opcode_counts=dict(hist),matched_rtc_pairs=pairs,unmatched_follow_records=reject,
        temperature_c_min=min(pairtemps) if pairtemps else None,temperature_c_max=max(pairtemps) if pairtemps else None)
    (output_dir/f'{run}_summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    return summary

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('run');a.add_argument('capture');a.add_argument('output_dir');x=a.parse_args()
    print(json.dumps(analyze(x.run,x.capture,x.output_dir),indent=2))
