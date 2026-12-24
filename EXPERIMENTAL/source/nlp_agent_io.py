"""Machine-readable agent tools for the generic IO_RAW API. No device credentials."""
from nlp_io import IO,Mode,Bus
from nlp_batch import BatchIO

def prop(t,description,**kw):return dict(type=t,description=description,**kw)
PIN=prop('integer','Arduino pin number; A0..A5 are 14..19',minimum=2,maximum=19)
NODE=prop('integer','Verified NLP node id',minimum=1,maximum=65533)
BYTE=prop('integer','Byte',minimum=0,maximum=255)
DATA=prop('array','Bytes for a bounded transaction',items=BYTE,maxItems=32)

def spec(name,desc,params,required,write=True):
 return dict(name=name,description=desc,parameters=dict(type='object',properties={'node':NODE,**params},required=['node',*required],additionalProperties=False),physical_write=write)
TOOLS=[
 spec('resources','Discover pin modes, reserved pins, supported protocols',{},[],False),
 spec('gpio_mode','Claim a verified wired GPIO. Keep unknown lines as inputs.',{'pin':PIN,'mode':prop('integer','1 input; 2 pull-up; 3 output; 4 open drain',enum=[1,2,3,4]),'initial':prop('integer','Initial value, open drain 1 releases',enum=[0,1])},['pin','mode','initial']),
 spec('gpio_write','Write an already configured GPIO',{'pin':PIN,'value':prop('integer','Low or high',enum=[0,1])},['pin','value']),
 spec('gpio_read','Read an already configured pin',{'pin':PIN},['pin'],False),
 spec('adc','Claim and sample an analog pin (A0..A5)',{'pin':PIN},['pin']),
 spec('pwm','Claim supported PWM pin and set duty',{'pin':PIN,'value':BYTE},['pin','value']),
 spec('release_pin','Release a configured GPIO/PWM/ADC pin to high impedance',{'pin':PIN},['pin']),
 spec('bus_config','Claim I2C/SPI/1-Wire/UART with known wiring. Bus codes 1..4. I2C b=0 100k or 1 400k. SPI a=CS,b=(rate index<<2)|mode. 1-Wire a=pin. UART a=RX,b=(rate code<<5)|TX.',{'bus':prop('integer','Bus code',enum=[1,2,3,4]),'a':BYTE,'b':BYTE},['bus','a','b']),
 spec('bus_release','Release an active bus to high impedance',{'bus':prop('integer','Bus code',enum=[1,2,3,4])},['bus']),
 spec('i2c_scan','Probe addresses on already configured safe I2C bus, do not infer model solely from address',{},[]),
 spec('onewire_search','Search ROM ids on already configured safe 1-Wire pin',{},[]),
 spec('transfer','Execute a bounded transaction. bus=1 I2C arg=address; 2 SPI; 3 1-Wire arg=reset flag; 4 UART. read is read count.',{'bus':prop('integer','Bus code',enum=[1,2,3,4]),'data':DATA,'arg':BYTE,'read':prop('integer','Read length',minimum=0,maximum=32)},['bus','data','arg','read']),
 spec('gpio_sequence','Run up to 8 GPIO write/read/port/delay steps after all pins have been configured. Four bytes per step; opcode 3 write, 4 read, 5 port, 32 delay up to 2000 us.',{'steps':prop('array','Four-byte steps',items=prop('array','Step',items=BYTE,minItems=4,maxItems=4),minItems=1,maxItems=8)},['steps'])]

# v0.9 tools are intent-first and use compact binary payloads behind the
# existing text-to-wire gateway; the client negotiates legacy fallback.
BRIDGE=prop('integer','Verified USB-connected gateway node ID',minimum=1,maximum=65533)
TOOLS.extend([
 spec('batch_resources','Read all pin ownership/modes in a compact semantic snapshot on v0.10 (v0.9 batch/v0.8 maps fallback); fallback to legacy maps if unavailable. Pin modes describe firmware claims, not attached electrical hardware.',{'bridge':BRIDGE},['bridge'],False),
 spec('batch_i2c_scan','Semantic fast path on v0.10; probe addresses on already configured electrically verified 100/400 kHz I2C bus. ACK locates address only; verify model/controller from datasheet and readback.',{'bridge':BRIDGE},['bridge']),
 spec('batch_onewire_search','Find ROM IDs on an already configured known safe 1-Wire pin; verify CRC. Never probe arbitrary unknown pins.',{'bridge':BRIDGE},['bridge']),
 spec('batch_transfer','Execute bounded I2C/SPI/1-Wire/UART transaction, verified by negotiated batch or legacy reply.',{'bridge':BRIDGE,'bus':prop('integer','Bus code',enum=[1,2,3,4]),'data':DATA,'arg':BYTE,'read':prop('integer','Read length',minimum=0,maximum=32)},['bridge','bus','data','arg','read']),
 spec('batch_strobe_stream','Generic bounded port-mask stream with high/low strobe; all output pins must already be claimed, no reserved pins, strobe distinct. Requires negotiated v0.10 support. Values outside mask are invalid.',{'bridge':BRIDGE,'port':prop('integer','Arduino pin group 0 D0-D7, 1 D8-D15, 2 D16-D19',minimum=0,maximum=2),'mask':prop('integer','Claimed output bit mask',minimum=1,maximum=255),'strobe':PIN,'width_us':prop('integer','High pulse microseconds',minimum=1,maximum=255),'gap_us':BYTE,'values':prop('array','Port values masked to declared outputs',items=BYTE,minItems=1,maxItems=25)},['bridge','port','mask','strobe','width_us','gap_us','values']),
 spec('batch_gpio_sequence','Local validated compact GPIO sequence, 32 encoded bytes maximum. Four bytes per typed step: 3 write, 4 read, 5 port, 32 delay up to 2000 us, 33 high pulse on verified output (pin,0,1..255 us). No arbitrary code, total delay <=8000 us. Legacy fallback supports only old <=8 steps.',{'bridge':BRIDGE,'steps':prop('array','Four-byte steps',items=prop('array','Step',items=BYTE,minItems=4,maxItems=4),minItems=1,maxItems=32)},['bridge','steps']),
])

def execute(serial,tool,args,allow_write=False):
    schema=next((x for x in TOOLS if x['name']==tool),None)
    if schema is None:raise ValueError('Unknown tool')
    if schema['physical_write'] and not allow_write:raise PermissionError('Physical I/O requires explicit write permission')
    required=set(schema['parameters']['required']);allowed=set(schema['parameters']['properties'])
    if not required<=args.keys() or not args.keys()<=allowed:raise ValueError('Invalid arguments')
    def validate(value,rule):
        kind=rule['type']
        if kind=='integer' and (type(value)!=int or not rule.get('minimum',-2**31)<=value<=rule.get('maximum',2**31-1) or ('enum'in rule and value not in rule['enum'])):raise ValueError('Invalid integer parameter')
        if kind=='array':
            if not isinstance(value,list) or not rule.get('minItems',0)<=len(value)<=rule.get('maxItems',32):raise ValueError('Invalid array')
            for i in value:validate(i,rule['items'])
    for k,v in args.items():validate(v,schema['parameters']['properties'][k])
    a=dict(args);node=a.pop('node')
    if tool.startswith('batch_'):
        io=BatchIO(serial,node,a.pop('bridge'))
        dispatch={'batch_resources':io.resources,'batch_i2c_scan':io.scan_i2c_fast,
                  'batch_onewire_search':lambda:[x.hex() for x in io.search_onewire()],
                  'batch_transfer':lambda bus,data,arg,read:list(io.xfer(bus,bytes(data),arg,read)),
                  'batch_gpio_sequence':lambda steps:list(io.sequence(steps)),
                  'batch_strobe_stream':lambda **block:list(io.strobe_sequence([block]))}
        return {'node':node,'tool':tool,'result':dispatch[tool](**a)}
    io=IO(serial,node)
    dispatch={'resources':io.resources,'gpio_mode':lambda pin,mode,initial:io.mode(pin,mode,initial),'gpio_write':lambda pin,value:io.write(pin,value),'gpio_read':lambda pin:io.read(pin),'adc':lambda pin:io.adc(pin),'pwm':lambda pin,value:io.pwm(pin,value),'release_pin':lambda pin:io.release_pin(pin),'bus_config':lambda bus,a,b:io.configure(bus,a,b),'bus_release':lambda bus:io.release_bus(bus),'i2c_scan':io.scan_i2c_fast,'onewire_search':lambda:[x.hex() for x in io.search_onewire()],'transfer':lambda bus,data,arg,read:list(io.xfer(bus,bytes(data),arg,read)),'gpio_sequence':lambda steps:list(io.sequence(steps))}
    return {'node':node,'tool':tool,'result':dispatch[tool](**a)}
if __name__=='__main__':
    import json;print(json.dumps(TOOLS,indent=2))
