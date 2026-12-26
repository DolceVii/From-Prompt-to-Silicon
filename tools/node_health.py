"""Per-member observation and bounded baseline rediscovery policy.
Missing members are not silently removed from the expected set. Only an
explicitly expected application UID may re-enter the active set.
"""
from collections import deque
from statistics import median

class MemberHealth:
    def __init__(self):
        self.received=self.lost=self.raw_losses=self.recovered=self.consecutive_misses=0
        self.last_good=None;self.present=False;self.rtt=deque(maxlen=50)
    def observe(self,first,ok,elapsed_ms,now):
        self.raw_losses+=not first;self.received+=ok;self.lost+=not ok
        self.recovered+=bool(ok and not first)
        if ok:self.last_good=now;self.consecutive_misses=0;self.rtt.append(elapsed_ms)
        else:self.consecutive_misses+=1
    def snapshot(self,now):
        v=sorted(self.rtt)
        return {'present':self.present,'received':self.received,'lost':self.lost,
                'raw_losses':self.raw_losses,'recovered':self.recovered,
                'consecutive_misses':self.consecutive_misses,
                'last_good_age_s':None if self.last_good is None else round(max(0,now-self.last_good),3),
                'rtt_p50_ms':round(median(v),3) if v else None,
                'rtt_p95_ms':round(v[int(.95*(len(v)-1))],3) if v else None}

class Membership:
    def __init__(self,gateway,remote,scan_min=30,scan_max=120):
        self.gateway=gateway;self.expected=tuple(remote);self.active=tuple(remote)
        self.health={u:MemberHealth() for u in (gateway,*remote)}
        self.scan_min=scan_min;self.scan_max=scan_max;self.scan_interval=scan_min;self.next_scan=None
    def baseline_members(self,found):
        # Discovery never silently adds an unknown UID or a node in boot mode.
        return tuple(u for u in self.expected if found.get(u.hex())=='application')
    def qualified(self,active,now):
        old_missing=self.missing
        self.active=tuple(active)
        for u,h in self.health.items():
            present=u==self.gateway or u in self.active
            h.present=present
            if present:h.consecutive_misses=0
        if self.missing:
            self.scan_interval=(min(self.scan_interval*2,self.scan_max) if old_missing==self.missing and self.next_scan is not None else self.scan_min)
            self.next_scan=now+self.scan_interval
        else:self.scan_interval=self.scan_min;self.next_scan=None
    @property
    def missing(self):return tuple(u for u in self.expected if u not in self.active)
    def isolated_failure(self):
        # Two consecutive terminal misses on one remote, with a healthy
        # gateway and other active remotes; baseline discovery precedes fallback.
        failing=[u for u in self.active if self.health[u].consecutive_misses>=2]
        return failing[0] if len(failing)==1 and self.health[self.gateway].consecutive_misses==0 and all(self.health[u].consecutive_misses==0 for u in self.active if u!=failing[0]) else None
    def rediscover_due(self,now):return self.next_scan is not None and now>=self.next_scan
    def snapshot(self,now):
        return {'expected_nodes':[u.hex() for u in (self.gateway,*self.expected)],
                'nodes':[u.hex() for u in (self.gateway,*self.active)],
                'missing_nodes':[u.hex() for u in self.missing],
                'degraded':bool(self.missing),'node_metrics':{u.hex():h.snapshot(now) for u,h in self.health.items()},
                'next_discovery_s':None if self.next_scan is None else round(max(0,self.next_scan-now),3)}
