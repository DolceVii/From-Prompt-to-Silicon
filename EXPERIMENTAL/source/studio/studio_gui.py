"""NLP Agent Studio Windows desktop application. No network or COM opens on startup."""
from __future__ import annotations
import hashlib
import json
import os
import pathlib
import queue
import shutil
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from studio_core import (Agent, Cancelled, MCPClient, Provider, ScopeConfig, StudioError,
                         compact,parse_decimal_list,parse_pairs,validate_endpoint,sanitize)

APP="NLP Agent Studio"
VERSION="v0.49"
HERE=pathlib.Path(sys.executable if getattr(sys,"frozen",False) else __file__).resolve().parent

def default_python():
    options=[HERE/".venv"/"Scripts"/"python.exe",HERE.parent/".venv"/"Scripts"/"python.exe"]
    if not getattr(sys,"frozen",False):options.append(pathlib.Path(sys.executable))
    options.extend(sorted((pathlib.Path.home()/"AppData"/"Local"/"Programs"/"Python").glob("Python*/python.exe"),reverse=True))
    for f in options:
        if f.is_file():return str(f)
    return shutil.which("python.exe") or ""

def default_server():
    options=[]
    for base in (HERE,HERE.parent,HERE.parent.parent):
        options.append(base/"nlp_mcp_inventory.py")
    for f in options:
        if f.is_file():return str(f)
    return ""

class Studio(tk.Tk):
    def __init__(self):
        super().__init__()
        if '--smoke-test' in sys.argv:self.withdraw()
        self.title(APP+"  |  "+VERSION)
        self.geometry("1060x800");self.minsize(890,675)
        self.configure(background="#111b28")
        self.protocol("WM_DELETE_WINDOW",self.on_close)
        self.events=queue.Queue();self.worker=None;self.cancel=threading.Event()
        self.history=None;self.session_hash=None;self.closing=False;self.fields=[];self.last_error=None
        self.v={
          "endpoint":tk.StringVar(value="http://localhost:11434/v1"),"model":tk.StringVar(value="qwen3:4b"),
          "key":tk.StringVar(),"env_key":tk.BooleanVar(value=False),"port":tk.StringVar(),"nodes":tk.StringVar(value="1"),
          "gateway":tk.StringVar(),"gateway_uid":tk.StringVar(),"server":tk.StringVar(value=default_server()),"python":tk.StringVar(value=default_python()),
          "i2c":tk.StringVar(),"onewire":tk.StringVar(),"gpioin":tk.StringVar(),"gpioout":tk.StringVar(),"adc":tk.StringVar(),
          "i2caddr":tk.StringVar(),"pled":tk.StringVar(),"plcd":tk.StringVar(),"prtc":tk.StringVar(),"advisory":tk.StringVar(),"wiring":tk.BooleanVar(value=False),"active":tk.BooleanVar(value=False),
          "privacy":tk.BooleanVar(value=False)}
        self.status=tk.StringVar(value="Έτοιμο · Δεν ανοίχθηκε COM ούτε έγινε δικτυακή κλήση.")
        self._style();self._build()
        self.after(80,self.pump)

    def _style(self):
        st=ttk.Style(self);st.theme_use("clam")
        bg="#111b28";panel="#1a2636";fg="#eff6ff";muted="#a7bcd1";accent="#38bdf8"
        st.configure(".",font=("Segoe UI",10),background=bg,foreground=fg)
        st.configure("TFrame",background=bg);st.configure("Panel.TFrame",background=panel)
        st.configure("TLabel",background=bg,foreground=fg);st.configure("Panel.TLabel",background=panel,foreground=fg)
        st.configure("Muted.TLabel",foreground=muted)
        st.configure("Title.TLabel",font=("Segoe UI Semibold",21),foreground=fg)
        st.configure("Tag.TLabel",font=("Segoe UI",10,"bold"),foreground=accent)
        st.configure("TButton",background="#304661",foreground=fg,padding=(11,6),borderwidth=0)
        st.map("TButton",background=[("active","#3d5672"),("disabled","#233246")])
        st.configure("Accent.TButton",background="#0e7490",foreground="#ffffff",font=("Segoe UI Semibold",10),padding=(14,7))
        st.map("Accent.TButton",background=[("active","#0891b2"),("disabled","#233246")])
        st.configure("TEntry",fieldbackground="#0e1826",foreground=fg,insertioncolor=fg,padding=7,bordercolor="#304661")
        st.configure("TCombobox",fieldbackground="#0e1826",foreground=fg,arrowcolor=muted,padding=7)
        st.configure("TCheckbutton",background=bg,foreground=fg,font=("Segoe UI",10))
        st.configure("TLabelframe",background=bg,foreground=fg,bordercolor="#31455b")
        st.configure("TLabelframe.Label",background=bg,foreground=accent,font=("Segoe UI Semibold",11))
        st.configure("TNotebook",background=bg,borderwidth=0);st.configure("TNotebook.Tab",padding=(18,10),foreground=fg,background=panel)
        st.map("TNotebook.Tab",background=[("selected","#304661")])
    def _build(self):
        shell=ttk.Frame(self,padding=16);shell.pack(fill="both",expand=True)
        header=ttk.Frame(shell);header.pack(fill="x")
        ttk.Label(header,text=APP,style="Title.TLabel").pack(side="left")
        ttk.Label(header,text="  •  "+VERSION,style="Tag.TLabel").pack(side="left",padx=12)
        ttk.Label(header,text="LOCAL AI  /  MCP  /  NLP-BUS",style="Muted.TLabel").pack(side="right")
        ttk.Label(shell,text="Φυσική γλώσσα προς πραγματικά περιφερειακά · το AI στον υπολογιστή, ο έλεγχος στον δίαυλο.",style="Muted.TLabel").pack(anchor="w",pady=(4,12))
        self.tabs=ttk.Notebook(shell);self.tabs.pack(fill="both",expand=True)
        config=ttk.Frame(self.tabs,padding=12);chat=ttk.Frame(self.tabs,padding=10)
        self.tabs.add(config,text="1  Ρυθμίσεις σύνδεσης");self.tabs.add(chat,text="2  Συνομιλία + ενέργειες")
        cfg_canvas=tk.Canvas(config,background="#111b28",highlightthickness=0,borderwidth=0)
        cfg_scroll=ttk.Scrollbar(config,orient="vertical",command=cfg_canvas.yview);cfg_canvas.configure(yscrollcommand=cfg_scroll.set)
        cfg_scroll.pack(side="right",fill="y");cfg_canvas.pack(side="left",fill="both",expand=True)
        cfg_body=ttk.Frame(cfg_canvas);cid=cfg_canvas.create_window((0,0),window=cfg_body,anchor="nw")
        cfg_body.bind("<Configure>",lambda e:cfg_canvas.configure(scrollregion=cfg_canvas.bbox("all")))
        cfg_canvas.bind("<Configure>",lambda e:cfg_canvas.itemconfigure(cid,width=e.width))
        self._config(cfg_body);self._chat(chat)
        ttk.Separator(shell).pack(fill="x",pady=(8,6))
        ttk.Label(shell,textvariable=self.status,style="Muted.TLabel").pack(anchor="w")

    def row(self,parent,r,label,key,width=50,browse=None,show=None):
        ttk.Label(parent,text=label).grid(row=r,column=0,sticky="w",padx=(8,10),pady=4)
        e=ttk.Entry(parent,textvariable=self.v[key],width=width,show=show or "")
        e.grid(row=r,column=1,sticky="ew",pady=4,padx=(0,8));self.fields.append(e)
        if browse:
            b=ttk.Button(parent,text="Επιλογή…",command=browse);b.grid(row=r,column=2,padx=(0,8));self.fields.append(b)
        return e
    def _config(self,p):
        p.columnconfigure(0,weight=1)
        ai=ttk.Labelframe(p,text="AI provider",padding=(6,6));ai.grid(row=0,column=0,sticky="ew",pady=(0,9));ai.columnconfigure(1,weight=1)
        self.row(ai,0,"Endpoint","endpoint")
        self.row(ai,1,"Model ID","model")
        self.row(ai,2,"API key (προσωρινό)","key",show="•")
        c=ttk.Checkbutton(ai,text="Χρήση της μεταβλητής περιβάλλοντος OPENAI_API_KEY μόνο αν δεν συμπληρωθεί κλειδί",variable=self.v["env_key"]);c.grid(row=3,column=1,columnspan=2,sticky="w",pady=4);self.fields.append(c)
        ttk.Label(ai,text="Δωρεάν τοπικά: Ollama σε localhost + ήδη εγκατεστημένο μοντέλο με tool calling. Δεν γίνεται εγκατάσταση/λήψη αυτόματα.",wraplength=790,style="Muted.TLabel").grid(row=4,column=0,columnspan=3,sticky="w",padx=8,pady=4)
        c=ttk.Checkbutton(ai,text="Επιτρέπω αποστολή της συνομιλίας και των σχετικών (αποπροσωποποιημένων) αποτελεσμάτων στον επιλεγμένο provider.",variable=self.v["privacy"]);c.grid(row=5,column=0,columnspan=3,sticky="w",padx=8,pady=4);self.fields.append(c)
        hw=ttk.Labelframe(p,text="Τοπικό MCP · NLP-BUS",padding=(6,6));hw.grid(row=1,column=0,sticky="ew",pady=(0,9));hw.columnconfigure(1,weight=1)
        self.row(hw,0,"Python interpreter","python",browse=lambda:self.choose("python",[("Python","python*.exe")]))
        self.row(hw,1,"MCP server","server",browse=lambda:self.choose("server",[("MCP server","nlp_mcp_inventory.py")]))
        ttk.Label(hw,text="Serial gateway").grid(row=2,column=0,sticky="w",padx=(8,10),pady=4)
        self.ports=ttk.Combobox(hw,textvariable=self.v["port"],values=[],width=20);self.ports.grid(row=2,column=1,sticky="w",pady=4);self.fields.append(self.ports)
        b=ttk.Button(hw,text="COM refresh",command=self.refresh_ports);b.grid(row=2,column=2,padx=(0,8));self.fields.append(b)
        self.row(hw,3,"Node IDs (π.χ. 1 2)","nodes")
        self.row(hw,4,"Gateway node (προαιρετικό)","gateway")
        self.row(hw,5,"Gateway UID (16 hex, για ενεργό scope)","gateway_uid")
        sc=ttk.Labelframe(p,text="Περιορισμένο ηλεκτρικό scope · προεπιλογή: metadata only",padding=(6,6));sc.grid(row=2,column=0,sticky="ew");sc.columnconfigure(1,weight=1);sc.columnconfigure(3,weight=1)
        for i,(l,k,l2,k2) in enumerate([
          ("I²C scan nodes","i2c","1-Wire node:pin","onewire"),
          ("GPIO in node:pin","gpioin","GPIO out node:pin","gpioout"),
          ("ADC node:pin","adc","I²C node:address","i2caddr"),
          ("Periodic LED node:pin","pled","Periodic LCD node:0x27","plcd"),
          ("Periodic RTC node:0x68","prtc","TinyML advisory nodes","advisory")]):
            for col,label,key in ((0,l,k),(2,l2,k2)):
                ttk.Label(sc,text=label).grid(row=i,column=col,sticky="w",padx=8,pady=4)
                e=ttk.Entry(sc,textvariable=self.v[key],width=18);e.grid(row=i,column=col+1,sticky="ew",padx=8,pady=4);self.fields.append(e)
        ttk.Label(sc,text="Παράδειγμα μορφής: 2:4, 3:6 ή 2:0x27. Κενά scope = καμία ηλεκτρική ενέργεια.",style="Muted.TLabel").grid(row=5,column=0,columnspan=4,sticky="w",padx=8,pady=4)
        for i,(key,label) in enumerate([("wiring","Έχω επιβεβαιώσει καλωδίωση, τροφοδοσία, τάσεις και ηλεκτρική ασφάλεια για τα δηλωμένα scope."),("active","Επιτρέπω φυσικές ενέργειες ΜΟΝΟ στα παραπάνω συγκεκριμένα scope.")],6):
            c=ttk.Checkbutton(sc,text=label,variable=self.v[key]);c.grid(row=i,column=0,columnspan=4,sticky="w",padx=8,pady=3);self.fields.append(c)
        ttk.Button(p,text="Συνέχεια στη συνομιλία",style="Accent.TButton",command=lambda:self.tabs.select(1)).grid(row=3,column=0,sticky="e",pady=10)

    def _chat(self,p):
        panes=tk.PanedWindow(p,orient="horizontal",background="#111b28",sashwidth=8,borderwidth=0);panes.pack(fill="both",expand=True)
        left=ttk.Frame(panes,padding=(3,0));right=ttk.Frame(panes,padding=(3,0))
        panes.add(left,minsize=360,stretch="always");panes.add(right,minsize=330,stretch="always")
        ttk.Label(left,text="ΣΥΝΟΜΙΛΙΑ",style="Tag.TLabel").pack(anchor="w",pady=(0,6))
        self.conversation=self.text_panel(left)
        ttk.Label(right,text="MCP · ΕΡΓΑΛΕΙΑ / ΑΠΟΔΕΙΞΕΙΣ",style="Tag.TLabel").pack(anchor="w",pady=(0,6))
        self.trace=self.text_panel(right)
        self.append(self.conversation,"Studio","Ρύθμισε τον AI provider, MCP server και COM. Έπειτα στείλε μια φυσική εντολή. Ο έλεγχος ξεκινά μόνο με την αποστολή.")
        self.append(self.trace,"Ασφάλεια","Δεν έχουν εκτελεστεί εργαλεία. Μόνο το επιτρεπόμενο scope. Τα προσωρινά GPIO claims αποδεσμεύονται στο τέλος του αιτήματος.")
        bottoms=ttk.Frame(p,padding=(0,10,0,0));bottoms.pack(fill="x")
        self.prompt=tk.Text(bottoms,height=3,background="#0e1826",foreground="#eff6ff",insertbackground="#eff6ff",font=("Segoe UI",11),relief="flat",padx=10,pady=7,wrap="word")
        self.prompt.pack(side="left",fill="x",expand=True)
        self.prompt.bind("<Control-Return>",lambda _:(self.send(), "break")[1])
        buttons=ttk.Frame(bottoms);buttons.pack(side="right",padx=(10,0))
        self.send_btn=ttk.Button(buttons,text="ΑΠΟΣΤΟΛΗ",style="Accent.TButton",command=self.send);self.send_btn.pack(fill="x")
        self.stop_btn=ttk.Button(buttons,text="Διακοπή",command=self.stop,state="disabled");self.stop_btn.pack(fill="x",pady=4)
        self.new_btn=ttk.Button(buttons,text="Νέα συνομιλία",command=self.clear);self.new_btn.pack(fill="x")
    def text_panel(self,p):
        container=ttk.Frame(p);container.pack(fill="both",expand=True)
        text=tk.Text(container,wrap="word",background="#0e1826",foreground="#e4edf7",insertbackground="#eff6ff",font=("Segoe UI",10),relief="flat",padx=12,pady=12,state="disabled")
        scroll=ttk.Scrollbar(container,orient="vertical",command=text.yview);text.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right",fill="y");text.pack(side="left",fill="both",expand=True)
        text.tag_configure("label",foreground="#38bdf8",font=("Segoe UI Semibold",11))
        text.tag_configure("error",foreground="#fda4af")
        return text
    def append(self,text,label,value,err=False):
        text.configure(state="normal");text.insert("end",label+"\n",("label",));text.insert("end",str(value)+"\n\n",("error",) if err else ())
        text.see("end");text.configure(state="disabled")
    def choose(self,key,filetypes):
        p=filedialog.askopenfilename(parent=self,filetypes=filetypes)
        if p:self.v[key].set(p)
    def refresh_ports(self):
        # Port enumeration only; never opens a serial port.
        try:
            from serial.tools import list_ports
            ports=[p.device for p in list_ports.comports()]
            self.ports.configure(values=ports)
            self.status.set("Θύρες που αναφέρουν τα Windows: "+(", ".join(ports) if ports else "καμία")+". Δεν ανοίχτηκε θύρα.")
        except Exception:
            self.status.set("Η απαρίθμηση COM απέτυχε. Μπορείς να γράψεις τη θύρα χειροκίνητα.")
    def snapshot(self):
        d={k:v.get() for k,v in self.v.items()}
        extra=[]
        for key,flag,mx in [("gpioin","--gpio-in",19),("gpioout","--gpio-out",19),("adc","--adc",19),("i2caddr","--i2c-address",119),("pled","--periodic-led",19),("plcd","--periodic-lcd",39),("prtc","--periodic-rtc",104)]:
            extra.extend((flag,(str(n),str(value))) for n,value in parse_pairs(d[key],right_max=mx))
        g=d["gateway"].strip()
        scope=ScopeConfig(python=d["python"],server=d["server"],port=d["port"].strip(),nodes=parse_decimal_list(d["nodes"]),
            i2c_nodes=parse_decimal_list(d["i2c"]),onewire=parse_pairs(d["onewire"],right_max=19),verified_wiring=d["wiring"],
            active_allowed=d["active"],bridge=int(g) if g else None,extra=tuple(extra),gateway_uid=d["gateway_uid"].strip() or None,advisory_nodes=parse_decimal_list(d["advisory"]))
        argv=scope.argv()
        if not d["privacy"]:raise ValueError("Confirm the provider data-sharing checkbox before sending.")
        endpoint,_=validate_endpoint(d["endpoint"])
        key=d["key"] if d["key"] else (os.environ.get("OPENAI_API_KEY","") if d["env_key"] else "")
        # Do not bind a remotely configured credential to a loopback provider by accident.
        if endpoint.startswith("http:") and d["env_key"] and not d["key"] and key:
            raise ValueError("Disable OPENAI_API_KEY for local HTTP or enter a local/session key explicitly.")
        provider=Provider(endpoint,d["model"],key)
        identity=hashlib.sha256(compact([provider.url,provider.model,hashlib.sha256(key.encode()).hexdigest(),argv]).encode()).hexdigest()
        return argv,provider,identity

    def send(self):
        if self.worker and self.worker.is_alive():return
        prompt=self.prompt.get("1.0","end").strip()
        if not prompt:return
        try:argv,provider,identity=self.snapshot()
        except (ValueError,OSError) as exc:messagebox.showerror("Ρυθμίσεις",str(exc),parent=self);self.tabs.select(0);return
        if self.session_hash!=identity:
            if self.history:self.append(self.conversation,"Studio","Η σύνδεση/το AI/scope άλλαξε. Το προηγούμενο ιστορικό δεν αποστέλλεται σε νέο provider ή νέο scope.")
            self.history=None;self.session_hash=identity
        self.prompt.delete("1.0","end");self.append(self.conversation,"Εσύ",sanitize(prompt,provider.key))
        self.cancel.clear();self.busy(True)
        self.status.set("AI σε εξέλιξη… Δεν επιτρέπεται αλλαγή scope κατά τη διάρκεια του αιτήματος.")
        baseline=self.history
        def work():
            mcp=None
            try:
                # The server initializes lazily and opens serial only on validated calls.
                if self.cancel.is_set():raise Cancelled("Cancelled.")
                mcp=MCPClient(argv)
                agent=Agent(provider,mcp,event=lambda kind,name,data:self.events.put(("trace",kind,name,data)))
                if baseline:agent.history=baseline.copy()
                result=agent.turn(prompt,self.cancel)
                self.events.put(("answer",result,agent.history))
            except Exception as exc:
                self.events.put(("error",sanitize(str(exc),provider.key)))
            finally:
                if mcp:
                    try:mcp.close()
                    except Exception:self.events.put(("error","MCP cleanup failed. Check whether the prior hardware action ended; do not retry blindly."))
                self.events.put(("done",))
        self.worker=threading.Thread(target=work,daemon=True);self.worker.start()
    def busy(self,flag):
        for f in self.fields:
            try:f.state(["disabled"] if flag else ["!disabled"])
            except tk.TclError:pass
        self.send_btn.state(["disabled"] if flag else ["!disabled"])
        self.new_btn.state(["disabled"] if flag else ["!disabled"])
        self.stop_btn.state(["!disabled"] if flag else ["disabled"])
    def stop(self):
        self.cancel.set();self.status.set("Διακοπή ζητήθηκε. Περιμένω τη λήξη της τρέχουσας συναλλαγής, χωρίς νέες ενέργειες.")
        self.stop_btn.state(["disabled"])
    def clear(self):
        if self.worker and self.worker.is_alive():return
        self.history=None;self.session_hash=None
        for t in (self.conversation,self.trace):
            t.configure(state="normal");t.delete("1.0","end");t.configure(state="disabled")
        self.append(self.conversation,"Studio","Νέα συνομιλία. Δεν μεταφέρθηκε το προηγούμενο ιστορικό.")
    def pump(self):
        try:
            while True:
                e=self.events.get_nowait();kind=e[0]
                if kind=="trace":self.append(self.trace,("ΕΝΕΡΓΕΙΑ  " if e[1]=="action" else "ΑΠΟΤΕΛΕΣΜΑ  ")+e[2],json.dumps(e[3],ensure_ascii=False,indent=2),e[1]=="result" and isinstance(e[3],dict) and e[3].get("isError"))
                elif kind=="answer":self.append(self.conversation,"AI",e[1]);self.history=e[2]
                elif kind=="error":self.append(self.conversation,"Σφάλμα / διακοπή",e[1],True)
                elif kind=="done":
                    self.busy(False);self.status.set("Ολοκληρώθηκε ο βρόχος. Έλεγξε αποτελέσματα και τυχόν προειδοποίηση εκκαθάρισης.")
                    if self.closing:self.destroy();return
        except queue.Empty:pass
        self.after(80,self.pump)
    def on_close(self):
        if self.worker and self.worker.is_alive():
            if messagebox.askyesno("Τερματισμός","Να μην εκτελεστούν νέες ενέργειες και να κλείσει όταν τελειώσει η τρέχουσα συναλλαγή;",parent=self):
                self.closing=True;self.stop()
            return
        self.destroy()
if __name__=="__main__":
    app=Studio()
    if "--smoke-test" in sys.argv:
        app.update_idletasks();app.destroy()
    else:app.mainloop()


