"""Revise the original technical report's first page and historical headings without altering measured waveform images."""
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
P=Path(__file__).resolve().parents[1]/'docs/NLP_BUS_Experimental_Report_20261225.pdf';d=fitz.open(P);W,H=A4
for n,f in [('Times','times.ttf'),('Times-Bold','timesbd.ttf')]:pdfmetrics.registerFont(TTFont(n,str(Path('C:/Windows/Fonts')/f)))
pdfmetrics.registerFontFamily('Times',normal='Times',bold='Times-Bold')
body=ParagraphStyle('Body',fontName='Times',fontSize=10.4,leading=12.8,alignment=TA_JUSTIFY)
cap=ParagraphStyle('Cap',fontName='Times',fontSize=9,leading=11,alignment=TA_LEFT)
head=ParagraphStyle('Head',fontName='Times-Bold',fontSize=10.6,leading=12,alignment=TA_LEFT)
def overlay(page,rects,draw):
 for r in rects:page.add_redact_annot(fitz.Rect(r),fill=(1,1,1))
 page.apply_redactions(images=0,graphics=1,text=0)
 b=io.BytesIO();c=canvas.Canvas(b,pagesize=A4,pageCompression=1)
 draw(c);c.showPage();c.save();o=fitz.open(stream=b.getvalue(),filetype='pdf')
 page.show_pdf_page(page.rect,o,0,overlay=True);o.close()
def paragraph(c,t,x,top,width,style=body,limit=None):
 p=Paragraph(t,style);_,h=p.wrap(width,1000);assert limit is None or top+h<=limit,(t,h,limit);p.drawOn(c,x,H-top-h);return top+h
def first(c):
 paragraph(c,'Το πρωτότυπο υλοποιήθηκε σε τρεις ATmega328P/PB (16 MHz, 2 KiB SRAM). Η χωριστή τελική δοκιμή v28 (9.000 s) κατέγραψε 23.652 επικοινωνίες host, 16.962 peer εργασίες, 280 ανακτημένες αστοχίες D8, 0 τελικές απώλειες και 0 ανιχνευμένες επανεκκινήσεις. Επαληθεύτηκαν 128 B λογικής SRAM σε δύο ιδιοκτήτες, 124/124 αναγνώσεις ακεραιότητας και 151/151 έγκυρες χρονικές δειγματοληψίες RTC (453/453 καταστάσεις).',40,285,251.2,limit=402)
 paragraph(c,'<b>Διάρθρωση.</b> Η τεχνική αναφορά αναλύει τους μηχανισμούς, τους ελέγχους κώδικα, τις συγκρίσεις και τα πειράματα. Οι προηγούμενες εκδόσεις διακρίνονται από την τελική v28. Συνοδευτική επιστημονική τεχνική σύνθεση: NLP_BUS_Research_Analysis_GR.pdf. Τα δημόσια JSON και ο ανεξάρτητος offline επαληθευτής διατίθενται στο ίδιο αποθετήριο.',304.1,529,251.2,limit=641)
 paragraph(c,'Σύνοψη τριών 150λεπτων παρατηρήσεων ανά έκδοση, όχι ισοδύναμο benchmark.',40,658,515.3,cap)
 rows=[['Μετρική','Αρχική 2.1.0','Ιστορική v23/v24','Τελική v28'],['Επιτυχείς επικοινωνίες host','23.308','23.544','23.652'],['Peer εκτελέσεις','17.033','16.974','16.962'],['Αρχικές αστοχίες / τελικές','264 / 0','348 / 0','280 / 0'],['Έγκυρες χρονικές δειγματοληψίες RTC','577/577','499/499','151/151'],['Κοινόχρηστα blocks (έλεγχοι)','Μη υλοποιημένο','504/504','124/124']]
 t=Table(rows,colWidths=[218,96,108,93],rowHeights=[16]*6);t.setStyle(TableStyle([('FONTNAME',(0,0),(-1,-1),'Times'),('FONTNAME',(0,0),(-1,0),'Times-Bold'),('FONTSIZE',(0,0),(-1,-1),8.8),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e8e8e8')),('ALIGN',(1,0),(-1,-1),'CENTER'),('VALIGN',(0,0),(-1,-1),'MIDDLE'),('LINEABOVE',(0,0),(-1,0),.5,colors.grey),('LINEBELOW',(0,0),(-1,0),.5,colors.grey),('LINEBELOW',(0,-1),(-1,-1),.5,colors.grey)]))
 t.wrap(515,1000);t.drawOn(c,40,H-674-96)
overlay(d[0],[(39,283,292,401),(303,528,556,619),(39,657,557,770)],first)
def hist23(c):
 paragraph(c,'ΠΑΡΑΡΤΗΜΑ Θ. Ιστορική δοκιμή v23/v24',45,330.6,244,head)
overlay(d[22],[(45,328,290,344)],hist23)
# Page 27 comparison headings retain relative scope as historical; results untouched.
def hist27(c):
 paragraph(c,'Πριν / μετά την ενσωμάτωση v23/v24',45,411,348,head)
 paragraph(c,'23.308/23.544 αιτήματα, 17.033/16.974 peer, μηδέν τελικές απώλειες σε 150 min.',45,424,348,cap,limit=440)
overlay(d[26],[(44,411,395,435)],hist27)
tmp=P.with_suffix('.tmp.pdf');d.save(tmp,garbage=4,deflate=True);d.close();tmp.replace(P)
d=fitz.open(P);assert all(k in d[0].get_text() for k in ('23.652','16.962','124/124','453/453','Ιστορική v23/v24'))
assert '150,46 λεπτών κατέγραψε' not in d[0].get_text()
print('Technical report first page and historical labels corrected')

