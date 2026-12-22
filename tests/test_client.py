import pathlib,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from nlp_client import parse_capability,tools_from_capabilities
a=parse_capability("CAPABILITY NODE 2 TANK_LEVEL DRIVER ADC PIN 14 TYPE INT32 ACCESS GET UNIT RAW")
b=parse_capability("CAPABILITY NODE 3 FAN_SPEED DRIVER PWM PIN 5 TYPE INT32 ACCESS GET SET UNIT RAW")
c=parse_capability("CAPABILITY NODE 4 WATER_PUMP DRIVER GPIO_OUT PIN 4 TYPE BOOL ACCESS GET SET UNIT -")
t=tools_from_capabilities([a,b,c])
assert len(t)==5 and t[0]["bus_command"]=="GET 2 TANK_LEVEL"
assert t[2]["parameters"]["properties"]["value"]["maximum"]==255
assert t[-1]["parameters"]["properties"]["value"]["type"]=="boolean"
print("PASS dynamic discovery -> AI tool JSON schema")
