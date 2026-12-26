"""Read the application v26 queue counters; no physical operation."""
import struct
from rtc_time import request

def parse_queue_diag(raw):
    if len(raw)!=8:raise ValueError('Invalid queue diagnostic length')
    expired,blocked,rate_drop,revert=struct.unpack('<4H',raw)
    return dict(status=0,queue_expired=expired,blocked_start=blocked,rate_transition_drops=rate_drop,lease_reverts=revert)

def queue_diag_request(link,uid):
    raw,_,_=request(link,uid,0x6f,timeout=.5,retries=3)
    return parse_queue_diag(raw)
