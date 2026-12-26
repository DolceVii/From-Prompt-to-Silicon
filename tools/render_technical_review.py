from pathlib import Path
import fitz,io
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.enums import TA_JUSTIFY,TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph,Table,TableStyle
from reportlab.lib import colors
from reportlab.lib.utils import ImageReader
D=Path(__file__).resolve().parents[1]/'docs';P=D/'NLP_BUS_Experimental_Report_20261225.pdf';d=fitz.open(P);W,H=A4;M=45;G=13;FW=W-2*M;CW=(FW-G)/2
for n,f in [('Times','times.ttf'),('Times-Bold','timesbd.ttf')]:pdfmetrics.registerFont(TTFont(n,str(Path('C:/Windows/Fonts')/f)))
pdfmetrics.registerFontFamily('Times',normal='Times',bold='Times-Bold')
body=ParagraphStyle('Body',fontName='Times',fontSize=10.4,leading=12.8,alignment=TA_JUSTIFY)
head=ParagraphStyle('Head',fontName='Times-Bold',fontSize=11.8,leading=14,alignment=TA_LEFT)
cap=ParagraphStyle('Cap',fontName='Times',fontSize=8.6,leading=10.5,alignment=TA_LEFT)
assert 'Βιβλιογραφία' in d[-1].get_text();assert 'Ε19: ενεργή' not in '\n'.join(pg.get_text() for pg in d)
pos=len(d)-1;buf=io.BytesIO();c=canvas.Canvas(buf,pagesize=A4,pageCompression=1)
def para(t,x,y,w,style=body,gap=5):
 q=Paragraph(t,style);_,h=q.wrap(w,1000);q.drawOn(c,x,y-h);return y-h-gap
def cols(title,left,right):
 y=para(title,M,H-39,FW,head,7);y1=y2=y
 for t in left:y1=para(t,M,y1,CW)
 for t in right:y2=para(t,M+CW+G,y2,CW)
 return min(y1,y2)-4
def table(y,rows,widths):
 t=Table(rows,colWidths=widths);t.setStyle(TableStyle([('FONTNAME',(0,0),(-1,-1),'Times'),('FONTNAME',(0,0),(-1,0),'Times-Bold'),('FONTSIZE',(0,0),(-1,-1),8.8),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e8e8e8')),('ALIGN',(1,1),(-1,-1),'CENTER'),('LINEBELOW',(0,0),(-1,0),.5,colors.grey),('LINEBELOW',(0,-1),(-1,-1),.5,colors.grey)]));_,th=t.wrap(FW,1000);t.drawOn(c,M,y-th);return y-th-7
def picture(y,f,label,maxh):
 im=ImageReader(str(D/f));iw,ih=im.getSize();h=min(FW*ih/iw,maxh);w=h*iw/ih;assert y-h>60;c.drawImage(im,M+(FW-w)/2,y-h,w,h);return para(label,M,y-h-4,FW,cap)
def footer(n):
 c.setStrokeColor(colors.HexColor('#888888'));c.setLineWidth(.3);c.line(M,42,W-M,42);c.setFont('Times',8);c.drawString(M,29,'NLP-BUS  |  Τεχνική αναφορά  |  26.12.2026');c.drawRightString(W-M,29,str(n));c.showPage()
left=[
'<b>1. Αναπαραγωγιμότητα του 150λεπτου.</b> Η δημόσια σειρά 151 δειγμάτων περιλαμβάνει πλέον alias session/process, μετρητές USB/D8, σχετικούς monotonic χρόνους, uptime uint32, ανά κόμβο peer counters, GPIO και LCD. Ο verify_final_v28_data.py ανακατασκευάζει μετρητές και συνέχεια uptime ανεξάρτητα από σύνοψη. Το ιδιωτικό αρχείο SHA-256 επαληθεύτηκε. Δεν αποτελεί ανάγνωση της αιτίας reset από MCUSR.',
'<b>2. Ε19, ενεργή SRAM.</b> 16 αντιστοιχισμένα ζεύγη των 32 B, 32/32 ακριβείς μεταφορές, host median 83,017 ms και peer 221,765 ms. Σε 24 ανταγωνιστικές CAS στον ίδιο ιδιοκτήτη, 9 host και 15 peer νικητές, πάντα version +1 και ακριβή bytes νικητή. Καθυστερήσεις προσφοράς 0, 30, 100, 300 ms. Δεν ισχυριζόμαστε επιτάχυνση ή ενιαία φυσική μνήμη.'
]
right=[
'<b>3. Διπλές εργασίες.</b> Η πρώτη σειρά είχε 8 ολοκληρωμένα ζεύγη, με μία παρατηρημένη εκκρεμή εργασία μετά τη δεύτερη αποδοχή. Στην 9η δοκιμή δεν αντιστοιχίστηκε job απάντηση: διακοπή και επαναφορά 4/4 blocks. Η ακριβής αιτία δεν απομονώθηκε.',
'<b>4. Επανάληψη.</b> Η νέα δοκιμή χρησιμοποίησε start_copy και wait_copy με επαλήθευση ticket/operation ID και quiet/polling 100 ms. 16/16 ζεύγη, 32/32 εργασίες, ακριβείς SHA-256 και version +1. Η πρώτη εργασία ήδη ολοκληρωμένη στο πρώτο δείγμα 16/16. Δεν αποδεικνύεται επικάλυψη και των 16. Επαναφορά 4/4 αρχικών bytes χωρίς rewind των εκδόσεων.',
'<b>5. Όριο επανάληψης.</b> Native C έλεγχος του shared_mem.h: μετά reset φρέσκια epoch απορρίπτει stale CAS, αλλά επανάληψη παλαιού OPEN με ίδιο nonce επιτρέπει stale CAS. Πρόκειται για περιορισμό έμπιστου διαύλου. Όχι φυσικό reset, ούτε αλλαγή Stage 0/1.'
]
y=cols('Ε19: ενεργή SRAM, ανταγωνισμός και αναπαραγωγιμότητα v28',left,right)
y=table(y,[['Διαδικασία','Αποτέλεσμα'],['Matched host/peer (16 ζεύγη)','32/32 μεταφορές'],['Συγκρούσεις CAS','24/24 ένας νικητής'],['Αρχική διπλή σειρά','8 ζεύγη, διακοπή στην 9η'],['Επανάληψη (ήρεμη παρατήρηση)','16/16 ζεύγη, 32/32 εργασίες'],['Επαναφορά τοπικών blocks','4/4 ανά σειρά']],[286,FW-286])
y=picture(y,'NLP_BUS_Review_Experiments_20261226.png','Σχ. 53. Μετρημένες καθυστερήσεις, νικητές CAS και πρώτη αστοχία στα τρία ζεύγη πραγματικά διαφορετικής απόφασης Ε20.',min(170,y-80));assert y>47
footer(pos+1)
left=[
'<b>6. E20: σχεδιασμός.</b> 12 ζεύγη στα 48 kbit/s με slot 40 ms, 8 στα 52 kbit/s με slot 150 ms. Κοινά 8 warmup, 24 αιτήματα των 48 B ανά σκέλος, ισορροπία σειράς. Το frozen ML και ο κανόνας αποφασίζουν πριν από κάθε ζεύγος, frozen Beta πρόβλεψη χωριστά. 20 ζεύγη, 40 σκέλη, 960 αιτήματα, μηδέν τελικές απώλειες.',
'<b>7. Διαφορετική απόφαση.</b> 3 ζεύγη στα 52 kbit/s: ML 22 ms hold, κανόνας 0 ms. 15/72 έναντι 4/72 πρώτες αστοχίες, διαφορά +3,+4,+4, exact p=0,25. Slot median 351,142/40,691 ms, όχι RTT 40,135/40,072 ms. Useful goodput 303,449/309,963 B/s.'
]
right=[
'<b>8. Όριο ML.</b> Στα 48 kbit/s όλα τα ζεύγη είχαν ίδια απόφαση. Στα 52 kbit/s 5 ίδια και 3 διαφορετικά. Brier όλων των ολοκληρωμένων arms: 0,055254 frozen ML, 0,053130 κανόνας, 0,056135 frozen Beta. Τρία ζεύγη διαφωνίας και μία εγκατάσταση: όχι τεκμηριωμένη γενική υπεροχή κανόνα, ούτε υπεροχή TinyML. Το μοντέλο και τα έξι HEX έμειναν ίδια.',
'<b>9. Παλμοί.</b> Μετά την επιστροφή στα 48 kbit/s καταγράφηκαν LOAD, RULE και ML, 74/82/60 πραγματικές ακμές. Ανακατασκευή 3/3 ακριβών broadcast πλαισίων από ticks και CRC-16/CCITT. Είναι χωριστές ψηφιακές λήψεις μετά το E20, όχι οι παλμοί των χαμένων απαντήσεων. Timer1 62,5 ns ονομαστική ανάλυση, όχι ακρίβεια ή αναλογική μέτρηση.'
]
y=cols('Ε20: διαφοροποίηση πολιτικής TinyML και κανόνα',left,right)
y=table(y,[['Συνθήκη','TinyML (πρώτες/αιτήματα)','Κανόνας (πρώτες/αιτήματα)'],['48 kbit/s','0/288','1/288'],['52 kbit/s','32/192','23/192'],['3 ζεύγη διαφωνίας','15/72','4/72'],['Σύνολο (τελικές 0/960)','32/480','24/480']],[177,164,FW-341])
y=picture(y,'NLP_BUS_Review_Waveforms_20261226.png','Σχ. 54. Πραγματικές ακμές D8 μετά την E20. Ανεξάρτητα αποκωδικοποιημένα broadcast πλαίσια, CRC OK.',min(245,y-80));assert y>47
footer(pos+2);c.save();p=fitz.open(stream=buf.getvalue(),filetype='pdf');d.insert_pdf(p,start_at=pos)
last=d[-1]
for block in last.get_text('dict')['blocks']:
 if block['type']!=0:continue
 for line in block['lines']:
  for span in line['spans']:
   if span['bbox'][0]>500 and span['bbox'][1]>790 and span['text'].strip().isdigit():last.add_redact_annot(fitz.Rect(span['bbox'])+(-1,-1,1,1),fill=(1,1,1))
last.apply_redactions(images=0,graphics=0,text=0)
last.insert_text((542,813),str(len(d)),fontname='Times-Roman',fontsize=8)
tmp=P.with_suffix('.tmp.pdf');d.save(tmp,garbage=4,deflate=True);d.close();tmp.replace(P)
d=fitz.open(P);assert 'Βιβλιογραφία' in d[-1].get_text() and 'Ε19: ενεργή' in d[-3].get_text() and 'Ε20: διαφοροποίηση' in d[-2].get_text();print('Technical report',len(d),'pages')

