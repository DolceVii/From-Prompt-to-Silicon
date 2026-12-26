
from pathlib import Path
import json,io,fitz,argparse
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.enums import TA_JUSTIFY,TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph,Table,TableStyle
from reportlab.lib import colors
from reportlab.lib.utils import ImageReader
ROOT=Path(__file__).resolve().parents[1];D=ROOT/'docs'
d=json.loads((D/'NLP_BUS_E09_Validation_20261226.json').read_text(encoding='utf-8'))
W,H=A4;M=45;G=13;CW=(W-M*2-G)/2
for n,f in [('Times','times.ttf'),('Times-Bold','timesbd.ttf')]:pdfmetrics.registerFont(TTFont(n,str(Path('C:/Windows/Fonts')/f)))
pdfmetrics.registerFontFamily('Times',normal='Times',bold='Times-Bold')
body=ParagraphStyle('Body',fontName='Times',fontSize=10.4,leading=12.8,alignment=TA_JUSTIFY)
hd=ParagraphStyle('Heading',parent=body,fontName='Times-Bold',fontSize=11.8,leading=14,alignment=TA_LEFT)
cap=ParagraphStyle('Caption',parent=body,fontSize=8.6,leading=10.5,alignment=TA_LEFT)
p=argparse.ArgumentParser();p.add_argument('--report',type=Path,default=D/'NLP_BUS_Experimental_Report_20261225.pdf');args=p.parse_args()
src=fitz.open(args.report);assert 'Βιβλιογραφία' in src[-1].get_text()
assert 'v27. Ασφάλεια' not in src[-2].get_text()
pos=len(src)-1
buf=io.BytesIO();c=canvas.Canvas(buf,pagesize=A4,pageCompression=1)
def para(t,x,y,w,style=body,gap=5):
 q=Paragraph(t,style);_,h=q.wrap(w,1000);q.drawOn(c,x,y-h);return y-h-gap
b=d['matched_stress']['v26']['summary'];a=d['matched_stress']['v27']['summary'];s=d['short_stability'];cb=d['compiler_stack_audit']['26'];ca=d['compiler_stack_audit']['27']
y=para('Παράρτημα: v27. Ασφάλεια στοίβας και αποκλειστική καταγραφή',M,H-40,W-2*M,hd,7)
left=[
 '<b>1. Διόρθωση.</b> Το main.c κατασκευάζει 14 payload μέσα στο τελικό frame (b+14), όχι σε δεύτερο buffer. Η app_frame παραλείπει το memcpy όταν οι διευθύνσεις ταυτίζονται. Η service_tick δεν γίνεται inline, ώστε το πλαίσιο RTC/LCD να μη δεσμεύεται ταυτόχρονα με την handle. Με avr-gcc 7.3.0 LTO, τα ακριβή HEX αναπαράχθηκαν byte προς byte: compiler frame main 57→2 B, handle 137→108 B.',
 '<b>2. Ιδιοκτησία trace.</b> Ο ISR στο όριο 104 ακμών δηλώνει FULL πριν το main αποδεσμεύσει mode TRACE. Η phy_trace_busy και η ατομική phy_trace_packet_reset αποτρέπουν την πρόωρη επαναχρησιμοποίηση. Native C test του συγκεκριμένου διαστήματος με έλεγχο ότι count/παλμοί διατηρούνται. Buffer 208 B, 104 χρονικά διαστήματα ή 162 B αποκωδικοποιημένο πλαίσιο, όχι ταυτόχρονα.',
 '<b>3. Στατική ανάλυση.</b> Από .su και disassembly, συντηρητικό άθροισμα κλήσεων + ενός ISR: 235→156 B, με έλεγχο 7 στόχων του μοναδικού υπολογισμένου άλματος στο HEX. Στατική SRAM 1.631 B. Υπόλοιπο 182→261 B. Ισχύει για συγκεκριμένο κώδικα και μη εμφωλευμένα ISR, όχι για αλλοίωση μνήμης.'
]
right=[
 f'<b>4. Πραγματικές δοκιμές.</b> Ίδια διάταξη, RTC, peer, LED/LCD, 48 kbit/s / 500 kbaud. Τέσσερα blocks 18 αιτημάτων (16, 48, 146 B), εναλλαγή packet/raw, τρεις πλήρεις προσφορές 162 B μέχρι όριο ακμών. v26: {b["echo_ok"]}/72 echo, {b["decoded_exact"]}/4 πλήρη πακέτα, {b["raw_exact"]}/4 raw, {b["edge_cap"]}/3 όριο 104 ακμών. v27: {a["echo_ok"]}/72 echo, {a["decoded_exact"]}/4 πακέτα, {a["raw_exact"]}/4 raw, {a["edge_cap"]}/3 όριο. Watermark Node3 {b["min_stack"]}→{a["min_stack"]} B. Στα CAP: 3/3 v26 και 2/3 v27 γνωστό prefix, 1 μη ταυτοποιημένη λήψη.',
 f'<b>5. Εγκατάσταση και επαλήθευση.</b> 621/621 σελίδες OTA v27, Stage 0/1 αμετάβλητα, 4 SRAM blocks αποκατεστημένα. {s["duration_s"]} s: {s["host_received"]} host, {s["peer_completed"]} peer, {s["host_recovered"]} ανακτήσεις, {s["host_final_losses_delta"]} τελικές απώλειες, {s["resets_detected"]} ανιχνευμένες επανεκκινήσεις, min watermark {s["min_stack_gap"]} B. 65 Python, 8 native C suites, 6 HEX.',
 '<b>6. Όριο reset (E05).</b> Το MCUSR καθαρίζεται από Stage 0 και εφαρμογή. Στις 3 προγραμματισμένες αναβαθμίσεις OTA παρατηρήθηκε ασυνέχεια uptime· δεν διαβάστηκε αιτία από MCUSR. Δεν ενεργοποιήθηκε WDT επιτήρησης χωρίς επαληθευμένο μέγιστο χρόνο και ασφαλή πολιτική επαναφοράς.'
]
y1=y2=y
for t in left:y1=para(t,M,y1,CW)
for t in right:y2=para(t,M+CW+G,y2,CW)
y=min(y1,y2)-4
for n,caption in [('NLP_BUS_v27_Stack_20261226.png','Σχ. 45. Μετρημένο watermark και συντηρητικό υπόλοιπο compiler (διακριτές ποσότητες).'),('NLP_BUS_v27_Waveforms_20261226.png','Σχ. 46. Πραγματικοί ψηφιακοί παλμοί D8. Οι έγκυρες λήψεις επιβεβαιώθηκαν με CRC. CAP: όριο 104 ακμών, όχι πλήρες πλαίσιο.')]:
 im=ImageReader(str(D/n));iw,ih=im.getSize();width=W-2*M;height=width*ih/iw
 # Limit waveform to remaining space, preserving source and aspect ratio.
 if n.endswith('Waveforms_20261226.png') and y-height<82:
  height=y-82;width=height*iw/ih
 assert y-height>62 and height>0
 c.drawImage(im,M+(W-2*M-width)/2,y-height,width=width,height=height);y-=height+4
 y=para(caption,M,y,W-2*M,cap,6)
assert y>48,y
c.setStrokeColor(colors.HexColor('#888888'));c.setLineWidth(.3);c.line(M,42,W-M,42);c.setFont('Times',8);c.drawString(M,29,'NLP-BUS  |  Πειραματική αναφορά  |  26.12.2026');c.drawRightString(W-M,29,str(pos+1));c.showPage();c.save()
page=fitz.open(stream=buf.getvalue(),filetype='pdf');src.insert_pdf(page,start_at=pos)
last=src[-1]
for block in last.get_text('dict')['blocks']:
 if block['type']!=0:continue
 for line in block['lines']:
  for span in line['spans']:
   if span['bbox'][0]>500 and span['bbox'][1]>790 and span['text'].strip().isdigit():last.add_redact_annot(fitz.Rect(span['bbox'])+(-1,-1,1,1),fill=(1,1,1))
last.apply_redactions(images=0,graphics=0,text=0)
last.insert_text((542,813),str(len(src)),fontname='Times-Roman',fontsize=8)
out=args.report.with_suffix('.tmp.pdf');src.save(out,garbage=4,deflate=True);src.close();out.replace(args.report)
v=fitz.open(args.report);assert 'Ασφάλεια στοίβας' in v[-2].get_text() and 'Βιβλιογραφία' in v[-1].get_text()
print('Pages',len(v))
