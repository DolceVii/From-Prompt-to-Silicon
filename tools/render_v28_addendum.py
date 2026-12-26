
from pathlib import Path
import json,io,fitz,argparse,statistics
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
d=json.loads((D/'NLP_BUS_E11_E13_Validation_20261226.json').read_text(encoding='utf-8'))
W,H=A4;M=45;G=13;CW=(W-M*2-G)/2
for n,f in [('Times','times.ttf'),('Times-Bold','timesbd.ttf')]:pdfmetrics.registerFont(TTFont(n,str(Path('C:/Windows/Fonts')/f)))
pdfmetrics.registerFontFamily('Times',normal='Times',bold='Times-Bold')
body=ParagraphStyle('Body',fontName='Times',fontSize=10.4,leading=12.8,alignment=TA_JUSTIFY)
hd=ParagraphStyle('Heading',parent=body,fontName='Times-Bold',fontSize=11.8,leading=14,alignment=TA_LEFT)
cap=ParagraphStyle('Caption',parent=body,fontSize=8.6,leading=10.5,alignment=TA_LEFT)
p=argparse.ArgumentParser();p.add_argument('--report',type=Path,default=D/'NLP_BUS_Experimental_Report_20261225.pdf');args=p.parse_args()
src=fitz.open(args.report);assert 'Βιβλιογραφία' in src[-1].get_text();assert 'v28. Ταυτότητα' not in src[-2].get_text()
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
def figure(y,n,caption):
 im=ImageReader(str(D/n));iw,ih=im.getSize();width=W-2*M;height=width*ih/iw
 if y-height<82:height=y-82;width=height*iw/ih
 assert y-height>62 and height>0
 c.drawImage(im,M+(W-2*M-width)/2,y-height,width=width,height=height);return para(caption,M,y-height-4,W-2*M,cap,6)
def footer(page):
 c.setStrokeColor(colors.HexColor('#888888'));c.setLineWidth(.3);c.line(M,42,W-M,42);c.setFont('Times',8);c.drawString(M,29,'NLP-BUS  |  Πειραματική αναφορά  |  26.12.2026');c.drawRightString(W-M,29,str(page));c.showPage()
def fm(v):return str(v).replace('.',',')
rh=d['copy_summary']['host'];rp=d['copy_summary']['peer'];oh=d['optimized_copy_summary']['host'];op=d['optimized_copy_summary']['peer'];cpu=d['cpu_summary'];s=d['short_stability'];poll=d['poll_summary'];cli=d['cli_wait']
left=[
 '<b>1. Διόρθωση E11.</b> Το SM_REQ v2 μεταφέρει operation ID 32-bit μετά το σώμα και η απάντηση το επιστρέφει με replay flag. Host: action, UID, ticket, operation ID, μήκος και CRC. Το SM_JOB_CTL επιστρέφει query nonce, η peer read απάντηση ελέγχεται έναντι του operation ID και του αρχικού scope. Η τελευταία επιτυχής CAS διατηρεί ακριβή ταυτότητα, block/offset/length και ελέγχει τα bytes/version πριν επαναλάβει ACK. Η επόμενη επιτυχής εγγραφή εκτοπίζει την cache. Κόστος 22 B στατικής SRAM (1.540 B memory owners).',
 '<b>2. Πραγματικές αρνητικές δοκιμές.</b> Αποκρύφθηκε εσκεμμένα από τον host μία πραγματική CRC-valid CAS απάντηση ανά memory owner. 2/2 ακριβή replay ACK, μία μόνο αύξηση version. Ίδιο ID με διαφορετικό payload, stale version και λάθος epoch απορρίφθηκαν. Με εκτόπιση cache, read-back επιβεβαίωσε κατάσταση, όχι writer (OUTCOME_UNKNOWN). Ίδιο peer request επέστρεψε ίδιο ticket/version· μεταλλαγμένο σώμα ίδιο ID απορρίφθηκε. Δεν έγινε ηλεκτρική έγχυση σφάλματος.',
 '<b>3. Όρια επέμβασης.</b> Η ρίζα OTA διατηρεί Chaskey-12 για manifest/page/image. CRC/UID/transaction IDs των runtime εντολών δεν αποτελούν MAC. Έμπιστος φυσικός δίαυλος. Το ιδιωτικό issuer ledger αποτρέπει διαφορετική εικόνα ίδιας έκδοσης μέσω του CLI (padded bytes+length hash, ανά UID/region/version). Δεν είναι αμετάβλητο απέναντι σε κάτοχο κλειδιού/PC.'
]
right=[
 '<b>4. Αντιστοιχισμένο SRAM workload.</b> Οκτώ ζεύγη 32 B, ανά δύο κατευθύνσεις και δύο blocks, εναλλασσόμενη σειρά. Host read+CAS έναντι peer read+local CAS. Ίδια δεδομένα/αρχική τιμή στόχου και τελική επαλήθευση. 8/8 και στις δύο διαδρομές, μία αύξηση έκδοσης. Χρόνος από host start μέχρι read-back, όχι μόνο airtime. 256 χρήσιμα bytes ανά τρόπο. Host TX και παρατηρημένες memory replies, όχι συνολική κυκλοφορία D8.',
 f'<b>5. Ίδιο έργο CPU.</b> Οκτώ είσοδοι TinyML (12–64 kbit/s) εκτελέστηκαν τοπικά στον Node1, host-mediated στον Node2 και Node1→peer Node2: 8/8 ταυτόσημα αποτελέσματα. Διάμεσο cycles {fm(cpu["local_cycles"]["median"])}/{fm(cpu["host_remote_cycles"]["median"])}/{fm(cpu["peer_worker_cycles"]["median"])}. Διάμεσος RTT {fm(cpu["local_host_rtt_ms"]["median"])}/{fm(cpu["host_remote_rtt_ms"]["median"])}/{fm(cpu["peer_dispatch_rtt_ms"]["median"])} ms αντίστοιχα. Peer RTT dispatch→result, όχι 500 ms προγραμματισμένη αναμονή.',
 '<b>6. Ακεραιότητα και εγκατάσταση.</b> 621/621 σελίδες OTA v28. Stage 0/1 αμετάβλητα, trace HEX Node3 ακριβώς ίδιο. Τέσσερα SRAM blocks διατηρήθηκαν κατά OTA και αποκαταστάθηκαν μετά τις προσωρινές εγγραφές. Η περιοδική peer εργασία Node1 επανήλθε στην αρχική διαμόρφωση, με εσκεμμένη επανεκκίνηση μετρητών.'
]
y=cols('Παράρτημα: v28. Ταυτότητα συναλλαγών και αντιστοιχισμένη συνεργασία',left,right)
rows=[['Μέγεθος (8 ζεύγη)','Host αρχικό','Peer αρχικό','Host επανάληψη','Peer 100 ms'],['Διάμεσος χρόνος (ms)',fm(rh['latency_ms']['median']),fm(rp['latency_ms']['median']),fm(oh['latency_ms']['median']),fm(op['latency_ms']['median'])],['P95 nearest rank (ms)',fm(rh['latency_ms']['p95_nearest_rank']),fm(rp['latency_ms']['p95_nearest_rank']),fm(oh['latency_ms']['p95_nearest_rank']),fm(op['latency_ms']['p95_nearest_rank'])],['Useful B/s',fm(rh['aggregate_useful_goodput_Bps']),fm(rp['aggregate_useful_goodput_Bps']),fm(oh['aggregate_useful_goodput_Bps']),fm(op['aggregate_useful_goodput_Bps'])],['Host TX bytes',rh['host_tx_bytes'],rp['host_tx_bytes'],oh['host_tx_bytes'],op['host_tx_bytes']]]
y=table(y,rows,[141,91,91,91,W-2*M-414])
y=figure(y,'NLP_BUS_v28_Collaboration_20261226.png','Σχ. 47. Ίδια δεδομένα SRAM ανά ζεύγος, αρχική και επαναληπτική δοκιμή με διαφορετικό polling· RTT των ίδιων εισόδων CPU.')
assert y>48,y;footer(pos+1)
left=[
 f'<b>7. Διερεύνηση επαναλήψεων.</b> Το peer Node2→Node1 χρειαζόταν δύο απόπειρες (και στη v25). Σε τέσσερα ζεύγη με ενεργό Node3, η γρήγορη τηλεμετρία 25 ms έδωσε {poll["fast_poll"]["first_attempt"]}/4 ολοκληρώσεις πρώτης απόπειρας έναντι {poll["quiet350"]["first_attempt"]}/4 με αρχική σιωπή 350 ms. {poll["fast_poll"]["observed_exact"]}/4 και {poll["quiet350"]["observed_exact"]}/4 ακριβείς SM_RESULT 77 B με CRC. Συσχέτιση με polling, όχι αποδεδειγμένη ηλεκτρική αιτία.',
 f'<b>8. Βελτίωση host.</b> wait_job/wait_copy: αρχική σιωπή 100 ms, status ανά 100 ms, ίδια ταυτότητα, χωρίς επανάληψη mutation. Επαναληπτικά 8 ζεύγη με ίδια δεδομένα/σειρά: {op["first_attempt"]}/8 πρώτη απόπειρα peer, {oh["first_attempt"]}/8 host. Διάμεσος peer {fm(rp["latency_ms"]["median"])} → {fm(op["latency_ms"]["median"])} ms. Το sm-copy --wait-copy ελέγχθηκε από πραγματικό CLI: {cli["attempts"]} απόπειρες, {fm(cli["elapsed_ms"])} ms mailbox, ακριβής κατάσταση και επαναφορά bytes.'
]
right=[
 '<b>9. Ανταγωνιστικές εγγραφές.</b> 8/8 συγκρούσεις host+peer με ίδιο CAS version: ένας μόνο νικητής (8 host), μία αύξηση έκδοσης, ακριβή bytes. Με ελεγχόμενες καθυστερήσεις 0/100/300/650 ms και δύο κατευθύνσεις, 8/8 ένας νικητής· 2/2 host στα 0 ms και 6/6 peer στις μεγαλύτερες καθυστερήσεις. Όχι εκτίμηση γενικής fairness ούτε κοινή φυσική RAM.',
 f'<b>10. Καταγραφή και τελικός έλεγχος.</b> {sum(x.get("exact",False) for x in d["peer_packet_metadata"])}/{len(d["peer_packet_metadata"])} ακριβές peer SM_REQ (41 B, CRC). Διευθύνσεις UID και raw addressed bytes ιδιωτικά. 2/3 πρώτες broadcast λήψεις και 1/1 νέα SRAM. {fm(s["duration_s"])} s: {s["host_received"]} host, {s["peer_completed"]} peer, {s["host_recovered"]} ανακτήσεις, {s["host_final_losses_delta"]} τελικές απώλειες και {s["resets_detected"]} ανιχνευμένες επανεκκινήσεις. min watermark {s["min_stack_gap"]} B. 77 Python, 8 C, 6 HEX. Δεν δοκιμάστηκε κακόβουλος συμμετέχων.'
]
y=cols('Παράρτημα v28 (συνέχεια): ανάκτηση, polling, ανταγωνισμός και παλμοί',left,right)
rows=[['Ζεύγος','Host αρχικό ms','Peer αρχικό ms','Host νέο ms','Peer νέο ms']]
for a,b in zip(d['copy_pairs'],d['optimized_copy_pairs']):
 def val(pair,mode):return fm(round(next(z['elapsed_ms'] for z in pair['runs'] if z['mode']==mode),1))
 rows.append([a['pair']+1,val(a,'host'),val(a,'peer'),val(b,'host'),val(b,'peer')])
y=table(y,rows,[65,110,110,110,W-2*M-395])
y=figure(y,'NLP_BUS_v28_Waveforms_20261226.png','Σχ. 48. Νέες πραγματικές broadcast ακμές D8 με έγκυρο CRC. Διακριτός έλεγχος φυσικής λειτουργίας μετά τις συναλλαγές, όχι οι παλμοί των ιδιωτικών addressed CAS/peer πακέτων.')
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
out=args.report.with_suffix('.tmp.pdf');src.save(out,garbage=4,deflate=True);src.close();out.replace(args.report)
v=fitz.open(args.report);assert 'Ταυτότητα συναλλαγών' in v[-3].get_text() and 'Βιβλιογραφία' in v[-1].get_text()
print('Pages',len(v))
