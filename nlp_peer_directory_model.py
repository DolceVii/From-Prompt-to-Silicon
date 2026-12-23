"""v0.19 DESIGN MODEL ONLY. No firmware or serial side effects."""
from dataclasses import dataclass
PIN_MASK=(1<<20)-1
WORDS=9
@dataclass(frozen=True)
class DirectorySummary:
    uid:int
    features:int
    supported:int
    free:int
    def encode(self):
        for v,maxv in [(self.uid,(1<<64)-1),(self.features,0xffffffff),(self.supported,PIN_MASK),(self.free,PIN_MASK)]:
            if type(v) is not int or not 0<=v<=maxv:raise ValueError("Invalid directory metadata")
        if self.uid in (0,(1<<64)-1) or self.free&~self.supported:raise ValueError("UID or resource mask invalid")
        return self.uid.to_bytes(8,"big")+self.features.to_bytes(4,"big")+self.supported.to_bytes(3,"big")+self.free.to_bytes(3,"big")
    @classmethod
    def decode(cls,b):
        if type(b) is not bytes or len(b)!=18:raise ValueError("Expected atomic 18-byte summary")
        obj=cls(int.from_bytes(b[:8],"big"),int.from_bytes(b[8:12],"big"),int.from_bytes(b[12:15],"big"),int.from_bytes(b[15:18],"big"))
        obj.encode();return obj

class Assembler:
    def __init__(self,source,tag,deadline):
        if type(source)is not int or source not in (1,2,3) or type(tag)is not int or not 1<=tag<=65535:raise ValueError("Invalid provisioned source/tag")
        self.source=source;self.tag=tag;self.deadline=deadline;self.words={};self.poison=False
    def chunk(self,*,source,tag,index,value,now):
        if self.poison or now>self.deadline:raise ValueError("Expired or poisoned snapshot")
        if source!=self.source or tag!=self.tag or type(index)is not int or not 0<=index<WORDS or type(value)is not int or not 0<=value<=65535:raise ValueError("Wrong snapshot/index/value")
        if index in self.words and self.words[index]!=value:self.poison=True;raise ValueError("Conflicting duplicate")
        self.words[index]=value
    def complete(self,now):
        if self.poison or now>self.deadline or len(self.words)!=WORDS:raise ValueError("Incomplete/expired directory; no partial publish")
        return DirectorySummary.decode(b"".join(self.words[i].to_bytes(2,"big") for i in range(WORDS)))

class BoundedDirectory:
    def __init__(self,local,peers):
        if type(local)is not int or local not in (1,2,3):raise ValueError("Unknown role")
        self.peers=frozenset(peers)
        if not self.peers or any(type(n)is not int or n not in (1,2,3) or n==local for n in self.peers):raise ValueError("Bounded two-peer provision required")
        self.records={}
    def publish(self,peer,complete,now):
        if peer not in self.peers or not isinstance(complete,DirectorySummary):raise ValueError("Unprovisioned or incomplete metadata")
        complete.encode()
        self.records[peer]=(complete,now)
    def inspect(self,peer,now,ttl=60):
        if peer not in self.peers:raise ValueError("Unknown peer")
        if peer not in self.records:return {"health":"unknown","metadata":None}
        rec,t=self.records[peer];age=max(0,now-t)
        return {"health":"stale" if age>=ttl else "metadata_recent","metadata":rec,"age_s":age,"identity_authenticated":False}
