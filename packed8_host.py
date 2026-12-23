"""Source-only PACK8 OTA host proof. No serial opening, no key reads.
Caller supplies trusted UID/sign callback, exclusive established link, and
exchange(Frame, expect_reply) with exactly one acknowledged frame or None.
Bus bursts are unacknowledged, UART bursts require ACK. No implicit retries.
"""
import struct,binascii
from direct_dual_uart import Frame,ProtocolError,Uncertain,crc16,BEGIN,QUERY,AUTH_LO,AUTH_HI,BURST,PAGE_LO,PAGE_HI,FINISH,ACK,ERROR,LIMIT
MASK=0xffff;CAP=0xfffc;CAP_STATUS=14;DOMAIN=b'\xa8'
class Packed8:
 def __init__(self,source,target,exchange,*,transport,authorized=False):
  if authorized is not True:raise PermissionError('operator authorization required')
  if source==target or not 1<=source<=65534 or not 1<=target<=65534 or transport not in ('bus','uart'):raise ValueError('link identity/transport')
  self.source,self.target,self.exchange,self.transport=source,target,exchange,transport;self.seq=0;self.proven=False
 def _send(self,kind,arg=0,aux=0,value=bytes(4),seq=None,expect=True):
  if seq is None:self.seq=(self.seq+1)&255;seq=self.seq
  f=Frame(self.source,self.target,seq,kind,arg,aux,value);reply=self.exchange(f,expect)
  if not expect:
   if reply is not None:raise Uncertain('unexpected unsolicited reply')
   return None
  if not isinstance(reply,Frame) or (reply.source,reply.target,reply.seq,reply.arg>>8)!=(self.target,self.source,f.seq,kind) or reply.kind not in (ACK,ERROR):raise Uncertain('missing/mismatched ACK; stop')
  if reply.kind==ERROR or reply.arg&255:raise ProtocolError('root rejected',kind=kind,status=reply.arg&255)
  return reply
 def prove(self):
  try:self._send(QUERY,CAP)
  except ProtocolError as e:
   if (e.kind,e.status)!=(QUERY,CAP_STATUS):raise
   self.proven=True;return
  raise ProtocolError('root capability not recognized')
 def upload(self,uid,counter,image,sign,*,differential=True):
  if not self.proven:raise ProtocolError('fresh capability probe required')
  self.proven=False
  if len(uid)!=8 or uid in (bytes(8),b'\xff'*8) or not 1<=counter<=65534 or not 2<=len(image)<=LIMIT or image[:2]==b'\xff'*2:raise ValueError('metadata')
  def tag(data):
   t=sign(data)
   if not isinstance(t,bytes) or len(t)!=8:raise ValueError('MAC length')
   return t
  def bitmap(i,hint=False,p=None):
   q=self._send(QUERY,(0x8000|i) if hint else i,crc16(p) if hint else 0)
   b=int.from_bytes(q.value,'big')
   if q.aux!=i or b&~MASK:raise Uncertain('invalid target bitmap')
   return b
  crc=binascii.crc32(image)&0xffffffff;manifest=tag(uid+struct.pack('>HHI',counter,len(image),crc)+DOMAIN)
  self._send(BEGIN,0x8000|len(image),counter,struct.pack('>I',crc));self._send(AUTH_LO,value=manifest[:4]);self._send(AUTH_HI,value=manifest[4:])
  pages=(len(image)+127)//128;packed=0;skips=0;readback_recoveries=0
  for i in range(pages):
   p=image[i*128:i*128+128].ljust(128,b'\xff');bits=bitmap(i,True,p) if differential else 0;hint=bits==MASK
   def fill(b):
    nonlocal packed
    for k in range(16):
     if b>>k&1:continue
     d=p[8*k:8*k+8];r=self._send(BURST,int.from_bytes(d[:2],'big'),int.from_bytes(d[2:4],'big'),d[4:],seq=((i&15)<<4)|k,expect=self.transport=='uart');packed+=1
     if r is not None and r.aux!=i:raise Uncertain('BURST ACK page index')
    if self.transport=='bus' and b!=MASK:
     b=bitmap(i)
     if b!=MASK:
      for k in range(16):
       if b>>k&1:continue
       d=p[8*k:8*k+8];self._send(BURST,int.from_bytes(d[:2],'big'),int.from_bytes(d[2:4],'big'),d[4:],seq=((i&15)<<4)|k,expect=False);packed+=1
      if bitmap(i)!=MASK:raise Uncertain('missing chunks after bounded replay; stop')
   mac=tag(uid+struct.pack('>HH',counter,i)+p)
   def commit(b):
    fill(b)
    if self._send(PAGE_LO,i,value=mac[:4]).aux!=i:raise Uncertain('PAGE_LO index')
    if self._send(PAGE_HI,i,value=mac[4:]).aux!=i+1:raise Uncertain('PAGE_HI index')
   def commit_checked(b):
    nonlocal readback_recoveries
    try:commit(b)
    except ProtocolError as e:
     # Only an explicit post-write verify failure can enter recovery.
     # QUERY with CRC hint reloads actual flash; the fresh signed page MAC
     # over those bytes must still pass before the index advances.
     if (e.kind,e.status)!=(PAGE_HI,6):raise
     if bitmap(i,True,p)!=MASK:raise Uncertain('post-write flash CRC mismatch; stop')
     commit(MASK)  # exactly one recovery; no extra erase if readback matches
     readback_recoveries+=1
   try:commit_checked(bits);skips+=hint
   except ProtocolError as e:
    if not hint or (e.kind,e.status)!=(PAGE_HI,3):raise
    if bitmap(i)!=0:raise Uncertain('MAC failure reset not verified')
    commit_checked(0)
  if self._send(FINISH,counter).aux!=pages:raise Uncertain('FINISH index')
  return {'pages':pages,'packed_frames':packed,'unchanged_pages':skips,'readback_recoveries':readback_recoveries,'counter':counter,'image_crc':crc}

