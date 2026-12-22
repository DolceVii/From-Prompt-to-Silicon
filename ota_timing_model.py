#!/usr/bin/env python3
"""Illustrative transfer model; not measured on a physical bus.
Assumes 8 kbit/s, short wire, no collisions and enough USB admission capacity.
Control ACK/page flash/MAC and retries make real times longer.
"""
import argparse
import math

def estimate(pages, node=1, host_turnaround_ms=3.0, chunk_bytes=6, window=4):
    if not 1<=node<=65533 or not 1<=window<=4 or chunk_bytes not in (6,8):raise ValueError('bad model parameters')
    if pages<1 or pages>224 or host_turnaround_ms<0:raise ValueError('bad page count or host delay')
    # Nominal SOF 375us + gap 125us + 17*8*125us = 17.5ms.
    frame=17.5
    command_wire=42*10/115.2
    queued_wire=10*10/115.2
    tx_ok_wire=13*10/115.2
    slots=math.ceil(128/chunk_bytes)
    jitter=[8+(node*17+seq*13)%11 for seq in range(slots)]
    # Single frame host waits for FW TX OK before next FW RAW line.
    seq_ms=sum(command_wire+j+frame+tx_ok_wire+host_turnaround_ms for j in jitter)
    # Pipelined ideal: initial admission+jitter once, subsequent queued frames
    # limited by the gateway post-transmit gap or USB handshake, whichever is slower.
    bus_spacing=frame+8+node%17
    serial_spacing=command_wire+queued_wire+host_turnaround_ms
    steady=max(bus_spacing,serial_spacing)
    pipe_ms=seq_ms if window==1 else min(seq_ms,command_wire+jitter[0]+frame+tx_ok_wire+(slots-1)*steady)
    control_frames=8 if chunk_bytes==6 else 6 # initial/final QUERY pair, split/full page MAC ACKs
    control_floor=control_frames*(frame+8)
    return dict(pages=pages,slots=slots,frames_per_page=slots+control_frames,
                single_burst_ms=round(seq_ms,3),ideal_pipeline_burst_ms=round(pipe_ms,3),
                burst_saving_seconds=round((seq_ms-pipe_ms)*pages/1000,3),
                single_page_estimate_s=round((seq_ms+control_floor)/1000,4),
                pipeline_page_estimate_s=round((pipe_ms+control_floor)/1000,4),
                full_transfer_floor_s=round(pages*(slots+control_frames)*(frame+8)/1000,3),
                pipeline_estimate_s=round(pages*(pipe_ms+control_floor)/1000,3),
                theoretical_steady_frames_per_second=round(1000/(frame+8),3))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--pages',type=int,default=197);p.add_argument('--node',type=int,default=1);p.add_argument('--host-ms',type=float,default=3);p.add_argument('--window',type=int,default=4)
    a=p.parse_args()
    import json
    for n in (6,8):print(f'{n}-byte bursts (8B requires unflashed experimental bootloader):\n'+json.dumps(estimate(a.pages,a.node,a.host_ms,n,a.window),indent=2))
