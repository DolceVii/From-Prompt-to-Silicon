"""Offline demo: two host agents, one scheduler, simulated resource maps only."""
from concurrent.futures import ThreadPoolExecutor
import pathlib,sys,json
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from nlp_inventory import Inventory
from nlp_mcp_inventory import Scope
from nlp_intent_scheduler import Policy,IntentScheduler
from nlp_io import Op

class SimulatedIO:
    def version(self):return 0x0800
    def maps(self):return {"free":0xFDEFC,"raw_claimed":0,"named_claimed":0}
    def call(self,op,a=0,*_):
        assert op==Op.MAP
        return {5:0xFDEFC,6:0x1FF}[a]

inv=Inventory(None,io_factory=lambda link,node:SimulatedIO())
scheduler=IntentScheduler({"observer_a":Policy(Scope([1])),"observer_b":Policy(Scope([2]))},lambda:inv)
try:
    a,b=scheduler.bind("observer_a"),scheduler.bind("observer_b")
    def task(agent,node):
        agent.submit("first","inventory",{"nodes":[node],"fresh":True})
        r=agent.status("first",wait=2)
        return {"node":node,"status":r["status"],"summary":r.get("result",{}).get("summary"),"demo_only":True}
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures=[pool.submit(task,a,1),pool.submit(task,b,2)]
        print(json.dumps([f.result() for f in futures],indent=2))
finally:
    scheduler.close()
