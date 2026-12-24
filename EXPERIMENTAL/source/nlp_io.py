#!/usr/bin/env python3
"""NLP-BUS generic v0.8/v0.9 I/O client. Device logic stays on the host."""
import argparse, contextlib, time
from enum import IntEnum
class Op(IntEnum):
    MAP=1;MODE=2;WRITE=3;READ=4;PORT=5;PWM=6;ADC=7;RELEASE=8;CONFIG=9;BEGIN=10;PUSH=11;XFER=12;FETCH=13;END=14;SCAN=15;SEQ=16;PEER_POLICY=17
class Mode(IntEnum):
    IN=1;PULLUP=2;OUT=3;OD=4
class Bus(IntEnum):
    I2C=1;SPI=2;ONEWIRE=3;UART=4

def pack(op,a=0,b=0,c=0):
    vals=tuple(int(x) for x in (op,a,b,c))
    if not 1<=vals[0]<=17 or any(not 0<=x<=255 for x in vals[1:]):raise ValueError('Invalid operation field')
    return (vals[0]<<24)|(vals[1]<<16)|(vals[2]<<8)|vals[3]

class IO:
    def __init__(self,serial,node,timeout=8):
        if not 1<=node<=65533:raise ValueError('Directed node ID required')
        self.ser=serial;self.node=node;self.timeout=timeout
    def _command(self,cmd):
        prefix=f'ANSWER NODE {self.node} IO ';err=f'ERROR NODE {self.node} IO '
        self.ser.write((cmd+'\n').encode('ascii'));self.ser.flush();limit=time.monotonic()+self.timeout
        while time.monotonic()<limit:
            line=self.ser.readline().decode('ascii','replace').strip()
            if line.startswith(prefix):return int(line[len(prefix):])
            if line.startswith(err) or line.startswith(('REQUEST BUSY','JOIN IN PROGRESS','NO CONFIRMATION','INVALID ')):raise RuntimeError(line)
        raise TimeoutError('No matching IO reply; do not blindly retry non-idempotent operations')
    def call(self,op,a=0,b=0,c=0):return self._command(f'SET {self.node} IO {pack(op,a,b,c)}')
    def free(self):return self._command(f'GET {self.node} IO')
    def maps(self):return {name:self.call(Op.MAP,i) for i,name in enumerate(('free','raw_claimed','named_claimed'))}
    def version(self):return self.call(Op.MAP,4)
    def resources(self):
        maps=self.maps();supported=self.call(Op.MAP,5);features=self.call(Op.MAP,6)
        modes={0:'FREE',1:'INPUT',2:'PULLUP',3:'OUTPUT',4:'OPEN_DRAIN',5:'PWM',6:'ADC',7:'I2C',8:'SPI',9:'ONEWIRE',10:'UART'}
        pins=[]
        for p in range(20):
            mode=self.call(Op.MAP,3,p) if maps['raw_claimed']&(1<<p) else 0
            pins.append(dict(pin=p,label=f'A{p-14}' if p>=14 else f'D{p}',status='CLAIMED' if mode else 'RESERVED' if not supported&(1<<p) else 'FREE',mode=modes.get(mode,'UNKNOWN'),adc=p>=14,pwm=p in (3,5,6,9,10,11)))
        return {'node':self.node,'api_version':self.version(),'features':features,'pins':pins,'maps':maps,'i2c_pins':[18,19],'spi_pins':[10,11,12,13],'usb_uart':[0,1],'nlp_bus':8}
    def _fetch(self,n):
        if n<0:raise OSError(f'Peripheral status {n}')
        if n>32:raise RuntimeError('Invalid response length')
        return bytes(self.call(Op.FETCH,i) for i in range(n))
    def scan_i2c_fast(self):
        with self.stage():bits=self._fetch(self.call(Op.SCAN,Bus.I2C))
        if len(bits)!=14:raise RuntimeError('Invalid scan bitmap')
        return [i+8 for i in range(112) if bits[i>>3]&(1<<(i&7))]
    def search_onewire(self,max_devices=32):
        if not 1<=max_devices<=64:raise ValueError('Bounded device count required')
        previous=b'';seen=[]
        for _ in range(max_devices):
            with self.stage(previous):data=self._fetch(self.call(Op.SCAN,Bus.ONEWIRE))
            if not data:return seen
            if len(data)!=9 or not data[0] or crc8(data[:7])!=data[7] or data[8]>64:raise RuntimeError('Invalid 1-Wire ROM or CRC')
            rom=data[:8]
            if rom in seen:raise RuntimeError('Duplicate ROM search result')
            seen.append(rom)
            if data[8]==0:return seen
            previous=data
        raise RuntimeError('1-Wire discovery limit reached')
    def sequence(self,steps):
        steps=list(steps)
        if not 1<=len(steps)<=8:raise ValueError('1..8 bounded operations required')
        encoded=bytearray()
        for step in steps:
            if len(step)!=4 or int(step[0]) not in (Op.WRITE,Op.READ,Op.PORT,32) or any(not 0<=int(x)<=255 for x in step):raise ValueError('Invalid sequence step')
            if int(step[0])==32 and (int(step[1]) or (int(step[2])<<8|int(step[3]))>2000):raise ValueError('Delay must be 0..2000 us')
            encoded.extend(map(int,step))
        with self.stage(encoded):return self._fetch(self.call(Op.SEQ))
    def mode(self,p,mode,initial=0):return self.call(Op.MODE,p,initial,mode)
    def write(self,p,val):return self.call(Op.WRITE,p,0,val)
    def read(self,p):return self.call(Op.READ,p)
    def port(self,p,mask,value):return self.call(Op.PORT,p,mask,value)
    def port_read(self,p,mask):return self.call(Op.PORT,p|128,mask)
    def pwm(self,p,value):return self.call(Op.PWM,p,0,value)
    def adc(self,p):return self.call(Op.ADC,p)
    def release_pin(self,p):return self.call(Op.RELEASE,0,0,p)
    def configure(self,bus,a=0,b=0):return self.call(Op.CONFIG,bus,a,b)
    def release_bus(self,bus):return self.call(Op.RELEASE,bus)
    @contextlib.contextmanager
    def stage(self,data=b''):
        data=bytes(data)
        if len(data)>32:raise ValueError('32 bytes maximum per staged transaction')
        self.call(Op.BEGIN)
        try:
            for i in range(0,len(data),2):
                chunk=data[i:i+2];self.call(Op.PUSH,len(chunk),chunk[0],chunk[1] if len(chunk)==2 else 0)
            yield
        finally:self.call(Op.END)
    def xfer(self,bus,data=b'',arg=0,read=0):
        with self.stage(data):
            n=self.call(Op.XFER,bus,arg,read)
            if n<0:raise OSError(f'Peripheral status {n}')
            if n>32:raise RuntimeError('Invalid response length')
            return bytes(self.call(Op.FETCH,i) for i in range(n))
    def i2c_scan(self):
        # Caller must have configured I2C. An address ACK identifies a responding address, not the model.
        found=[]
        for addr in range(8,120):
            with self.stage():
                if self.call(Op.XFER,Bus.I2C,addr,0)==0:found.append(addr)
        return found
    def i2c(self,addr,tx=b'',read=0):return self.xfer(Bus.I2C,tx,addr,read)
    def spi(self,tx):return self.xfer(Bus.SPI,tx)
    def onewire(self,tx=b'',read=0,reset=True):return self.xfer(Bus.ONEWIRE,tx,int(reset),read)
    def uart(self,tx=b'',read=0):return self.xfer(Bus.UART,tx,0,read)
    def ds18b20(self,rom):
        rom=bytes(rom)
        if len(rom)!=8 or rom[0]!=0x28 or crc8(rom[:7])!=rom[7]:raise ValueError('Valid DS18B20 ROM required')
        # Externally powered DS18B20, not parasite power. 12-bit worst-case conversion wait.
        self.onewire(b"\x55"+rom+b"\x44",0);time.sleep(.8)
        scratch=self.onewire(b"\x55"+rom+b"\xbe",9)
        if len(scratch)!=9 or crc8(scratch[:8])!=scratch[8]:raise RuntimeError('DS18B20 scratchpad CRC failed')
        return int.from_bytes(scratch[:2],'little',signed=True)/16.0

def crc8(data):
    crc=0
    for v in data:
        for _ in range(8):
            mix=(crc^v)&1;crc>>=1
            if mix:crc^=0x8c
            v>>=1
    return crc

class MatrixKeypad:
    """Host-side scan of known passive wiring; no device-specific firmware."""
    def __init__(self,io,rows,cols):
        self.io=io;self.rows=tuple(rows);self.cols=tuple(cols);pins=self.rows+self.cols
        if not self.rows or not self.cols or len(self.cols)>6 or len(set(pins))!=len(pins):raise ValueError('Distinct rows and columns; at most 6 columns')
    def begin(self):
        pins=self.rows+self.cols;free=self.io.maps()['free']
        if any(not free&(1<<p) for p in pins):raise RuntimeError('Keypad pin occupied')
        for p in self.rows:self.io.mode(p,Mode.OD,1)
        for p in self.cols:self.io.mode(p,Mode.PULLUP)
    def scan(self):
        pressed=[]
        for r,p in enumerate(self.rows):
            steps=[(Op.WRITE,p,0,0)]+[(Op.READ,c,0,0) for c in self.cols]+[(Op.WRITE,p,0,1)]
            values=self.io.sequence(steps)
            if len(values)!=len(self.cols):raise RuntimeError('Invalid matrix read')
            pressed.extend((r,c) for c,v in enumerate(values) if v==0)
        return pressed

class ParallelLCD:
    """HD44780-compatible 16x2, 4-bit, R/W tied to GND; no LCD firmware."""
    def __init__(self,io,rs=12,e=11,data=(7,6,5,3),rw=None):
        self.io=io;self.rs=rs;self.e=e;self.data=tuple(data);self.rw=rw
        self.pins=(rs,e,*self.data)+(() if rw is None else (rw,))
        if len(self.data)!=4 or len(set(self.pins))!=len(self.pins):raise ValueError('Distinct pins required')
    def _nibble(self,n):
        groups={}
        for i,p in enumerate(self.data):
            port=p//8;bit=1<<(p%8);mask,v=groups.get(port,(0,0));groups[port]=(mask|bit,v|(bit if n&(1<<i) else 0))
        self.io.write(self.e,0)
        for port,(mask,v) in groups.items():self.io.port(port,mask,v)
        time.sleep(.002)
        for port,(mask,v) in groups.items():
            if self.io.port_read(port,mask)!=v:raise RuntimeError('LCD GPIO data mismatch before E pulse')
        self.io.write(self.e,1);time.sleep(.002);self.io.write(self.e,0);time.sleep(.002)
    def byte(self,n,rs=0):
        self.io.write(self.rs,rs);self._nibble(n>>4);self._nibble(n&15)
        if not rs and n in (1,2):time.sleep(.003)
    def begin(self):
        pins=self.pins;maps=self.io.maps();occupied=maps['raw_claimed']|maps['named_claimed']
        if any(occupied&(1<<p) or not maps['free']&(1<<p) for p in pins):raise RuntimeError('LCD pin occupied; release it before configuring')
        ordered=(self.e,)+(() if self.rw is None else (self.rw,))+(self.rs,*self.data)
        for p in ordered:self.io.mode(p,Mode.OUT,0)
        time.sleep(.15)
        self._nibble(3);time.sleep(.02);self._nibble(3);time.sleep(.005);self._nibble(3);self._nibble(2)
        for cmd in (0x28,0x08,0x01,0x06,0x0C):self.byte(cmd)
    def _read_nibble(self):
        groups={}
        for p in self.data:groups[p//8]=groups.get(p//8,0)|(1<<(p%8))
        self.io.write(self.e,1);time.sleep(.002)
        try:
            values={port:self.io.port_read(port,mask) for port,mask in groups.items()}
            if any(self.io.port_read(port,mask)!=value for port,value in values.items() for mask in (groups[port],)):
                raise RuntimeError('LCD data unstable while E high')
        finally:self.io.write(self.e,0);time.sleep(.002)
        return sum(((values[p//8]>>(p%8))&1)<<i for i,p in enumerate(self.data))
    def read_text(self,row=0,col=0,count=16):
        if self.rw is None:raise ValueError('R/W must be connected to an MCU pin')
        if row not in (0,1) or not 0<=col<16 or not 0<=count<=16-col:raise ValueError('Invalid LCD range')
        self.byte(0x80+row*0x40+col)
        # Never drive data against the display: inputs first, RW high last.
        for p in self.data:self.io.mode(p,Mode.IN)
        try:
            self.io.write(self.rs,1);self.io.write(self.rw,1)
            result=bytes((self._read_nibble()<<4)|self._read_nibble() for _ in range(count))
            return result
        finally:
            # If any of these acknowledgments fails, do NOT drive the data pins.
            self.io.write(self.e,0);self.io.write(self.rw,0)
            for p in self.data:self.io.mode(p,Mode.OUT,0)
    def text(self,text,row=0,col=0):
        if row not in (0,1) or not 0<=col<16:raise ValueError('Invalid LCD cursor')
        data=text.encode('ascii')
        if len(data)>16-col or any(not 32<=v<=126 for v in data):raise ValueError('Only printable ASCII fitting this row')
        self.byte(0x80+row*0x40+col)
        for c in data:self.byte(c,1)

def main():
    import serial
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--port',required=True);p.add_argument('--node',required=True,type=int);p.add_argument('--allow-write',action='store_true');p.add_argument('action',choices=['map','resources','lcd','lcd-text','lcd-read','i2c-scan','onewire-scan']);p.add_argument('text',nargs='?',default='Hello Word');p.add_argument('--pin',type=int);p.add_argument('--rw',type=int,default=2);p.add_argument('--rw-grounded',action='store_true');a=p.parse_args()
    if a.action not in ('map','resources') and not a.allow_write:p.error('Physical actions require --allow-write')
    s=serial.Serial();s.port=a.port;s.baudrate=115200;s.timeout=.2;s.write_timeout=2;s.dtr=False;s.rts=False;s.open()
    try:
        time.sleep(2);s.reset_input_buffer();io=IO(s,a.node)
        if a.action=='map':print(io.maps())
        elif a.action=='resources':
            import json;print(json.dumps(io.resources(),indent=2))
        elif a.action in ('lcd','lcd-text','lcd-read'):
            lcd=ParallelLCD(io,rw=None if a.rw_grounded else a.rw)
            if a.action=='lcd':lcd.begin()
            if a.action!='lcd-read':lcd.text(a.text)
            if lcd.rw is not None:
                observed=lcd.read_text(count=16 if a.action=='lcd-read' else len(a.text));print('LCD DDRAM:',repr(observed))
                if a.action!='lcd-read' and observed!=a.text.encode('ascii'):raise RuntimeError('LCD readback mismatch')
            else:print('LCD write commands acknowledged; verify visible display.')
        elif a.action=='onewire-scan':
            if a.pin is None:raise ValueError('Specify a verified safe 1-Wire GPIO with --pin')
            io.configure(Bus.ONEWIRE,a.pin)
            try:
                for rom in io.search_onewire():print({'rom':rom.hex(),'family':f'0x{rom[0]:02X}','type':'DS18B20' if rom[0]==0x28 else 'unknown'})
            finally:io.release_bus(Bus.ONEWIRE)
        else:
            io.configure(Bus.I2C)
            try:print([f'0x{x:02X}' for x in io.scan_i2c_fast()])
            finally:io.release_bus(Bus.I2C)
    finally:s.close()
if __name__=='__main__':main()

