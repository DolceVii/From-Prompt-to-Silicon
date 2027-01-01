# -*- coding: utf-8 -*-
"""Render the bilingual 2.1.0 / app-v31 technical report with measured v29 evidence and separate v30 pulse evidence.
Requirements: Python 3, PyMuPDF 1.26.6, ReportLab 4.4.10, Liberation Serif/Mono fonts.
Run in a full Git checkout: python tools/render_v29_focused_report.py --repo . --out build/v29_report
Historical inputs are read from a pinned Git commit; no private data or network access is required.
This writes new PDFs and a QA manifest to --out only. A matching repository ZIP can optionally be checked.
"""
from pathlib import Path
import argparse, hashlib, json, zipfile, csv, re, math, sys, io, subprocess, tempfile
from xml.sax.saxutils import escape
import fitz
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, Table, TableStyle
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib import colors
from render_v29_report_content import P

PINNED='328d5854f182144c1531717f53af26d3702e2240'
EXPECTED_SOURCE={
 'en':'4a47f8d57875e4a3566bf31ee8324304a5b26352c15b321495007a8cb18d7226',
 'gr':'dd00151705f7ae9b514e5eed0bdc69ba08469ee4602f57c97492f688ef0de64f',
}
FILES={'en':'NLP_BUS_Research_Analysis_EN.pdf','gr':'NLP_BUS_Experimental_Report_20261225.pdf'}
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1],help='Full public repository checkout')
parser.add_argument('--out',type=Path,required=True,help='Output directory')
parser.add_argument('--source-rev',default=PINNED,help='Git revision containing the exact historical input editions')
parser.add_argument('--font-dir',type=Path,help='Directory containing LiberationSerif-*.ttf and LiberationMono-Regular.ttf')
parser.add_argument('--verify-zip',type=Path,help='Optional ZIP of the exact repository revision; verifies all archive members')
args=parser.parse_args()
BASE=args.out.resolve();BASE.mkdir(parents=True,exist_ok=True)
REPO=args.repo.resolve()
WORK=tempfile.TemporaryDirectory(prefix='nlp_bus_report_');WORKDIR=Path(WORK.name)
MANIFEST=json.loads((REPO/'docs/NLP_BUS_Release_Manifest.json').read_text())
SOURCE={};OUTPUT={}
for lang,name in FILES.items():
    original=subprocess.check_output(['git','show',f'{args.source_rev}:docs/{name}'],cwd=REPO)
    if hashlib.sha256(original).hexdigest()!=EXPECTED_SOURCE[lang]:raise ValueError('Historical PDF SHA mismatch: '+name)
    SOURCE[lang]=WORKDIR/name;SOURCE[lang].write_bytes(original)
    OUTPUT[lang]=BASE/name
FONT_DIR=args.font_dir
if FONT_DIR is None:
    FONT_DIR=next((x for x in [Path('/usr/share/fonts/truetype/liberation2'),Path('/usr/share/fonts/truetype/liberation')] if (x/'LiberationSerif-Regular.ttf').is_file()),None)
if FONT_DIR is None:parser.error('Provide --font-dir with Liberation Serif/Mono .ttf fonts.')
for n,f in [('Times','LiberationSerif-Regular.ttf'),('Times-B','LiberationSerif-Bold.ttf'),('Times-I','LiberationSerif-Italic.ttf'),('Mono','LiberationMono-Regular.ttf')]:
    pdfmetrics.registerFont(TTFont(n,str(FONT_DIR/f)))
W,H=fitz.open(SOURCE['en'])[0].rect.width,fitz.open(SOURCE['en'])[0].rect.height
L=45; R=W-45; G=16; CW=(R-L-G)/2; X2=L+CW+G
GRAY=colors.HexColor('#d9d9d9'); DARK=colors.HexColor('#252525')
ROUTE='https://github.com/DolceVii/From-Prompt-to-Silicon'
REV=PINNED[:7] # immutable source revision
STYLES={
 'body':ParagraphStyle('Body',fontName='Times',fontSize=10.4,leading=13.0,alignment=4,spaceAfter=0,allowWidows=0,allowOrphans=0),
 'sub':ParagraphStyle('Sub',fontName='Times-B',fontSize=11.2,leading=13.5,alignment=0),
 'small':ParagraphStyle('Small',fontName='Times',fontSize=9.0,leading=11.0,alignment=0),
 'cell':ParagraphStyle('Cell',fontName='Times',fontSize=9.2,leading=11.2,alignment=0),
 'cellB':ParagraphStyle('CellB',fontName='Times-B',fontSize=9.2,leading=11.2,alignment=0),
 'center':ParagraphStyle('Center',fontName='Times',fontSize=9.2,leading=11.1,alignment=1),
 'label':ParagraphStyle('Label',fontName='Times',fontSize=9.3,leading=11.3,alignment=0),
}
# Style matches prior A4, two-column Times-family typography, thin rows/boxes and monochrome titles.
QA={}

def sha(data): return hashlib.sha256(data).hexdigest()
def T(lang,en,gr): return en if lang=='en' else gr

def pdraw(c,text,x,y,w,style='body'):
    p=Paragraph(escape(str(text)),STYLES[style]); _,height=p.wrap(w,H)
    if y+height>795: raise ValueError(f'paragraph overflow page {c.getPageNumber()} y {y} + {height}: {str(text)[:70]}')
    p.drawOn(c,x,H-y-height);return y+height

def block(c,data,x,y):
    for heading,text in data:
        y=pdraw(c,heading,x,y,CW,'sub')+3
        y=pdraw(c,text,x,y,CW,'body')+13
    return y

def title(c,title,y=43):
    c.setFont('Times-B',13.5); c.setFillColor(colors.black); c.drawString(L,H-y,title)

def footer(c,lang,n,section='main'):
    c.setStrokeColor(colors.HexColor('#aaaaaa'));c.setLineWidth(.45);c.line(L,H-800,R,H-800)
    c.setFillColor(colors.black);c.setFont('Times',8.4)
    c.drawString(L,H-812,T(lang,'NLP-BUS | Technical and scientific report | '+('app-v29 evidence' if n==10 else 'app-v31'),'NLP-BUS | Τεχνική και επιστημονική αναφορά | '+('τεκμήρια app-v29' if n==10 else 'app-v31')))
    c.drawRightString(R,H-812,str(n))

def cols(c,n,lang,start):
    a=P[n][lang]
    return max(block(c,a['left'],L,start),block(c,a['right'],X2,start))

def tbl(c,lang,y,caption,rows,widths,compact=False):
    # Wrap table text in the body font and retain the ruled header.
    y=pdraw(c,caption,L,y,R-L,'small')+5
    cells=[[Paragraph(escape(str(s)),STYLES['cellB' if i==0 else 'cell']) for s in row] for i,row in enumerate(rows)]
    tab=Table(cells,colWidths=[(R-L)*v for v in widths])
    pad=2.8 if compact else 4.2
    tab.setStyle(TableStyle([
      ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#eeeeee')),('VALIGN',(0,0),(-1,-1),'MIDDLE'),
      ('LINEABOVE',(0,0),(-1,0),.7,colors.black),('LINEBELOW',(0,0),(-1,0),.5,colors.black),('LINEBELOW',(0,-1),(-1,-1),.7,colors.black),
      ('LINEBELOW',(0,1),(-1,-2),.23,colors.HexColor('#a9a9a9')),('LEFTPADDING',(0,0),(-1,-1),5),('RIGHTPADDING',(0,0),(-1,-1),5),('TOPPADDING',(0,0),(-1,-1),pad),('BOTTOMPADDING',(0,0),(-1,-1),pad)]))
    _,height=tab.wrap(R-L,H)
    if y+height>793:raise ValueError(f'table overflow page {c.getPageNumber()} y={y} h={height} {caption}')
    tab.drawOn(c,L,H-y-height);return y+height+9

def draw_box(c,x,y,w,h,lines,bg='#f6f6f6'):
    c.setStrokeColor(colors.HexColor('#595959')); c.setLineWidth(.7);c.setFillColor(colors.HexColor(bg));c.rect(x,H-y-h,w,h,fill=1,stroke=1)
    c.setFillColor(colors.black)
    for k,line in enumerate(lines):
        c.setFont('Times-B' if k==0 else 'Times',9.4 if k==0 else 8.6)
        c.drawCentredString(x+w/2,H-y-13-11*k,line)

def topology(c,lang,y):
    # Connectors are bidirectional line segments, with no arrowheads.
    cx=(L+R)/2
    draw_box(c,cx-82,y,164,34,[T(lang,'Host controller / typed interface','Ελεγκτής υπολογιστή / διεπαφή'),'USB 500 kbaud'])
    centers=[L+82,cx,R-82]; w=151; by=y+65
    c.setStrokeColor(colors.HexColor('#595959'));c.setLineWidth(.8);c.line(cx,H-y-34,centers[0],H-by); 
    for x,label,role in zip(centers,['Node1 | ATmega328PB','Node2 | ATmega328P','Node3 | ATmega328PB'],[T(lang,'RTC / SRAM owner','RTC / Ιδιοκτήτης SRAM'),T(lang,'I²C LCD / SRAM owner','I²C LCD / Ιδιοκτήτης SRAM'),T(lang,'Parallel LCD / trace / SRAM','LCD / καταγραφή / SRAM')]):
        draw_box(c,x-w/2,by,w,34,[label,role]);c.line(x,H-by-34,x,H-by-47)
    c.setLineWidth(1.3);c.line(centers[0],H-by-47,centers[-1],H-by-47)
    c.setFont('Times',9.0);c.drawCentredString(cx,H-by-59,T(lang,'Common D8 / open-drain 3.3 V / common GND','Κοινή D8 / ανοικτή εκροή 3,3 V / κοινή GND'))
    return pdraw(c,T(lang,'Fig. M1. Physical roles of the current v31 installation. The USB attachment is shown at Node1. Lines show connections, not measured waveforms.','Σχ. M1. Φυσικοί ρόλοι της σημερινής διάταξης v31. Η σύνδεση USB φαίνεται στον Node1. Οι γραμμές δηλώνουν συνδέσεις, όχι μετρημένες κυματομορφές.'),L,by+65,R-L,'small')+10

def queue_diagram(c,lang,y):
    # The geometry is illustrative. Buffer widths represent byte capacity, not acquired signal.
    bx=L+10; bwidth=(R-L)-20; h=25
    labels=T(lang,['Active buffer: 64 B frame','98 B free','Pending A: 60 B','Pending B: 35 B','67 B free'],['Ενεργός χώρος: πλαίσιο 64 B','98 B ελεύθερα','Εκκρεμές Α: 60 B','Εκκρεμές Β: 35 B','67 B ελεύθερα'])
    for row,(sizes,lab) in enumerate([([64,98],labels[:2]),([60,35,67],labels[2:])]):
        x=bx;cy=y+row*34
        for k,(n,t) in enumerate(zip(sizes,lab)):
            w=bwidth*n/162;c.setStrokeColor(colors.HexColor('#707070'));c.setLineWidth(.6);c.setFillColor(colors.HexColor('#e5ebee') if k<len(sizes)-1 else colors.HexColor('#f6f6f6'));c.rect(x,H-cy-h,w,h,stroke=1,fill=1);c.setFont('Times',9);c.setFillColor(colors.black);c.drawCentredString(x+w/2,H-cy-16,t);x+=w
    return pdraw(c,T(lang,'Fig. M1a. Illustrative packing of the two 162 B queues. The sum of the pending frames is 95 B, within capacity; this is a memory layout, not a measured traffic distribution.','Σχ. M1α. Παράδειγμα διάταξης των δύο χώρων 162 B. Τα εκκρεμή πλαίσια αθροίζονται σε 95 B και χωρούν. Πρόκειται για διάταξη μνήμης, όχι μετρημένη κατανομή κίνησης.'),L,y+69,R-L,'small')+8

def host_diagram(c,lang,y):
    wid=94;gap=((R-L)-5*wid)/4;levels=[T(lang,['External client','Structured call'],['Εξωτερικός πελάτης','Δομημένο αίτημα']),T(lang,['nlp_agent / nlpctl','Resource / UID'],['nlp_agent / nlpctl','Υπηρεσία / UID']),T(lang,['Local files','Mailbox IPC'],['Τοπικά αρχεία','Mailbox IPC']),T(lang,['adaptive_link','One USB owner'],['adaptive_link','Μία σύνδεση USB']),T(lang,['Gateway / D8','Node service'],['Πύλη / D8','Υπηρεσία κόμβου'])]
    for i,ls in enumerate(levels):
        x=L+i*(wid+gap);draw_box(c,x,y,wid,38,ls)
        if i<4:c.setStrokeColor(colors.HexColor('#595959'));c.setLineWidth(.8);c.line(x+wid,H-y-19,x+wid+gap,H-y-19)
    return pdraw(c,T(lang,'Fig. M1b. Host control path. Replies traverse the same chain; peer tasks and direct memory copies can instead use D8 between nodes.','Σχ. M1β. Διαδρομή ελέγχου από τον υπολογιστή. Οι απαντήσεις περνούν από την ίδια διαδρομή. Εργασίες και αντιγραφές μεταξύ κόμβων μπορούν να χρησιμοποιούν απευθείας τον D8.'),L,y+49,R-L,'small')+5

def memory_diagram(c,lang,y):
    # Current v31 logical regions; the earlier v29 evidence keeps its original two owners.
    cy=y;wid=151; xs=[L+5,(L+R)/2-wid/2,R-5-wid]
    c.setStrokeColor(colors.HexColor('#444444'));c.setFillColor(colors.black);c.setFont('Times-B',10)
    for x,label in zip(xs,['Node1','Node2','Node3']):
        c.drawCentredString(x+wid/2,H-cy-9,label+' | '+T(lang,'owner','ιδιοκτήτης'))
        for k in (0,1):
            bx=x+k*wid/2;draw_box(c,bx,cy+15,wid/2,36,[T(lang,f'Block {k}',f'Περιοχή {k}'),'32 B / version'])
        c.line(x+wid/2,H-cy-51,x+wid/2,H-cy-66)
    c.setStrokeColor(colors.HexColor('#595959'));c.setLineWidth(.8);c.line(xs[0]+wid/2,H-cy-66,xs[-1]+wid/2,H-cy-66);c.setFont('Times',9);c.drawCentredString(W/2,H-cy-79,T(lang,'Shared D8: direct peer READ and local CAS','Κοινή D8: απευθείας peer READ και τοπική CAS'))
    return pdraw(c,T(lang,'Fig. M1c. Six independently versioned 32 B regions in current v31 (192 B). Node3 also has separate trace storage. The measured v29 deployment had four regions (128 B). Logical sharing is not one physical RAM.','Σχ. M1γ. Έξι περιοχές των 32 B με ανεξάρτητη έκδοση στη σημερινή v31 (192 B). Ο Node3 διαθέτει και χωριστό χώρο καταγραφής. Η μετρημένη v29 είχε τέσσερις περιοχές (128 B). Η λογική κοινή χρήση δεν δημιουργεί μία φυσική RAM.'),L,cy+87,R-L,'small')+6

def update_diagram(c,lang,y):
    wid=115;gap=((R-L)-4*wid)/3
    ls=T(lang,[['1. BEGIN','Manifest, PENDING'],['2. PAGE','Index, 128 B, MAC'],['3. FINISH','Image tag, VALID'],['4. RUN','Verified boot']], [['1. BEGIN','Περιγραφή, PENDING'],['2. PAGE','Δείκτης, 128 B, MAC'],['3. FINISH','Έλεγχος εικόνας, VALID'],['4. RUN','Ελεγμένη εκκίνηση']])
    for i,a in enumerate(ls):
        x=L+i*(wid+gap);draw_box(c,x,y,wid,38,a)
        if i<3:c.setStrokeColor(colors.HexColor('#595959'));c.setLineWidth(.8);c.line(x+wid,H-y-19,x+wid+gap,H-y-19)
    return pdraw(c,T(lang,'Fig. M1d. Root update steps. The wire acknowledgements are checked by the host; a lost ACK is not assumed to be a completed write.','Σχ. M1δ. Βήματα αναβάθμισης από την αρχική βαθμίδα. Ο υπολογιστής ελέγχει τις επιβεβαιώσεις. Χαμένο ACK δεν θεωρείται ολοκληρωμένη εγγραφή.'),L,y+47,R-L,'small')+5

def report_intro(c,lang):
    c.setFillColor(colors.black);c.setFont('Times-B',21);c.drawCentredString(W/2,H-63,'NLP-BUS (Neural Language Protocol Bus)')
    c.setFont('Times-B',15.8);c.drawCentredString(W/2,H-85,T(lang,'Architecture and operation of release 2.1.0 / app-v31','Αρχιτεκτονική και λειτουργία της έκδοσης 2.1.0 / app-v31'))
    c.setFont('Times',11.4);c.drawCentredString(W/2,H-104,T(lang,'Distributed services, TinyML, shared SRAM, diagnostics and bootloader','Κατανεμημένες υπηρεσίες, TinyML, κοινόχρηστη SRAM, διάγνωση και bootloader'))
    c.setFont('Times',10);c.drawCentredString(W/2,H-122,'Georgios Kourtidis')
    c.drawCentredString(W/2,H-139,T(lang,'From Prompt to Silicon | Current implementation and physical evidence | 1 January 2027','From Prompt to Silicon | Τρέχουσα υλοποίηση και πραγματικά τεκμήρια | 1 Ιανουαρίου 2027'))
    c.drawCentredString(W/2,H-156,'github.com/DolceVii/From-Prompt-to-Silicon')
    c.linkURL(ROUTE,(W/2-100,H-158,W/2+100,H-146),relative=0,thickness=0)
    y=cols(c,1,lang,169)
    rows=T(lang,[['Physical evidence and current profiles','Result and scope'],['Application profiles installed','Three nodes on v31; extended validation pending; v29 evidence remains distinct'],['v29 test at 48 kbit/s (146.969 s)','900/900 verified responses, 2,290 valid stored frames'],['v29 long-duration observation (29,311.133 s)','78,384 successful communications, 1 recovered initial failure, 0 recorded final losses'],['D8 application transfer (1 January 2027)','15,768 B FAP verified byte for byte; separate challenge, p. 11'],['Detailed evidence','Main pp. 8-11. Earlier evidence is in the separately labeled appendix.']], [['Φυσικά τεκμήρια και σημερινά προφίλ','Αποτέλεσμα και όρια'],['Εγκατεστημένες εφαρμογές','Τρεις κόμβοι στη v31. Εκκρεμεί επαλήθευση μεγάλης διάρκειας. Χωριστά οι μετρήσεις v29'],['Δοκιμή v29 48 kbit/s (146,969 s)','900/900 επιβεβαιωμένες αποκρίσεις, 2.290 έγκυρα αποθηκευμένα πλαίσια'],['Δοκιμή μεγάλης διάρκειας v29 (29.311,133 s)','78.384 επιτυχείς επικοινωνίες, 1 ανακτημένη αρχική αστοχία, 0 καταγεγραμμένες τελικές απώλειες'],['Μεταφορά εφαρμογής μέσω D8 (1/1/2027)','15.768 B FAP με ακριβή επαλήθευση, χωριστό παράδειγμα σ. 11'],['Αναλυτικά τεκμήρια','Κύριες σ. 8-11. Παλαιότερα τεκμήρια σε χωριστό παράρτημα.']])
    y=tbl(c,lang,y,T(lang,'Table M1. Summary of the deployed application and its physical tests.','Πίνακας M1. Σύνοψη ενεργής εφαρμογής και φυσικών δοκιμών της.'),rows,[.38,.62],True)
    footer(c,lang,1);c.showPage();return y

def p2(c,lang):
    title(c,P[2][lang]['title']);y=cols(c,2,lang,57)
    y=topology(c,lang,y+1)
    h=T(lang,['Profile / physical role','Flash (B)','Static SRAM (B)','SRAM not static (B)'],['Εφαρμογή / φυσικός ρόλος','Flash (B)','Στατική SRAM (B)','Υπόλοιπο SRAM (B)'])
    fmt=lambda n:f'{n:,}' if lang=='en' else f'{n:,}'.replace(',','.')
    m=json.loads(subprocess.check_output(['git','show',PINNED+':docs/NLP_BUS_Release_Manifest.json'],cwd=REPO))['flash_sram_bytes']; rows=[h]
    for k,label in [('app_atmega328pb.hex','Node1 / 328PB v29'),('app_atmega328p.hex','Node2 / 328P v29'),('app_trace_atmega328pb.hex','Node3 / trace 328PB v29'),('app_trace_atmega328p.hex',T(lang,'trace 328P (compile only)','trace 328P (μόνο μεταγλώττιση)'))]:
        f,s=m[k];rows.append([label,fmt(f),fmt(s),fmt(2048-s)])
    current=MANIFEST['current_firmware_release']
    assert current['revision']=='app-v31',current['revision']
    for node,label in [('Node1','Node1 / 328PB v31'),('Node2','Node2 / 328P v31'),('Node3',T(lang,'Node3 / combined v31','Node3 / συνδυασμένο v31'))]:
        profile=current['application_profiles'][node]
        f,s=profile['flash_bytes'],profile['static_sram_bytes']
        rows.append([label,fmt(f),fmt(s),fmt(2048-s)])
    y=tbl(c,lang,y,T(lang,'Table M2. Measured v29 profile sizes and current v31 profile sizes.','Πίνακας M2. Μεγέθη μετρημένων προφίλ v29 και σημερινών προφίλ v31.'),rows,[.39,.19,.21,.21],True)
    footer(c,lang,2);c.showPage();return y

def p3(c,lang):
    title(c,P[3][lang]['title']);y=cols(c,3,lang,57)
    rows=T(lang,[['Field','Bytes','Meaning'],['SYNC','1','0xD5, start marker'],['Body length','1','12 to 158'],['Opcode','1','Service / response selector'],['UID','11','Request destination or reply source; zero destination = broadcast'],['Payload','0 to 146','Service-specific fields'],['CRC','2','Low byte first, length and body checked'],['Total','16 to 162','Full decoded frame']], [['Πεδίο','Bytes','Ερμηνεία'],['SYNC','1','0xD5, αρχή πλαισίου'],['Μήκος σώματος','1','12 έως 158'],['Κωδικός','1','Επιλογή υπηρεσίας / απάντησης'],['UID','11','Προορισμός αιτήματος ή πηγή απάντησης, μηδέν στον προορισμό = προς όλους'],['Δεδομένα','0 έως 146','Πεδία της υπηρεσίας'],['CRC','2','Πρώτο χαμηλό byte, έλεγχος μήκους και σώματος'],['Σύνολο','16 έως 162','Πλήρες αποκωδικοποιημένο πλαίσιο']])
    y=tbl(c,lang,y,T(lang,'Table M3. Current application frame, not the legacy 8-byte development frame.','Πίνακας M3. Σημερινό πλαίσιο εφαρμογής, όχι το αρχικό πειραματικό πλαίσιο 8 bytes.'),rows,[.29,.19,.52],True)
    y=pdraw(c,T(lang,'Source: src/app/main.c, src/boot/root.c, src/app/phy_app.c, src/app/tx_queue_deadline.h. The timing correction of v29 is physically tested in the measurements on p. 8.','Πηγές: src/app/main.c, src/boot/root.c, src/app/phy_app.c, src/app/tx_queue_deadline.h. Η διόρθωση χρονισμού της v29 εξετάζεται στη φυσική δοκιμή της σ. 8.'),L,y,R-L,'small')
    y=queue_diagram(c,lang,y+18)
    footer(c,lang,3);c.showPage();return y

def p4(c,lang):
    title(c,P[4][lang]['title']);y=cols(c,4,lang,57)
    rows=T(lang,[['Operation','Host or firmware behavior'],['Start','Discover at baseline, select valid applications, inspect capabilities and readiness'],['Qualification','Test actual echo payloads at requested rates, reject unverified candidates'],['Normal operation','One serial owner, renew leases, service local requests, monitor outcomes'],['Recovery','Rediscover missing nodes; use verified rate fallback and bounded retries'],['Stop / interrupted host','Release or wait for rate-lease expiry, restore baseline']], [['Λειτουργία','Συμπεριφορά υπολογιστή ή firmware'],['Εκκίνηση','Αναγνώριση στον βασικό ρυθμό, επιλογή εφαρμογών, έλεγχος δυνατοτήτων και ετοιμότητας'],['Επαλήθευση','Πραγματικά αιτήματα echo στους ζητούμενους ρυθμούς, απόρριψη μη επιβεβαιωμένων επιλογών'],['Κανονική λειτουργία','Μία σειριακή σύνδεση, ανανέωση μισθώσεων, χωριστή εξυπηρέτηση και παρακολούθηση εκβάσεων'],['Ανάκτηση','Νέα αναγνώριση απόντων, επαληθευμένη μείωση ρυθμού και οριοθετημένη επανάληψη'],['Διακοπή / απώλεια host','Αποδέσμευση ή λήξη μίσθωσης, επαναφορά βασικών ρυθμών']])
    y=tbl(c,lang,y,T(lang,'Table M4. Host session logic in adaptive_link.py.','Πίνακας M4. Λογική συνεδρίας του adaptive_link.py.'),rows,[.31,.69],True)
    y=pdraw(c,T(lang,'Local usage examples, with COM8 as an illustrative port rather than a fixed device identity:','Παραδείγματα τοπικής χρήσης, με COM8 ως ενδεικτική θύρα και όχι ως σταθερή ταυτότητα συσκευής:'),L,y,R-L,'small')+5
    c.setFont('Mono',9.2);c.setFillColor(colors.black)
    for line in ['python tools/adaptive_link.py --port COM8 --start-bus 48000 --start-usb 500000','python tools/nlp_agent.py inventory']:
        if pdfmetrics.stringWidth(line,'Mono',9.2)>R-L:raise ValueError('code length')
        c.drawString(L+4,H-y-11,line);y+=13
    y=host_diagram(c,lang,y+16)
    assert y<792
    footer(c,lang,4);c.showPage();return y

def p5(c,lang):
    title(c,P[5][lang]['title']);y=cols(c,5,lang,57)
    rows=T(lang,[['Resource','Role / interface'],['gpio.d4 / lcd.16x2','Local LED and display tasks, 0x30 / 0x31'],['ml.link / peer.task','Local prediction, 0x40; peer job/result 0x41 / 0x42; control 0x43'],['mem.shared','Owner OPEN, READ, CAS via 0x70 / 0x71 and gateway reply 0xF0; jobs via 0x72'],['rtc.time','Source/receiver states and software timestamps, 0x61 to 0x6A'],['Trace / maintenance','0x60 edge recording, 0x6E decoded frame, 0x6B diagnostics, 0x6C maintenance']], [['Υπηρεσία','Ρόλος / διεπαφή'],['gpio.d4 / lcd.16x2','Τοπικές εργασίες LED και LCD, 0x30 / 0x31'],['ml.link / peer.task','Τοπική πρόβλεψη 0x40, ανάθεση/αποτέλεσμα 0x41 / 0x42, έλεγχος 0x43'],['mem.shared','OPEN, READ, CAS μέσω 0x70 / 0x71 και απάντηση πύλης 0xF0, εργασίες 0x72'],['rtc.time','Ποιότητα πηγής/δεκτών και χρόνοι λογισμικού, 0x61 έως 0x6A'],['Καταγραφή / συντήρηση','0x60 ακμές, 0x6E πλαίσια, 0x6B διάγνωση, 0x6C συντήρηση']])
    y=tbl(c,lang,y,T(lang,'Table M5. Implemented interfaces of the current firmware. Availability and readiness are separate.','Πίνακας M5. Υλοποιημένες διεπαφές του σημερινού firmware. Διακρίνονται διαθεσιμότητα και ετοιμότητα.'),rows,[.32,.68],True)
    y=memory_diagram(c,lang,y+15)
    footer(c,lang,5);c.showPage();return y

def p6(c,lang):
    title(c,P[6][lang]['title']);y=cols(c,6,lang,57)
    rows=T(lang,[['Quality','Meaning'],['q0','Invalid UTC'],['q1','Valid physical RTC source'],['q2','Confirmed receiver synchronization'],['q3','Previously locked, holdover at age 3.5 to <15 s'],['q4','Acquisition or reacquisition without confirmed lock']], [['Ποιότητα','Ερμηνεία'],['q0','Μη έγκυρος UTC'],['q1','Έγκυρη φυσική πηγή RTC'],['q2','Επιβεβαιωμένος συγχρονισμός δέκτη'],['q3','Διατήρηση αναφοράς μετά από κλείδωμα, ηλικία 3,5 έως <15 s'],['q4','Αρχικός ή νέος συγχρονισμός χωρίς επιβεβαίωση']])
    y=tbl(c,lang,y,T(lang,'Table M6. RTC time quality is distinct from electrical bit timing.','Πίνακας M6. Η ποιότητα RTC διακρίνεται από τον ηλεκτρικό χρονισμό των bit.'),rows,[.23,.77],True)
    label=T(lang,'v31 native clock readback evidence','Τεκμήριο εγγενούς ρολογιού v31')
    c.setFont('Times',8.4)
    c.drawString(L,H-y-9,label)
    c.linkURL(ROUTE+'/blob/main/docs/NLP_BUS_v31_Native_RTC_20270101.json',(L,H-y-11,L+pdfmetrics.stringWidth(label,'Times',8.4),H-y+1),relative=0,thickness=0)
    y+=12
    footer(c,lang,6);c.showPage();return y

def p7(c,lang):
    title(c,P[7][lang]['title']);y=cols(c,7,lang,57)
    rows=T(lang,[['Byte addresses','Capacity','Function'],['0x7000-0x7FFF','4,096 B','Protected Stage 0 root, not writable through OTA'],['0x6F80-0x6FFF','128 B','Stage 1 metadata'],['0x6800-0x6F7F','1,920 B','Stage 1 (15 pages)'],['0x6780-0x67FF','128 B','Application metadata'],['0x0000-0x677F','26,496 B','Application (207 pages)']], [['Διευθύνσεις byte','Χωρητικότητα','Λειτουργία'],['0x7000-0x7FFF','4.096 B','Προστατευμένη βαθμίδα Stage 0, χωρίς εγγραφή μέσω OTA'],['0x6F80-0x6FFF','128 B','Μεταδεδομένα Stage 1'],['0x6800-0x6F7F','1.920 B','Stage 1 (15 σελίδες)'],['0x6780-0x67FF','128 B','Μεταδεδομένα εφαρμογής'],['0x0000-0x677F','26.496 B','Εφαρμογή (207 σελίδες)']])
    y=tbl(c,lang,y,T(lang,'Table M7. Flash regions in src/boot/update.h, byte addresses.','Πίνακας M7. Περιοχές Flash στο src/boot/update.h, διευθύνσεις σε bytes.'),rows,[.28,.19,.53],True)
    y=pdraw(c,T(lang,'Implementation: src/boot/root.c, src/boot/stage1.c, src/boot/update.c, src/app/maintenance_lease.h, tools/updater.py, tools/maintenance.py and tools/issuer_ledger.py.','Υλοποίηση: src/boot/root.c, src/boot/stage1.c, src/boot/update.c, src/app/maintenance_lease.h, tools/updater.py, tools/maintenance.py και tools/issuer_ledger.py.'),L,y,R-L,'small')
    y=update_diagram(c,lang,y+18)
    footer(c,lang,7);c.showPage();return y


def load_duration():
    p=REPO/'docs/NLP_BUS_v29_LongDuration_20261231.csv'
    assert sha(p.read_bytes())==MANIFEST['v29_long_duration']['sha256']
    d=list(csv.DictReader(p.open(newline=''))); assert len(d)==978
    last=d[-1];assert int(last['usb_success_delta'])+int(last['d8_success_delta'])==78384
    assert all(int(x['nodes_present'])==3 and int(x['bus_baud'])==48000 and int(x['usb_baud'])==500000 for x in d)
    assert all(int(x['usb_final_loss'])==0 and int(x['d8_final_loss'])==0 for x in d)
    return d

def chart(c,lang,d,top,labels,series,ylims,yticks,chart_title,ylabel):
    x=L+55; width=R-x-13; y=top+25; height=139
    c.setFont('Times-B',10.7);c.setFillColor(colors.black);c.drawString(L,H-top-8,chart_title)
    ymin,ymax=ylims; xmax=float(d[-1]['elapsed_s'])/3600
    def px(t):return x+float(t)/3600/xmax*width
    def py(v):return H-y-height+(float(v)-ymin)/(ymax-ymin)*height
    c.setLineWidth(.3);c.setStrokeColor(colors.HexColor('#d2d2d2'))
    for t in yticks:c.line(x,py(t),x+width,py(t))
    for h in [0,2,4,6,8]:c.line(px(h*3600),H-y-height,px(h*3600),H-y)
    palette=['#3c5670','#44866a','#b47648']
    for label,seq,col in zip(labels,series,palette):
        c.setStrokeColor(colors.HexColor(col));c.setLineWidth(.85)
        q=c.beginPath()
        for i,(r,v) in enumerate(zip(d,seq)):
            if i==0:q.moveTo(px(r['elapsed_s']),py(v))
            else:q.lineTo(px(r['elapsed_s']),py(v))
        c.drawPath(q,stroke=1,fill=0)
    c.setStrokeColor(colors.HexColor('#565656'));c.setLineWidth(.7);c.rect(x,H-y-height,width,height,stroke=1,fill=0)
    c.setFillColor(colors.black);c.setFont('Times',8.4)
    fmt=lambda v: f'{v:g}' if ymax<100 else (f'{int(v):,}' if lang=='en' else f'{int(v):,}'.replace(',','.'))
    for t in yticks:c.drawRightString(x-5,py(t)-2.5,fmt(t))
    for h in [0,2,4,6,8]:c.drawCentredString(px(h*3600),H-y-height-11,str(h))
    c.drawCentredString(x+width/2,H-y-height-24,T(lang,'Elapsed time (h)','Χρόνος από την έναρξη (h)'))
    c.saveState();c.translate(L+3,H-y-height/2);c.rotate(90);c.drawCentredString(0,0,ylabel);c.restoreState()
    lx=x;ly=H-y-height-39
    for label,col in zip(labels,palette):
        c.setStrokeColor(colors.HexColor(col));c.setLineWidth(1.0);c.line(lx,ly+3,lx+12,ly+3);c.setFillColor(colors.black);c.drawString(lx+15,ly,label);lx+=15+pdfmetrics.stringWidth(label,'Times',8.4)+14
    return top+210

def measured_chart_page(c,lang):
    title(c,T(lang,'10. Measured v29 continuity and interpretation','10. Μετρημένη συνέχεια της v29 και ερμηνεία'))
    d=load_duration();y=57
    total=[int(x['usb_success_delta'])+int(x['d8_success_delta']) for x in d]
    y=chart(c,lang,d,y,T(lang,['USB','D8','Total'],['USB','D8','Σύνολο']),[[int(x['usb_success_delta']) for x in d],[int(x['d8_success_delta']) for x in d],total],(0,80000),[0,20000,40000,60000,80000],T(lang,'Successful communications since test start','Επιτυχείς επικοινωνίες από την έναρξη'),T(lang,'Transactions','Συναλλαγές'))
    y=chart(c,lang,d,y,['Node1','Node2','Node3'],[[float(x[f'node{i}_p95_ms']) for x in d] for i in [1,2,3]],(0,65),[0,15,30,45,60],T(lang,'Recorded rolling P95 RTT from controller snapshots','Καταγεγραμμένο κυλιόμενο P95 RTT στα στιγμιότυπα'),T(lang,'P95 RTT (ms)','P95 RTT (ms)'))
    y=pdraw(c,T(lang,'Fig. M3. All 978 public CSV snapshots. Curves join cumulative counters and sampled rolling percentiles, not continuous analogue measurements. The P95 series are windowed controller values, not the percentile of every transaction during the full observation.','Σχ. M3. Και τα 978 δημόσια στιγμιότυπα CSV. Οι γραμμές ενώνουν σωρευτικούς μετρητές και δειγματοληπτημένα κυλιόμενα εκατοστημόρια, όχι συνεχείς αναλογικές μετρήσεις. Οι τιμές P95 αφορούν παράθυρα του ελεγκτή, όχι το εκατοστημόριο όλων των συναλλαγών της συνολικής δοκιμής.'),L,y,R-L,'small')+15
    if lang=='en':
        a=[('What is demonstrated','For the measured setup, successful communication rose throughout the observation at 48 kbit/s D8 and 500 kbaud USB. The controller retained three detected nodes, transmission generation 1 and zero recorded terminal losses. The counters record one initial D8 failure and its recovery. The independent physical capture test on p. 8 separately validates decoding and the timing correction.')]
        b=[('What is not demonstrated','The observations are not an unrestricted latency or reliability guarantee, a multi-topology test or an analogue waveform measurement. The LCD measurements concern the SRAM text buffer and the second LCD and Flipper were not monitored independently for the whole period. Older SRAM, TinyML, OTA, RTC and fault-injection experiments are retained with version-specific boundaries in the appendix.')]
    else:
        a=[('Τι αποδεικνύεται','Στη μετρημένη διάταξη, οι επιτυχείς επικοινωνίες αυξάνονταν σε όλη τη δοκιμή με D8 στα 48 kbit/s και USB στα 500 kbaud. Καταγράφηκαν οι τρεις κόμβοι, γενιά σύνδεσης 1 και μηδέν τελικές απώλειες. Οι μετρητές έδειξαν μία αρχική αστοχία D8 και ανάκτησή της. Η ανεξάρτητη φυσική καταγραφή της σ. 8 εξετάζει χωριστά αποκωδικοποίηση και διόρθωση χρονισμού.')]
        b=[('Τι δεν αποδεικνύεται','Δεν προκύπτει απεριόριστη εγγύηση καθυστέρησης ή αξιοπιστίας, έλεγχος πολλών τοπολογιών ή αναλογική κυματομορφή. Οι αναγνώσεις LCD αφορούν το αντίγραφο κειμένου SRAM. Η δεύτερη LCD και το Flipper δεν παρακολουθήθηκαν ανεξάρτητα όλη τη διάρκεια. Οι προηγούμενες δοκιμές SRAM, TinyML, OTA, RTC και εισαγωγής αστοχιών παραμένουν στο παράρτημα με την αντίστοιχη έκδοση.')]
    y=max(block(c,a,L,y),block(c,b,X2,y))
    y=pdraw(c,T(lang,'Data: docs/NLP_BUS_v29_LongDuration_20261231.csv and accompanying summary, independently checkable with tools/verify_long_duration_v29.py. The independent Flipper frame CSV contains derived anonymized records; CRC was checked before anonymization.','Δεδομένα: docs/NLP_BUS_v29_LongDuration_20261231.csv και συνοδευτική περίληψη, ελέγξιμα μέσω tools/verify_long_duration_v29.py. Το CSV του Flipper περιέχει ανωνυμοποιημένες παράγωγες εγγραφές. Το CRC ελέγχθηκε πριν την ανωνυμοποίηση.'),L,y,R-L,'small')
    footer(c,lang,10);c.showPage();return y

def appendix_divider(c,lang):
    c.setFont('Times-B',17.5);c.drawCentredString(W/2,H-64,T(lang,'Practical example and historical evidence index','Πρακτικό παράδειγμα και ευρετήριο ιστορικών τεκμηρίων'))
    c.setFont('Times',11);c.drawCentredString(W/2,H-85,T(lang,'Original measurements and comparisons before the deployed v29 application','Αρχικές μετρήσεις και συγκρίσεις πριν από την ενεργή εφαρμογή v29'))
    text=T(lang,'These 44 historical pages retain the complete original evidence, experimental diagrams, captured pulses, tables, preliminary or negative results and source references. They are labeled H01 to H44, corresponding to pages 1 to 44 of the prior technical report. References to old pages within a historical section denote these H-page numbers, not the physical page number of this rebuilt report. Main pages 8 and 9 contain the two actual v29 measurement sections, formerly pages 45 and 46. The bibliography follows the appendix.','Οι 44 ιστορικές σελίδες διατηρούν πλήρη τα αρχικά τεκμήρια, τα πειραματικά διαγράμματα, τις καταγραφές παλμών, τους πίνακες, τα προκαταρκτικά ή αρνητικά αποτελέσματα και τις πηγές. Οι ενδείξεις H01 έως H44 αντιστοιχούν στις σελίδες 1 έως 44 της προηγούμενης τεχνικής αναφοράς. Οι εσωτερικές αναφορές σε παλαιές σελίδες αφορούν αυτή την αρίθμηση H, όχι τη φυσική αρίθμηση της αναδιαμορφωμένης αναφοράς. Οι κύριες σελίδες 8 και 9 περιέχουν τις δύο πραγματικές μετρήσεις v29, που βρίσκονταν στις παλαιές σελίδες 45 και 46. Η βιβλιογραφία ακολουθεί το παράρτημα.')
    y=pdraw(c,text,L,106,R-L,'body')+18
    rows=T(lang,[['Historical pages','Evidence and version scope'],['H01-H06','Prior architectural description and original summary through v28. Current behavior is described in the main report.'],['H07-H11','Initial deployment and 2.1.0 observations, rate checks, RTC time and trace; coordinated firmware tests.'],['H12-H16','2.1.0 controlled experiments (E1-E5), queue ablation, timing policies and prediction; third-party comparison.'],['H17-H23','RTC recovery and prior integrated v23/v24 experiments, peer and shared SRAM, software excerpts of the historical implementation.'],['H24-H28','Earlier waveform, recovered response, comparative and same-payload rate measurements before v25.'],['H29','v25 correction validation and historical physical traces.'],['H30','v26 rejoin, saturation, queue and recovery.'],['H31','v27 stack bounds and mutually exclusive trace capture.'],['H32-H38','v28 E11/E13, E14, 150-minute test, E19/E20.'],['H39-H44','Earlier controlled comparisons and prior literature, v28 memory budget and E21/E21b identity recovery.']], [['Ιστορικές σελίδες','Τεκμήριο και έκδοση'],['H01-H06','Προηγούμενη περιγραφή αρχιτεκτονικής και αρχική σύνοψη έως v28. Η τρέχουσα λειτουργία περιγράφεται στην κύρια ενότητα.'],['H07-H11','Αρχική εγκατάσταση και μετρήσεις 2.1.0, ρυθμοί, κοινή ώρα και ακμές, συντονισμένες αναβαθμίσεις.'],['H12-H16','Ελεγχόμενες δοκιμές 2.1.0 (E1-E5), απομόνωση ουράς, πολιτικές χρόνου και πρόβλεψη, σύγκριση άλλων συστημάτων.'],['H17-H23','Ανάκτηση RTC και ενσωματωμένες δοκιμές v23/v24, εργασίες και κοινόχρηστη SRAM, ιστορικά αποσπάσματα λογισμικού.'],['H24-H28','Παλαιότερες κυματομορφές, αποκρίσεις και ανάκτηση, σύγκριση ρυθμών με ίδια δεδομένα πριν από v25.'],['H29','Διορθώσεις και επαλήθευση v25 με ιστορικές καταγραφές ακμών.'],['H30','v26, επανένταξη, κορεσμός, ουρά και ανάκτηση.'],['H31','v27, στοίβα και αποκλειστική καταγραφή.'],['H32-H38','v28, E11/E13, E14, δοκιμή 150 λεπτών, E19/E20.'],['H39-H44','Παλαιότερες συγκρίσεις και βιβλιογραφία, μνήμη v28 και ανάκτηση ταυτότητας E21/E21b.']])
    y=tbl(c,lang,y,T(lang,'Appendix index: original historical numbering and experiment boundaries.','Ευρετήριο παραρτήματος: αρχική ιστορική αρίθμηση και όρια πειραμάτων.'),rows,[.22,.78],True)
    text=T(lang,'The historical PDF and evidence remain pinned in project Git history. The deployed v29 source and release manifest correspond to a checked snapshot of commit 328d585. The earlier real results are not recast as v29 measurements. Firmware images, published anonymized data and the source of the measurements have not been changed by this report.','Η ιστορική αναφορά και τα τεκμήρια παραμένουν στο ιστορικό Git του έργου. Ο κώδικας της v29 και το αναγνωριστικό έκδοσης αντιστοιχούν σε ελεγμένο στιγμιότυπο του commit 328d585. Τα προηγούμενα πραγματικά αποτελέσματα δεν παρουσιάζονται ως μετρήσεις της v29. Οι εικόνες firmware, τα δημόσια ανωνυμοποιημένα δεδομένα και η προέλευση των μετρήσεων δεν αλλάζουν από την παρούσα αναφορά.')
    y=pdraw(c,text,L,y+6,R-L,'body')
    y=pdraw(c,T(lang,'Practical example: D8 transfer of a Flipper application (1 January 2027)','Πρακτικό παράδειγμα: μεταφορά εφαρμογής Flipper μέσω D8 (1/1/2027)'),L,y+12,R-L,'sub')+4
    a=[('',T(lang,'On 1 January 2027, with Nodes1/2 on v29, Node3 on v30 and host H2, the host sent a known Analyzer v1.7 application image through the AVR gateway over D8 at 48 kbit/s (host USB 500 kbaud). The passive PA7 receiver accepted 198 ordered data chunks, reconstructing all 15,768 B. Three rounds of 200 protected frames (600 total) with 120 ms pacing took 74.39 s on the sender; no reverse acknowledgement was used. Redundant rounds are included in this duration.','Την 1η Ιανουαρίου 2027, με Node1/2 στη v29, Node3 στη v30 και host H2, ο υπολογιστής μετέφερε γνωστή εικόνα Analyzer v1.7 μέσω της πύλης AVR και της D8 στα 48 kbit/s (USB host 500 kbaud). Ο παθητικός δέκτης PA7 συνέθεσε 15.768 B από 198 τμήματα δεδομένων σε σειρά. Τρεις κύκλοι των 200 προστατευμένων πλαισίων (600 συνολικά), με διάστημα αποστολής 120 ms, διήρκεσαν 74,39 s στον πομπό. Δεν υπήρχε αντίστροφη επιβεβαίωση. Ο χρόνος περιλαμβάνει τους επαναληπτικούς κύκλους.'))]
    b=[('',T(lang,'One-time local pairing and HMAC-SHA256 checked authenticity and integrity. USB readback independently matched the published FAP byte for byte and by SHA-256. With explicit local launch control, the received file ran, displaying synchronized RTC, DS3231 temperature 25 °C, three observed IDs, 128 valid CRC frames, zero CRC errors and zero drops. The receiver reported Reject=0 and Qdrop=0. USB was used for receiver bootstrap, pairing, observation, readback and launch control, not the transferred FAP payload. This is not a full firmware flash, automatic unattended installation, reverse ACK or confidentiality guarantee. Stop counters include intentional wrong-rate transition and do not establish payload corruption.','Εφάπαξ τοπική σύζευξη και HMAC-SHA256 έλεγξαν γνησιότητα και ακεραιότητα. Ανεξάρτητη επανάγνωση USB επαλήθευσε byte προς byte και με SHA-256 το δημοσιευμένο FAP. Με ρητή εντολή εκκίνησης εκτελέστηκε το ληφθέν αρχείο και εμφανίστηκαν συγχρονισμένο RTC, θερμοκρασία DS3231 25 °C, τρία αναγνωριστικά, 128 έγκυρα πλαίσια CRC, μηδέν σφάλματα CRC και απώλειες. Ο δέκτης ανέφερε Reject=0 και Qdrop=0. Το USB χρησιμοποιήθηκε για προετοιμασία δέκτη, σύζευξη, παρατήρηση, επανάγνωση και εκκίνηση, όχι για το περιεχόμενο FAP. Δεν πρόκειται για πλήρη ενημέρωση firmware, αυτόματη ανεπίβλεπτη εγκατάσταση, αντίστροφη επιβεβαίωση ή εμπιστευτικότητα. Οι μετρητές Stop περιλαμβάνουν σκόπιμη μετάβαση σε λάθος ρυθμό και δεν αποδεικνύουν αλλοίωση δεδομένων.'))]
    y=max(pdraw(c,a[0][1],L,y,CW,'small'),pdraw(c,b[0][1],X2,y,CW,'small'))
    y=pdraw(c,'FAP SHA-256: ada0d0fd346cb019642fc7dee25ef3184ddf9b23cffbdb4549fed6c97d3009f5',L,y+2,R-L,'small')
    y+=2
    label=T(lang,'Physical challenge evidence and verification','Τεκμήρια φυσικής δοκιμής και επαλήθευση')
    c.setFont('Times',9);c.drawString(L,H-y-9,label)
    c.linkURL(ROUTE+'/blob/main/experiments/d8-flipper-fap/'+T(lang,'README.md','README_GR.md'),(L,H-y-11,L+pdfmetrics.stringWidth(label,'Times',9),H-y+1),relative=0,thickness=0)
    y+=13
    # Draw the measured digital edge intervals, not a reconstruction from a screenshot.
    capture=REPO/'docs/NLP_BUS_v30_D8_Pulse_Capture_20270101.json'
    assert sha(capture.read_bytes())=='16831c7750481832177bf5546c59a6a5c5c29c06bf21ab1c4c6a6423fe0c8887'
    raw=json.loads(capture.read_text()); measured=[]; tick=0
    assert raw['edges']==len(raw['deltas_ticks'])==62 and raw['exact_match']
    assert raw['timer_hz']==16000000 and raw['initial_level_after_trigger']==0
    for delta in raw['deltas_ticks']:
        tick+=delta;measured.append(tick)
    assert measured[0]==0 and measured[-1]==62908
    # Re-decode the timestamp sequence and verify the anonymous broadcast and CRC.
    import bisect,binascii
    def level(t):return 1-(bisect.bisect_right(measured,t)&1)
    bits=raw['ticks_per_bit'];decoded=[];minimum=0
    for i,t in enumerate(measured):
        if i%2 or t<minimum:continue
        if level(t+.5*bits)!=0 or level(t+9.5*bits)!=1:continue
        decoded.append(sum(level(t+(1.5+j)*bits)<<j for j in range(8)));minimum=t+9.7*bits
        if len(decoded)>=2 and len(decoded)==decoded[1]+4:break
    b=bytes(decoded)
    assert b[0]==0xd5 and b[2]==0x20 and b[3:14]==bytes(11) and b[14:-2]==b'V30'
    assert binascii.crc_hqx(b[1:-2],0xffff)==int.from_bytes(b[-2:],'little')==raw['crc']
    # Match the existing monochrome measured-waveform figures: frame,
    # HIGH/LOW levels, dotted vertical grid, microseconds and Timer1 label.
    px=L+31;py=H-y-45;pw=233;ph=32
    c.saveState()
    c.setStrokeColor(colors.HexColor('#b9b9b9'));c.setLineWidth(.3);c.setDash(1,1.5)
    for us in (0,1000,2000,3000):
        xx=px+pw*(us*16/measured[-1]);c.line(xx,py-5,xx,py+ph+6)
    c.setDash();c.setStrokeColor(colors.black);c.setLineWidth(.5)
    c.rect(px,py-5,pw,ph+11,stroke=1,fill=0)
    c.setFillColor(colors.black);c.setFont('Times',7)
    for us in (0,1000,2000,3000):
        xx=px+pw*(us*16/measured[-1]);c.line(xx,py-5,xx,py-8);c.drawCentredString(xx,py-15,str(us))
    for label,yy in (('LOW',py),('HIGH',py+ph)):
        c.line(px-3,yy,px,yy);c.drawRightString(px-5,yy-2,label)
    c.drawCentredString(px+pw/2,py-23,T(lang,'Time (μs) | Timer1 16 MHz','Χρόνος (μs) | Timer1 16 MHz'))
    c.setStrokeColor(colors.black);c.setLineWidth(.65)
    path=c.beginPath();path.moveTo(px,py+ph);state=1
    for t in measured:
        xx=px+pw*t/measured[-1];path.lineTo(xx,py+state*ph);state=1-state;path.lineTo(xx,py+state*ph)
    c.drawPath(path);c.restoreState()
    cap=T(lang,'Fig. M4. Real digital edges captured by Node3 (app-v30) at 20:51:49 EET, 48 kbit/s. A separate controlled broadcast V30 produced 62 edges, Timer1 tick 62.5 ns, CRC 0x04FF verified. Not FAP transfer pulses or an analogue voltage measurement.','Σχ. M4. Πραγματικές ψηφιακές ακμές από τον Node3 (app-v30) στις 20:51:49 EET, 48 kbit/s. Χωριστή ελεγχόμενη εκπομπή V30: 62 ακμές, Timer1 62,5 ns ανά tick, CRC 0x04FF επαληθευμένο. Δεν είναι παλμοί μεταφοράς FAP ούτε μέτρηση αναλογικής τάσης.')
    y=max(y+69,pdraw(c,cap,L+276,y,R-L-276,'small'))
    label=T(lang,'Measured edge intervals (JSON)','Μετρημένα διαστήματα ακμών (JSON)')
    c.setFont('Times',8);c.drawString(L,H-y-9,label)
    c.linkURL(ROUTE+'/blob/main/docs/NLP_BUS_v30_D8_Pulse_Capture_20270101.json',(L,H-y-11,L+pdfmetrics.stringWidth(label,'Times',8),H-y+1),relative=0,thickness=0)
    y+=12
    footer(c,lang,11);c.showPage();return y


def overlay(c,page,lang,footnum,history=None,main=None):
    """Modify only specified text regions. Do not remove vector graphics or raster evidence."""
    existing=page.get_links(); blocks=page.get_text('dict')['blocks']
    edits=[]
    def replace_by_prefix(prefix,newtext,style='body',pad=0):
        matches=[]
        for b in blocks:
            if b['type']!=0:continue
            s=' '.join(s['text'] for l in b['lines'] for s in l['spans']);s=re.sub(r'\s+',' ',s).strip()
            if s.startswith(prefix):matches.append(b)
        if len(matches)!=1:raise RuntimeError(('prefix',page.number,prefix,len(matches)))
        b=matches[0];r=fitz.Rect(b['bbox']);
        # Original body width is used, not just the width of the longest line.
        if style=='body':width=(R-r.x0) if r.x0<50 and r.x1>300 else 246
        elif style=='heading':width=R-r.x0
        else:width=R-r.x0
        edits.append((r,newtext,style,width))
    if history==1:
        replace_by_prefix(T(lang,'Structure.','Διάρθρωση.'),T(lang,'Historical scope. The previous 2.1.0 and v28 results are preserved here as historical evidence. The deployed v29 timing correction and long-duration measurement are now in main pp. 8-10. Evidence files and verifiers remain available.','Ιστορικό αντικείμενο. Τα αποτελέσματα 2.1.0 και v28 διατηρούνται εδώ ως παλαιότερα τεκμήρια. Η διόρθωση χρονισμού και η δοκιμή μεγάλης διάρκειας v29 βρίσκονται στις κύριες σ. 8-10. Τα δεδομένα και οι επαληθευτές παραμένουν διαθέσιμα.'))
    if history==17:
        replace_by_prefix(T(lang,'The repository [21] contains source code','Ο πηγαίος κώδικας, firmware HEX'),T(lang,'The repository [21] contains the source code, current v29 HEX, experimental data, installation and reproduction instructions. Historical revisions are identified in the project Git history. The code retains the MIT license. Copyright © 2026 Georgios Kourtidis. See LICENSE and NOTICE.md for attribution and other tools.','Το αποθετήριο [21] περιέχει πηγαίο κώδικα, σημερινά HEX v29, πειραματικά δεδομένα και οδηγίες εγκατάστασης και αναπαραγωγής. Οι ιστορικές εκδόσεις προσδιορίζονται στο ιστορικό Git. Ο κώδικας διατηρεί την άδεια MIT. Copyright © 2026 Georgios Kourtidis. Τα LICENSE και NOTICE.md περιέχουν αναφορές και λοιπά εργαλεία.'))
    if history==42:
        replace_by_prefix(T(lang,'Generative AI use declaration.','Δήλωση χρήσης παραγωγικής AI.'),T(lang,'Data provenance. The evidence files identify the test conditions and firmware versions. Source code and physical measurements remain distinct from the software-based verification procedures.','Προέλευση δεδομένων. Τα αρχεία τεκμηρίων προσδιορίζουν τις συνθήκες και τις εκδόσεις firmware. Οι φυσικές μετρήσεις και ο πηγαίος κώδικας διακρίνονται από τις διαδικασίες επαλήθευσης με λογισμικό.'),'small')
    if history==44:
        replace_by_prefix(T(lang,'Research responsibility.','Ερευνητική ευθύνη.'),T(lang,'Evidence scope. E21 and E21b were carried out on the physical v28 installation. The public JSON records the paired transactions and recovery outcomes. Missing acknowledgement observation was induced at the host after correct reception, not by corrupting the electrical D8 signal. Software verifiers and protocol tests remain distinct from physical tests.','Αντικείμενο τεκμηρίων. Οι E21 και E21b εκτελέστηκαν στη φυσική εγκατάσταση v28. Τα δημόσια JSON καταγράφουν τις αντιστοιχισμένες συναλλαγές και την έκβαση ανάκτησης. Η απόκρυψη επιβεβαίωσης έγινε στον υπολογιστή μετά από σωστή λήψη, όχι μέσω αλλοίωσης του ηλεκτρικού σήματος D8. Οι έλεγχοι λογισμικού και πρωτοκόλλου διακρίνονται από τις φυσικές δοκιμές.'))
    if main==8:
        replace_by_prefix(T(lang,'XXXIX. Timer1','XXXIX. Εντοπισμός'),T(lang,'8. Physical verification of v29: Timer1 and decoded frames','8. Φυσική επαλήθευση v29: Timer1 και αποκωδικοποίηση πλαισίων'),'heading')
        replace_by_prefix(T(lang,'Fig. 56.','Σχ. 56.'),T(lang,'Fig. M2. Actual capture of the erroneous 4.129 ms LOW pulse before correction. Digital logic level, not analogue voltage measurement.','Σχ. M2. Πραγματική καταγραφή του λανθασμένου παλμού LOW 4,129 ms πριν από τη διόρθωση. Ψηφιακή λογική στάθμη, όχι αναλογική μέτρηση τάσης.'),'small')
        replace_by_prefix(T(lang,'Table XLVII.','Πίνακας XLVII.'),T(lang,'Table M8. Comparison under local USB load and active RTC (around 45 s).','Πίνακας M8. Σύγκριση υπό τοπικό φορτίο USB και ενεργό RTC (περίπου 45 s).'),'small')
    if main==9:
        replace_by_prefix(T(lang,'XL. Long-duration','XL. Δοκιμή μεγάλης'),T(lang,'9. Long-duration physical operation of v29 (approximately 8 h)','9. Πραγματική λειτουργία μεγάλης διάρκειας της v29 (περίπου 8 h)'),'heading')
        replace_by_prefix(T(lang,'Table XLVIII.','Πίνακας XLVIII.'),T(lang,'Table M9. Measured results of the v29 long-duration test.','Πίνακας M9. Μετρημένα αποτελέσματα της δοκιμής μεγάλης διάρκειας v29.'),'small')
    # Redact only prior footer text on all reused pages; preserve bottom rule and all plots.
    page.add_redact_annot(fitz.Rect(42,804,R+2,819),fill=False)
    for r,_,_,_ in edits:page.add_redact_annot(r+(-.1,-.15,.1,.15),fill=False)
    page.apply_redactions(images=0,graphics=0,text=0)
    # new text placed into original footprints, with explicit height checks
    edits_canvas=canvas.Canvas(c,pagesize=(W,H),invariant=True)
    for r,s,sty,w in edits:
        if sty=='heading':
            fsize=13.0; maxw=R-r.x0
            while pdfmetrics.stringWidth(s,'Times-B',fsize)>maxw:fsize-=.2
            edits_canvas.setFillColor(colors.black);edits_canvas.setFont('Times-B',fsize);edits_canvas.drawString(r.x0,H-r.y0-fsize+1.6,s)
            continue
        pstyle=STYLES[sty].clone(sty+'overlay'); pstyle.fontSize=10.4 if sty=='body' else 9.0; pstyle.leading=13 if sty=='body' else 10.7
        p=Paragraph(escape(s),pstyle);_,h=p.wrap(w,H)
        while h>r.height+3.0:
            pstyle.fontSize-=.12;pstyle.leading-=.15
            if pstyle.fontSize<8:raise ValueError(('too small',page.number,s))
            p=Paragraph(escape(s),pstyle);_,h=p.wrap(w,H)
        p.drawOn(edits_canvas,r.x0,H-r.y0-h+1)
    edits_canvas.setFillColor(colors.black);edits_canvas.setFont('Times',8.2)
    if history:
        # Header is a navigation label; original figure and table identifiers remain intact.
        if history==1: scope='2.1.0 / v23-v24 / v28'
        elif history<=6:scope=T(lang,'prior architecture, before v29','προηγούμενη αρχιτεκτονική, πριν τη v29')
        elif history<=16:scope='2.1.0 / E1-E5' if history>=12 else T(lang,'2.1.0 and earlier tests','2.1.0 και παλαιότερες δοκιμές')
        elif history<=23:scope='2.1.0 / v23-v24'
        elif history<=28:scope=T(lang,'earlier trace and recovery tests','παλαιότερες δοκιμές καταγραφής και ανάκτησης')
        elif history<=31:scope='v'+str(25+history-29)
        elif history<=38:scope='v28'
        elif history<=42:scope=T(lang,'prior comparisons and v28','παλαιότερες συγκρίσεις και v28')
        else:scope='v28'
        edits_canvas.setFillColor(colors.HexColor('#444444'));edits_canvas.drawString(L,H-27,T(lang,'Historical evidence','Ιστορικό τεκμήριο')+f' | H{history:02d} | '+scope)
        edits_canvas.setFillColor(colors.black);edits_canvas.drawString(L,H-812,T(lang,'NLP-BUS | Historical evidence | Original numbering H','NLP-BUS | Ιστορικά τεκμήρια | Αρχική αρίθμηση H')+f'{history:02d}')
        edits_canvas.drawRightString(R,H-812,f'{footnum} | H{history:02d}')
    else:
        edits_canvas.drawString(L,H-812,T(lang,'NLP-BUS | Technical and scientific report | app-v29','NLP-BUS | Τεχνική και επιστημονική αναφορά | app-v29'))
        edits_canvas.drawRightString(R,H-812,str(footnum))
    edits_canvas.showPage();edits_canvas.save()
    # restore original links whose rectangles overlapped text; no change in URL.
    after=page.get_links(); old_keys=lambda v:(v['kind'],tuple(v['from']),v.get('uri'),v.get('page'))
    have={old_keys(v) for v in after}
    for link in existing:
        if old_keys(link) not in have:
            page.insert_link({k:v for k,v in link.items() if k not in ('xref','id')})
    return existing


def assemble(lang):
    tmp=WORKDIR/f'core_{lang}.pdf';c=canvas.Canvas(str(tmp),pagesize=(W,H),invariant=True);c.setAuthor('Georgios Kourtidis');c.setTitle('NLP-BUS 2.1.0 / app-v31')
    ends=[report_intro(c,lang),p2(c,lang),p3(c,lang),p4(c,lang),p5(c,lang),p6(c,lang),p7(c,lang),measured_chart_page(c,lang),appendix_divider(c,lang)];c.save()
    assert all(y<795 for y in ends)
    src=fitz.open(SOURCE[lang]);fresh=fitz.open(tmp);out=fitz.open()
    out.insert_pdf(fresh,from_page=0,to_page=6,links=True)
    out.insert_pdf(src,from_page=44,to_page=45,links=True)
    out.insert_pdf(fresh,from_page=7,to_page=8,links=True)
    out.insert_pdf(src,from_page=0,to_page=43,links=True)
    out.insert_pdf(src,from_page=46,to_page=46,links=True)
    assert len(out)==56
    source_map={7:44,8:45,55:46};source_map.update({11+i:i for i in range(44)})
    for idx,old in source_map.items():
        b=io.BytesIO();p=out[idx]
        overlay(b,p,lang,idx+1,history=old+1 if old<44 else None,main=idx+1 if idx in (7,8) else None)
        od=fitz.open(stream=b.getvalue(),filetype='pdf');p.show_pdf_page(p.rect,od,0,overlay=True);od.close()
    # Add observer and project-rights references.
    p=out[55]
    pairs=[
        (T(lang,'Flipper Devices: FAP application format','Flipper Devices: μορφή εφαρμογής FAP'),'https://developer.flipper.net/flipperzero/doxygen/apps_on_sd_card.html'),
        (T(lang,'STMicroelectronics: STM32WB RM0434','STMicroelectronics: STM32WB RM0434'),'https://www.st.com/resource/en/reference_manual/rm0434-stm32wb-series-advanced-armbased-32bit-mcus-stmicroelectronics.pdf'),
        (T(lang,'Project bibliography and sources','Βιβλιογραφία και πηγές του έργου'),ROUTE+'/blob/main/docs/BIBLIOGRAPHY_'+('EN' if lang=='en' else 'GR')+'.md'),
        (T(lang,'License and attribution notice','Άδειες και προέλευση'),ROUTE+'/blob/main/'+('NOTICE_EN.md' if lang=='en' else 'NOTICE.md')),
        ('MIT license / Copyright 2026 Georgios Kourtidis',ROUTE+'/blob/main/LICENSE'),
        (T(lang,'Original data and figures: CC BY 4.0','Πρωτότυπα δεδομένα και σχήματα: CC BY 4.0'),'https://creativecommons.org/licenses/by/4.0/'),
    ]
    b=io.BytesIO()
    credits=canvas.Canvas(b,pagesize=(W,H),invariant=True)
    credits.setFont('Times-B',9)
    credits.drawString(L,H-691,T(lang,'Additional sources and rights','Πρόσθετες πηγές και άδειες'))
    credits.setFont('Times',9)
    for k,(label,url) in enumerate(pairs):
        y=705+13*k
        assert pdfmetrics.stringWidth(label,'Times',9)<CW
        credits.drawString(L,H-y,label)
        p.insert_link({'kind':fitz.LINK_URI,'from':fitz.Rect(L,y-10,L+pdfmetrics.stringWidth(label,'Times',9),y+3),'uri':url})
    credits.showPage();credits.save()
    extra=fitz.open(stream=b.getvalue(),filetype='pdf');p.show_pdf_page(p.rect,extra,0,overlay=True);extra.close()
    toc=[[1,T(lang,'Current architecture and scope','Τρέχουσα αρχιτεκτονική και αντικείμενο'),1]]
    for n in range(2,8):toc.append([1,P[n][lang]['title'],n])
    toc.extend([[1,T(lang,'8. Physical validation of Timer1 and decoded frames','8. Φυσική επαλήθευση Timer1 και πλαισίων'),8],[1,T(lang,'9. Long-duration test','9. Δοκιμή μεγάλης διάρκειας'),9],[1,T(lang,'10. Measured continuity','10. Μετρημένη συνέχεια'),10],[1,T(lang,'Practical example and historical evidence index','Πρακτικό παράδειγμα και ιστορικό ευρετήριο'),11]])
    for old in [1,7,12,17,24,29,30,31,32,39,44]:toc.append([2,f'H{old:02d}',11+old])
    toc.append([1,T(lang,'References','Βιβλιογραφία'),56]);out.set_toc(toc)
    out.set_metadata({'title':T(lang,'NLP-BUS 2.1.0 / app-v31: Architecture and operation','NLP-BUS 2.1.0 / app-v31: Αρχιτεκτονική και λειτουργία'),'author':'Georgios Kourtidis','subject':T(lang,'Current technical report with separate historical evidence','Τρέχουσα τεχνική αναφορά με χωριστά ιστορικά τεκμήρια'),'keywords':'NLP-BUS, app-v31, app-v29 evidence, AVR, TinyML, SRAM, RTC, OTA','creationDate':'D:20270101000000Z','modDate':'D:20270101000000Z'})
    out.save(OUTPUT[lang],garbage=4,deflate=True,no_new_id=True);out.close();fresh.close()
    final=fitz.open(OUTPUT[lang])
    # Preserve all original raster image placements and actual decoded pixel content.
    for outi,srci in source_map.items():
        a,b=src[srci],final[outi]; ai=a.get_image_info(hashes=True);bi=b.get_image_info(hashes=True)
        assert len(ai)==len(bi),(lang,srci,len(ai),len(bi))
        assert [(list(i['bbox']),i['digest']) for i in ai]==[(list(i['bbox']),i['digest']) for i in bi],(lang,srci,'raster changed')
        # All original URL destinations in retained pages remain accessible.
        olduri=[l.get('uri') for l in a.get_links() if l.get('uri')]
        newuri=[l.get('uri') for l in b.get_links() if l.get('uri')]
        assert sorted(olduri)==sorted(newuri) if outi!=55 else (all(newuri.count(u)>=olduri.count(u) for u in set(olduri)) and len(newuri)==len(olduri)+6),(lang,srci,'links changed',olduri,newuri)
    QA[lang]={'source_sha256':sha(SOURCE[lang].read_bytes()),'output_sha256':sha(OUTPUT[lang].read_bytes()),'pages':len(final),'main_pages':10,'historical_pages':44,'appendix_index_pages':1,'bibliography_pages':1,'original_raster_images':sum(len(p.get_image_info()) for p in src),'preserved_rasters':sum(len(final[o].get_image_info()) for o in source_map),'original_external_links':sum(len(p.get_links()) for p in src),'new_external_links':sum(len(p.get_links()) for p in final),'new_page_content_bottom_y':ends,'source_to_output_map':{str(k+1):v+1 for k,v in source_map.items()}}
    print(lang,OUTPUT[lang].name,sha(OUTPUT[lang].read_bytes()),ends)
    final.close();src.close()


def verify_inputs():
    d={}
    for n,expected in MANIFEST['firmware_sha256'].items():
        actual=sha((REPO/n).read_bytes());assert actual==expected,('Firmware SHA mismatch',n)
    current=MANIFEST['current_firmware_release']
    assert current['revision']=='app-v31'
    for node,profile in current['application_profiles'].items():
        actual=sha((REPO/profile['path']).read_bytes())
        assert actual==profile['sha256'],('Current firmware SHA mismatch',node,profile['path'])
    QA['input']={'firmware_hashes_verified':len(MANIFEST['firmware_sha256']),'current_firmware_hashes_verified':len(current['application_profiles']),'historical_source_revision':args.source_rev}
    if args.verify_zip:
        with zipfile.ZipFile(args.verify_zip) as z:
            for n in z.namelist():
                if n.endswith('/'):continue
                committed=subprocess.check_output(['git','show',f'{args.source_rev}:{n}'],cwd=REPO)
                assert z.read(n)==committed,('archive/git mismatch',n)
                d[n]=sha(committed)
        QA['input']['zip_sha256']=sha(args.verify_zip.read_bytes())
        QA['input']['zip_members_matched_byte_for_byte']=len(d)

if __name__=='__main__':
    verify_inputs()
    for lang in ['en','gr']:assemble(lang)
    (BASE/'build_QA.json').write_text(json.dumps(QA,indent=2,ensure_ascii=False),encoding='utf-8')
    WORK.cleanup()
