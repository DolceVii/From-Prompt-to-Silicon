"""Explicit host API for v31 one-slot time-bounded autonomous service.
Caller owns verified identity/transport/target and electrical wiring scope.
"""
from nlp_io import Op
FEATURE=0x200000
RTC_FEATURE=0x800000
MASK=0xfdefc

def number(v,lo,hi):
 if type(v) is not int or not lo<=v<=hi:raise ValueError('Integer out of range')
 return v

def led_spec(pin,half_period_ms,ttl_s):
 number(pin,2,19);number(half_period_ms,50,30000);number(ttl_s,1,65535)
 if not MASK&(1<<pin):raise ValueError('Reserved pin')
 return bytes((pin,))+half_period_ms.to_bytes(2,'big')+ttl_s.to_bytes(2,'big')

def lcd_spec(address,seconds_since_midnight,ttl_s):
 if type(address) is not int or address!=0x27:raise ValueError('Only verified PCF8574 0x27 mapping supported')
 number(seconds_since_midnight,0,86399);number(ttl_s,1,65535)
 return bytes((address,))+seconds_since_midnight.to_bytes(3,'big')+ttl_s.to_bytes(2,'big')

def rtc_spec(lcd_address,rtc_address,ttl_s,*,verified_rtc=False):
 if verified_rtc is not True:raise PermissionError('Explicitly confirmed DS3231 required; address ACK is not identity')
 if type(lcd_address) is not int or lcd_address!=0x27 or type(rtc_address) is not int or rtc_address!=0x68:raise ValueError('Verified PCF8574 0x27 and DS3231 0x68 only')
 number(ttl_s,1,65535);return bytes((lcd_address,rtc_address))+ttl_s.to_bytes(2,'big')

class PeriodicClient:
 def __init__(self,io,*,gateway,verified_identity=False,verified_wiring=False,allow_active=False):
  self.io=io;self.gateway=number(gateway,1,65533)
  if verified_identity is not True:raise PermissionError('Explicit verified target and gateway identity required')
  self.active=verified_wiring is True and allow_active is True
  self.attempted=False
 def check(self):
  if self.io.version()!=0x900:raise RuntimeError('Target has no autonomous periodic service')
  features=self.io.call(Op.MAP,6);number(features,0,0xffffffff)
  if features&FEATURE==0:raise RuntimeError('Target has no autonomous periodic service')
  return features
 def status(self):
  self.check();return self._status()
 def _status(self):
  v=self.io.call(Op.MAP,9);number(v,0,(1<<26)-1)
  mode=v&3;reason=(v>>2)&7;pin=(v>>5)&31;owner=v>>10
  if mode>3 or reason>4 or (mode==0 and owner) or (mode and not owner) or (mode==1 and not MASK&(1<<pin)) or (mode!=1 and pin!=31):raise RuntimeError('Malformed service status')
  return {'mode':mode,'owner':owner,'pin':pin if mode==1 else None,'reason':reason}
 def _start(self,mode,payload,mask):
  if not self.active:raise PermissionError('Explicit active verified wiring scope required')
  self.attempted=False
  features=self.check()
  if mode==3 and features&RTC_FEATURE==0:raise RuntimeError('Target has no autonomous RTC mode')
  if self._status()['mode']:raise RuntimeError('Service already active')
  free=self.io.call(Op.MAP,0);number(free,0,(1<<20)-1)
  if free&mask!=mask:raise RuntimeError('Required resource not free')
  self.attempted=True
  if self.io.batch(13,payload,mode,0)!=b'':raise RuntimeError('Unexpected commit output')
  s=self._status()
  if s['mode']!=mode or s['owner']!=self.gateway:raise RuntimeError('Service start not confirmed; inspect status, no retry')
  return s
 def led(self,pin,half_period_ms,ttl_s):return self._start(1,led_spec(pin,half_period_ms,ttl_s),1<<pin)
 def lcd(self,address,seconds_since_midnight,ttl_s):return self._start(2,lcd_spec(address,seconds_since_midnight,ttl_s),(1<<18)|(1<<19))
 def rtc(self,lcd_address,rtc_address,ttl_s,*,verified_rtc=False):
  payload=rtc_spec(lcd_address,rtc_address,ttl_s,verified_rtc=verified_rtc)
  return self._start(3,payload,(1<<18)|(1<<19))
 def stop(self,*,expected=None,before_commit=None):
  if not self.active:raise PermissionError('Explicit active scope required')
  self.attempted=False
  self.check();s=self._status()
  if expected is not None and s!=expected:raise PermissionError('Service changed/expired; no stop issued')
  if s['mode'] and s['owner']!=self.gateway and getattr(self.io,'node',None)!=self.gateway:raise PermissionError('Only service owner or local USB node may stop')
  if before_commit is not None:before_commit()
  self.attempted=True
  if self.io.batch(13,b'',0,0)!=b'':raise RuntimeError('Unexpected stop output')
  s=self._status()
  if s['mode']:raise RuntimeError('Stop not verified')
  return s
