from pathlib import Path
import json,io,argparse,html
import fitz
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.enums import TA_JUSTIFY,TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph,Preformatted
from reportlab.lib import colors
from reportlab.lib.utils import ImageReader
ROOT=Path(__file__).resolve().parents[1];D=ROOT/'docs'
p=argparse.ArgumentParser(description='Insert verified v25 technical addendum immediately before original bibliography.');p.add_argument('--report',type=Path,default=D/'NLP_BUS_Experimental_Report_20261225.pdf');args=p.parse_args()
data=json.loads((D/'NLP_BUS_Correction_Validation_20261226.json').read_text(encoding='utf-8'))
assert len(data['ota'])==3 and all(r['verified'] and r['pages_verified']==207 for r in data['ota'])
W,H=A4;M=45;G=13;CW=(W-M*2-G)/2
for n,f in [('Times','times.ttf'),('Times-Bold','timesbd.ttf')]:pdfmetrics.registerFont(TTFont(n,str(Path('C:/Windows/Fonts')/f)))
pdfmetrics.registerFontFamily('Times',normal='Times',bold='Times-Bold')
body=ParagraphStyle('Body',fontName='Times',fontSize=10.4,leading=12.8,alignment=TA_JUSTIFY,spaceAfter=5)
hd=ParagraphStyle('Heading',parent=body,fontName='Times-Bold',fontSize=11.8,leading=14,alignment=TA_LEFT)
cap=ParagraphStyle('Caption',parent=body,fontSize=8.6,leading=10.5,alignment=TA_LEFT)
src=fitz.open(args.report)
assert 'Βιβλιογραφία' in src[-1].get_text()
if len(src)>2 and 'Παράρτημα Ν. Αναθεώρηση v25' in src[-2].get_text():src.delete_page(len(src)-2)
insert_at=len(src)-1
buf=io.BytesIO();c=canvas.Canvas(buf,pagesize=A4,pageCompression=1)
def para(t,x,y,w,style=body,gap=5):
    q=Paragraph(t,style);_,h=q.wrap(w,1000);q.drawOn(c,x,y-h);return y-h-gap
def fmt(v):return str(v).replace('.',',')
top=H-40
top=para('Παράρτημα Ν. Αναθεώρηση v25: διορθώσεις και επαλήθευση',M,top,W-2*M,hd,7)
x1=M;x2=M+CW+G;y1=y2=top
left=[
('<b>Α. Firmware και RTC.</b> Η εφαρμογή v25 εγκαταστάθηκε στους τρεις υπάρχοντες ATmega μέσω USB/NLP-BUS. Οι 621/621 σελίδες επιβεβαιώθηκαν. Χρόνοι Node1/2/3: '+ ' / '.join(fmt(r['seconds']) for r in data['ota'])+' s. Stage 0/1 αμετάβλητα. Διορθώθηκε η μοναδική αρχική απόπειρα RTC με έως τέσσερις αναγνώσεις και διαστήματα 1, 5, 20 s, χωρίς αυτόματη εγγραφή ημερολογίου. Το νέο C test αναπαράγει την προσωρινή χαμηλή SCL, αποκατάσταση και εξάντληση του ορίου. Μετά OTA q1/q2/q2 και 500 kbaud/48 kbit/s.'),
('<b>Β. Συνεργασία CPU και χρονισμός.</b> Οι δύο αναγνώσεις TCNT1 έγιναν ατομικές μέσω ATOMIC_BLOCK. Δεν απενεργοποιούνται interrupts σε όλη την inference. Σε 9/9 αντιστοιχισμένες τοπικές και peer μετρήσεις ο ίδιος worker/ρυθμός έδωσε ακριβώς ίδια πρόβλεψη. Διάμεσος '+str(data['cpu_matched_inference']['summary']['local_elapsed_cycles'])+' κύκλοι τοπικής και '+str(data['cpu_matched_inference']['summary']['peer_worker_elapsed_cycles'])+' κύκλοι απομακρυσμένης inference, διάμεσος peer RTT '+str(data['cpu_matched_inference']['summary']['peer_request_roundtrip_ms'])+' ms. Ο χρόνος μεταφοράς υπερβαίνει τον καθαρό υπολογισμό· δεν τεκμηριώνεται speedup.'),
('<b>Γ. Λογική κοινή SRAM.</b> Η επέκταση SM_JOB_CTL χρησιμοποιεί 32-bit operation_id μαζί με το ticket. 4/4 απευθείας αντιγραφές σε δύο κατευθύνσεις με ακριβή bytes και version+1· 4/4 παρωχημένες CAS απορρίφθηκαν. Τα τέσσερα αρχικά blocks αποθηκεύτηκαν και αποκαταστάθηκαν, με νέες epochs μετά την OTA. Σε χαμένο ACK χωρίς ταυτότητα writer το host δηλώνει αβεβαιότητα, όχι ψευδή επιτυχία.')
]
right=[
('<b>Δ. Πληρότητα καταγραφής.</b> 8/8 πλήρη αποκωδικοποιημένα πλαίσια (2 ανά μήκος 16, 64, 144, 162 B), ακριβής αντιστοιχία και CRC. 3/3 νέες φυσικές λήψεις ακμών για NLP BUS, HELLO, AI NODE (94, 84, 92 ακμές). Ο κοινός επικεφαλής είναι ίδιος σκόπιμα για έλεγχο παλινδρόμησης· τα διακριτά payload παράγουν διαφορετική ακολουθία. Μετά επανήλθαν οι τρεις κόμβοι.'),
('<b>Ε. Έλεγχος δεδομένων.</b> 15/15 SHA-256 των αρχειοθετημένων πηγών επαληθεύτηκαν. Δημοσιεύτηκαν 10.900 ανωνυμοποιημένα πραγματικά αιτήματα E1, E2R, E3, E4 με block/σειρά, αποτέλεσμα, επαναλήψεις, payload, RTT. Επανυπολογίζονται counts, διάμεσος, P95, goodput και ζευγαρωμένα E1/E4 αποτελέσματα. Τα δεδομένα E3 διατηρούν και το μερικό block. 59/59 Python tests, έξι native C suites, έξι δημόσια HEX αναπαραγώγιμα.'),
('<b>ΣΤ. Έλεγχος σταθερότητας.</b> Αθροιστικά counters συνεδρίας και μετρημένο watermark αντί απλού snapshot. Ο έλεγχος αποτυγχάνει σε οριστική απώλεια, ελλιπή counters ή ανακολουθία uptime. Watermark αμέσως μετά OTA '+ ' / '.join(map(str,data['postcheck']['stack_watermark']))+' B, μετά capture '+ ' / '.join(map(str,data['postcheck']['post_trace_watermark']))+' B. Τα νέα στοιχεία αφορούν τη v25· τα προηγούμενα 150λεπτα αποτελέσματα παραμένουν ιστορικά αποτελέσματα v23/v24.')
]
if data.get('short_stability'):
 s=data['short_stability'];right.append('<b>Σύντομη δοκιμή v25.</b> '+fmt(s['duration_s'])+' s, '+str(s['valid'])+'/'+str(s['samples'])+' δείγματα, '+str(s['host_final_losses_delta'])+' οριστικές απώλειες, '+str(s['resets_detected'])+' εντοπισμένες ανακολουθίες uptime/reset, watermark '+str(s['min_stack_gap'])+' B. Αποτέλεσμα κριτηρίων: '+('PASS' if s['screened_pass'] else 'FAIL')+'.')
for t in left:y1=para(t,x1,y1,CW)
for t in right:y2=para(t,x2,y2,CW)
y=min(y1,y2)-8
# Same original v25 plot as the scientific synthesis, not drawn from guessed bytes.
img=ImageReader(str(D/'NLP_BUS_v25_Waveforms_20261226.png'));iw,ih=img.getSize();width=W-2*M;height=width*ih/iw
assert y-height-30>48,(y,height)
c.drawImage(img,M,y-height,width=width,height=height,mask='auto');y-=height+5
y=para('Σχ. 43. Πραγματικές καταγεγραμμένες ψηφιακές ακμές D8 της v25 στα 48 kbit/s. Χρόνος από Timer1, όχι απόλυτη UTC ή αναλογική κυματομορφή. Ίδια εικόνα στην επιστημονική σύνθεση.',M,y,width,cap)
c.setStrokeColor(colors.HexColor('#888888'));c.setLineWidth(.3);c.line(M,42,W-M,42);c.setFont('Times',8);c.drawString(M,29,'NLP-BUS  |  Τεχνική αναφορά  |  26.12.2026');c.drawRightString(W-M,29,str(insert_at+1));c.showPage();c.save()
page=fitz.open(stream=buf.getvalue(),filetype='pdf');src.insert_pdf(page,start_at=insert_at)
last=src[-1]
# Preserve original bibliography text and layout, replace only previous page numeral.
for block in last.get_text('dict')['blocks']:
 if block['type']!=0:continue
 for line in block['lines']:
  for span in line['spans']:
   if span['bbox'][0]>500 and span['bbox'][1]>790 and span['text'].strip().isdigit():
    rect=fitz.Rect(span['bbox']);last.add_redact_annot(rect+(-1,-1,1,1),fill=(1,1,1))
last.apply_redactions(images=0,graphics=0,text=0)
last.insert_text((542,813),str(len(src)),fontname='Times-Roman',fontsize=8)
out=args.report.with_suffix('.tmp.pdf');src.save(out,garbage=4,deflate=True);src.close();out.replace(args.report)
v=fitz.open(args.report);assert 'Παράρτημα Ν. Αναθεώρηση v25' in v[-2].get_text() and 'Βιβλιογραφία' in v[-1].get_text()
print('Pages',len(v),'appendix and bibliography verified')
