"""Local Arduino sketch builder with explicit peripheral ownership."""
import argparse, hashlib, json, os, pathlib, shutil, tempfile
from nlp_build import ROOT, BASE_PROFILES, build, register_custom

def toolchain():
    root=pathlib.Path(os.environ.get('LOCALAPPDATA',''))/'Arduino15/packages/arduino'
    compiler=sorted((root/'tools/avr-gcc').glob('*/bin/avr-gcc.exe'),reverse=True)
    cores=sorted((root/'hardware/avr').glob('*/cores/arduino'),reverse=True)
    if not compiler or not cores:raise ValueError('Arduino AVR Boards not found; supply --avr and --core')
    return compiler[0].parent,cores[0].parent.parent

def compile_sketch(sketch,base,libs=(),pins=(),avr=None,core=None):
    p=pathlib.Path(sketch).resolve()
    if p.suffix.lower()!='.ino' or not p.is_file():raise ValueError('Select a local .ino file')
    if base not in BASE_PROFILES:raise ValueError('Invalid base profile')
    pins=set(map(int,pins));libs=sorted(set(libs))
    if 'Wire' in libs:
        if BASE_PROFILES[base][1]:raise ValueError('Choose basic or edge when sketch owns I2C')
        pins.update((18,19))
    if 'SPI' in libs:pins.update((10,11,12,13))
    # Hardware SPI owns D13 (SCK) in the application. Bootloader still blinks D13.
    # External pull-up on every CS is required to keep all SPI peripherals deselected in OTA.
    if pins & ({0,1,8} if 'SPI' in libs else {0,1,8,13}):raise ValueError('Reserved D0/D1 USB, D8 bus, D13 status (except hardware SPI)')
    if not pins<=set(range(2,20)):raise ValueError('Pins must be 2..19')
    if not avr or not core:avr,core=toolchain()
    key=hashlib.sha256(p.read_bytes()+repr((base,libs,sorted(pins))).encode()).hexdigest()[:12]
    name='custom_'+key;folder=ROOT/'firmware'/name
    with tempfile.TemporaryDirectory(dir=ROOT/'firmware') as tmp:
        m=build(base,avr,core,out=tmp,sketch=p,libraries=libs,reserved_pins=pins)
        m.update(profile=name,base_profile=base,sketch_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),reserved_pins=sorted(pins))
        (pathlib.Path(tmp)/'manifest.json').write_text(json.dumps(m,indent=2)+'\n')
        shutil.copy2(p,pathlib.Path(tmp)/'sketch.ino')
        folder.mkdir(exist_ok=True)
        for f in pathlib.Path(tmp).iterdir():shutil.copy2(f,folder/f.name)
    register_custom(name,base)
    return m

def open_builder(gui):
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    import threading
    win=tk.Toplevel(gui.root);win.title('NLP-BUS | Sketch Builder / Driver Manager')
    win.geometry('680x490')
    body=ttk.Frame(win,padding=15);body.pack(fill='both',expand=True)
    source=tk.StringVar();base=tk.StringVar(value='edge');pins=tk.StringVar()
    def choose():
        p=filedialog.askopenfilename(parent=win,filetypes=[('Arduino sketch','*.ino')])
        if p:source.set(p)
    ttk.Label(body,text='Sketch (.ino)').pack(anchor='w')
    row=ttk.Frame(body);row.pack(fill='x');ttk.Entry(row,textvariable=source).pack(side='left',fill='x',expand=True);ttk.Button(row,text='Επιλογή',command=choose).pack(side='right')
    ttk.Label(body,text='Core / MCU / PHY').pack(anchor='w',pady=(10,0))
    ttk.Combobox(body,textvariable=base,values=list(BASE_PROFILES),state='readonly').pack(fill='x')
    template=tk.StringVar()
    templates={'Blink':('Blink',[],[5]),'LCD (PCF8574 / I2C)':('LCD_PCF8574',['Wire'],[18,19]),'GPS (NMEA / serial)':('GPS',['SoftwareSerial'],[6,7]),'SPI (software mode 0)':('Software_SPI',[],[5,6,7,9]),'SPI (hardware)':('Hardware_SPI',['SPI'],[10,11,12,13]),'Motor PWM (external driver)':('Motor_PWM',[],[6])}
    ttk.Label(body,text='Παραδείγματα περιφερειακών').pack(anchor='w',pady=(8,0))
    selector=ttk.Combobox(body,textvariable=template,values=list(templates),state='readonly');selector.pack(fill='x')
    def select_template(event=None):
        name,libs,used=templates[template.get()]
        source.set(str(ROOT/'examples'/name/(name+'.ino')))
        pins.set(','.join(map(str,used)))
        for k,v in options.items():v.set(k in libs)
    selector.bind('<<ComboboxSelected>>',select_template)
    ttk.Label(body,text='Βιβλιοθήκες (μόνο ό,τι χρειάζεται το sketch)').pack(anchor='w',pady=(10,0))
    options={x:tk.BooleanVar() for x in ('Wire','SPI','SoftwareSerial')}
    row=ttk.Frame(body);row.pack(fill='x')
    for lib,var in options.items():ttk.Checkbutton(row,text=lib,variable=var).pack(side='left')
    ttk.Label(body,text='1-Wire: προφίλ onewire / mixed ή sketch. SPI hardware: D13=SCK, IDENTIFY off· CS pull-up υποχρεωτικό.').pack(anchor='w')
    ttk.Label(body,text='Pins εφαρμογής, χωρισμένα με κόμμα (π.χ. 5,6,7,18,19)').pack(anchor='w',pady=(10,0))
    ttk.Entry(body,textvariable=pins).pack(fill='x')
    info=ttk.Label(body,text='Χωρίς delay() στο loop. Μην αγγίζετε D0, D1, D8, D13 ή ενεργές NLP εξόδους.',wraplength=620);info.pack(anchor='w',pady=12)
    def finish(result,error):
        button.configure(state='normal')
        if error:info.configure(text=str(error)[:1500]);return
        gui.fw_profile_box.configure(values=list(__import__('nlp_build').PROFILES))
        gui.fw_profile.set(result['profile'])
        info.configure(text=f"Build OK: {result['flash']} B Flash / {result['static_sram']} B SRAM. Επιλέξτε στόχο και Prepare OTA.")
    def start():
        try:
            if gui.job_busy:raise ValueError('Περιμένετε να ολοκληρωθεί το OTA')
            args=(source.get(),base.get(),[k for k,v in options.items() if v.get()],[int(x.strip()) for x in pins.get().split(',') if x.strip()])
            if 'SPI' in args[2] and not messagebox.askyesno('SPI / D13','D13 γίνεται SCK και το IDENTIFY δεν αναβοσβήνει στην εφαρμογή. Κατά το OTA, D13 αναβοσβήνει: απαιτείται εξωτερικό pull-up σε ΚΑΘΕ CS. Συνέχεια;',parent=win):return
        except Exception as e:info.configure(text=str(e));return
        button.configure(state='disabled');info.configure(text='Μεταγλώττιση...')
        def work():
            try:r=compile_sketch(*args);win.after(0,lambda:finish(r,None))
            except Exception as e:win.after(0,lambda e=e:finish(None,e))
        threading.Thread(target=work,daemon=True).start()
    button=ttk.Button(body,text='Build sketch',command=start);button.pack(anchor='w')
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('sketch');a.add_argument('--profile',choices=BASE_PROFILES,required=True);a.add_argument('--library',action='append',default=[]);a.add_argument('--pin',type=int,action='append',default=[]);a.add_argument('--avr');a.add_argument('--core');o=a.parse_args()
    print(json.dumps(compile_sketch(o.sketch,o.profile,o.library,o.pin,o.avr,o.core),indent=2))
