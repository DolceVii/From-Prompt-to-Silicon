"""NLP-BUS Control Studio — Windows desktop dashboard."""
from __future__ import annotations
import argparse, csv, queue, tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import ttk, filedialog, messagebox
from serial.tools import list_ports
from console_backend import Worker, LED_NAMES

BG="#0e1624"; PANEL="#182638"; RAISED="#203149"; LINE="#34465f"; TEXT="#eef4fd"
MUTED="#a9bbd2"; ACCENT="#6de0d1"; DANGER="#ff9499"; GOLD="#ffd178"
COLORS={1:"#74e8a4",2:"#ff818a",3:"#ffdb74"}
KNOWN={"GREEN","RED","YELLOW"}

def show_value(value):
    if value is None:return "—"
    if type(value) is bool:return "ON" if value else "OFF"
    if isinstance(value,float):return f"{value:.3f}".rstrip("0").rstrip(".")
    return str(value)

def rate_text(bps):
    return f"{bps/1000:g} kbit/s".replace(".",",") if bps else "—"

class App:
    def __init__(self,root,demo=False):
        self.root=root; self.demo=demo; self.worker=Worker()
        self.status=tk.StringVar(value="Εκτός σύνδεσης")
        self.network_label=tk.StringVar(value="Χωρίς ενεργό δίαυλο")
        self.port=tk.StringVar();self.live=tk.BooleanVar(value=True)
        self.write_enabled=tk.BooleanVar(value=False);self.number=tk.StringVar(value="128")
        self.selected_label=tk.StringVar(value="Διάλεξε λειτουργία από τον πίνακα.")
        self.warning=tk.StringVar(value="")
        self.connected=False;self.busy=None;self.seq=0;self.closing=False
        self.nodes={};self.caps={};self.samples={};self.history=[];self.last_warn=()
        self.cards={};self.pending_action=None
        self.style();self.build();self.refresh_ports();self.controls()
        self.root.protocol("WM_DELETE_WINDOW",self.close)
        self.root.after(70,self.drain)
        self.root.after(350,self.poll)
        if demo:self.root.after(100,self.toggle)

    def style(self):
        self.root.title("NLP-BUS | Control Studio")
        self.root.geometry("1130x730");self.root.minsize(910,650)
        self.root.configure(bg=BG)
        s=ttk.Style(self.root);s.theme_use("clam")
        s.configure(".",font=("Segoe UI",10),foreground=TEXT,background=BG)
        s.configure("TFrame",background=BG)
        s.configure("Panel.TFrame",background=PANEL)
        s.configure("TLabel",background=BG,foreground=TEXT)
        s.configure("Muted.TLabel",foreground=MUTED)
        s.configure("Panel.TLabel",background=PANEL,foreground=MUTED)
        s.configure("Section.TLabel",font=("Segoe UI",12,"bold"))
        s.configure("Eyebrow.TLabel",foreground=ACCENT,font=("Segoe UI",9,"bold"))
        s.configure("Title.TLabel",font=("Segoe UI",25,"bold"))
        s.configure("Warn.TLabel",foreground=GOLD)
        s.configure("TButton",background=RAISED,foreground=TEXT,borderwidth=0,padding=(11,6))
        s.map("TButton",background=[("active",LINE)],foreground=[("disabled","#788ba5")])
        s.configure("Primary.TButton",background=ACCENT,foreground=BG,font=("Segoe UI",10,"bold"),padding=(13,7))
        s.map("Primary.TButton",background=[("active","#9eeade"),("disabled",RAISED)],foreground=[("disabled",MUTED)])
        s.configure("TCheckbutton",background=BG,foreground=TEXT,padding=(3,2))
        s.map("TCheckbutton",background=[("active",BG)])
        s.configure("TCombobox",fieldbackground=RAISED,background=RAISED,foreground=TEXT,arrowcolor=ACCENT,padding=5)
        s.map("TCombobox",fieldbackground=[("readonly",RAISED)],selectbackground=[("readonly",RAISED)],selectforeground=[("readonly",TEXT)])
        s.configure("TEntry",fieldbackground=RAISED,foreground=TEXT,insertcolor=TEXT,padding=4)
        s.configure("Treeview",fieldbackground=PANEL,background=PANEL,foreground=TEXT,relief="flat",rowheight=29,borderwidth=1,bordercolor=LINE,lightcolor=LINE,darkcolor=LINE)
        s.configure("Treeview.Heading",background=RAISED,foreground=MUTED,font=("Segoe UI",9,"bold"),padding=(7,5),borderwidth=0)
        s.map("Treeview",background=[("selected",LINE)],foreground=[("selected",TEXT)])
        s.configure("TNotebook",background=BG,borderwidth=1,bordercolor=LINE,lightcolor=LINE,darkcolor=LINE)
        s.configure("TNotebook.Tab",background=PANEL,foreground=MUTED,padding=(15,7))
        s.map("TNotebook.Tab",background=[("selected",RAISED)],foreground=[("selected",TEXT)])

    def build(self):
        wrap=ttk.Frame(self.root,padding=(24,18));wrap.pack(fill="both",expand=True)
        hdr=ttk.Frame(wrap);hdr.pack(fill="x")
        ttk.Label(hdr,text="NLP-BUS  /  WORKBENCH",style="Eyebrow.TLabel").pack(anchor="w")
        ttl=ttk.Frame(hdr);ttl.pack(fill="x",pady=(2,0))
        ttk.Label(ttl,text="Control Studio",style="Title.TLabel").pack(side="left")
        ttk.Label(ttl,textvariable=self.status,style="Eyebrow.TLabel").pack(side="right",padx=4)
        ttk.Label(hdr,textvariable=self.network_label,style="Muted.TLabel").pack(anchor="w")
        bar=ttk.Frame(wrap);bar.pack(fill="x",pady=(14,12))
        ttk.Label(bar,text="Θύρα COM",style="Muted.TLabel").pack(side="left",padx=(0,8))
        self.ports=ttk.Combobox(bar,textvariable=self.port,state="readonly",width=10)
        self.ports.pack(side="left",padx=(0,6));self.ports.bind("<<ComboboxSelected>>",lambda _:self.controls())
        self.refresh_btn=ttk.Button(bar,text="Θύρες",command=self.refresh_ports);self.refresh_btn.pack(side="left",padx=(0,8))
        self.connect_btn=ttk.Button(bar,text="Σύνδεση",style="Primary.TButton",command=self.toggle)
        self.connect_btn.pack(side="left",padx=(0,8))
        self.scan_btn=ttk.Button(bar,text="Σάρωση δικτύου",command=lambda:self.submit("discover"))
        self.scan_btn.pack(side="left",padx=(0,12))
        ttk.Checkbutton(bar,text="Ζωντανή ανάγνωση",variable=self.live).pack(side="right")
        row=ttk.Frame(wrap);row.pack(fill="x",pady=(0,10))
        for n in LED_NAMES:
            row.columnconfigure(n-1,weight=1,uniform="nodes")
            box=tk.Frame(row,bg=PANEL,highlightthickness=1,highlightbackground=LINE)
            box.grid(row=0,column=n-1,sticky="nsew",padx=(0 if n==1 else 8,0))
            tk.Frame(box,bg=COLORS[n],height=3).pack(fill="x")
            line=tk.Frame(box,bg=PANEL);line.pack(fill="x",padx=13,pady=(8,0))
            tk.Label(line,text=f"NODE 0{n}",bg=PANEL,fg=COLORS[n],font=("Segoe UI",9,"bold")).pack(side="left")
            dot=tk.Canvas(line,width=19,height=19,bg=PANEL,highlightthickness=0)
            dot.pack(side="right")
            lamp=dot.create_oval(3,3,16,16,fill=LINE,outline="")
            _,display,_=LED_NAMES[n]
            value=tk.Label(box,text=f"{display}  ·  —",bg=PANEL,fg=TEXT,font=("Segoe UI",14,"bold"))
            value.pack(anchor="w",padx=13,pady=(3,0))
            info=tk.Label(box,text="Δεν έχει εντοπιστεί",bg=PANEL,fg=MUTED,font=("Segoe UI",9))
            info.pack(anchor="w",padx=13,pady=(3,2))
            uid=tk.Label(box,text="UID · —",bg=PANEL,fg=MUTED,font=("Consolas",9))
            uid.pack(anchor="w",padx=13,pady=(0,8))
            for w in (box,line,value,info,uid,dot):
                w.bind("<Button-1>",lambda _,node=n:self.select_node(node))
            self.cards[n]=(dot,lamp,value,info,uid)
        ttk.Label(wrap,textvariable=self.warning,style="Warn.TLabel").pack(anchor="w",pady=(0,6))
        nb=ttk.Notebook(wrap);nb.pack(fill="both",expand=True)
        device=ttk.Frame(nb,padding=(12,10));logs=ttk.Frame(nb,padding=(12,10))
        nb.add(device,text="Κόμβοι και λειτουργίες");nb.add(logs,text="Διάγνωση και συμβάντα")
        self.table=ttk.Treeview(device,columns=("node","name","driver","pin","value","sample"),show="headings",height=6)
        for key,label,width in [("node","Κόμβος",78),("name","Λειτουργία",135),("driver","Τύπος",125),
                                 ("pin","Pin",64),("value","Τελευταία τιμή",120),("sample","Ώρα μέτρησης",145)]:
            self.table.heading(key,text=label);self.table.column(key,width=width,minwidth=58,anchor="w")
        self.table.pack(fill="both",expand=True);self.table.bind("<<TreeviewSelect>>",lambda _:self.controls())
        actions=ttk.Frame(device);actions.pack(fill="x",pady=(8,0))
        self.get_btn=ttk.Button(actions,text="Ανάγνωση",command=lambda:self.selected_action("GET"))
        self.get_btn.pack(side="left",padx=(0,6))
        self.ident_btn=ttk.Button(actions,text="Εντόπισε (D13)",command=lambda:self.selected_action("identify"))
        self.ident_btn.pack(side="left",padx=(0,14))
        self.guard=ttk.Checkbutton(actions,text="Ενεργοποίηση χειρισμού",variable=self.write_enabled,command=self.controls)
        self.guard.pack(side="left",padx=(0,8))
        self.on_btn=ttk.Button(actions,text="ON",command=lambda:self.selected_action("SET",True));self.on_btn.pack(side="left",padx=(0,5))
        self.off_btn=ttk.Button(actions,text="OFF",command=lambda:self.selected_action("SET",False));self.off_btn.pack(side="left",padx=(0,8))
        self.pwm_entry=ttk.Entry(actions,textvariable=self.number,width=5);self.pwm_entry.pack(side="left",padx=(0,4))
        self.pwm_btn=ttk.Button(actions,text="PWM",command=self.set_pwm);self.pwm_btn.pack(side="left")
        ttk.Label(device,textvariable=self.selected_label,style="Muted.TLabel").pack(anchor="w",pady=(5,0))
        logbar=ttk.Frame(logs);logbar.pack(fill="x",pady=(0,8))
        self.diag_buttons=[]
        for label,cmd in (("Κατάσταση γέφυρας","STATUS"),("Εντολές","HELP")):
            button=ttk.Button(logbar,text=label,command=lambda c=cmd:self.submit("diag",c))
            button.pack(side="left",padx=(0,7));self.diag_buttons.append(button)
        ttk.Button(logbar,text="Εξαγωγή CSV",command=self.export).pack(side="right")
        self.log_box=tk.Text(logs,background=PANEL,foreground=TEXT,insertbackground=TEXT,relief="flat",
                             height=8,padx=12,pady=8,wrap="word",font=("Consolas",10),state="disabled")
        self.log_box.pack(fill="both",expand=True)
        footer=ttk.Frame(wrap);footer.pack(fill="x",pady=(8,0))
        ttk.Label(footer,text="Διαγνωστικό εργαλείο · δεν αλλάζει firmware",style="Muted.TLabel").pack(side="left")
        ttk.Label(footer,text="Το ON/OFF είναι στιγμιότυπο, όχι μέτρηση περιόδου",style="Muted.TLabel").pack(side="right")

    def refresh_ports(self):
        if self.demo:
            self.ports["values"]=("DEMO",);self.port.set("DEMO")
        else:
            ports=sorted(list_ports.comports(),key=lambda p:(0 if p.vid in (0x0403,0x1A86,0x10C4) else 1,p.device))
            values=tuple(x.device for x in ports)
            self.ports["values"]=values
            if self.port.get() not in values:
                self.port.set("COM6" if "COM6" in values else values[0] if values else "")
        self.controls()

    def toggle(self):
        if self.connected:self.submit("disconnect");return
        if not self.port.get():return
        self.submit("connect",self.port.get(),self.demo)

    def submit(self,op,*args):
        if self.closing:return False
        if self.busy:
            if self.busy[1]=="poll" and op!="poll" and self.pending_action is None:
                self.pending_action=(op,args);self.controls();return True
            return False
        self.seq+=1;self.busy=(self.seq,op)
        if op in ("connect","discover"):self.status.set("Αναζήτηση κόμβων…")
        self.worker.submit(self.seq,op,*args);self.controls()
        return True

    def log(self,kind,line):
        stamp=datetime.now().strftime("%H:%M:%S")
        self.history.append((stamp,kind,str(line)))
        self.log_box.configure(state="normal");self.log_box.insert("end",f"{stamp}  {kind:<9} {line}\n")
        if len(self.history)>2000:self.history.pop(0);self.log_box.delete("1.0","2.0")
        self.log_box.see("end");self.log_box.configure(state="disabled")

    def export(self):
        path=filedialog.asksaveasfilename(defaultextension=".csv",initialfile="NLP-BUS_log.csv",
                                          filetypes=[("CSV","*.csv")])
        if not path:return
        try:
            with Path(path).open("w",encoding="utf-8-sig",newline="") as out:
                w=csv.writer(out);w.writerow(("Ώρα","Τύπος","Μήνυμα"))
                for time_,kind,msg in self.history:
                    w.writerow((time_,kind,"'"+msg if msg.lstrip().startswith(("=","+","-","@","\t","\r")) else msg))
            self.log("CSV","Το αρχείο αποθηκεύτηκε.")
        except OSError as e:messagebox.showerror("Εξαγωγή",str(e))

    def apply_network(self,data):
        old=(self.table.selection() or ("",))[0]
        self.nodes={x["node"]:x for x in data["nodes"]};self.bridge=data["bridge"]
        self.caps={(n,c["name"]):c for n,x in self.nodes.items() for c in x["capabilities"]}
        self.samples={}
        self.last_warn=tuple(data["warnings"])
        self.warning.set("Ελλιπής σάρωση. Ο χειρισμός είναι κλειδωμένος." if self.last_warn else "")
        for w in self.last_warn:self.log("ΠΡΟΣΟΧΗ",w)
        bps=self.nodes.get(self.bridge,{}).get("phy_bps")
        self.network_label.set(f"Γέφυρα Node {self.bridge} · {self.port.get()} · {rate_text(bps)} · {len(self.nodes)} κόμβοι")
        self.log("ΣΑΡΩΣΗ",f"Γέφυρα {self.bridge}, {len(self.nodes)} κόμβοι, {rate_text(bps)}")
        for iid in self.table.get_children():self.table.delete(iid)
        for (n,name),c in sorted(self.caps.items()):
            v=c["pin"];self.table.insert("","end",iid=f"{n}:{name}",values=(f"Node {n}",name,c["driver"],f"D{v}" if v<14 else f"A{v-14}","—","—"))
        if old and self.table.exists(old):self.table.selection_set(old)
        elif self.table.get_children():self.table.selection_set(self.table.get_children()[0])
        self.draw_samples()

    def draw_samples(self):
        for (n,name),s in self.samples.items():
            iid=f"{n}:{name}"
            if self.table.exists(iid):
                data=list(self.table.item(iid,"values"))
                data[4]="Χωρίς απάντηση" if s["error"] else show_value(s["value"])
                data[5]=s["at"][11:23]
                self.table.item(iid,values=data)
        for n,(dot,lamp,value,info,uid) in self.cards.items():
            name,display,period=LED_NAMES[n];node=self.nodes.get(n);state=self.samples.get((n,name))
            on=bool(state and not state["error"] and state["value"] is True)
            dot.itemconfigure(lamp,fill=COLORS[n] if on else LINE)
            display_value="—" if not state or state["error"] else show_value(state["value"])
            value.configure(text=f"{display}  ·  {display_value}")
            if node:
                seen=(f" · {state['at'][11:19]}" if state and not state["error"] else "")
                info.configure(text=f"{node.get('mcu','—')} · {rate_text(node.get('phy_bps'))}{seen}")
            else:info.configure(text="Δεν έχει εντοπιστεί")
            uid.configure(text=f"UID · {node['uid']}" if node else "UID · —")

    def selected(self):
        selected=self.table.selection()
        if not selected:return None
        n,name=selected[0].split(":",1);return self.caps.get((int(n),name))
    def select_node(self,n):
        for iid in self.table.get_children():
            if iid.startswith(f"{n}:"):
                self.table.selection_set(iid);self.table.see(iid);self.controls();return

    def controls(self):
        online=self.connected and not self.closing
        available=(self.busy is None or self.busy[1]=="poll") and self.pending_action is None
        ready=online and available
        c=self.selected();can=bool(ready and c)
        write=can and self.write_enabled.get() and not self.last_warn and "SET" in c["access"]
        def allow(widget,ok):widget.state(("!disabled",) if ok else ("disabled",))
        self.connect_btn.configure(text="Αποσύνδεση" if online else "Σύνδεση")
        allow(self.connect_btn,available and (online or bool(self.port.get())))
        allow(self.ports,not online and not self.busy and not self.demo)
        allow(self.refresh_btn,not online and not self.busy and not self.demo)
        allow(self.scan_btn,ready);allow(self.get_btn,can);allow(self.ident_btn,can and not self.last_warn)
        allow(self.guard,online);allow(self.on_btn,write and c["type"]=="BOOL");allow(self.off_btn,write and c["type"]=="BOOL")
        allow(self.pwm_entry,write and c["driver"]=="PWM");allow(self.pwm_btn,write and c["driver"]=="PWM")
        for b in self.diag_buttons:allow(b,ready)
        if c and c["name"] in KNOWN:
            self.selected_label.set("Με το αυτόνομο blink, το ON/OFF ισχύει μέχρι την επόμενη εναλλαγή.")
        elif c:self.selected_label.set(f'{c["driver"]} · {"/".join(c["access"])}')
        else:self.selected_label.set("Διάλεξε λειτουργία από τον πίνακα.")

    def selected_action(self,op,value=None):
        c=self.selected()
        if not c:return
        n,name=c["node"],c["name"]
        if op=="SET" and not self.write_enabled.get():return
        if op=="SET":self.submit(op,n,name,value)
        elif op=="identify":self.submit(op,n)
        else:self.submit(op,n,name)
    def set_pwm(self):
        try:value=int(self.number.get());assert 0<=value<=255
        except (ValueError,AssertionError):self.log("PWM","Χρειάζεται ακέραιος 0–255.");return
        self.selected_action("SET",value)

    def poll(self):
        if self.closing:return
        if self.connected and self.live.get() and not self.busy:
            labels=[(n,name) for n,(name,_,_) in LED_NAMES.items() if (n,name) in self.caps]
            if labels:self.submit("poll",labels)
        self.root.after(180,self.poll)

    def clear_network(self):
        self.connected=False;self.caps.clear();self.nodes.clear();self.samples.clear();self.last_warn=()
        self.write_enabled.set(False);self.warning.set("");self.pending_action=None
        self.status.set("Εκτός σύνδεσης");self.network_label.set("Χωρίς ενεργό δίαυλο")
        for iid in self.table.get_children():self.table.delete(iid)
        self.draw_samples()

    def drain(self):
        if self.closing:return
        while True:
            try:seq,op,data,error=self.worker.events.get_nowait()
            except queue.Empty:break
            if self.busy!=(seq,op):continue
            self.busy=None
            if error:
                msg,broken=error;self.log("ΣΦΑΛΜΑ",msg)
                if self.demo:print("DEMO_ERROR",msg,flush=True)
                if broken or op=="connect":self.clear_network()
                else:
                    self.status.set("Συνδεδεμένο · έλεγχος")
                    if op=="discover":self.last_warn=(msg,);self.warning.set("Η σάρωση απέτυχε. Κάνε νέα σάρωση.")
            elif op in ("connect","discover"):
                self.connected=True;self.status.set("DEMO · Προσομοίωση" if self.demo else "Συνδεδεμένο")
                self.apply_network(data)
            elif op=="disconnect":
                self.clear_network();self.log("ΣΥΝΔΕΣΗ","Αποσύνδεση.")
            elif op in ("GET","SET","poll"):
                self.samples.update(data)
                if op!="poll":
                    for (n,name),v in data.items():self.log(op,f"Node {n} · {name}: {show_value(v['value'])}")
                self.draw_samples()
            elif op in ("diag","identify"):
                if not data:self.log("ΕΝΤΟΛΗ","Η εντολή στάλθηκε. Δεν επιβεβαιώθηκε απόκριση.")
                for line in data:self.log(op.upper(),line)
            if self.pending_action and self.connected:
                follow_args=self.pending_action;self.pending_action=None
                self.submit(follow_args[0],*follow_args[1])
            self.controls()
        self.root.after(70,self.drain)

    def close(self):
        self.closing=True
        self.worker.submit(-1,"stop")
        self.root.destroy()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo",action="store_true")
    args=parser.parse_args()
    root=tk.Tk();App(root,demo=args.demo);root.mainloop()

if __name__=="__main__":main()
