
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
d=json.loads((D/'NLP_BUS_E14_Validation_20261226.json').read_text(encoding='utf-8'));a=d['primary_summary'];sp=d['stress_summary'];s=d['short_stability'];f=d['first_incomplete_summary'];pred=a['prediction_scores']['heldout']
W,H=A4;M=45;G=13;CW=(W-M*2-G)/2
for n,ff in [('Times','times.ttf'),('Times-Bold','timesbd.ttf')]:pdfmetrics.registerFont(TTFont(n,str(Path('C:/Windows/Fonts')/ff)))
pdfmetrics.registerFontFamily('Times',normal='Times',bold='Times-Bold')
body=ParagraphStyle('Body',fontName='Times',fontSize=10.4,leading=12.8,alignment=TA_JUSTIFY)
hd=ParagraphStyle('Heading',parent=body,fontName='Times-Bold',fontSize=11.8,leading=14,alignment=TA_LEFT)
cap=ParagraphStyle('Caption',parent=body,fontSize=8.6,leading=10.5,alignment=TA_LEFT)
p=argparse.ArgumentParser();p.add_argument('--report',type=Path,default=D/'NLP_BUS_Experimental_Report_20261225.pdf');args=p.parse_args()
src=fitz.open(args.report);assert 'Βιβλιογραφία' in src[-1].get_text();assert 'Ε14: TinyML' not in src[-2].get_text()
pos=len(src)-1
buf=io.BytesIO();c=canvas.Canvas(buf,pagesize=A4,pageCompression=1)
def para(t,x,y,w,style=body,gap=5):
 q=Paragraph(t,style);_,h=q.wrap(w,1000);q.drawOn(c,x,y-h);return y-h-gap
def cols(title,left,right):
 y=para(title,M,H-40,W-2*M,hd,7);y1=y2=y
 for t in left:y1=para(t,M,y1,CW)
 for t in right:y2=para(t,M+CW+G,y2,CW)
 return min(y1,y2)-4
def table(y,rows,widths):
 t=Table(rows,colWidths=widths);t.setStyle(TableStyle([('FONTNAME',(0,0),(-1,-1),'Times'),('FONTSIZE',(0,0),(-1,-1),8.8),('FONTNAME',(0,0),(-1,0),'Times-Bold'),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e8e8e8')),('ALIGN',(1,1),(-1,-1),'CENTER'),('LINEBELOW',(0,0),(-1,0),.5,colors.grey),('LINEBELOW',(0,-1),(-1,-1),.5,colors.grey)]))
 _,h=t.wrap(W-2*M,1000);t.drawOn(c,M,y-h);return y-h-7
def figure(y,n,caption,minspace=82):
 im=ImageReader(str(D/n));iw,ih=im.getSize();width=W-2*M;height=width*ih/iw
 if y-height<minspace:height=y-minspace;width=height*iw/ih
 assert y-height>62 and height>0
 c.drawImage(im,M+(W-2*M-width)/2,y-height,width=width,height=height);return para(caption,M,y-height-4,W-2*M,cap,6)
def footer(page):
 c.setStrokeColor(colors.HexColor('#888888'));c.setLineWidth(.3);c.line(M,42,W-M,42);c.setFont('Times',8);c.drawString(M,29,'NLP-BUS  |  Πειραματική αναφορά  |  26.12.2026');c.drawRightString(W-M,29,str(page));c.showPage()
def fm(v,n=3):return '—' if v is None else str(round(v,n)).replace('.',',')
ml=a['arms']['ml'];rule=a['arms']['rule']
left=[
 '<b>1. Frozen μοντέλο 1.</b> Η v28 και τα Q8 coefficients δεν άλλαξαν. 568 πραγματικά train πακέτα, 600 validation μόνο στα 48 kbit/s. Feature: rate, όχι φόρτος/ουρά/payload/node. Προηγούμενη E3: 20/32 πλήρη blocks και ένα μερικό 100 αιτημάτων, δεν συγχωνεύεται.',
 '<b>2. Σχεδιασμός.</b> Δύο αντίστροφες διαδρομές 12/24/36/48 kbit/s, δύο ζεύγη ανά rate ανά διαδρομή, ισορροπημένο AB/BA. 16 ζεύγη, 32 blocks, 24 αιτήματα 48 B ανά block (768). Ίδια hashes payload, εναλλασσόμενοι Node2/Node3, slot 200 ms. Κοινά 8 warmup πριν από κάθε ζεύγος. Frozen ML hold 22 ms όταν p(success)&lt;0,98, κανόνας hold 22 ms όταν warmup έχει πρώτη αστοχία. Ίδια διαθέσιμη ιστορία, όχι lookahead.',
 f'<b>3. Πρώτη ανολοκλήρωτη επανάληψη.</b> {f["complete_arms"]}/32 πλήρη blocks, {f["arm_requests"]} αιτήματα, {f["first_losses"]} πρώτες/{f["terminal_losses"]} τελικές απώλειες. Αποτυχία assertion διαγνωστικού ελέγχου χωρίς καταγεγραμμένο πεδίο. Επαναφορά 3 κόμβων επιβεβαιωμένη. Νέα επανάληψη με αναλυτικά snapshots και renew πριν από κάθε κόμβο, έως 3 RTC επανελέγχους, όχι απόκρυψη μη έγκυρου δείγματος.'
]
right=[
 f'<b>4. Ολοκληρωμένη σύγκριση.</b> {a["successful_blocks"]}/32 blocks, {ml["requests"]} αιτήματα ανά arm. {a["same_action_pairs"]}/16 ζεύγη ίδιας απόφασης hold, {a["different_action_pairs"]}/16 διαφορετικής. Πρώτες αστοχίες {ml["first_losses"]}/{rule["first_losses"]}, τελικές {ml["final_losses"]}/{rule["final_losses"]}. RTT από πρώτο send έως έγκυρη τελική απάντηση, χωριστά slot latency, πραγματικό offered rate και goodput. Δεν προκύπτει αιτιώδες όφελος από ζεύγη όπου οι αποφάσεις ήταν ίδιες.',
 '<b>5. Υπηρεσίες ενεργές.</b> RTC, peer, LED/LCD, ίδια καλωδίωση. 8 φυσικές qualifications στις 4 ταχύτητες και επαναφορά 48k/500k. Ελέγχθηκαν rate, RTC και min watermark στην αρχή/τέλος session. Μετρημένα first/final losses διατηρούνται, όχι θεωρητικές προβλέψεις throughput.',
 '<b>6. Χρονικός διαχωρισμός.</b> Shadow host Beta-binomial rate/node, 8 ενεργές prior παρατηρήσεις από αρχικό train + Beta(1,1). Ενημέρωση μόνο μετά από καθένα των πρώτων 8 ζευγών, πάγωμα πριν τα επόμενα 8. Δεν εκπαιδεύτηκε σε held-out ή stress. Η παραγωγική TinyML παρέμεινε αμετάβλητη.'
]
y=cols('Παράρτημα v28 — Ε14: TinyML και κανόνας, πραγματική σύγκριση',left,right)
rows=[['Μέγεθος (384 αιτήματα ανά arm)','TinyML frozen','Κανόνας'],['Πρώτες / τελικές αστοχίες',f'{ml["first_losses"]} / {ml["final_losses"]}',f'{rule["first_losses"]} / {rule["final_losses"]}'],['Median / P95 RTT (ms)',f'{fm(ml["median_rtt_ms"])} / {fm(ml["p95_rtt_ms"])}',f'{fm(rule["median_rtt_ms"])} / {fm(rule["p95_rtt_ms"])}'],['Median slot latency (ms)',fm(ml['median_slot_latency_ms']),fm(rule['median_slot_latency_ms'])],['Useful B/s',fm(ml['goodput_Bps']),fm(rule['goodput_Bps'])],['Πραγματικό offered req/s',fm(ml['offered_rps']),fm(rule['offered_rps'])]]
y=table(y,rows,[220,142,W-2*M-362])
y=figure(y,'NLP_BUS_E14_Policy_20261226.png','Σχ. 49. Πρώτες αστοχίες και useful goodput στα ίδια ολοκληρωμένα πραγματικά blocks ανά ρυθμό.')
assert y>48,y;footer(pos+1)
left=[
 f'<b>7. Held-out scoring.</b> {pred["model"]["n"]} αποτελέσματα, {pred["model"]["first_losses"]} πρώτες αστοχίες. Brier frozen/rule/online: {fm(pred["model"]["brier"],6)} / {fm(pred["rule"]["brier"],6)} / {fm(pred["online"]["brier"],6)}. Log loss (clipping 0,001–0,999): {fm(pred["model"]["log_loss_clipped"],6)} / {fm(pred["rule"]["log_loss_clipped"],6)} / {fm(pred["online"]["log_loss_clipped"],6)}. Ζευγαρωτή bootstrap95 και exact randomisation στα δεδομένα. Όχι ML superiority σε ανεξάρτητο hardware.',
 f'<b>8. Χωριστό stress.</b> Slot 40 ms (ονομαστικό 25 req/s) στα 48k, {sp["completed_pairs"]}/8 πλήρη ζεύγη, {sp["all_attempted_arm_requests"]} προσφορές arms και {sp["all_terminal_losses"]} τελικές απώλειες. Η κύρια σειρά δεν συγχωνεύεται με το stress. Useful goodput (μόνο πλήρη ζεύγη): {fm(sp["arms_complete_pairs_only"]["ml"]["goodput_Bps"])}/{fm(sp["arms_complete_pairs_only"]["rule"]["goodput_Bps"])} B/s (ML/κανόνας). Οι μερικές δοκιμές διατηρούνται. Το online challenger μένει παγωμένο. Καμία αλλαγή production model.'
]
right=[
 '<b>9. Μεταξύ συστημάτων.</b> PJON 13.1: SoftwareBitBang reference source ενεργό HIGH, pull-down και pin10 για 328PB, σε αντίθεση με D8 open-drain 3,3 V pull-up του NLP-BUS. Δεν εκτελέστηκε PJON στην παρούσα φυσική διάταξη. Οι compile-only Firmata/PJON μετρήσεις χωριστά, Jacdac διαφορετικό PHY. Ψηφιακά ticks Timer1 62,5 ns, όχι αναλογική τάση/ΗΜΣ. 6/9 ιστορικές OTA διαδρομές, USB Node2 μη διαθέσιμη.',
 f'<b>10. Τελική επαλήθευση.</b> {fm(s["duration_s"])} s: {s["host_received"]} host, {s["peer_completed"]} peer, {s["host_recovered"]} ανακτήσεις, {s["host_final_losses_delta"]} τελικές απώλειες, {s["resets_detected"]} ανιχνευμένες επανεκκινήσεις, min watermark {s["min_stack_gap"]} B. Ίδια v28, 80 Python, 8 C, 6 HEX. Οι νέες ακριβείς broadcast καταγραφές είναι διακριτός έλεγχος φυσικής λειτουργίας μετά τα πειράματα.'
]
y=cols('Παράρτημα Ε14 (συνέχεια): held-out, stress και όρια σύγκρισης',left,right)
y=figure(y,'NLP_BUS_E14_Forecast_20261226.png','Σχ. 50. Held-out Brier/log loss και χωριστό stress (μόνο πλήρη ζεύγη).',minspace=330)
y=figure(y,'NLP_BUS_E14_Waveforms_20261226.png','Σχ. 51. Νέες πραγματικές ψηφιακές broadcast ακμές D8 με έγκυρο CRC. Οι ατελείς προσπάθειες εμφανίζονται στα δεδομένα.')
assert y>48,y;footer(pos+2)
c.save();page=fitz.open(stream=buf.getvalue(),filetype='pdf');src.insert_pdf(page,start_at=pos)
last=src[-1]
for block in last.get_text('dict')['blocks']:
 if block['type']!=0:continue
 for line in block['lines']:
  for span in line['spans']:
   if span['bbox'][0]>500 and span['bbox'][1]>790 and span['text'].strip().isdigit():last.add_redact_annot(fitz.Rect(span['bbox'])+(-1,-1,1,1),fill=(1,1,1))
last.apply_redactions(images=0,graphics=0,text=0)
last.insert_text((542,813),str(len(src)),fontname='Times-Roman',fontsize=8)
last.insert_textbox(fitz.Rect(306.6,552,552,620),'[38] PJON 13.1 (2db76ac). SoftwareBitBang reference source.\nhttps://github.com/gioblu/PJON/blob/\n2db76ac20be37072920ee2c533292465e07f60cf/\nsrc/strategies/SoftwareBitBang/SoftwareBitBang.h',fontname='TNR-E14',fontfile='C:/Windows/Fonts/times.ttf',fontsize=8.9)
out=args.report.with_suffix('.tmp.pdf');src.save(out,garbage=4,deflate=True);src.close();out.replace(args.report)
v=fitz.open(args.report);assert 'Ε14: TinyML' in v[-3].get_text() and 'Βιβλιογραφία' in v[-1].get_text() and '[38]' in v[-1].get_text()
print('Pages',len(v))
