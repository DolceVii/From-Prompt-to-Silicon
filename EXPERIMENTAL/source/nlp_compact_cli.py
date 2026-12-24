"""Safe user CLI for explicit legacy or compact USB, no mode guessing."""
import argparse,json,time,re
from nlp_safe_session import open_guarded
from nlp_inventory import Inventory
from nlp_mcp_inventory import Scope
from nlp_batch import BatchIO
from nlp_io import Bus
from examples.dual_lcd_clock import I2CLCD

def run(raw,*,transport,gateway,gateway_uid,node,action,allow_write=False,verified_wiring=False,pin=None,address=None,text='',row=0,initialize=False):
    if action not in ('inventory','gpio-read','i2c-lcd'):raise ValueError('Unsupported action')
    if action!='inventory' and not (allow_write is True and verified_wiring is True):raise PermissionError('Active physical operations require --allow-write and --verified-wiring')
    if action=='gpio-read' and (type(pin) is not int or not 2<=pin<=19 or pin in (8,13)):raise ValueError('Specify verified input pin')
    if action=='i2c-lcd' and (type(address) is not int or not 8<=address<=119 or type(row) is not int or row not in (0,1) or type(text) is not str or len(text)>16 or any(not 32<=ord(c)<=126 for c in text)):
        raise ValueError('Verified address and printable ASCII text 0..16, row 0/1 required')
    guard=open_guarded(raw,transport=transport,expected_gateway=gateway,expected_uid=gateway_uid,allowed_nodes=[node],allow_write=action!='inventory' and allow_write,verified_wiring=verified_wiring)
    inv=Inventory(guard,io_factory=lambda s,n:BatchIO(s,n,guard.bridge))
    try:
        if action=='inventory':return inv.observe([node],fresh=True)
        if action=='gpio-read':
            scope=Scope([node],gpio_in=[(node,pin)],allow_write=True,wiring_verified=True)
            try:return scope.call(lambda:inv,'gpio_read',{'node':node,'pin':pin})
            finally:
                errors=scope.close(inv)
                if errors:raise RuntimeError('GPIO release uncertain: '+str(errors))
        io=inv.client(node);mask=(1<<18)|(1<<19)
        if io.maps()['free']&mask!=mask:raise RuntimeError('I2C pins not free; no claim attempted')
        io.configure(Bus.I2C) # Claim only after exact acknowledgement.
        try:
            lcd=I2CLCD(io,address)
            if initialize:lcd.initialize()
            lcd.put(row,0,text)
            return {'node':node,'address':address,'row':row,'text':text,'acknowledged':True,'visible_display_verified':False}
        finally:io.release_bus(Bus.I2C)
    finally:guard.close()

def main(argv=None,*,serial_factory=None,sleep=time.sleep):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--port',required=True);p.add_argument('--transport',choices=('legacy','compact'),required=True);p.add_argument('--gateway',type=int,required=True);p.add_argument('--gateway-uid');p.add_argument('--node',type=int,required=True);p.add_argument('--allow-write',action='store_true');p.add_argument('--verified-wiring',action='store_true');p.add_argument('--pin',type=int);p.add_argument('--address',type=lambda x:int(x,0));p.add_argument('--text',default='');p.add_argument('--row',type=int,default=0);p.add_argument('--initialize',action='store_true');p.add_argument('action',choices=('inventory','gpio-read','i2c-lcd'));a=p.parse_args(argv)
    # Reject missing permissions before opening a port (opening may reset a node).
    if not 1<=a.gateway<=65533 or not 1<=a.node<=65533:p.error("Invalid node ID")
    if a.gateway_uid is not None and not re.fullmatch(r"[0-9A-Fa-f]{16}",a.gateway_uid):p.error("Invalid gateway UID")
    if a.action!='inventory' and not (a.allow_write and a.verified_wiring and a.gateway_uid):p.error('Active operations require --allow-write --verified-wiring --gateway-uid')
    if a.action=="gpio-read" and (a.pin is None or not 2<=a.pin<=19 or a.pin in (8,13)):p.error("Verified input pin required")
    if a.action=="i2c-lcd" and (a.address is None or not 8<=a.address<=119 or a.row not in (0,1) or len(a.text)>16 or any(not 32<=ord(c)<=126 for c in a.text)):p.error("Verified address and printable ASCII text 0..16, row 0/1 required")
    if serial_factory is None:
        import serial
        serial_factory=serial.Serial
    raw=serial_factory(port=None,baudrate=115200,timeout=.25,write_timeout=2);raw.dtr=False;raw.rts=False;raw.port=a.port
    try:
        raw.open();sleep(.8);raw.reset_input_buffer();result=run(raw,transport=a.transport,gateway=a.gateway,gateway_uid=a.gateway_uid,node=a.node,action=a.action,allow_write=a.allow_write,verified_wiring=a.verified_wiring,pin=a.pin,address=a.address,text=a.text,row=a.row,initialize=a.initialize);print(json.dumps(result,indent=2));return result
    finally:
        if getattr(raw,'is_open',True):raw.close()
if __name__=='__main__':main()
