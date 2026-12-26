from pathlib import Path
import fitz,io,re,html,argparse,hashlib
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.enums import TA_JUSTIFY,TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph,Table,TableStyle
from reportlab.lib import colors

# Integrate the non-duplicated scientific methodology into the full technical
# report. The predecessor PDFs remain accessible in the pinned Git commit.
ROOT=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument('--base',type=Path,required=True,help='Technical PDF from commit 55e410750427f3a279bf299ea42253d776f3d374')
ap.add_argument('--output',type=Path,required=True)
a=ap.parse_args()
assert a.base.resolve()!=a.output.resolve(),'Use a separate predecessor input'
doc=fitz.open(a.base)
assert len(doc)==39 and 'Βιβλιογραφία' in doc[-1].get_text()
W,H=A4;M=45;G=13;FW=W-2*M;CW=(FW-G)/2
for n,f in [('Times','times.ttf'),('Times-Bold','timesbd.ttf'),('Times-Italic','timesi.ttf')]:
 pdfmetrics.registerFont(TTFont(n,str(Path('C:/Windows/Fonts')/f)))
pdfmetrics.registerFontFamily('Times',normal='Times',bold='Times-Bold',italic='Times-Italic')
body=ParagraphStyle('Body',fontName='Times',fontSize=10.4,leading=12.8,alignment=TA_JUSTIFY,spaceAfter=5)
head=ParagraphStyle('Head',fontName='Times-Bold',fontSize=11.8,leading=14,alignment=TA_LEFT)
cap=ParagraphStyle('Cap',fontName='Times',fontSize=8.6,leading=10.5,alignment=TA_LEFT)
ref=ParagraphStyle('Ref',fontName='Times',fontSize=9.0,leading=11,alignment=TA_LEFT,leftIndent=13,firstLineIndent=-13)
def para(c,t,x,y,w,style=body,gap=5):
 q=Paragraph(t,style);_,h=q.wrap(w,1000);q.drawOn(c,x,y-h);return y-h-gap
def overlay(page,rect,draw):
 page.add_redact_annot(fitz.Rect(rect),fill=(1,1,1));page.apply_redactions(images=0,graphics=0,text=0)
 b=io.BytesIO();c=canvas.Canvas(b,pagesize=A4,pageCompression=1)
 draw(c);c.showPage();c.save();o=fitz.open(stream=b.getvalue(),filetype='pdf');page.show_pdf_page(page.rect,o,0,overlay=True);o.close()
def title(c):
 c.setFillColor(colors.black)
 lines=[('NLP-BUS (Neural Language Protocol Bus):',21),('Αυτόνομο δίκτυο μικροελεγκτών 8-bit χαμηλού κόστους',17),('με κατανεμημένη τεχνητή νοημοσύνη, κατανεμημένη κοινόχρηστη SRAM και αυτοδιάγνωση',12.4)]
 for (line,size),y in zip(lines,[61,81,103]):
  size=min(size,size*(FW-4)/pdfmetrics.stringWidth(line,'Times-Bold',size))
  c.setFont('Times-Bold',size)
  assert pdfmetrics.stringWidth(line,'Times-Bold',size)<FW
  c.drawCentredString(W/2,H-y,line)
overlay(doc[0],(44,40,551,109),title)
# Change only the cross-reference in the first-page text block; retain design.
def first(c):
 y=para(c,'<b>Διάρθρωση.</b> Η ενιαία τεχνική και επιστημονική αναφορά αναλύει τους μηχανισμούς, τον κώδικα, τις συγκρίσεις και τα πειράματα. Οι προηγούμενες εκδόσεις διακρίνονται από την τελική v28. Η μεθοδολογία και οι πρόσθετες στατιστικές λεπτομέρειες ολοκληρώνουν την αξιολόγηση. Τα δημόσια JSON και οι offline επαληθευτές διατίθενται στο αποθετήριο.',304.1,H-529,251.2)
 assert H-y<=640
overlay(doc[0],(303.5,528.0,556.0,620.0),first)
def caption(c):
 para(c,'Σχ. 43. Πραγματικές καταγεγραμμένες ψηφιακές ακμές D8 της v25 στα 48 kbit/s. Χρόνος από Timer1, όχι απόλυτη UTC ή αναλογική κυματομορφή.',45,H-677,FW,cap)
overlay(doc[28],(44,677,557,699),caption)
# Delete only the old bibliography page. Preserve original pages and figures.
doc.delete_page(len(doc)-1)
buf=io.BytesIO();c=canvas.Canvas(buf,pagesize=A4,pageCompression=1)
def footer(n):
 c.setStrokeColor(colors.HexColor('#888888'));c.setLineWidth(.3);c.line(M,42,W-M,42);c.setFont('Times',8);c.drawString(M,29,'NLP-BUS  |  Τεχνική και επιστημονική αναφορά  |  26.12.2026');c.drawRightString(W-M,29,str(n));c.showPage()
def cols(title,left,right):
 y=para(c,title,M,H-39,FW,head,7);y1=y2=y
 for t in left:y1=para(c,t,M,y1,CW)
 for t in right:y2=para(c,t,M+CW+G,y2,CW)
 return min(y1,y2)-4
def table(y,rows,widths):
 t=Table(rows,colWidths=widths);t.setStyle(TableStyle([('FONTNAME',(0,0),(-1,-1),'Times'),('FONTNAME',(0,0),(-1,0),'Times-Bold'),('FONTSIZE',(0,0),(-1,-1),9),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e8e8e8')),('ALIGN',(1,1),(-1,-1),'CENTER'),('LINEBELOW',(0,0),(-1,0),.5,colors.grey),('LINEBELOW',(0,-1),(-1,-1),.5,colors.grey)]));_,th=t.wrap(FW,1000);t.drawOn(c,M,y-th);return y-th-7

left=[
'<b>Ερευνητικό ερώτημα.</b> Η αξιολόγηση ξεχωρίζει τη δυνατότητα συνύπαρξης των υπηρεσιών στους τρεις 8-bit MCU, το κόστος RTC και peer κίνησης στην παράδοση, καθώς και την ορθότητα της λογικής SRAM και της ανάκτησης. Τα αρνητικά ή μερικά πειράματα παραμένουν χωριστά από τις ολοκληρωμένες δοκιμές. Επανάληψη μετά από αλλαγή firmware έχει νέο αναγνωριστικό. Δεν θεωρείται κάθε πακέτο ανεξάρτητο στατιστικό δείγμα.',
'<b>Ε1 και E4: σύγκριση κατά ζεύγη.</b> Οκτώ ζεύγη των 200 αιτημάτων ανά σκέλος, 4 AB/4 BA, ίδιο payload και ρυθμός, timeout 250 ms, έως δύο επαναλήψεις. Το p προκύπτει από 70 επιτρεπόμενες ισορροπημένες αναθέσεις [34]. Ο ωφέλιμος ρυθμός ορίζεται ως bytes των επιτυχών λογικών αιτημάτων ανά πραγματικό δευτερόλεπτο, όχι ως ονομαστική ταχύτητα PHY. Για Ε1, RTT P50/P95 με RTC ενεργό 40,307/64,433 ms έναντι 40,207/56,310 ms χωρίς διάδοση. Διαφορά αρχικών αστοχιών +1,00 ποσοστιαία μονάδα, περιγραφικό 95% block bootstrap [0,5625, 1,50], p=0,02857. Τα αποτελέσματα συμπληρώνουν τον Πίνακα XVI (σ. 13).',
'<b>Ε2R: πραγματική διαγνωστική επανάληψη.</b> Τα τρία παράθυρα επανακλείδωσης που παρατηρήθηκαν διήρκεσαν 3,7492, 2,4427 και 1,7043 s. Μέγιστος ωφέλιμος ρυθμός 1.236,643 B/s: αφορά επιτυχή request payload, όχι ονομαστικό bitrate. Η σειρά με την περιοδική διαγνωστική κίνηση δεν συγχωνεύεται με την αρχική διακοπείσα Ε2. Ο Πίνακας XVIII (σ. 15) δίνει τα υπόλοιπα μετρημένα μεγέθη.'
]
right=[
'<b>Σύγκριση δημοσιευμένων συστημάτων.</b> PJON 13.1 [32,38] αναφέρει 1,97–3,34 kB/s μεταξύ modes SoftwareBitBang. Jacdac [4] 1 Mbaud ονομαστικά και παράδειγμα STM32G030 περίπου 14 kB εφαρμογής/3 kB runtime RAM. Grace [20] χρησιμοποιεί ξεχωριστούς παρατηρητές, με καταγραφή έως 8 MHz και αναφερόμενο μέσο σφάλμα συγχρονισμού 1,53 μs με κοινή αναφορά. FTSP [24] και RBS [25] αφορούν ασύρματα συστήματα και ακρίβεια τάξης μs. Τα δεδομένα δεν είναι ισοδύναμα με την ημερολογιακή ποιότητα ms και το μετρημένο request goodput του NLP-BUS. Τα 62,5 ns είναι κβάντο timer, όχι πιστοποιημένη ακρίβεια ή αναλογική μέτρηση.',
'<b>Footprint.</b> Η προγενέστερη έκδοση χωρίς κοινή SRAM (ATmega328P) είχε 19.108 B Flash/1.386 B στατική SRAM, πριν την ενσωμάτωση 21.888/1.501 B του Node2. Πρόκειται για σαφώς διακριτές αναθεωρήσεις, όχι ισοδύναμη σύγκριση φορτίου με τα stock PJON/Firmata builds του Πίνακα XIV. Το TeenyLIME [36,37] αποτελεί συναφή προγενέστερη εργασία κοινών λογικών tuples. Εδώ χρησιμοποιούνται byte-addressed blocks με ιδιοκτήτη και CAS.',
'<b>Προγενέστερες μεταφορές OTA.</b> Στις ενσωματώσεις compact, RTC, decoded trace και shared SRAM οι επιβεβαιωμένες σελίδες ήταν 621/621, 621/621, 207/207 και 414/414. Η τελευταία δοκιμασμένη μεταφορά Node1 μέσω USB: 16,694 s· Node2 μέσω NLP-BUS: 50,422 s. Περιλαμβάνονται η επαλήθευση και η επιστροφή σε λειτουργία, όχι μόνο airtime. Δεν τεκμηριώνεται φυσική διακοπή κατά Flash write.'
]
y=cols('XXXIII. Μεθοδολογία σύγκρισης και συμπληρωματικές μετρήσεις',left,right)
y=para(c,'Πίνακας XXXVIII. E2R: ακριβείς P95 RTT από τα 24 ολοκληρωμένα blocks.',M,y,FW,cap)
y=table(y,[['Payload / κύκλος','P95 (ms)','Goodput (B/s)','Πρώτες/τελικές'],['8 B / 0,30 s','40,21','53,21','0/0'],['8 B / 0,10 s','40,90','141,13','1/0'],['48 B / 0,30 s','58,80','319,18','0/0'],['48 B / 0,10 s','59,48','753,38','2/0'],['128 B / 0,30 s','98,89','834,17','1/0'],['128 B / 0,10 s','102,32','1.236,64','4/0']],[140,100,125,FW-365])
y=para(c,'Πίνακας XXXIX. E4: ανταγωνισμός στον δίαυλο, όχι ισοδύναμο υπολογιστικό έργο.',M,y,FW,cap)
y=table(y,[['Συνθήκη','Host','Πρώτες/τελικές','P95 (ms)','Goodput (B/s)','Peer'],['Με peer','1.600','29/0','52,79','314,77','466'],['Χωρίς peer','1.600','13/0','39,70','317,41','0']],[100,65,90,75,105,FW-435])
y=para(c,'Η μέση ζευγαρωτή μεταβολή P95 στο E4 ήταν +9,710 ms. Διαφορά αρχικών αστοχιών +1,00 ποσοστιαία μονάδα, περιγραφικό 95% block bootstrap [0,50, 1,5625], ακριβής περιορισμένη τυχαιοποίηση p=0,02857. Και τα δύο σκέλη είχαν μηδέν τελικές απώλειες.',M,y,FW,body)
assert y>49,y
footer(39)
left=[
'<b>Ε3 και E14: πρόβλεψη έναντι παρέμβασης.</b> Η παλαιότερη Ε3 online Beta καταγράφει log-loss 0,0299987, έναντι παγωμένης prior 0,0315441 και σταθερής βασικής πρόβλεψης p=0,001 (0,0286275). Δεν προκύπτει υπεροχή. Στο held-out E14 (σ. 35), ζευγαρωτή μέση διαφορά Brier frozen−rule −0,000483, 95% block bootstrap [−0,000759, −0,000118], exact sign-randomization p=0,055. Frozen−online −8,4×10<super>−5</super>, 95% block bootstrap [−0,000315, 0,000178]. Μικρό n=8 held-out ζεύγη και μόνο δύο πρώτες αστοχίες. Στο χωριστό stress E14, 8/8 ζεύγη ίδιας απόφασης, πραγματικός ρυθμός 22,255/22,783 req/s, καθυστερημένα slots 116/132 (ML/κανόνας). Οι διαφορές throughput δεν αποτελούν αιτιώδη αποτελέσματα διαφορετικής πολιτικής.',
'<b>Ε13: κόστος συνεργασίας.</b> Στο αρχικό matched copy, διάμεση ζευγαρωτή διαφορά peer−host 496,017 ms. Με ήρεμη παρατήρηση, συγκεντρωτικό useful goodput 232,915/173,995 B/s (host/peer). Ο ίδιος υπολογισμός TinyML εκτελέστηκε σε 8/8 ταυτόσημες εισόδους: CPU 113,5/113,5/112,5 cycles (τοπικός/host-mediated/peer), RTT 3,242/19,142/21,0 ms. Διακρίνονται πραγματικός υπολογισμός και κόστος μεταφοράς από latency επιτήρησης. Δεν τεκμηριώνεται speedup ούτε κοινός φυσικός χώρος διευθύνσεων.',
'<b>Διακριτή ανάκτηση RTC.</b> Στην προγενέστερη ενσωματωμένη δοκιμή v23/v24, οι δύο πρόσθετες ενεργοποιήσεις bus clear (8 παλμοί SCL έκαστη) παρατηρήθηκαν στα 2.294,723 s και 5.374,166 s από την έναρξη δειγματοληψίας. Είναι χρόνοι παρατήρησης host, όχι ακριβή timestamps κάθε ακμής. Η προγενέστερη 68,17 min παρατήρηση διακόπηκε από τον χειριστή για stress, όχι λόγω σφάλματος.'
]
right=[
'<b>Αντιστοίχιση δεδομένων.</b> Η προγενέστερη ενσωματωμένη v23/v24 έχει 7.848 USB + 15.696 D8 = 23.544 επικοινωνίες, ενώ η v28 έχει διαφορετικό πλήθος και 151 χρονικές δειγματοληψίες (τρεις καταστάσεις RTC ανά δείγμα). Δεν αθροίζονται οι δύο δοκιμές.',
'<b>Ανοικτή αναπαραγωγιμότητα.</b> Η δημόσια τεκμηρίωση περιλαμβάνει NLP_BUS_Research_Results_20261226.json και 10.900 ανωνυμοποιημένα αιτήματα στο NLP_BUS_Research_Trials_20261226.csv. Τα πραγματικά ticks και οι αποκωδικοποιήσεις διατίθενται στο NLP_BUS_Waveforms_Recovery_20261226.json· η ανάκτηση RTC στο NLP_BUS_RTC_Recovery_20261225.json. Ο ανεξάρτητος verifier tools/verify_research_data.py επανακωδικοποιεί πραγματικές λήψεις και CRC. Τα τεκμήρια v28 περιλαμβάνουν NLP_BUS_v28_Final_150min_20261226.json και NLP_BUS_Review_Validation_20261226.json (E19/E20). Οι 151 snapshots περιέχουν uptime, alias session/process, GPIO και μετρητές. Δεν δημοσιεύονται ιδιωτικά UID ή κλειδιά.',
'<b>Διόρθωση offline ελέγχου.</b> Ο verify_final_v28_data.py αναγνωρίζει πλέον rollover των uint16 μετρητών peer/LCD modulo 65.536, ενώ το uptime παραμένει uint32. Επαναλήφθηκαν 85/85 offline tests, με τέσσερις νέους συνθετικούς ελέγχους υπερχείλισης, ανάστροφης μεταβολής και εύρους. Οι 151 πραγματικές μετρήσεις και τα έξι HEX επαληθεύτηκαν αμετάβλητα. Δεν έγινε νέα φυσική δοκιμή 150 λεπτών.',
'<b>Επιστημονικό συμπέρασμα.</b> Το ενδιαφέρον είναι η μετρημένη συνύπαρξη των υπηρεσιών σε περιορισμένους 8-bit MCU, όχι καθολική υπεροχή. Η τεκμηρίωση αφορά μία πραγματική εγκατάσταση και περιλαμβάνει αρνητικές παρατηρήσεις, όχι πιστοποίηση προϊόντος.',
'<b>Δήλωση χρήσης AI και διαθεσιμότητα.</b> ChatGPT/Codex χρησιμοποιήθηκε για υποβοήθηση υλοποίησης, ανάλυση, ελέγχους και συγγραφή. Ο κώδικας (MIT), οι εκδόσεις και τα ανωνυμοποιημένα δεδομένα βρίσκονται στο <link href="https://github.com/DolceVii/From-Prompt-to-Silicon" color="#31556c">github.com/DolceVii/From-Prompt-to-Silicon</link> [21]. Το κείμενο είναι τεχνική τεκμηρίωση του ανοικτού έργου, όχι άρθρο υποβληθέν ή αποδεκτό σε περιοδικό.'
]
left.append(right[-1]);right=right[:-1]
y=cols('XXXIV. Στατιστική ερμηνεία, ανάκτηση και αναπαραγωγιμότητα',left,right)
y=para(c,'Πίνακας XL. E3: πέντε αντιστοιχισμένες επαναλήψεις ανά πολιτική (500 αιτήματα ανά σκέλος).',M,y,FW,cap)
y=table(y,[['Πολιτική','Πρώτες/τελικές','P95 (ms)','Πρόσθετη αναμονή (ms)'],['none','1/0','69,80','0,00'],['fixed_22ms','3/0','80,82','22,00'],['online_beta','2/0','78,47','12,19'],['fixed_25ms','2/0','84,00','25,00']],[125,100,90,FW-315])
assert y>49,y
footer(40)
# Consolidated numbering of the full technical report. Preserve all references
# and add clickable links from the former scientific bibliography/repo sources.
refs=[
('Microchip/Atmel. ATmega328P Datasheet.','https://ww1.microchip.com/downloads/en/DeviceDoc/Atmel-7810-Automotive-Microcontrollers-ATmega328P_Datasheet.pdf'),
('Microchip. ATmega328PB Datasheet.','https://ww1.microchip.com/downloads/aemDocuments/documents/MCU08/ProductDocuments/DataSheets/40001906C.pdf'),
('PJON. Multi-master communication library.','https://github.com/gioblu/PJON'),
('T. Ball et al. Jacdac: Service-Based Prototyping of Embedded Systems. PLDI 2024.','https://www.microsoft.com/en-us/research/publication/jacdac-pldi2024/'),
('Firmata. Protocol documentation.','https://github.com/firmata/protocol'),
('W3C. Web of Things Thing Description 1.1.','https://www.w3.org/TR/wot-thing-description11/'),
('H. Ren, D. Anicic, T. A. Runkler. TinyOL: TinyML with Online-Learning on Microcontrollers. 2021.','https://arxiv.org/abs/2103.08295'),
('WCH. CH340 USB-UART. FTDI, FT232R datasheet (συναφής διασύνδεση USB).','https://www.wch.cn/products/CH340.html','https://www.ftdichip.com/Support/Documents/DataSheets/ICs/DS_FT232R_V212.pdf'),
('Hitachi. HD44780U LCD controller datasheet.','https://cdn.sparkfun.com/assets/9/5/f/7/b/HD44780.pdf'),
('Texas Instruments. PCF8574 datasheet.','https://www.ti.com/lit/ds/symlink/pcf8574.pdf'),
('NXP. UM10204 I²C-bus specification.','https://www.nxp.com/docs/en/user-guide/UM10204.pdf'),
('Python Software Foundation, Python; C. Liechti, pySerial.','https://www.python.org/','https://pyserial.readthedocs.io/'),
('GNU AVR-GCC; AVR-LibC 2.0.0; AVRDUDE; ArduinoISP; Microchip MPLAB SIM.','https://gcc.gnu.org/','https://github.com/avrdudes/avr-libc/tree/avr-libc-2_0_0-release'),
('N. Mouha et al. Chaskey: An Efficient MAC Algorithm for 32-bit Microcontrollers. 2014.','https://eprint.iacr.org/2014/386'),
('ISO/IEC 29192-6. Lightweight cryptography: Message authentication codes. Chaskey-12.','https://www.iso.org/standard/71116.html'),
('D. R. Cox. The Regression Analysis of Binary Sequences. 1958.','https://doi.org/10.1111/j.2517-6161.1958.tb00292.x'),
('Microchip. Timer1 Input Capture Interrupt, AVR example.','https://onlinedocs.microchip.com/oxy/GUID-93DE33AC-A8E1-4DD9-BDA3-C76C7CB80969-en-US-2/GUID-02F9F4F0-0467-4D39-8374-F896EB1E6C87.html'),
('Microchip. ATmega328PB, Using the Input Capture Unit.','https://onlinedocs.microchip.com/oxy/GUID-0EC909F9-8FB7-46B2-BF4B-05290662B5C3-en-US-12.1.1/GUID-A55E12E2-5F05-4C0F-A588-BF0347326DEE.html'),
('pico-coder. sigrok-pico, logic analyzer.','https://github.com/pico-coder/sigrok-pico'),
('Chalmers University of Technology. Grace, distributed digital signal tracing.','https://research.chalmers.se/en/publication/535417','https://research.chalmers.se/en/publication/532562'),
('G. Kourtidis. NLP-BUS: From Prompt to Silicon. Πηγαίος κώδικας, τεκμηρίωση και μετρήσεις.','https://github.com/DolceVii/From-Prompt-to-Silicon'),
('ReportLab. ReportLab PDF User Guide; PyMuPDF. Παραγωγή και έλεγχος του παρόντος PDF.','https://www.reportlab.com/docs/reportlab-userguide.pdf','https://pymupdf.readthedocs.io/'),
('Analog Devices / Maxim. DS3231, Extremely Accurate I²C-Integrated RTC/TCXO/Crystal. Rev. 10.','https://www.analog.com/media/en/technical-documentation/data-sheets/ds3231.pdf'),
('M. Maróti et al. The Flooding Time Synchronization Protocol. SenSys 2004.','https://archive.isis.vanderbilt.edu/node/3598'),
('J. Elson, L. Girod, D. Estrin. Fine-Grained Network Time Synchronization Using Reference Broadcasts. OSDI 2002.','https://www.usenix.org/conference/osdi-02/fine-grained-network-time-synchronization-using-reference-broadcasts'),
('AUTOSAR. Specification of Time Synchronization over CAN, R21-11.','https://www.autosar.org/fileadmin/standards/R21-11/CP/AUTOSAR_SWS_TimeSyncOverCAN.pdf'),
('M. Gergeleit, H. Streich. Implementing a Distributed High-Resolution Real-Time Clock using the CAN-Bus. ICC 1994.','https://can-cia.org/fileadmin/cia/documents/proceedings/1994_gergeleit.pdf'),
('K. Srinivasan et al. The β-factor: Measuring Wireless Link Burstiness. SenSys 2008.','https://sing.stanford.edu/site/assets/publications/sensys08srinivasan.pdf'),
('J. Wen et al. A Link Quality Estimation Model for Energy-Efficient Wireless Sensor Networks. ICC 2014.','https://www.rn.inf.tu-dresden.de/uploads/Publikationen/ICC2014final.pdf'),
('P²IT: Predicting Packet Interarrival Time in Asynchronous Duty-Cycling Sensor Networks. IEEE MASS 2013.','https://tns.thss.tsinghua.edu.cn/sun/publications/2013.15.pdf'),
('J. Gama et al. On evaluating stream learning algorithms. Machine Learning, 2013.','https://doi.org/10.1007/s10994-012-5320-9'),
('PJON 13.1. Επίσημη έκδοση και SoftwareBitBang, δεσμευμένη αναθεώρηση 2db76ac.','https://github.com/gioblu/PJON/blob/2db76ac20be37072920ee2c533292465e07f60cf/src/strategies/SoftwareBitBang/README.md'),
('Firmata Arduino 2.5.9. Επίσημος πηγαίος κώδικας και πρωτόκολλο.','https://github.com/firmata/arduino','https://github.com/firmata/protocol'),
('NIST/SEMATECH. Randomized block designs.','https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm'),
('Elsevier. Generative AI policies for journals.','https://www.elsevier.com/about/policies-and-standards/generative-ai-policies-for-journals'),
('P. Costa et al. TeenyLIME: Transiently Shared Tuple Space Middleware for Wireless Sensor Networks, 2006.','https://www.microsoft.com/en-us/research/publication/teenylime-transiently-shared-tuple-space-middleware-wireless-sensor-networks/'),
('P. Costa et al. Programming Wireless Sensor Networks with the TeenyLIME Middleware, 2007.','https://www.microsoft.com/en-us/research/publication/programming-wireless-sensor-networks-teenylime-middleware/'),
('PJON 13.1 (2db76ac). SoftwareBitBang reference source.','https://github.com/gioblu/PJON/blob/2db76ac20be37072920ee2c533292465e07f60cf/src/strategies/SoftwareBitBang/SoftwareBitBang.h')
]
c.setFont('Times-Bold',11.8);c.drawCentredString(W/2,H-51,'Βιβλιογραφία')
# Link texts are compact, full URLs are visible in docs/BIBLIOGRAPHY_GR.md.
for start,end,x in [(0,19,M),(19,38,M+CW+G)]:
 y=H-72
 for i in range(start,end):
  entry=refs[i];text=f'[{i+1}] {html.escape(entry[0])}'
  for j,u in enumerate(entry[1:],1):text+=f' <link href="{html.escape(u,quote=True)}" color="#31556c">[{j if len(entry)>2 else "Πηγή"}]</link>'
  y=para(c,text,x,y,CW,ref,6.0)
 assert y>49,(start,y)
footer(41);c.save()
supp=fitz.open(stream=buf.getvalue(),filetype='pdf');doc.insert_pdf(supp,links=True)
doc.set_metadata({**doc.metadata,'title':'NLP-BUS (Neural Language Protocol Bus): Αυτόνομο δίκτυο μικροελεγκτών 8-bit χαμηλού κόστους με κατανεμημένη τεχνητή νοημοσύνη, κατανεμημένη κοινόχρηστη SRAM και αυτοδιάγνωση','author':'Georgios Kourtidis','subject':'Αρχιτεκτονική, μετρήσεις και αξιολόγηση NLP-BUS 2.1.0 / v28'})
doc.save(a.output,garbage=4,deflate=True);doc.close()
d=fitz.open(a.output)
assert len(d)==41 and 'Βιβλιογραφία' in d[-1].get_text()
assert 'NLP_BUS_Research_Analysis_GR.pdf' not in '\n'.join(x.get_text() for x in d)
print('Unified report:',len(d),'pages; original technical content preserved, non-duplicated complement and one bibliography')

