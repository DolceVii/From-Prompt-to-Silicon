import argparse,time,tkinter as tk
from console_backend import Worker

def worker_test(port=None):
    w=Worker()
    def request(seq,op,*args):
        w.submit(seq,op,*args)
        i,kind,data,error=w.events.get(timeout=40)
        assert i==seq and kind==op and error is None,error
        return data
    try:
        n=request(1,"connect",port or "DEMO",not port)
        assert {x["node"]:x.get("phy_bps") for x in n["nodes"]}=={1:8000,2:8000,3:8000},n
        caps=[(1,"GREEN"),(2,"RED"),(3,"YELLOW")]
        out=request(2,"poll",caps)
        assert set(out)==set(caps) and all(type(v["value"]) is bool for v in out.values()),out
        if not port:
            a=request(3,"SET",1,"GREEN",True)
            assert a[(1,"GREEN")]["value"] is True
            a=request(4,"SET",1,"GREEN",False)
            assert a[(1,"GREEN")]["value"] is False
        request(5,"disconnect")
        print("PASS:",f"hardware {port}, 3 nodes at 8 kbit/s, read-only" if port else "demo read/write, network and disconnect")
    finally:
        w.submit(-1,"stop")

def ui_test():
    from nlp_control_studio import App
    root=tk.Tk();a=App(root,demo=True)
    try:
        deadline=time.monotonic()+6
        while (not a.connected or not a.samples) and time.monotonic()<deadline:
            root.update();time.sleep(.03)
        assert a.connected and len(a.nodes)==3 and len(a.table.get_children())==3
        assert set(a.samples)=={(1,"GREEN"),(2,"RED"),(3,"YELLOW")}
        a.select_node(2);root.update()
        assert a.selected()["name"]=="RED"
        assert a.on_btn.instate(("disabled",))
        a.write_enabled.set(True);a.controls();assert not a.on_btn.instate(("disabled",))
        a.write_enabled.set(False);a.controls();a.log("ΔΟΚΙΜΗ","Έλεγχος διεπαφής")
        print("PASS: live Tk window, all cards, row selection and actuation guard")
    finally:a.close()

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--hardware")
    p.add_argument("--ui",action="store_true")
    x=p.parse_args()
    worker_test(x.hardware)
    if x.ui:ui_test()
