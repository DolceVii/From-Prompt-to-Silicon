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
W,H=A4;M=45;G=13;CW=(W-M*2-G)/2
for n,ff in [('Times','times.ttf'),('Times-Bold','timesbd.ttf')]:pdfmetrics.registerFont(TTFont(n,str(Path('C:/Windows/Fonts')/ff)))
pdfmetrics.registerFontFamily('Times',normal='Times',bold='Times-Bold')
body=ParagraphStyle('Body',fontName='Times',fontSize=10.4,leading=12.8,alignment=TA_JUSTIFY)
hd=ParagraphStyle('Heading',parent=body,fontName='Times-Bold',fontSize=11.8,leading=14,alignment=TA_LEFT)
cap=ParagraphStyle('Caption',parent=body,fontSize=8.6,leading=10.5,alignment=TA_LEFT)
p=argparse.ArgumentParser();p.add_argument('--report',type=Path,default=D/'NLP_BUS_Experimental_Report_20261225.pdf');args=p.parse_args()
src=fitz.open(args.report);assert 'Βιβλιογραφία' in src[-1].get_text();assert 'Τελική επαλήθευση v28: 150' not in src[-2].get_text()
pos=len(src)-1
buf=io.BytesIO();c=canvas.Canvas(buf,pagesize=A4,pageCompression=1)
def para(t,x,y,w,style=body,gap=5):
 q=Paragraph(t,style);_,h=q.wrap(w,1000);q.drawOn(c,x,y-h);return y-h-gap
def cols(title,left,right):
 y=para(title,M,H-39,W-2*M,hd,7);y1=y2=y
 for t in left:y1=para(t,M,y1,CW)
 for t in right:y2=para(t,M+CW+G,y2,CW)
 return min(y1,y2)-4
left=[
 '<b>1. Διάταξη και κριτήρια.</b> Η ίδια v28 στους τρεις ATmega, 48 kbit/s D8 και 500 kbaud USB, RTC, peer, LED και LCD ενεργά. 9.000 s, 151/151 έγκυρα δείγματα ανά 60 s. Νέα ανεξάρτητη δοκιμή, όχι τα προηγούμενα 150λεπτα άλλων αναθεωρήσεων. Όριο απόρριψης: τελική απώλεια, reset/session, μη έγκυρο RTC/LCD ή watermark κάτω από 200 B.',
 '<b>2. Κατανεμημένη SRAM.</b> 31 read-only σειρές, 4 blocks των 32 B, περίπου ανά 300 s, αρχή και τέλος. 124/124 ακριβείς αναγνώσεις. SHA-256, epoch και version σταθερά ανά block. Δεν είναι συνεχής εγγραφή, CAS ή έλεγχος ολόκληρης της SRAM.'
]
right=[
 '<b>3. Αποτελέσματα.</b> 280 αστοχίες D8 ανακτήθηκαν. Οι 23.652 host συναλλαγές είναι άθροισμα USB και D8, όχι μοναδικές εντολές χρήστη. Εργασίες peer Node1/2/3: 3.848/7.964/5.150, επαναλήψεις 66/11/113. Δύο LCD, 10.347 και 10.348 ενημερώσεις αντίστοιχα.',
 '<b>4. Ερμηνεία.</b> E13: 563,371 → 176,333 ms peer μετά τη μείωση polling, αλλά host 69,879 ms. Όχι απόδειξη σύγκρουσης ή υπεροχής peer. E14: ίδια απόφαση 16/16 ζεύγη, δεν αποδεικνύεται υπεροχή TinyML. Καμία αλλαγή HEX ή μοντέλου. Οι προγενέστερες πραγματικές ψηφιακές λήψεις δεν αποδίδονται αιτιωδώς στο νέο soak.'
]
y=cols('Τελική επαλήθευση v28: 150 λεπτά συνεχούς λειτουργίας',left,right)
rows=[['Μέγεθος','Αποτέλεσμα'],['USB / D8 επιτυχείς συναλλαγές','7.884 / 15.768'],['Host / ανακτήσεις / τελικές απώλειες','23.652 / 280 / 0'],['Peer εργασίες / τελικές αποτυχίες','16.962 / 0'],['Ανιχνευμένες επανεκκινήσεις','0'],['SRAM / RTC / LCD έλεγχοι','124/124 · 453/453 · 302/302'],['Watermark Node1 / Node2 / Node3','333 / 339 / 286 B']]
t=Table(rows,colWidths=[270,W-2*M-270]);t.setStyle(TableStyle([('FONTNAME',(0,0),(-1,-1),'Times'),('FONTSIZE',(0,0),(-1,-1),8.8),('FONTNAME',(0,0),(-1,0),'Times-Bold'),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e8e8e8')),('ALIGN',(1,1),(-1,-1),'CENTER'),('LINEBELOW',(0,0),(-1,0),.5,colors.grey),('LINEBELOW',(0,-1),(-1,-1),.5,colors.grey)]));_,th=t.wrap(W-2*M,1000);t.drawOn(c,M,y-th);y-=th+7
im=ImageReader(str(D/'NLP_BUS_v28_Final_150min_20261226.png'));iw,ih=im.getSize();height=min((W-2*M)*ih/iw,y-89);width=height*iw/ih;assert height>140;c.drawImage(im,M+(W-2*M-width)/2,y-height,width=width,height=height);y=para('Σχ. 52. Πραγματικοί σωρευτικοί μετρητές, ανακτήσεις και stack watermark. Το 200 B είναι όριο αποδοχής, όχι μέτρηση. Αρχείο: NLP_BUS_v28_Final_150min_20261226.json.',M,y-height-4,W-2*M,cap,6)
assert y>47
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
v=fitz.open(args.report);assert 'Τελική επαλήθευση v28: 150' in v[-2].get_text() and 'Βιβλιογραφία' in v[-1].get_text();print('Pages',len(v))
