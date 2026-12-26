
from pathlib import Path
import json,io,html,argparse,fitz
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
d=json.loads((D/'NLP_BUS_E07_E08_Validation_20261226.json').read_text(encoding='utf-8'))
W,H=A4;M=45;G=13;CW=(W-M*2-G)/2
for n,f in [('Times','times.ttf'),('Times-Bold','timesbd.ttf')]:pdfmetrics.registerFont(TTFont(n,str(Path('C:/Windows/Fonts')/f)))
pdfmetrics.registerFontFamily('Times',normal='Times',bold='Times-Bold')
body=ParagraphStyle('Body',fontName='Times',fontSize=10.4,leading=12.8,alignment=TA_JUSTIFY)
hd=ParagraphStyle('Heading',parent=body,fontName='Times-Bold',fontSize=11.8,leading=14,alignment=TA_LEFT)
cap=ParagraphStyle('Caption',parent=body,fontSize=8.6,leading=10.5,alignment=TA_LEFT)
p=argparse.ArgumentParser();p.add_argument('--report',type=Path,default=D/'NLP_BUS_Experimental_Report_20261225.pdf');args=p.parse_args()
src=fitz.open(args.report);assert 'Βιβλιογραφία' in src[-1].get_text()
assert 'ΕΠΑΝΕΝΤΑΞΗ' not in src[-2].get_text()
pos=len(src)-1
buf=io.BytesIO();c=canvas.Canvas(buf,pagesize=A4,pageCompression=1)
def para(t,x,y,w,style=body,gap=5):
 q=Paragraph(t,style);_,h=q.wrap(w,1000);q.drawOn(c,x,y-h);return y-h-gap
m=d['membership']['summary'];b=d['queue_lease']['burst'];diag=d['queue_lease']['diagnostic_delta']
y=para('Παράρτημα: v26. Επανένταξη κόμβου, ουρά και ανάκτηση ρυθμού',M,H-40,W-2*M,hd,7)
left=[
 f'<b>1. Επανένταξη (E07).</b> Με το v25 στο πραγματικό δίκτυο, εσκεμμένα αποκρύφθηκαν {d["membership"]["discarded_attempts"]} απόπειρες, εκ των οποίων {m["observed_responses_discarded"]} πραγματικές απαντήσεις Node3, και μία πραγματική παρατήρηση ανακάλυψης. Καταγράφηκαν {m["intentional_terminal_losses"]} τελικές εσκεμμένες απώλειες και {m["degraded_samples"]} δείγματα degraded. Οι υγιείς κόμβοι είχαν {m["healthy_node_terminal_losses"]} τελικές απώλειες. Επανένταξη του Node3 στα 48 kbit/s με διατήρηση των μετρητών. Δεν έγινε φυσική αποσύνδεση.',
 '<b>2. Κώδικας host.</b> Το node_health.py κρατά μητρώο αναμενόμενων UID, απουσιών, μετρητών και RTT ανά κόμβο. Το adaptive_link.py επιτρέπει λειτουργία υποσυνόλου, επανελέγχει απομονωμένες αστοχίες πριν μειώσει τον ρυθμό, και κάνει περιοδική ανακάλυψη. Το nlpctl.py απορρίπτει ρητά αίτημα σε γνωστό απόντα κόμβο αντί να αποκρύπτει την απουσία.',
 '<b>3. Εγκατάσταση εφαρμογής.</b> 621/621 σελίδες OTA v26. Stage 0/1 αμετάβλητα. Τέσσερα SRAM blocks αποκαταστάθηκαν byte προς byte με νέα epochs. Χρόνοι Node1/2/3: '+ ' / '.join(str(x['seconds']) for x in d['ota'])+' s.'
]
right=[
 '<b>4. Ουρά (E08).</b> Το tx_queue_deadline.h και main.c κρατούν τον αρχικό χρόνο εισόδου και απορρίπτουν μη εκκινημένα/επαναληπτικά πλαίσια μετά από 600 ms. Το phy_app.c προστατεύει το buffer ενεργής αποστολής και επαναφέρει τον δέκτη κατά την αλλαγή ρυθμού χωρίς οδήγηση HIGH.',
 f'<b>5. Ελεγχόμενος κορεσμός.</b> Προσφέρθηκαν {b["offered"]} αιτήματα των 48 B σε {b["duration_s"]} s χωρίς renew, στα 48 kbit/s / 500 kbaud. {b["matched_before_baseline"]} ακριβή echo πριν την επιστροφή, {b["unmatched_at_observation_end"]} χωρίς παρατηρημένο echo μέχρι τη λήξη. Εσκεμμένος κορεσμός, όχι συνήθης απώλεια. Στον Node1 καταγράφηκαν 1.635 απορρίψεις ουράς. Με φυσική λήξη της άδειας έγινε ανάκτηση 12 kbit/s / 250 kbaud και επαναξιολόγηση στα 48 kbit/s / 500 kbaud και στους τρεις.',
 '<b>6. Έλεγχοι.</b> 65 Python tests, 8 native C suites, 6 HEX. Η ανάκτηση γραμμής LOW ελέγχθηκε με εικονικούς καταχωρητές, όχι πραγματικό ηλεκτρικό σφάλμα. Watermark μετά την επαναφορά: '+ ' / '.join(map(str,d['stack_after']))+' B. Το προηγούμενο 150λεπτο πείραμα δεν είναι δοκιμή v26.'
]
if 'short_stability' in d:
 s=d['short_stability'];right.append(f'<b>Σύντομη δοκιμή:</b> {s.get("duration_s")} s, {s.get("valid")}/{s.get("samples")} έγκυρα δείγματα, {s.get("host_final_losses_delta")} τελικές απώλειες, watermark {s.get("min_stack_gap")} B. 258 αιτήματα host, 5 ανακτήσεις πρώτης απόπειρας, 191 peer jobs και 0 ανιχνευμένες επανεκκινήσεις.')
y1=y2=y
for t in left:y1=para(t,M,y1,CW)
for t in right:y2=para(t,M+CW+G,y2,CW)
y=min(y1,y2)-4
tab=[['Κόμβος','Λήξεις ουράς','Μη εκκινημένα','Απόρριψη ρυθμού','Λήξη άδειας','Stack (B)']]
for n in (1,2,3):
 z=diag[str(n)];tab.append([str(n),z['queue_expired'],z['blocked_start'],z['rate_transition_drops'],z['lease_reverts'],d['stack_after'][n-1]])
t=Table(tab,colWidths=[55,80,85,102,90,W-2*M-412]);t.setStyle(TableStyle([('FONTNAME',(0,0),(-1,-1),'Times'),('FONTSIZE',(0,0),(-1,-1),8.6),('FONTNAME',(0,0),(-1,0),'Times-Bold'),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e8e8e8')),('ALIGN',(1,1),(-1,-1),'CENTER'),('LINEBELOW',(0,0),(-1,0),.5,colors.grey),('LINEBELOW',(0,-1),(-1,-1),.5,colors.grey)]))
_,h=t.wrap(W-2*M,1000);t.drawOn(c,M,y-h);y-=h+8
if d['raw_edge_regression']:
 img=ImageReader(str(D/'NLP_BUS_v26_Waveforms_20261226.png'));iw,ih=img.getSize();width=min(W-2*M,(y-85)*iw/ih);height=width*ih/iw
 assert y-height>80
 c.drawImage(img,M+(W-2*M-width)/2,y-height,width=width,height=height);y-=height+5
 y=para('Σχ. 44. Πραγματικοί ψηφιακοί παλμοί D8 μετά την ανάκτηση. Οι καταγραφές δείχνουν έγκυρα πλαίσια μετά την επανένταξη, όχι τον παλμό της αστοχίας.',M,y,W-2*M,cap)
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
v=fitz.open(args.report);assert 'Επανένταξη κόμβου' in v[-2].get_text() and 'Βιβλιογραφία' in v[-1].get_text()
print('Pages',len(v))
