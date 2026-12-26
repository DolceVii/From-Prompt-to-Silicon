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
 lines=[('NLP-BUS (Neural Language Protocol Bus):',21),('Αυτόνομο δίκτυο μικροελεγκτών 8-bit χαμηλού κόστους',17),('με κατανεμημένες υπηρεσίες CPU, τοπικό TinyML, κοινόχρηστη SRAM και αυτοδιάγνωση',12.4)]
 for (line,size),y in zip(lines,[61,81,103]):
  size=min(size,size*(FW-4)/pdfmetrics.stringWidth(line,'Times-Bold',size))
  c.setFont('Times-Bold',size)
  assert pdfmetrics.stringWidth(line,'Times-Bold',size)<FW
  c.drawCentredString(W/2,H-y,line)
overlay(doc[0],(44,40,551,109),title)
# Change only the cross-reference in the first-page text block; retain design.
def contribution(c):
 y=para(c,'Η <b>επαληθευμένη συνεισφορά</b> είναι η ενοποίηση CPU, κοινόχρηστης SRAM με CAS, καταγραφής, RTC, TinyML και OTA σε 8-bit AVR με 2 KiB SRAM. Εξετάστηκαν PJON [3], Jacdac [4,39], Firmata [5], TeenyLIME [36,37] και νεότερη έρευνα TinyML [40–43]. Δεν εντοπίστηκε πλήρως αντίστοιχος συνδυασμός στις εξετασθείσες πηγές (XXXV–XXXVI).',304.1,H-287,251.2)
 assert H-y<=395,H-y
overlay(doc[0],(303.5,286.0,556.0,393.0),contribution)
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
'<b>Ερευνητικό ερώτημα.</b> Η αξιολόγηση ξεχωρίζει τη δυνατότητα συνύπαρξης των υπηρεσιών στους τρεις 8-bit MCU, το κόστος RTC και peer κίνησης στην παράδοση, καθώς και την ορθότητα της πρόσβασης στην κοινόχρηστη SRAM και της ανάκτησης. Τα αρνητικά ή μερικά πειράματα παραμένουν χωριστά από τις ολοκληρωμένες δοκιμές. Επανάληψη μετά από αλλαγή firmware έχει νέο αναγνωριστικό. Δεν θεωρείται κάθε πακέτο ανεξάρτητο στατιστικό δείγμα.',
'<b>Ε1 και E4: σύγκριση κατά ζεύγη.</b> Οκτώ ζεύγη των 200 αιτημάτων ανά σκέλος, 4 AB/4 BA, ίδιο payload και ρυθμός, timeout 250 ms, έως δύο επαναλήψεις. Το p προκύπτει από 70 επιτρεπόμενες ισορροπημένες αναθέσεις [34]. Ο ωφέλιμος ρυθμός ορίζεται ως bytes των επιτυχών λογικών αιτημάτων ανά πραγματικό δευτερόλεπτο, όχι ως ονομαστική ταχύτητα PHY. Για Ε1, RTT P50/P95 με RTC ενεργό 40,307/64,433 ms έναντι 40,207/56,310 ms χωρίς διάδοση. Διαφορά αρχικών αστοχιών +1,00 ποσοστιαία μονάδα, περιγραφικό 95% block bootstrap [0,5625, 1,50], p=0,02857. Τα αποτελέσματα συμπληρώνουν τον Πίνακα XVI (σ. 13).',
'<b>Ε2R: πραγματική διαγνωστική επανάληψη.</b> Τα τρία παράθυρα επανακλείδωσης που παρατηρήθηκαν διήρκεσαν 3,7492, 2,4427 και 1,7043 s. Μέγιστος ωφέλιμος ρυθμός 1.236,643 B/s: αφορά επιτυχή request payload, όχι ονομαστικό bitrate. Η σειρά με την περιοδική διαγνωστική κίνηση δεν συγχωνεύεται με την αρχική διακοπείσα Ε2. Ο Πίνακας XVIII (σ. 15) δίνει τα υπόλοιπα μετρημένα μεγέθη.'
]
right=[
'<b>Σύγκριση δημοσιευμένων συστημάτων.</b> PJON 13.1 [32,38] αναφέρει 1,97–3,34 kB/s μεταξύ modes SoftwareBitBang. Jacdac [4] 1 Mbaud ονομαστικά και παράδειγμα STM32G030 περίπου 14 kB εφαρμογής/3 kB runtime RAM. Grace [20] χρησιμοποιεί ξεχωριστούς παρατηρητές, με καταγραφή έως 8 MHz και αναφερόμενο μέσο σφάλμα συγχρονισμού 1,53 μs με κοινή αναφορά. FTSP [24] και RBS [25] αφορούν ασύρματα συστήματα και ακρίβεια τάξης μs. Τα δεδομένα δεν είναι ισοδύναμα με τη χρονική διαφορά σε ms και το μετρημένο request goodput του NLP-BUS. Τα 62,5 ns είναι κβάντο timer, όχι πιστοποιημένη ακρίβεια ή αναλογική μέτρηση.',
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
'<b>Ε3 και E14: πρόβλεψη έναντι παρέμβασης.</b> Η παλαιότερη Ε3 online Beta καταγράφει log-loss 0,0299987, έναντι παγωμένης prior 0,0315441 και σταθερής βασικής πρόβλεψης p=0,001 (0,0286275). Δεν προκύπτει υπεροχή. Στο held-out E14 (σ. 35), ζευγαρωτή μέση διαφορά Brier frozen−rule −0,000483, 95% block bootstrap [−0,000759, −0,000118], exact sign-randomization p=0,055. Frozen−online −8,4×10<super>−5</super>, 95% block bootstrap [−0,000315, 0,000178]. Μόνο 8 ανεξάρτητα ζεύγη επαλήθευσης και μόνο δύο πρώτες αστοχίες. Στο χωριστό stress E14, 8/8 ζεύγη ίδιας απόφασης, πραγματικός ρυθμός 22,255/22,783 req/s, καθυστερημένα slots 116/132 (ML/κανόνας). Οι διαφορές ρυθμού μεταφοράς δεν αποτελούν αιτιώδη αποτελέσματα διαφορετικής πολιτικής.',
'<b>Ε13: κόστος συνεργασίας.</b> Στην αρχική σύγκριση ισοδύναμων αντιγραφών, διάμεσος των διαφορών ανά ζεύγος peer−host 496,017 ms. Με αραιότερο έλεγχο, συνολικός ωφέλιμος ρυθμός μεταφοράς 232,915/173,995 B/s (host/peer). Ο ίδιος υπολογισμός TinyML εκτελέστηκε σε 8/8 ταυτόσημες εισόδους: CPU 113,5/113,5/112,5 cycles (τοπικός/host-mediated/peer), RTT 3,242/19,142/21,0 ms. Διακρίνονται πραγματικός υπολογισμός και κόστος μεταφοράς από latency επιτήρησης. Δεν τεκμηριώνεται επιτάχυνση ούτε κοινός φυσικός χώρος διευθύνσεων.',
'<b>Διακριτή ανάκτηση RTC.</b> Στην προγενέστερη ενσωματωμένη δοκιμή v23/v24, οι δύο πρόσθετες ενεργοποιήσεις bus clear (8 παλμοί SCL έκαστη) παρατηρήθηκαν στα 2.294,723 s και 5.374,166 s από την έναρξη δειγματοληψίας. Είναι χρόνοι παρατήρησης host, όχι ακριβή timestamps κάθε ακμής. Η προγενέστερη 68,17 min παρατήρηση διακόπηκε από τον χειριστή για stress, όχι λόγω σφάλματος.'
]
right=[
'<b>Αντιστοίχιση δεδομένων.</b> Η προγενέστερη ενσωματωμένη v23/v24 έχει 7.848 USB + 15.696 D8 = 23.544 επικοινωνίες, ενώ η v28 έχει διαφορετικό πλήθος και 151 χρονικές δειγματοληψίες (τρεις καταστάσεις RTC ανά δείγμα). Δεν αθροίζονται οι δύο δοκιμές.',
'<b>Ανοικτή αναπαραγωγιμότητα.</b> Η δημόσια τεκμηρίωση περιλαμβάνει NLP_BUS_Research_Results_20261226.json και 10.900 ανωνυμοποιημένα αιτήματα στο NLP_BUS_Research_Trials_20261226.csv. Τα πραγματικά ticks και οι αποκωδικοποιήσεις διατίθενται στο NLP_BUS_Waveforms_Recovery_20261226.json· η ανάκτηση RTC στο NLP_BUS_RTC_Recovery_20261225.json. Ο ανεξάρτητος verifier tools/verify_research_data.py επανακωδικοποιεί πραγματικές λήψεις και CRC. Τα τεκμήρια v28 περιλαμβάνουν NLP_BUS_v28_Final_150min_20261226.json και NLP_BUS_Review_Validation_20261226.json (E19/E20). Οι 151 snapshots περιέχουν uptime, alias session/process, GPIO και μετρητές. Δεν δημοσιεύονται ιδιωτικά UID ή κλειδιά.',
'<b>Διόρθωση offline ελέγχου.</b> Ο verify_final_v28_data.py αναγνωρίζει πλέον rollover των uint16 μετρητών peer/LCD modulo 65.536, ενώ το uptime παραμένει uint32. Επαναλήφθηκαν 85/85 offline tests, με τέσσερις νέους συνθετικούς ελέγχους υπερχείλισης, ανάστροφης μεταβολής και εύρους. Οι 151 πραγματικές μετρήσεις και τα έξι HEX επαληθεύτηκαν αμετάβλητα. Δεν έγινε νέα φυσική δοκιμή 150 λεπτών.',
'<b>Επιστημονικό συμπέρασμα.</b> Το ενδιαφέρον είναι η μετρημένη συνύπαρξη των υπηρεσιών σε περιορισμένους 8-bit MCU, όχι καθολική υπεροχή. Η τεκμηρίωση αφορά μία πραγματική εγκατάσταση και περιλαμβάνει αρνητικές παρατηρήσεις, όχι πιστοποίηση προϊόντος.',
'<b>Μεθοδολογία ανάπτυξης με AI.</b> Ο δημιουργός Γεώργιος Κουρτίδης καθόρισε την ιδέα, τις απαιτήσεις, τη φυσική διάταξη και τις κατευθύνσεις της έρευνας. Με ChatGPT/Codex σχεδιάστηκαν και αναπτύχθηκαν τμήματα κώδικα, διορθώσεις, αυτοματοποιημένες δοκιμές, ανάλυση καταγραφών, βιβλιογραφική αναζήτηση και το κείμενο. Οι φυσικές μετρήσεις προέρχονται από τους πραγματικούς MCU και διακρίνονται από τους ελέγχους λογισμικού. Κώδικας MIT και δεδομένα: <link href="https://github.com/DolceVii/From-Prompt-to-Silicon" color="#31556c">github.com/DolceVii/From-Prompt-to-Silicon</link> [21].'
]
left.append(right[-1]);right=right[:-1]
y=cols('XXXIV. Στατιστική ερμηνεία, ανάκτηση και αναπαραγωγιμότητα',left,right)
y=para(c,'Πίνακας XL. E3: πέντε αντιστοιχισμένες επαναλήψεις ανά πολιτική (500 αιτήματα ανά σκέλος).',M,y,FW,cap)
y=table(y,[['Πολιτική','Πρώτες/τελικές','P95 (ms)','Πρόσθετη αναμονή (ms)'],['none','1/0','69,80','0,00'],['fixed_22ms','3/0','80,82','22,00'],['online_beta','2/0','78,47','12,19'],['fixed_25ms','2/0','84,00','25,00']],[125,100,90,FW-315])
assert y>49,y
footer(40)
# Targeted prior-art mapping and explicit evidence traceability.
def wrap_table(y,rows,widths):
 cell=ParagraphStyle('Cell',fontName='Times',fontSize=9.0,leading=10.6,alignment=TA_LEFT)
 hdr=ParagraphStyle('Hdr',parent=cell,fontName='Times-Bold')
 data=[[Paragraph(html.escape(str(v)),hdr if i==0 else cell) for v in row] for i,row in enumerate(rows)]
 t=Table(data,colWidths=widths);t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e8e8e8')),('VALIGN',(0,0),(-1,-1),'TOP'),('LINEBELOW',(0,0),(-1,0),.5,colors.grey),('LINEBELOW',(0,-1),(-1,-1),.5,colors.grey),('TOPPADDING',(0,0),(-1,-1),3),('BOTTOMPADDING',(0,0),(-1,-1),3)]));_,th=t.wrap(FW,1000);t.drawOn(c,M,y-th);return y-th-7
left=[
'<b>Ερευνητικό κενό.</b> Η σύγκριση αφορά ολόκληρη την αρχιτεκτονική, όχι την πρωτιά μιας λειτουργίας ή τη μεγαλύτερη ονομαστική ταχύτητα. Ορίζονται έξι απαιτήσεις: (Α) λειτουργία σε κάθε κόμβο AVR 8-bit με 2 KiB SRAM, σε μία κοινή γραμμή δεδομένων, (Β) αναγνώριση υπηρεσιών και αυτόνομη εκτέλεση μεταξύ CPU, (Γ) οριοθετημένη κοινόχρηστη SRAM με epoch/version και ατομική CAS, (Δ) TinyML τοπικά για εκτίμηση αστοχιών επικοινωνίας, (Ε) κοινός χρόνος και ψηφιακή καταγραφή πακέτων/ακμών με ανάκτηση, (ΣΤ) αναβάθμιση με έλεγχο γνησιότητας μέσω του ίδιου διαύλου. Η πρωτοτυπία εξετάζεται στη συνύπαρξη Α–ΣΤ, όχι σε αυθαίρετο άθροισμα χαρακτηριστικών.',
'<b>Μέθοδος αναζήτησης (26.12.2026).</b> Στοχευμένη χαρτογράφηση ανοικτής βιβλιογραφίας, IEEE/ACM, arXiv, αρχικών αποθετηρίων και δημοσιευμένων εγγράφων πατεντών μέσω Google Patents. Χρησιμοποιήθηκαν συνδυασμοί ATmega328P/AVR, single-wire, distributed/shared memory, CAS, TinyML, firmware update, diagnostics, self-recovery. Εξετάστηκαν και μεγαλύτεροι MCU ως δυνητικά συναφείς. Το αρχείο PROTOCOL_COMPARISON_GR.md διατηρεί τα ερωτήματα και τις πηγές. Δεν δηλώνεται εξαντλητική ανασκόπηση ή νομική κρίση κατοχυρωσιμότητας.',
'<b>Κριτήριο αντιστοίχισης.</b> Απαιτείται τεκμηριωμένη υλοποίηση στο ίδιο ολοκληρωμένο σύστημα. Η απουσία αναφοράς σε λειτουργία δεν ισοδυναμεί με απόδειξη ανυπαρξίας· το σύμβολο «—» στον πίνακα σημαίνει μη τεκμηριωμένο στην εξετασθείσα πηγή.'
]
right=[
'<b>Πλησιέστερα συστήματα.</b> Το PJON [3,32,38] επιτυγχάνει μονοσύρματη πολυκόμβια επικοινωνία σε AVR. Το Jacdac [4,39] προσφέρει αναγνώριση υπηρεσιών και ενημέρωση firmware, ενώ η επίσημη υλοποίηση PADAUK απαιτεί μόλις 64 B RAM για τις βασικές λειτουργίες· συνεπώς δεν προβάλλεται πρωτιά ως προς ελάχιστη RAM. Το TeenyLIME [36,37] παρέχει κοινό χώρο tuples μεταξύ γειτονικών κόμβων, όχι την ίδια byte-addressed διεπαφή με CAS και epoch.',
'<b>PLX (Bosse, 2026) [40].</b> Στενά συναφής κατανεμημένη εικονική μηχανή με TinyML, σύγχρονο συντονισμό και μηνύματα ανάγνωσης/εγγραφής. Στον Πίνακα 6 της εργασίας, VM + Net + ML αντιστοιχεί σε 64 kB ROM και 20 kB RAM σε STM32 με τρεις θύρες. Η κοινή μνήμη του UNIX χρησιμοποιείται για προσομοίωση/παρατήρηση και διαφέρει από την πρόσβαση μεταξύ AVR. Η διαφορά είναι αρχιτεκτονική και περιορισμός πόρων, όχι benchmark ταχύτητας.',
'<b>Μηχανική μάθηση.</b> Το SOS [44] τεκμηριώνει προγενέστερη δυναμική αναβάθμιση σε ασύρματα AVR. Το DDSNN [41] διαμερίζει νευρωνικό δίκτυο σε ESP32-S3 (512 kB SRAM). Η εργασία [42] εκτελεί MNIST σε ATmega328P με 1,3 kB RAM. TDMiL [43] εξετάζει ετερογενή κατανεμημένη εκπαίδευση. Άρα ούτε TinyML σε AVR ούτε κατανεμημένη εκτέλεση μοντέλων είναι αυτοτελείς πρωτιές. Το NLP-BUS αξιολογεί μικρό μοντέλο πρόβλεψης συμπεριφοράς του διαύλου, όχι ισοδύναμο DNN.'
]
y=cols('XXXV. Έλεγχος πρωτοτυπίας και συναφών αρχιτεκτονικών',left,right)
y=para(c,'Πίνακας XLI. Συνοπτική αντιστοίχιση του εξετασθέντος τεχνικού πεδίου (—: δεν τεκμηριώνεται).',M,y,FW,cap)
y=wrap_table(y,[['Σύστημα','Πραγματική συνάφεια','Διαφορά από την πλήρη Α–ΣΤ'],['PJON [3,38]','Multi-master, software PHY σε ATmega· 1,97–3,34 kB/s αναφοράς','Ολοκληρωμένη συνεργασία/μνήμη/ML/OTA: —'],['Jacdac [4,39]','Αυτοαναγνώριση, υπηρεσίες, OTA· παραλλαγή PADAUK 64 B RAM','Ενιαίο σύνολο SRAM/CAS, ML, διάγνωση: —'],['TeenyLIME [36,37]','Κατανεμημένη κοινή μνήμη tuples','Byte blocks/CAS και η υπόλοιπη ενοποίηση: —'],['PLX [40]','Κατανεμημένη VM και ML· 20 kB RAM για VM + Net + ML, STM32','UART/mesh, όχι το ίδιο PHY ή όριο RAM'],['DDSNN [41]','Κατανεμημένο DNN, ESP32-S3 512 kB SRAM','Διαφορετικό ML, Wi-Fi και πολύ μεγαλύτερη μνήμη'],['PuneCon [42]','Εκτέλεση μοντέλου σε ATmega328P· 1,3 kB RAM','Συνεργασία/κοινή SRAM/OTA: —'],['TDMiL [43], SOS [44]','Κατανεμημένη μάθηση / δυναμική αναβάθμιση σε WSN','Πλήρης συνδυασμός Α–ΣΤ: —'],['NLP-BUS v28','Α–ΣΤ με τις επιφυλάξεις της επόμενης ενότητας','Πραγματικά τεκμήρια ανά λειτουργία, ίδιο πρωτότυπο']],[115,198,FW-313])
y=para(c,'Οι αναφερόμενες τιμές πόρων δεν είναι μετρήσεις ισοδύναμου έργου. Στο δικό μας v28 το static SRAM είναι 1.540 B για τους ιδιοκτήτες μνήμης και 1.631 B για τον Node3. Το ελάχιστο ελεύθερο περιθώριο στοίβας περιλαμβάνεται χωριστά στον Πίνακα XLII. Η μικρότερη υλοποίηση του Jacdac και το πιο σύνθετο ML των άλλων εργασιών αποκλείουν γενικούς ισχυρισμούς υπεροχής.',M,y,FW,body)
assert y>49,y
footer(41)
left=[
'<b>Προγενέστερη τεχνική πατεντών.</b> Τα US20010052056A1 [45] και US10031790B1 [46] περιγράφουν αντιστοίχως διαμοίραση μνήμης μέσω σειριακής διασύνδεσης και κατανεμημένο embedded σύστημα με δεδομένα, διάγνωση και ασφαλή ενημέρωση. Το US20150067119A1 [47] περιλαμβάνει προγραμματισμό μεταξύ κόμβων, ενώ US5579299A [48] μονοσύρματη επικοινωνία με διαιτησία. Το US20080256526A1 [49] περιγράφει ανάκτηση firmware από ομότιμη συσκευή. Το US5517015A [50] περιέχει ασφάλεια και αναγνώριση συσκευής πάνω σε 1-Wire με έναν master. Τα έγγραφα αυτά αναιρούν γενικούς ισχυρισμούς πρωτιάς για τις επιμέρους ιδέες. Δεν βρέθηκε σε αυτά το συγκεκριμένο σύνολο Α–ΣΤ υπό τον περιορισμό Α.',
'<b>Ουσιαστική τεχνική σύνδεση.</b> Οι υπηρεσίες χρησιμοποιούν κοινό PHY και ελεγχόμενη ταυτότητα συναλλαγής. Ο ιδιοκτήτης SRAM αποφασίζει μία CAS, ο requester ελέγχει ticket/operation ID και επανελέγχει την κατάσταση όταν λείπει ACK. Ο παρατηρητής καταγράφει το ίδιο φυσικό δίκτυο, με χρονική αναφορά RTC. Η συντήρηση περιορίζει ανταγωνιστική κίνηση με lease και επαναφέρει τις υπηρεσίες μετά την OTA. Έτσι η συνεισφορά δεν είναι μόνο κατάλογος ανεξάρτητων αλγορίθμων: αφορά τη συνύπαρξη και την αλληλεπίδραση σε περιορισμένους πόρους.'
]
right=[
'<b>Ελεγχόμενη διατύπωση πρωτοτυπίας.</b> Στο σύνολο των εξετασθέντων πηγών έως 26.12.2026 δεν εντοπίστηκε πλήρως αντίστοιχη, δημοσιευμένη και πειραματικά επαληθευμένη αρχιτεκτονική Α–ΣΤ σε AVR με μόλις 2 KiB SRAM ανά κόμβο και μία κοινή γραμμή δεδομένων. Η εργασία τεκμηριώνει τον συγκεκριμένο συνδυασμό και τους μετρημένους συμβιβασμούς του. Δεν αποδεικνύει παγκόσμια χρονική προτεραιότητα, πατέντα, ούτε υπεροχή σε κάθε κριτήριο.',
'<b>Αποτελέσματα που στηρίζουν τη διατύπωση.</b> Τα στοιχεία του Πίνακα XLII προέρχονται από διαφορετικά, ρητώς προσδιορισμένα πειράματα. Το τελικό v28 150λεπτο δεν εκτέλεσε OTA ή διαρκείς CAS. Οι OTA, οι ανταγωνιστικές εγγραφές και οι μετρήσεις TinyML έχουν δικά τους δεδομένα. Τα δύο κόμβοι αποθήκευσης και ο ψηφιακός παρατηρητής λειτουργούν στο ίδιο πρωτότυπο. Η δημοσιευόμενη έκδοση έχει 85/85 offline Python tests, χωρίς να εξισώνονται με φυσικά πειράματα.',
'<b>Όρια.</b> Οι τρεις κόμβοι δεν αποδεικνύουν κλιμάκωση. Η SRAM δεν είναι ενιαίος φυσικός χώρος ή cache-coherent. Δεν επιβεβαιώθηκε υπεροχή TinyML έναντι κανόνα, ούτε αναλογική πιστοποίηση του D8. Οι έξι από εννέα διαδρομές Stage 1 και η ανάκτηση μεταξύ σελίδων Flash δεν εγγυώνται κάθε περίπτωση διακοπής.'
]
y=cols('XXXVI. Τεκμήρια της συνεισφοράς και όρια ισχυρισμού',left,right)
y=para(c,'Πίνακας XLII. Ερευνητικές απαιτήσεις και υφιστάμενες μετρήσεις που τις στηρίζουν.',M,y,FW,cap)
y=wrap_table(y,[['Απαίτηση','Επαληθευμένο αποτέλεσμα','Τεκμήριο / σελίδα'],['Α. Πόροι','2 KiB ανά MCU· ελάχιστο stack 286 B σε Node3','v28 / 36'],['Β. CPU/υπηρεσίες','16.962 peer εργασίες, 0 τελικές· αυτόματη αναγνώριση','v28 / 36, 10'],['Γ. SRAM και CAS','128 B, 124/124 read-only, 32/32 ενεργές μεταφορές, 24/24 CAS με έναν νικητή','v28 / 36–37'],['Δ. TinyML','960 αιτήματα, 0 τελικές απώλειες· όχι υπεροχή ML','E20 / 38'],['Ε. Διάγνωση/χρόνος','280 ανακτήσεις, 453/453 RTC καταστάσεις· πραγματικά frames έως 162 B','v28 / 36, 25–26'],['ΣΤ. OTA','207/207 σελίδες ανά διαδρομή εφαρμογής· ανάκτηση Stage 1 μεταξύ σελίδων','Πίνακας IX / 10']],[125,274,FW-399])
y=para(c,'Πίνακας XLIII. Αντιστοίχιση δημοσιευμένων τεχνικών εγγράφων πατεντών.',M,y,FW,cap)
y=wrap_table(y,[['Έγγραφο','Αντίστοιχη προγενέστερη ιδέα','Διακριτή υλοποίηση'],['US20010052056A1 [45]','Σειριακή διασύνδεση και κοινή μνήμη','Ειδικές πλακέτες/λογική μεταφοράς δεδομένων'],['US10031790B1 [46]','Κοινά δεδομένα, διάγνωση, ασφαλής αναβάθμιση','ECU/gateway και bulletin board'],['US20150067119A1 [47]','Προγραμματισμός μεταξύ κόμβων','State machines και ενδεικτικά BLE'],['US5579299A [48]','Διαιτησία σε κοινή γραμμή','J1850, ξεχωριστή λογική Link/IDR'],['US20080256526A1 [49]','Ομότιμη ανάκτηση firmware','Αποθήκευση εναλλακτικών εικόνων σε εξωτερική μνήμη'],['US5517015A [50]','1-Wire αναγνώριση και ασφαλής μνήμη','Ένας bus master, όχι αντίστοιχη CPU συνεργασία']],[139,182,FW-321])
y=para(c,'<b>Δήλωση χρήσης παραγωγικής AI.</b> Το ChatGPT/Codex χρησιμοποιήθηκε στην ανάπτυξη, στους ελέγχους, στην ανάλυση και στη συγγραφή, όπως εξηγείται στην ενότητα XXXIV. Δεν αποτελεί συγγραφέα. Η πειραματική προέλευση των δεδομένων και ο πηγαίος κώδικας παραμένουν ελέγξιμοι.',M,y,FW,body)
assert y>49,y
footer(42)

exec(compile((ROOT/'tools/render_architecture_e21.py').read_text(encoding='utf-8'), 'render_architecture_e21.py','exec'))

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
('PJON 13.1 (2db76ac). SoftwareBitBang reference source.','https://github.com/gioblu/PJON/blob/2db76ac20be37072920ee2c533292465e07f60cf/src/strategies/SoftwareBitBang/SoftwareBitBang.h'),
('Microsoft. Jacdac firmware for PADAUK.', 'https://github.com/microsoft/jacdac-padauk'),
('S. Bosse. A Distributed Virtual Machine for Mesh-Grid Sensor Networks. Algorithms 19(6), 445, 2026.', 'https://doi.org/10.3390/a19060445'),
('Y. Bolat et al. Decentralized Distributed Sequential Neural Networks Inference. Sensors 25(15), 4595, 2025.', 'https://doi.org/10.3390/s25154595'),
('Memory-Efficient Neural Network Deployment Methodology for Low-RAM Microcontrollers. PuneCon 2024.', 'https://doi.org/10.1109/PuneCon63413.2024.10895526'),
('TDMiL: Tiny Distributed Machine Learning for Microcontroller-Based Interconnected Devices. IEEE, 2024.', 'https://ieeexplore.ieee.org/document/10745482/'),
('C.-C. Han et al. A Dynamic Operating System for Sensor Nodes. MobiSys 2005.', 'https://static.usenix.org/events/mobisys05/tech/full_papers/han/han_html/index.html'),
('US20010052056A1. Novel multiprocessor distributed memory system. 2001.', 'https://patents.google.com/patent/US20010052056A1/en'),
('US10031790B1. Sharing information in a distributed framework. 2018.', 'https://patents.google.com/patent/US10031790B1/en'),
('US20150067119A1. Dynamic Programming and Control of Networked Sensors and Microcontrollers. 2015.', 'https://patents.google.com/patent/US20150067119A1/en'),
('US5579299A. Communications network, a dual mode data transfer system. 1996.', 'https://patents.google.com/patent/US5579299A/en'),
('US20080256526A1. Automated firmware restoration to a peer programmable hardware device. 2008.', 'https://patents.google.com/patent/US20080256526A1/en'),
('US5517015A. Communication module. 1996.', 'https://patents.google.com/patent/US5517015A/en')
]
c.setFont('Times-Bold',11.8);c.drawCentredString(W/2,H-51,'Βιβλιογραφία')
# Link texts are compact, full URLs are visible in docs/BIBLIOGRAPHY_GR.md.
for start,end,x in [(0,25,M),(25,50,M+CW+G)]:
 y=H-72
 for i in range(start,end):
  entry=refs[i];text=f'[{i+1}] {html.escape(entry[0])}'
  for j,u in enumerate(entry[1:],1):text+=f' <link href="{html.escape(u,quote=True)}" color="#31556c">[{j if len(entry)>2 else "Πηγή"}]</link>'
  y=para(c,text,x,y,CW,ref,6.0)
 assert y>49,(start,y)
footer(45);c.save()
supp=fitz.open(stream=buf.getvalue(),filetype='pdf');doc.insert_pdf(supp,links=True)

def polish_document(doc):
 import statistics
 def clean(t):return re.sub(r'\s+',' ',t).strip()
 # Page number, original paragraph anchor, revised wording; None preserves untouched prose after targeted replacements.
 edits=[
(1,'Περίληψη.','<b>Περίληψη.</b> Παρουσιάζεται το NLP-BUS, μια αρχιτεκτονική χαμηλού κόστους που επιτρέπει σε μικροελεγκτές να αναγνωρίζουν τις λειτουργίες τους, να συνεργάζονται αυτόνομα και να ελέγχουν την επικοινωνία τους. Συνδυάζει μονοσύρματο δίαυλο πολλαπλών πομπών (multi-master), τοπική εκτέλεση TinyML, κατανομή εργασιών, κοινή ώρα, ψηφιακή καταγραφή παλμών και αναβάθμιση με έλεγχο γνησιότητας μέσω της ίδιας γραμμής.'),
(1,'Το πρωτότυπο υλοποιήθηκε','Το πρωτότυπο υλοποιήθηκε σε τρεις ATmega328P/PB (16 MHz, 2 KiB SRAM). Η τελική δοκιμή v28 (9.000 s) κατέγραψε 23.652 συναλλαγές με τον υπολογιστή και τον δίαυλο, 16.962 εργασίες μεταξύ κόμβων, 280 ανακτήσεις D8, 0 τελικές απώλειες και 0 ανιχνευμένες επανεκκινήσεις. Επαληθεύτηκαν 128 B κοινόχρηστης SRAM σε δύο κόμβους, 124/124 έλεγχοι ακεραιότητας και 151/151 έγκυρα δείγματα RTC (453/453 καταστάσεις).'),
(1,'1. Αυτοπεριγραφή και επιλογή','<b>1.</b> Αυτόματη αναγνώριση και επιλογή λειτουργίας χωρίς προκαθορισμένο πίνακα διευθύνσεων.<br/><b>2.</b> Αυτόνομη συνεργασία CPU και κατανεμημένη κοινόχρηστη SRAM με epoch/version/CAS.<br/><b>3.</b> OTA με έλεγχο γνησιότητας, αποκατάσταση επικοινωνίας και κοινή ώρα.<br/><b>4.</b> Καταγραφή παλμών και πλήρης αποκωδικοποίηση πακέτων έως 162 B.<br/><b>5.</b> Μέτρηση χρήσης Flash/SRAM και αποτυχιών πριν και μετά τις επαναλήψεις.'),
(1,'Η απευθείας σύνδεση','Η εκτέλεση εντολών υψηλού επιπέδου στο πραγματικό υλικό απαιτεί αναγνώριση λειτουργιών, τοπική εκτέλεση, παρατήρηση σφαλμάτων και αυτόματη αποκατάσταση. Το ερώτημα είναι αν αυτές οι λειτουργίες μπορούν να συνυπάρχουν σε ένα μικρό δίκτυο AVR, όχι μόνο αν ένας δίαυλος μεταφέρει δεδομένα.'),
(2,'Το CRC διαπιστώνει','Ο έλεγχος CRC εντοπίζει αλλοιώσεις, αλλά δεν διορθώνει bits. Η ακεραιότητα του πακέτου και η ολοκλήρωση της εργασίας εφαρμογής είναι διαφορετικά πράγματα: μια αποτυχημένη πρώτη μετάδοση μπορεί να επαναληφθεί. Καταγράφονται χωριστά η αιτία, οι επαναλήψεις και το τελικό αποτέλεσμα.'),
(3,'Παράδειγμα σημασιολογικής επιλογής','Παράδειγμα αυτόματης επιλογής συσκευής: αίτημα εγγραφής στην I²C LCD αντιστοιχεί στη μοναδική έτοιμη υπηρεσία lcd.16x2 με kind=2. Αν υπάρχουν περισσότεροι κατάλληλοι κόμβοι, απαιτείται ρητή επιλογή.'),
(3,'Σε σφάλμα στάθμης','Σε σφάλμα στάθμης κατά την εκπομπή, το φυσικό επίπεδο (PHY) ελευθερώνει αμέσως τη γραμμή. Το πλαίσιο διατηρείται και επαναμεταδίδεται μετά από ψευδοτυχαία καθυστέρηση 2–13 ms, έως πέντε προσπάθειες. Σε εσφαλμένο stop bit απορρίπτεται το byte, σε εσφαλμένο CRC το πλαίσιο δεν προωθείται. Η αποκατάσταση γίνεται με επαναμετάδοση, όχι με διόρθωση αλλοιωμένων bits.'),
(4,'Το timeout αφορά','Το χρονικό όριο αφορά την εργασία εφαρμογής, ενώ μια σύγκρουση στο φυσικό επίπεδο έχει ξεχωριστές προσπάθειες. Οι μετρητές peer_sent, completed, failed και retries ελέγχουν την παράδοση, όχι μόνο τις εκπομπές. Η περιοδική ανάθεση και η αναμονή δεν διακόπτουν τη λειτουργία LED/οθόνης. Δεν απαιτείται συνεχής εντολή από τον υπολογιστή.'),
(5,'Χωρίς νέα αντιστοιχισμένα μηνύματα','Χωρίς νέα μηνύματα συγχρονισμού, ο δέκτης διατηρεί την τελευταία αναφορά ώρας (holdover) μετά τα 3,5 s, και τη θεωρεί μη έγκυρη μετά τα 15 s. Καταγράφονται ποιότητα και ηλικία. Η LCD δείχνει ώρα Ελλάδας EET/EEST και θερμοκρασία RTC (όχι βαθμονομημένη θερμοκρασία χώρου), αλλιώς ένδειξη μη διαθεσιμότητας.'),
(6,'Η επιλογή ήταν διωνυμική','Επιλέχθηκε διωνυμική λογιστική παλινδρόμηση [16] αντί βαρύτερου νευρωνικού δικτύου, επειδή απαιτείται εκτίμηση της πιθανότητας επιτυχίας σύνδεσης σε 2 KiB SRAM. Ο υπολογιστής εκτιμά δύο παραμέτρους από πραγματικά πακέτα, με κανονικοποίηση της κλίσης. Στους ATmega εκτελείται μόνο το μοντέλο πρόβλεψης σε σταθερό σημείο Q8.'),
(6,'Η είσοδος είναι ο προτεινόμενος','Η είσοδος είναι ο προτεινόμενος ρυθμός r, όχι μέτρηση τάσης. Ένας κόμβος μπορεί να αναθέσει την πρόβλεψη σε άλλον. Ο δεύτερος επιστρέφει πρόβλεψη και κύκλους εκτέλεσης. Ο υπολογιστής επιλέγει τη χαμηλότερη συμβατή σύσταση των κόμβων και ελέγχει τη λειτουργία με πραγματικές μεταδόσεις. Η πρόβλεψη δεν εγγυάται την παράδοση.'),
(8,'Η ολοκλήρωση TX στον Node1','Η ολοκλήρωση της εκπομπής στον Node1 συνδέθηκε με UTC 14:42:55.859, 14:42:56.328 και 14:42:56.786 για τα τρία νέα πλαίσια. Η κοινή ώρα αντιστοιχεί στο συμβάν λογισμικού, ενώ οι διαφορές μεταξύ ακμών μετρήθηκαν από τον τοπικό Timer1. Έτσι συνδέονται οι κυματομορφές με συμβάντα επικοινωνίας, χωρίς να συγχέεται ο κοινός χρόνος με την ανάλυση του input capture.'),
(9,'Σε 14 holdover τριάδες','Σε 14 τριάδες δειγμάτων κατά την προσωρινή διατήρηση της τελευταίας ώρας, η διάμεση απόκλιση ήταν 78,5 ms και η μέγιστη 88 ms. Όταν η ώρα έπαψε να είναι έγκυρη, η LCD έδειξε ένδειξη μη διαθεσιμότητας. Με την επιστροφή της πηγής επανήλθαν ώρα και θερμοκρασία.'),
(11,'Ο τελικός έλεγχος προαπαιτούσε','Τα κριτήρια ήταν τουλάχιστον 150 λεπτά, 90% έγκυρα δείγματα, μηδέν τελικές απώλειες/απορρίψεις, σταθεροί ρυθμοί 48 kbit/s και 500 kbaud, ενεργές υπηρεσίες, έγκυρο RTC και ελεύθερο περιθώριο στοίβας ≥200 B. Ελέγχθηκαν χωριστά οι αποτυχίες εφαρμογής και τα σφάλματα CRC, stop bit ή σύγκρουσης.'),
(13,'AB/BA (70 αναθέσεις)','AB/BA (70 αναθέσεις): p=0,0286. Με οκτώ ζεύγη παραμένει ουσιαστική στατιστική αβεβαιότητα. Στο Α χάθηκε ένα αίτημα εφαρμογής. Δεν αποδείχθηκε αιτιώδης σχέση με τελικές απώλειες ή συγκεκριμένο ηλεκτρικό σφάλμα.'),
(20,'Η μνήμη είναι λογικά κοινή','Η κοινόχρηστη SRAM κατανέμεται σε δύο φυσικά ξεχωριστούς κόμβους. Ο Node1 και ο Node2 διαθέτουν από δύο περιοχές των 32 B, συνολικά 128 B. Κάθε διεύθυνση περιλαμβάνει UID κόμβου, αριθμό περιοχής και μετατόπιση. Ο Node3 παραμένει παρατηρητής για να διατηρήσει τη διαθέσιμη μνήμη του καταγραφικού.'),
(21,'γνωστοποίηση mem.shared','Η υπηρεσία mem.shared αναφέρει τη χωρητικότητα. Μόνο η ορισμένη'),
(21,'περιοχή είναι προσπελάσιμη','περιοχή μνήμης είναι προσβάσιμη, όχι αυθαίρετες διευθύνσεις SRAM.'),
(27,'48 kbit/s D8, έως 162 B καταγραφή','48 kbit/s D8, καταγραφή έως 162 B, 128 B κοινόχρηστης SRAM, RTC, TinyML, OTA. Node1/2 SRAM 1.501 B, Node3 1.618 B.'),
(27,'Η συνεισφορά είναι η συνύπαρξη','Η συνεισφορά είναι η συνεργασία των CPU, η κατανεμημένη κοινόχρηστη SRAM με epoch/version/CAS, η διάγνωση και η ανάκτηση στο ίδιο δίκτυο τριών ATmega.'),
(27,'Λογική μνήμη: ιδιοκτήτες / έλεγχοι','<b>Κοινόχρηστη SRAM: κόμβοι / έλεγχοι</b>'),
(29,'Γ. Λογική κοινή SRAM','<b>Γ. Κατανεμημένη κοινόχρηστη SRAM.</b> Η επέκταση SM_JOB_CTL χρησιμοποιεί 32-bit operation_id μαζί με το ticket. 4/4 απευθείας αντιγραφές σε δύο κατευθύνσεις με ακριβή δεδομένα και version+1· 4/4 παρωχημένες CAS απορρίφθηκαν. Οι τέσσερις αρχικές περιοχές αποθηκεύτηκαν και αποκαταστάθηκαν, με νέες epochs μετά την OTA. Αν χαθεί το ACK και δεν είναι γνωστό ποιος έγραψε, ο υπολογιστής δηλώνει αβεβαιότητα, όχι επιτυχία.'),
(29,'Β. Συνεργασία CPU και χρονισμός','<b>Β. Συνεργασία CPU και χρονισμός.</b> Οι δύο αναγνώσεις TCNT1 έγιναν ατομικές μέσω ATOMIC_BLOCK. Οι διακοπές δεν απενεργοποιούνται σε όλη τη διάρκεια της πρόβλεψης. Σε 9/9 αντιστοιχισμένες μετρήσεις ο ίδιος κόμβος και ρυθμός έδωσαν ακριβώς ίδια πρόβλεψη. Διάμεσος 163 κύκλοι τοπικής και 163 κύκλοι απομακρυσμένης εκτέλεσης, διάμεσος χρόνου επικοινωνίας 16 ms. Ο χρόνος μεταφοράς υπερβαίνει τον καθαρό υπολογισμό· δεν αποδείχθηκε επιτάχυνση.'),
(34,'4. Ολοκληρωμένη σύγκριση','<b>4. Ολοκληρωμένη σύγκριση.</b> 32/32 ομάδες μετρήσεων, 384 αιτήματα ανά σκέλος. 16/16 ζεύγη με ίδια απόφαση αναμονής, 0/16 με διαφορετική. Αστοχίες πρώτης προσπάθειας 3/0, τελικές 0/0. Μετρήθηκαν RTT από την πρώτη εκπομπή έως την έγκυρη απάντηση, χωριστά η καθυστέρηση προγραμματισμού, ο ρυθμός αιτημάτων και ο ωφέλιμος ρυθμός μεταφοράς. Όταν οι αποφάσεις ήταν ίδιες, δεν προκύπτει αιτιώδες όφελος.'),
(38,'6. E20: σχεδιασμός.','<b>6. E20: σχεδιασμός.</b> 12 ζεύγη στα 48 kbit/s με slot 40 ms, 8 στα 52 kbit/s με slot 150 ms. Κοινά 8 warmup, 24 αιτήματα των 48 B ανά σκέλος, ισορροπία σειράς. Frozen ML και κανόνας αποφασίζουν πριν από κάθε ζεύγος, frozen Beta πρόβλεψη χωριστά. 20 ζεύγη, 40 σκέλη, 960 αιτήματα, 0 τελικές απώλειες.'),
(36,'1. Διάταξη και κριτήρια','<b>1. Διάταξη και κριτήρια.</b> Ίδια v28 στους τρεις ATmega, 48 kbit/s D8 και 500 kbaud USB, RTC, συνεργασία κόμβων, LED και LCD ενεργά. 9.000 s, 151/151 έγκυρα δείγματα ανά 60 s. Νέα ανεξάρτητη δοκιμή, όχι τα προηγούμενα 150λεπτα άλλων εκδόσεων. Κριτήρια απόρριψης: τελική απώλεια, επανεκκίνηση ή αλλαγή συνεδρίας, μη έγκυρο RTC/LCD ή ελεύθερη στοίβα κάτω από 200 B.'),
]
 work={}
 for page_no,anchor,wording in edits:
  page=doc[page_no-1]
  blocks=[b for b in page.get_text('dict')['blocks'] if b.get('type')==0]
  matches=[]
  for b in blocks:
   t=clean(' '.join(sp['text'] for l in b['lines'] for sp in l['spans']))
   if t.startswith(anchor):matches.append(b)
  assert len(matches)==1,(page_no,anchor,len(matches))
  b=matches[0];x0,y0,x1,y1=b['bbox'];line_list=b['lines'];sizes=[sp['size'] for l in line_list for sp in l['spans'] if sp['text'].strip()];size=statistics.median(sizes)
  # Body reflow stays within its old rectangle. Single labels may use the remaining clear space in their column.
  width=(x1-x0)+1
  if page_no==27 and anchor.startswith('Λογική μνήμη'):width=245
  if len(line_list)>1:
   ys=[l['bbox'][1] for l in line_list];leading=statistics.median([v-u for u,v in zip(ys,ys[1:]) if v-u>1])
  else:leading=size*1.12
  style=ParagraphStyle('Polish',fontName='Times',fontSize=size,leading=leading,alignment=TA_JUSTIFY if len(line_list)>1 else TA_LEFT)
  pp=Paragraph(wording,style);_,ht=pp.wrap(width,1000);avail=y1-y0+max(2.4,leading-size)+1
  if ht>avail:
   # Use the old font size where possible; very small leading correction only, not a font/format redesign.
   style.leading*=avail/ht; pp=Paragraph(wording,style);_,ht=pp.wrap(width,1000)
  assert ht<=avail+.1 and style.leading>=size*1.02,(page_no,anchor,size,style.leading,ht,avail)
  work.setdefault(page_no,[]).append((fitz.Rect(x0-.15,y0-.15,x1+.15,y1+.15),pp,x0,H-y0+1-ht))
 # Share font subsets across all amended pages, keeping the PDF compact.
 stream=io.BytesIO();cv=canvas.Canvas(stream,pagesize=A4,pageCompression=1)
 for page_no,items in work.items():
  for rect,pp,x,y in items:pp.drawOn(cv,x,y)
  cv.showPage()
 cv.save();od=fitz.open(stream=stream.getvalue(),filetype='pdf')
 for j,(page_no,items) in enumerate(work.items()):
  page=doc[page_no-1]
  for rect,_,_,_ in items:page.add_redact_annot(rect,fill=(1,1,1))
  page.apply_redactions(images=0,graphics=0,text=0)
  page.show_pdf_page(page.rect,od,j,overlay=True)
 od.close()
 print('Language edits:',len(edits),'paragraphs')

polish_document(doc)
doc.set_metadata({**doc.metadata,'title':'NLP-BUS (Neural Language Protocol Bus): Αυτόνομο δίκτυο μικροελεγκτών 8-bit χαμηλού κόστους με κατανεμημένες υπηρεσίες CPU, τοπικό TinyML, κοινόχρηστη SRAM και αυτοδιάγνωση','author':'Georgios Kourtidis','subject':'Αρχιτεκτονική, μετρήσεις και αξιολόγηση NLP-BUS 2.1.0 / v28'})
doc.save(a.output,garbage=4,deflate=True);doc.close()
d=fitz.open(a.output)
assert len(d)==45 and 'Βιβλιογραφία' in d[-1].get_text()
assert 'NLP_BUS_Research_Analysis_GR.pdf' not in '\n'.join(x.get_text() for x in d)
print('Unified report:',len(d),'pages; original technical content preserved, non-duplicated complement and one bibliography')

