"""Read-only import; caller owns authorized already-open 57600 UART and signer.
Exact packet retries preserve PACK8 sequence nibble. No serial opening/reset.
"""
import time
from direct_dual_uart import Frame,Decoder,ACK,ERROR,Uncertain
class PackedUARTExchange:
 def __init__(self,raw,*,authorized=False,timeout=.8,retries=3,clock=time.monotonic):
  if authorized is not True:raise PermissionError('operator authorization required')
  if getattr(raw,'baudrate',None)!=57600 or not 0<timeout<=10 or not 0<=retries<=4:raise ValueError('verified 57600 link / bounded retry required')
  self.raw=raw;self.timeout=timeout;self.retries=retries;self.clock=clock;self.decoder=Decoder()
 def __call__(self,f,expect):
  if not expect:raise ValueError('UART always expects ACK')
  packet=f.wire()
  for _ in range(self.retries+1):
   self.decoder.expire()
   if self.raw.write(packet)!=len(packet):raise Uncertain('short write; stop')
   end=self.clock()+self.timeout
   while self.clock()<end:
    pending=getattr(self.raw,'in_waiting',None);n=64 if not isinstance(pending,int) else max(1,min(64,pending))
    for r in self.decoder.feed(self.raw.read(n)):
     if (r.source,r.target,r.seq,r.arg>>8)==(f.target,f.source,f.seq,f.kind) and r.kind in (ACK,ERROR):return r
  raise Uncertain('missing correlated ACK after exact bounded replay; stop')
