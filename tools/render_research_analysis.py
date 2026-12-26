from pathlib import Path
import json,re,html,bisect,math,io,sys,statistics
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.enums import TA_LEFT,TA_CENTER,TA_JUSTIFY
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph,Table,TableStyle,Preformatted,Spacer,Flowable
from reportlab.graphics.shapes import Drawing,Rect,Line,String,PolyLine,Circle
from reportlab.pdfgen import canvas
import fitz
import argparse
parser=argparse.ArgumentParser(description='Offline τεχνική σύνθεση NLP-BUS από δημοσιευμένα δεδομένα. Δεν χρησιμοποιεί το hardware.')
parser.add_argument('--output',type=Path)
parser.add_argument('--source',type=Path)
parser.add_argument('--qa',action='store_true')
args=parser.parse_args()
ROOT=Path(__file__).resolve().parents[1];D=ROOT/'docs';B=ROOT/'build'/'research_render';B.mkdir(parents=True,exist_ok=True)
src=args.source or D/'NLP_BUS_Research_Analysis_GR.md';out=args.output or B/'NLP_BUS_Research_Analysis_GR.pdf'
public=json.loads((D/'NLP_BUS_Research_Results_20261226.json').read_text(encoding='utf-8-sig'))
E1=public['E1_rtc_ablation'];E4=public['E4_peer_ablation'];E2=public['E2R_load'];F=public['final_integrated_150min'];Wdata=json.loads((D/'NLP_BUS_Waveforms_Recovery_20261226.json').read_text(encoding='utf-8'));waves=Wdata['verified_broadcasts'];frags=Wdata['fragments'];ret=Wdata['response_trials']['return48k'][0]['attempts'];fail=Wdata['response_trials']['52k'][-1]['attempts']
WIN=Path('C:/Windows/Fonts');LIN=Path('/usr/share/fonts/truetype/liberation2');font_dir=WIN if WIN.exists() else LIN
for name,win,lin in [('Times','times.ttf','LiberationSerif-Regular.ttf'),('Times-Bold','timesbd.ttf','LiberationSerif-Bold.ttf'),('Times-Italic','timesi.ttf','LiberationSerif-Italic.ttf')]:
 pdfmetrics.registerFont(TTFont(name,str(font_dir/(win if WIN.exists() else lin))))
pdfmetrics.registerFontFamily('Times',normal='Times',bold='Times-Bold',italic='Times-Italic')
W,H=A4;M=40;G=13;FW=W-2*M;CW=(FW-G)/2;TOP=H-44;BOTTOM=54
body=ParagraphStyle('Body',fontName='Times',fontSize=10.4,leading=12.8,alignment=TA_JUSTIFY,spaceAfter=5)
heading=ParagraphStyle('Heading',parent=body,fontName='Times-Bold',fontSize=11.8,leading=14,spaceBefore=6,spaceAfter=4,keepWithNext=True,alignment=TA_LEFT)
caption=ParagraphStyle('Caption',parent=body,fontSize=8.6,leading=10.5,alignment=TA_LEFT,spaceAfter=5)
cell=ParagraphStyle('Cell',fontName='Times',fontSize=8.8,leading=10.7,alignment=TA_LEFT);headcell=ParagraphStyle('HeadCell',parent=cell,fontName='Times-Bold');code=ParagraphStyle('Code',fontName='Courier',fontSize=8.25,leading=10.3,spaceAfter=0)
refstyle=ParagraphStyle('Ref',parent=body,fontSize=8.9,leading=10.6,alignment=TA_LEFT,leftIndent=12,firstLineIndent=-12,spaceAfter=3)
esc=lambda t:html.escape(t,quote=False)
def inline(t):
 return re.sub(r'\*\*(.+?)\*\*',r'<b>\1</b>',esc(t)).replace(chr(96),'')
co=canvas.Canvas(str(out),pagesize=A4,pageCompression=1);co.setTitle('NLP-BUS: Αυτόνομο δίκτυο 8-bit μικροελεγκτών');co.setAuthor('Georgios Kourtidis');pg=1;y=TOP
log=[]
def foot():
 global pg,y
 co.setStrokeColor(colors.HexColor('#888888'));co.setLineWidth(.3);co.line(M,42,W-M,42);co.setFont('Times',8);co.setFillColor(colors.black);co.drawString(M,29,'NLP-BUS | Επιστημονική τεχνική τεκμηρίωση | 26.12.2026');co.drawRightString(W-M,29,str(pg));co.showPage();pg+=1;y=TOP
# Flowables packed in a band of two columns. Splits only on actual paragraph lines; full-width charts/tables are indivisible.
def itemh(f,w):return f.wrap(w,1000)[1]
def pack(q,height):
 q=list(q);cols=[[],[]];used=[]
 for ci in range(2):
  a=0
  while q:
   f=q[0];sp=3 if a else 0;h=itemh(f,CW);space=height-a-sp
   if getattr(f,'keepWithNext',False) and len(q)>1:
    n=q[1];nh=itemh(n,CW)
    if h+min(nh,29)+3>space+1e-5:break
   if h<=space+1e-5:
    q.pop(0);a+=sp;cols[ci].append((f,a,h));a+=h
   elif isinstance(f,Paragraph) and f.style is not refstyle and space>=26:
    parts=f.split(CW,space)
    if len(parts)>1:
     p=parts[0];ph=itemh(p,CW)
     if ph>space+1e-4:break
     q=parts[1:]+q[1:];a+=sp;cols[ci].append((p,a,ph));a+=ph
    else:break
   else:break
  used.append(a)
 return cols,q,used

def draw_cols(cols,used):
 global y
 for idx,col in enumerate(cols):
  for f,off,hh in col:
   xx=M+idx*(CW+G);f.drawOn(co,xx,y-off-hh);log.append((pg,idx,round(y-off-hh,2),round(y-off,2),type(f).__name__))
 y-=max(used)+7

def flush_pending(pending,wideh=0,final=False):
 global y
 while pending:
  avail=y-BOTTOM
  if avail<25:foot();continue
  cap=avail-wideh-9 if wideh else avail-6
  if cap>22:
   cols,rem,used=pack(pending,cap)
   if not rem:
    lo=0;hi=cap
    for _ in range(30):
     mid=(lo+hi)/2
     if pack(pending,mid)[1]:lo=mid
     else:hi=mid
    cols,rem,used=pack(pending,hi+.1);assert not rem
    draw_cols(cols,used);return []
  cols,rem,used=pack(pending,avail-5)
  if len(rem)==len(pending) and not any(cols):foot();continue
  draw_cols(cols,used);pending=rem
  if pending or wideh:foot()
 return []

def group_height(group):return sum(itemh(f,FW)+(4 if i else 0) for i,f in enumerate(group))
def wide(group,pending):
 global y
 hh=group_height(group)
 if hh>TOP-BOTTOM:raise ValueError('Wide block too tall '+str(hh))
 pending=flush_pending(pending,hh)
 if y-BOTTOM<hh:foot()
 for i,f in enumerate(group):
  if i:y-=4
  h=itemh(f,FW);f.drawOn(co,M,y-h);log.append((pg,2,round(y-h,2),round(y,2),type(f).__name__));y-=h
 y-=8;return []
def label(d,x,y,s,fs=9,b=False,anchor='start'):d.add(String(x,y,str(s),textAnchor=anchor,fontName='Times-Bold' if b else 'Times',fontSize=fs))
def box(d,x,y,w,h,t,u):
 d.add(Rect(x,y,w,h,rx=3,ry=3,fillColor=colors.HexColor('#eeeeee'),strokeColor=colors.black,strokeWidth=.5));label(d,x+w/2,y+h-13,t,9.5,True,'middle');label(d,x+w/2,y+7,u,8,False,'middle')
def line(d,x1,y1,x2,y2,stroke=.55,gray=False):d.add(Line(x1,y1,x2,y2,strokeWidth=stroke,strokeColor=colors.HexColor('#b6b6b6') if gray else colors.black))
def topology():
 d=Drawing(FW,100);w=FW*.29
 for j,(t,u) in enumerate([('Node1 | 328PB','DS3231, LED, SRAM'),('Node2 | 328P','I²C LCD, LED, SRAM'),('Node3 | 328PB','Παράλληλη LCD, LED, trace')]):
  x=j*FW*.355;box(d,x,52,w,37,t,u);line(d,x+w/2,52,x+w/2,23)
 line(d,w/2,23,FW*.71+w/2,23,.9);label(d,FW/2,8,'D8, κοινή γραμμή 3,3 V | host μέσω USB-UART σε έναν κόμβο',9,False,'middle');return d

def mem():
 d=Drawing(FW,61);w=FW*.42;box(d,0,15,w,38,'Node1 | 64 B','block 0 / block 1');box(d,FW*.58,15,w,38,'Node2 | 64 B','block 0 / block 1');x1=w;x2=FW*.58
 for yy,sgn in [(42,1),(24,-1)]:
  line(d,x1,yy,x2,yy);end=x2 if sgn==1 else x1;line(d,end,yy,end-5*sgn,yy+3);line(d,end,yy,end-5*sgn,yy-3)
 return d

def ablation():
 d=Drawing(FW,104);groups=[('RTC ενεργό',E1['summary']['A']),('RTC ανενεργό',E1['summary']['B']),('Peer ενεργό',E4['summary']['A']),('Peer ανενεργό',E4['summary']['B'])]
 for i,(n,v) in enumerate(groups):
  yy=81-23*i;label(d,0,yy,n,9,True);val=v['first_failures'];d.add(Rect(115,yy-3,val*(FW-200)/32,10,fillColor=colors.HexColor('#707070'),strokeColor=None));label(d,120+val*(FW-200)/32,yy,f'{val}/1600 | τελικές {v["final_failures"]}',8.5)
 return d

def goodput():
 d=Drawing(FW,116);vs=list(E2['summary'].values());bw=(FW-32)/6
 for i,v in enumerate(vs):
  x=15+i*bw;val=v['goodput_request_payload_bytes_s'];h=val/1300*75;d.add(Rect(x+8,26,bw-16,h,fillColor=colors.HexColor('#686868' if v['cycle_target_s']==.3 else '#b5b5b5'),strokeColor=None));label(d,x+bw/2,30+h,f'{val:.1f}',8,False,'middle');label(d,x+bw/2,15,f'{v["payload_bytes"]} B',8,False,'middle');label(d,x+bw/2,4,f'{v["cycle_target_s"]:.2f} s',8,False,'middle')
 return d

def wave(d,x,y,ww,hh,ed,start,end,title):
 label(d,x,y+hh+7,title,9,True);left=x+18;right=x+ww-7;low=y+15;high=y+hh-5
 f=lambda t:left+(right-left)*(t-start)/(end-start)
 if end<=start:return
 for v,pos in [(0,low),(1,high)]:label(d,x,pos-2,str(v),8);line(d,left,pos,right,pos,.25,True)
 lev=1-(bisect.bisect_right(ed,start)&1);last=start
 for t in ed:
  if t<=start or t>end:continue
  v=high if lev else low;line(d,f(last),v,f(t),v,.75);line(d,f(t),v,f(t),low if lev else high,.75);lev=1-lev;last=t
 line(d,f(last),high if lev else low,right,high if lev else low,.75)
 for i in range(5):label(d,left+(right-left)*i/4,y+3,f'{(end-start)*i/4/16:.1f}',7.5,False,'middle')
 label(d,right,y-6,'μs',7.4,False,'end')
def pick(word,rate):return next(z for z in waves if z['word']==word and z['rate']==rate)
def fullwaves():
 d=Drawing(FW,164)
 for i,w in enumerate(('UUUU','NODE')):
  e=pick(w,48000);wave(d,0,85-i*79,FW,55,e['edges_ticks'],0,e['edges_ticks'][-1],f'{w} | {e["count"]} ακμές | CRC OK')
 return d

def zoomwaves():
 d=Drawing(FW,169)
 for i,w in enumerate(('UUUU','0000','F0F0','SRAM')):
  e=pick(w,48000);t=e['byte_start_ticks'][14];wave(d,(i%2)*(CW+G),88-(i//2)*82,CW,58,e['edges_ticks'],t,t+40*e['ticks_per_bit'],f'{w} | {e["count"]} ακμές | CRC OK')
 return d

def comparewaves():
 d=Drawing(FW,169)
 for i,rate in enumerate((48000,52000)):
  e=pick('UUUU',rate);t=e['byte_start_ticks'][14];wave(d,i*(CW+G),88,CW,58,e['edges_ticks'],t,t+14400,f'UUUU | {rate//1000} kbit/s | CRC OK')
 for i,e in enumerate((frags[0],frags[10])):wave(d,i*(CW+G),6,CW,58,e['edges_ticks'],0,e['edges_ticks'][-1],f'Απόσπασμα | {len(e["edges_ticks"])} ακμές | CRC N/A')
 return d

def retries():
 d=Drawing(FW,90)
 for i,(rate,a) in enumerate(zip((52,52,48),fail+ret)):
  yy=65-i*26;label(d,0,yy,f'{rate} kbit/s | #{a["attempt"]}',9,True);v=a['host_rtt_ms'];d.add(Rect(107,yy-2,v/300*(FW-185),11,fillColor=colors.HexColor('#777777' if a['host_ok'] else '#b8b8b8'),strokeColor=None));label(d,112+v/300*(FW-185),yy,f'{v:.3f} ms',8.5)
 return d

def peers():
 d=Drawing(FW,98);label(d,0,88,'Peer εκτελέσεις ανά CPU',10,True);label(d,CW+G,88,'Stack watermark / SRAM έλεγχοι',10,True)
 for i,(n,v) in enumerate(F['nodes'].items()):
  yy=67-i*25;label(d,0,yy,n,9);val=v['peer_completed_delta'];d.add(Rect(44,yy-2,val/8000*(CW-91),10,fillColor=colors.HexColor('#737373'),strokeColor=None));label(d,49+val/8000*(CW-91),yy,str(val),8.6);checks=v.get('shared_memory_matches',0);label(d,CW+G,yy,n+' | '+str(v['min_stack_watermark'])+' B',9);label(d,FW-5,yy,f'{checks}/{checks}' if checks else 'παρατηρητής',9,False,'end')
 return d

def rtcgraph():
 d=Drawing(FW,150);samples=Wdata['rtc_manual'];x0=52;x1=FW-10;tmax=samples[-1]['s'];xc=lambda t:x0+(x1-x0)*t/tmax
 for i in range(3):
  yy=120-i*32;label(d,0,yy,'Node'+str(i+1),9,True);line(d,x0,yy,x1,yy)
  for s in samples:
   xx=xc(s['s']);d.add(Circle(xx,yy,1.9,fillColor=colors.white,strokeColor=colors.black,strokeWidth=.5));label(d,xx,yy+5,'q'+str(s['quality'][i]),8,False,'middle')
 for t in [0,1.554,3.760,6.724]:label(d,xc(t),41,f'{t:.2f}s',8,False,'middle')
 for i,e in enumerate(Wdata['rtc_auto']):
  xx=(i+.5)*FW/3;label(d,xx,24,str(e['pulses'])+' παλμοί SCL',9.5,True,'middle');label(d,xx,11,'εκκίνηση' if not e['elapsed_s'] else f'{e["elapsed_s"]:.3f} s',8.5,False,'middle')
 return d
def rtc_suppression():
 # Identical original measured plot also embedded in the 29-page technical report.
 from reportlab.graphics.shapes import Image
 d=Drawing(FW,FW*.60);d.add(Image(0,0,FW,FW*.60,str(D/'NLP_BUS_RTC_Suppression_20261225.png')));return d

def v25_waveforms():
 from reportlab.graphics.shapes import Image
 d=Drawing(FW,FW*3.8/8.1);d.add(Image(0,0,FW,FW*3.8/8.1,str(D/'NLP_BUS_v25_Waveforms_20261226.png')));return d

def v26_waveforms():
 from reportlab.graphics.shapes import Image
 d=Drawing(FW,FW*3.8/8.1);d.add(Image(0,0,FW,FW*3.8/8.1,str(D/'NLP_BUS_v26_Waveforms_20261226.png')));return d

def v27_stack():
 from reportlab.graphics.shapes import Image
 d=Drawing(FW,FW*1.95/8.1);d.add(Image(0,0,FW,FW*1.95/8.1,str(D/'NLP_BUS_v27_Stack_20261226.png')));return d

def v27_waveforms():
 from reportlab.graphics.shapes import Image
 d=Drawing(FW,FW*3.8/8.1);d.add(Image(0,0,FW,FW*3.8/8.1,str(D/'NLP_BUS_v27_Waveforms_20261226.png')));return d

def v28_collaboration():
 from reportlab.graphics.shapes import Image
 d=Drawing(FW,FW*3.8/8.1);d.add(Image(0,0,FW,FW*3.8/8.1,str(D/'NLP_BUS_v28_Collaboration_20261226.png')));return d

def v28_waveforms():
 from reportlab.graphics.shapes import Image
 d=Drawing(FW,FW*3.8/8.1);d.add(Image(0,0,FW,FW*3.8/8.1,str(D/'NLP_BUS_v28_Waveforms_20261226.png')));return d

def e14_policy():
 from reportlab.graphics.shapes import Image
 d=Drawing(FW,FW*3.8/8.1);d.add(Image(0,0,FW,FW*3.8/8.1,str(D/'NLP_BUS_E14_Policy_20261226.png')));return d

def e14_forecast():
 from reportlab.graphics.shapes import Image
 d=Drawing(FW,FW*2.4/8.1);d.add(Image(0,0,FW,FW*2.4/8.1,str(D/'NLP_BUS_E14_Forecast_20261226.png')));return d

def e14_waveforms():
 from reportlab.graphics.shapes import Image
 d=Drawing(FW,FW*3.8/8.1);d.add(Image(0,0,FW,FW*3.8/8.1,str(D/'NLP_BUS_E14_Waveforms_20261226.png')));return d

def final_v28():
 from reportlab.graphics.shapes import Image
 w=FW*.82;h=w*4.6/8.1;d=Drawing(FW,h);d.add(Image((FW-w)/2,0,w,h,str(D/'NLP_BUS_v28_Final_150min_20261226.png')));return d
def review_results():
 from reportlab.graphics.shapes import Image
 d=Drawing(FW,FW*2.7/8.1);d.add(Image(0,0,FW,FW*2.7/8.1,str(D/'NLP_BUS_Review_Experiments_20261226.png')));return d
def review_waveforms():
 from reportlab.graphics.shapes import Image
 d=Drawing(FW,FW*3.8/8.1);d.add(Image(0,0,FW,FW*3.8/8.1,str(D/'NLP_BUS_Review_Waveforms_20261226.png')));return d
figs={1:topology,2:mem,3:ablation,4:rtc_suppression,5:goodput,6:fullwaves,7:zoomwaves,8:comparewaves,9:retries,10:peers,11:rtcgraph,12:v25_waveforms,13:v26_waveforms,14:v27_stack,15:v27_waveforms,16:v28_collaboration,17:v28_waveforms,18:e14_policy,19:e14_forecast,20:e14_waveforms,21:final_v28,22:review_results,23:review_waveforms}
# Title and author span the full width; all prose thereafter uses two columns.
ls=src.read_text(encoding='utf-8').splitlines();i=0;meta=[]
while len(meta)<3:
 t=ls[i].strip();i+=1
 if t:meta.append(t)
title=ParagraphStyle('Title',fontName='Times-Bold',fontSize=19.2,leading=22,alignment=TA_CENTER);meta_st=ParagraphStyle('Meta',fontName='Times',fontSize=10.5,leading=12.5,alignment=TA_CENTER)
for t,style in [(meta[0][2:],title),(meta[1],meta_st),(meta[2],meta_st),('github.com/DolceVii/From-Prompt-to-Silicon',meta_st)]:
 q=Paragraph(esc(t),style);h=itemh(q,FW);q.drawOn(co,M,y-h);y-=h+7
pending=[];refs=[];refs_mode=False
while i<len(ls):
 t=ls[i].strip();i+=1
 if not t:continue
 if t=='## Βιβλιογραφία':refs_mode=True;continue
 if refs_mode:refs.append(Paragraph(esc(t),refstyle));continue
 if t.startswith('## '):pending.append(Paragraph(esc(t[3:]),heading));continue
 if t.startswith('```'):
  cs=[]
  while i<len(ls) and not ls[i].strip().startswith('```'):cs.append(ls[i]);i+=1
  i+=1;pr=Preformatted('\n'.join(cs),code);assert max(pdfmetrics.stringWidth(l,'Courier',8.25) for l in cs)<FW-16
  tb=Table([[pr]],colWidths=[FW]);tb.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),colors.HexColor('#f2f2f2')),('BOX',(0,0),(-1,-1),.35,colors.grey),('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5)]));pending=wide([tb],pending);continue
 if t.startswith('Πίνακας '):
  j=i
  while j<len(ls) and not ls[j].strip():j+=1
  if j<len(ls) and ls[j].strip().startswith('|'):
   rr=[];i=j
   while i<len(ls):
    z=ls[i].strip()
    if not z:i+=1;continue
    if not z.startswith('|'):break
    if not re.fullmatch(r'[|\-: ]+',z):rr.append([v.strip() for v in z.strip('|').split('|')])
    i+=1
   n=len(rr[0]);assert all(len(row)==n for row in rr),t
   first=.32 if n<=3 else .25 if n==4 else .20;widths=[FW*first]+[FW*(1-first)/(n-1)]*(n-1)
   tb=Table([[Paragraph(esc(v),headcell if ix==0 else cell) for v in row] for ix,row in enumerate(rr)],colWidths=widths,repeatRows=1);tb.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#eeeeee')),('LINEABOVE',(0,0),(-1,0),.5,colors.black),('LINEBELOW',(0,0),(-1,0),.4,colors.black),('LINEBELOW',(0,-1),(-1,-1),.5,colors.black),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),3),('BOTTOMPADDING',(0,0),(-1,-1),3),('LEFTPADDING',(0,0),(-1,-1),4),('RIGHTPADDING',(0,0),(-1,-1),4)]));pending=wide([Paragraph(esc(t),caption),tb],pending);continue
 if re.match(r'^Σχ\. (\d+)\.',t):
  num=int(re.match(r'^Σχ\. (\d+)\.',t).group(1));assert num in figs;pending=wide([figs[num](),Paragraph(esc(t),caption)],pending);continue
 if t.startswith('Περίληψη.') or t.startswith('Λέξεις κλειδιά:'):
  key='Περίληψη.' if t.startswith('Περίληψη.') else 'Λέξεις κλειδιά:';pending.append(Paragraph('<b>'+esc(key)+'</b>'+esc(t[len(key):]),body));continue
 pending.append(Paragraph(inline(t),body))
flush_pending(pending)
# bibliography exclusively last, columns balanced; keep separate heading.
refhead=Paragraph('Βιβλιογραφία',heading);rh=itemh(refhead,FW)
if pack(refs,y-BOTTOM-rh-14)[1]:foot()
y-=rh;refhead.drawOn(co,M,y);y-=8
flush_pending(refs);foot();co.save()
# Audit and render every page.
pdf=fitz.open(out);print('Pages',len(pdf),'bytes',out.stat().st_size);alltext='\n'.join(p.get_text() for p in pdf)
assert all(k in pdf[0].get_text() for k in ('23.652','16.962','124/124','453/453'))
assert_old=('23.544','16.974','504/504','499/499')
for key in (*assert_old,'34,839','1.236,643','264 / 0','Βιβλιογραφία','24/24'):
 assert key in alltext,key
assert '|---|---' not in alltext and alltext.count('Βιβλιογραφία')==1 and 'Βιβλιογραφία' in pdf[-1].get_text();assert all(50<=a[2] and a[3]<=H-30 for a in log), [a for a in log if a[2]<50]
if not args.qa:
 print('QA text and pagination passed');sys.exit(0)
from PIL import Image,ImageOps
ims=[]
for k,p in enumerate(pdf):
 pix=p.get_pixmap(matrix=fitz.Matrix(1.0,1.0),alpha=False);im=Image.frombytes('RGB',(pix.width,pix.height),pix.samples);im.save(B/f'manuscript_revised_p{k+1}.png');ims.append(im)
ww,hh=ims[0].size;z=Image.new('RGB',(ww*3,hh*((len(ims)+2)//3)),'#ddd')
for k,im in enumerate(ims):z.paste(im,((k%3)*ww,(k//3)*hh))
z.save(B/'manuscript_revised_contact.png');(B/'manuscript_revised_layout.json').write_text(json.dumps(log));print('QA text and pagination passed')
