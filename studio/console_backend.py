"""NLP-BUS desktop console. One worker owns the COM connection."""
from __future__ import annotations
import copy
import queue
import threading
import time
from datetime import datetime
import serial
from nlp_agent import Agent

LED_NAMES={1:("GREEN","Πράσινο",1.0),2:("RED","Κόκκινο",0.5),3:("YELLOW","Κίτρινο",2.0)}
DEMO_UIDS={i:f"{i:016X}" for i in (1,2,3)}

def sample(value=None, error=None):
    return {"value":value,"error":error,"at":datetime.now().astimezone().isoformat(timespec="milliseconds")}

class ConsoleAgent(Agent):
    def lines(self,cmd,seconds):
        limit=min(seconds,3.8) if cmd.startswith(("GET ","SET ")) else seconds
        return super().lines(cmd,limit)

class Demo:
    def __init__(self):
        now=time.monotonic()
        self.epoch={n:now for n in LED_NAMES}
        self.base={n:False for n in LED_NAMES}
        self.nodes={}
        for n,(name,_,_) in LED_NAMES.items():
            cap={"node":n,"name":name,"driver":"GPIO_OUT","pin":4,"type":"BOOL","access":["GET","SET"],"unit":None}
            self.nodes[n]={"node":n,"uid":DEMO_UIDS[n],"mcu":"atmega328p" if n==2 else "atmega328pb","phy_bps":8000,"capabilities":[cap]}
    def discover(self):return {"bridge":3,"nodes":copy.deepcopy(list(self.nodes.values())),"warnings":[]}
    def read(self,n,name):
        if self.nodes[n]["capabilities"][0]["name"]!=name:raise ValueError("Άγνωστη λειτουργία")
        value=self.base[n]^bool(int((time.monotonic()-self.epoch[n])/LED_NAMES[n][2])&1)
        return {"value":value,"node":n,"name":name}
    def write(self,n,name,value):
        self.read(n,name); self.base[n]=bool(value); self.epoch[n]=time.monotonic()
        return self.read(n,name)
    def lines(self,cmd,seconds):return [f"DEMO {cmd}"]
    def close(self):pass

class Worker(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True,name="NLP-BUS COM")
        self.tasks=queue.Queue();self.events=queue.Queue()
        self.agent=None;self.network=None
        self.start()
    def emit(self,seq,op,data=None,error=None):self.events.put((seq,op,data,error))
    def submit(self,seq,op,*args):self.tasks.put((seq,op,args))
    def close_link(self):
        if self.agent is not None:
            self.agent.close()
        self.agent=None;self.network=None
    def open_link(self,port,demo):
        self.close_link()
        if demo:
            self.agent=Demo()
        else:
            c=serial.Serial(baudrate=115200,timeout=.22,write_timeout=2)
            c.port=port
            c.dtr=False;c.rts=False
            c.open()
            self.agent=ConsoleAgent(port,allow_write=True,connection=c)
            time.sleep(.8)
        try:
            self.network=self.agent.discover()
            return self.network
        except BaseException:
            self.close_link()
            raise
    def known_cap(self,n,name):
        if self.agent is None or self.network is None:raise RuntimeError("Δεν υπάρχει σύνδεση.")
        for node in self.network["nodes"]:
            if node["node"]==n:
                for cap in node["capabilities"]:
                    if cap["name"]==name:return cap
        raise RuntimeError("Η λειτουργία δεν έχει αναγνωριστεί. Κάνε νέα σάρωση.")
    def action(self,op,args):
        if op=="connect":return self.open_link(*args)
        if op=="disconnect":self.close_link();return None
        if self.agent is None:raise RuntimeError("Δεν υπάρχει σύνδεση.")
        if op=="discover":
            self.network=self.agent.discover()
            return self.network
        if op=="poll":
            out={}
            for n,name in args[0]:
                try:
                    self.known_cap(n,name)
                    out[(n,name)]=sample(self.agent.read(n,name)["value"])
                except (TimeoutError,RuntimeError,ValueError) as e:
                    out[(n,name)]=sample(error=str(e))
            return out
        if op in ("GET","SET"):
            n,name=args[:2]; cap=self.known_cap(n,name)
            if op=="SET":
                if self.network.get("warnings"):raise RuntimeError("Κάνε πρώτα καθαρή σάρωση.")
                if "SET" not in cap["access"]:raise ValueError("Λειτουργία μόνο για ανάγνωση.")
                value=args[2]
                if cap["type"]=="BOOL" and type(value) is not bool:raise ValueError("Διάλεξε ON ή OFF.")
                if cap["driver"]=="PWM" and (type(value) is not int or not 0<=value<=255):
                    raise ValueError("Η τιμή PWM πρέπει να είναι 0–255.")
                reply=self.agent.write(n,name,value)
            else:
                reply=self.agent.read(n,name)
            return {(n,name):sample(reply["value"])}
        if op=="identify":
            n=args[0]
            if self.network.get("warnings") or not any(x["node"]==n for x in self.network["nodes"]):
                raise RuntimeError("Ο κόμβος δεν έχει επαληθευτεί.")
            return self.agent.lines(f"IDENTIFY {n}",1.0)
        if op=="diag":
            command=args[0]
            if command not in ("STATUS","HELP"):raise ValueError("Μόνο STATUS ή HELP.")
            return self.agent.lines(command,1.3)
        raise ValueError("Άγνωστη εντολή.")
    def run(self):
        while True:
            seq,op,args=self.tasks.get()
            if op=="stop":
                self.close_link()
                return
            try:
                reply=self.action(op,args); self.emit(seq,op,reply)
            except Exception as e:
                if isinstance(e,(serial.SerialException,OSError)):
                    self.close_link()
                    self.emit(seq,op,error=("Η σειριακή σύνδεση χάθηκε ή η θύρα χρησιμοποιείται: "+str(e),True))
                else:self.emit(seq,op,error=(str(e),False))
