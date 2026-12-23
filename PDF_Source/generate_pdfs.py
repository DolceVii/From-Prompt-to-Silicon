from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph,Table,TableStyle
from reportlab.lib import colors
from xml.sax.saxutils import escape
from pathlib import Path
import fitz
from PIL import Image
BASE=Path(__file__).parent; OUT=(BASE.parent/'docs') if BASE.name=='PDF_Source' else BASE; MEDIA=(BASE.parent/'docs'/'media') if BASE.name=='PDF_Source' else BASE/'media'; QA=BASE/'qa'; QA.mkdir(exist_ok=True)
for n,f in [('Cal','calibri.ttf'),('B','calibrib.ttf'),('Mono','consola.ttf')]:
 pdfmetrics.registerFont(TTFont(n,str(Path(r'C:\Windows\Fonts')/f)))
W,H=A4; M=45; CW=W-2*M
BLACK=colors.HexColor('#222222');GRAY=colors.HexColor('#505050');LINE=colors.HexColor('#b6b6b6');PALE=colors.HexColor('#f2f2f2')
body=ParagraphStyle('body',fontName='Cal',fontSize=11.6,leading=15.4,textColor=BLACK,alignment=4)
small=ParagraphStyle('small',fontName='Cal',fontSize=9.6,leading=12.4,textColor=GRAY)
cell=ParagraphStyle('cell',fontName='Cal',fontSize=10.5,leading=13.0,textColor=BLACK)
head=ParagraphStyle('head',fontName='B',fontSize=10.5,leading=13.0,textColor=colors.white)
class Book:
 def __init__(s,file,section,total):
  s.c=canvas.Canvas(str(OUT/file),pagesize=A4,pageCompression=1);s.c.setTitle('NLP-BUS v0.49 | '+section);s.c.setAuthor('Georgios Kourtidis');s.c.setSubject('Ερευνητικό πρωτόκολλο AI και hardware');s.section=section;s.total=total;s.i=0
 def t(s,x,y,t,n=11,f='Cal',col=BLACK,center=False):
  s.c.setFillColor(col);s.c.setFont(f,n);(s.c.drawCentredString if center else s.c.drawString)(x,y,t)
 def line(s,x,y,X,Y,col=LINE,w=.7):
  s.c.setStrokeColor(col);s.c.setLineWidth(w);s.c.line(x,y,X,Y)
 def box(s,x,y,w,h,fill=PALE,stroke=LINE):
  s.c.setFillColor(fill);s.c.setStrokeColor(stroke);s.c.setLineWidth(.7);s.c.rect(x,y,w,h,fill=1,stroke=1)
 def page(s,k,t,lead=''):
  s.i+=1;s.t(M,H-30,'NLP-BUS  /  FROM PROMPT TO SILICON',9.3,'B',GRAY);s.c.setFillColor(GRAY);s.c.setFont('B',9.3);s.c.drawRightString(W-M,H-30,'v0.49  /  ΤΕΚΜΗΡΙΩΣΗ')
  s.line(M,H-41,W-M,H-41,BLACK,1);s.t(M,H-67,k,10,'B',GRAY);s.t(M,H-103,t,min(21,21*CW/max(CW,pdfmetrics.stringWidth(t,'B',21))),'B');s.y=H-122
  if lead:s.p(lead)
 def p(s,t,style=body,gap=9):
  p=Paragraph(escape(t).replace('\n','<br/>'),style);_,h=p.wrap(CW,1000);p.drawOn(s.c,M,s.y-h);s.y-=h+gap
 def h(s,t):
  s.y-=3;s.t(M,s.y-12,t,13,'B');s.y-=21
 def code(s,t):
  ls=t.split('\n');h=12*len(ls)+17;s.box(M,s.y-h,CW,h,PALE,LINE)
  for i,l in enumerate(ls):
   fsize=min(9.1,9.1*(CW-18)/max(CW-18,pdfmetrics.stringWidth(l,'Mono',9.1)))
   if fsize<7.7:raise Exception('Code too wide '+l)
   s.t(M+9,s.y-14-i*12,l,fsize,'Mono')
  s.y-=h+11
 def table(s,headers,rows,weights):
  ds=[[Paragraph(escape(x),head) for x in headers]]+[[Paragraph(escape(str(x)),cell) for x in r] for r in rows]
  tb=Table(ds,colWidths=[CW*x/sum(weights) for x in weights]);tb.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),GRAY),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,PALE]),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),8),('RIGHTPADDING',(0,0),(-1,-1),8),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6),('LINEBELOW',(0,1),(-1,-1),.4,LINE)]))
  _,h=tb.wrap(CW,1200);tb.drawOn(s.c,M,s.y-h);s.y-=h+12
 def note(s,title,t):
  p=Paragraph(escape(t),body);_,h=p.wrap(CW-25,1000);hh=h+33;s.box(M,s.y-hh,CW,hh,PALE,LINE);s.c.setFillColor(GRAY);s.c.rect(M,s.y-hh,4,hh,fill=1,stroke=0);s.t(M+12,s.y-15,title,11,'B');p.drawOn(s.c,M+12,s.y-h-24);s.y-=hh+11
 def cap(s,t):
  s.t(M,s.y-10,t,9.5,'B',GRAY);s.y-=20
 def flow(s,title,items):
  s.cap(title);ww=(CW-12*(len(items)-1))/len(items);yy=s.y-57
  for i,(a,b) in enumerate(items):
   x=M+i*(ww+12);s.box(x,yy,ww,57,PALE,LINE);s.t(x+ww/2,yy+40,f'{i+1:02}',10,'B',GRAY,True);s.t(x+ww/2,yy+24,a,11,'B',BLACK,True);s.t(x+ww/2,yy+10,b,9.2,'Cal',BLACK,True)
   if i<len(items)-1:s.line(x+ww,yy+28,x+ww+12,yy+28,GRAY,1)
  s.y=yy-13
 def topology(s):
  s.cap('ΣΧΗΜΑ  /  ΤΟΠΟΛΟΓΙΑ ΔΟΚΙΜΗΣ');y=s.y;xs=[M+105,M+267,M+429]
  for x,a,b in zip(xs,['NODE 1 / USB','NODE 2 / I²C','NODE 3 / GPIO'],['ATmega328PB','ATmega328P','ATmega328PB']):
   s.box(x-66,y-48,132,48);s.t(x,y-18,a,10.7,'B',BLACK,True);s.t(x,y-33,b,9.8,'Cal',BLACK,True);s.line(x,y-48,x,y-79,BLACK,1)
  s.line(M+9,y-79,W-M-9,y-79,BLACK,1.6);s.t(M+15,y-73,'PB0 / D8',8.6,'B');s.line(M+12,y-79,M+12,y-91,BLACK,1);s.box(M+7,y-110,10,19,colors.white,GRAY);s.line(M+12,y-110,M+12,y-120,BLACK,1);s.t(M+23,y-103,'Pull-up',9.2);s.t(M+23,y-121,'VPU (πάγκος 3,3 V)',9.1,'B',GRAY);s.line(M+9,y-150,W-M-9,y-150,GRAY,.9);s.t(M+12,y-144,'Κοινό GND',9,'B');s.y=y-163
 def flash(s):
  s.cap('ΣΧΗΜΑ  /  FLASH 32 KiB, ΔΙΕΥΘΥΝΣΕΙΣ BYTE');x=M+CW*28/32;y=s.y-37;s.box(M,y,x-M,37);s.t((M+x)/2,y+14,'Εφαρμογή 28 KiB',12,'B',BLACK,True);s.box(x,y,W-M-x,37,GRAY,GRAY);s.t((x+W-M)/2,y+14,'4 KiB',11,'B',colors.white,True);s.t(M,y-13,'0x0000',9,'Mono');s.t(x,y-13,'0x7000',9,'Mono',GRAY,True);s.c.setFont('Mono',9);s.c.setFillColor(GRAY);s.c.drawRightString(W-M,y-26,'0x7FFF');s.y=y-37
 def pins(s):
  s.cap('ΣΧΗΜΑ  /  ΛΟΓΙΚΟΙ ΑΡΙΘΜΟΙ ARDUINO, ΟΧΙ ΑΚΡΟΔΕΚΤΕΣ IC');g=3;w=(CW-9*g)/10;y=s.y
  for i in range(20):
   x=M+(i%10)*(w+g);yy=y-40-(i//10)*45;r=i in (0,1,8,13);c=colors.white if r else BLACK;s.box(x,yy,w,40,GRAY if r else PALE,LINE)
   s.t(x+w/2,yy+24,f'D{i}' if i<14 else f'A{i-14}',11,'B',c,True);s.t(x+w/2,yy+9,{0:'USB',1:'USB',8:'NLP',13:'ID/SPI',18:'SDA',19:'SCL',10:'SS',11:'MOSI',12:'MISO'}.get(i,'PWM' if i in (3,5,6,9) else ('ADC' if i>=14 else 'GPIO')),8.2,'Cal',c,True)
  s.y=y-99
 def waveform(s):
  s.cap('ΣΧΗΜΑ / ΟΝΟΜΑΣΤΙΚΟΙ ΧΡΟΝΟΙ 12 kbit/s (ακέραια μs)');y=s.y;x=M+55;scale=(CW-75)/499;hi=y-18;lo=y-54;s.t(M,hi-4,'HIGH',10,'B');s.t(M,lo-4,'LOW',10,'B')
  pts=[(-25,hi),(0,hi),(0,lo),(250,lo),(250,hi),(333,hi),(333,lo),(353,lo),(353,hi),(416,hi),(416,lo),(478,lo),(478,hi),(499,hi)]
  for (a,b),(d,e) in zip(pts,pts[1:]):s.line(x+a*scale,b,x+d*scale,e,BLACK,1.65)
  for a in (0,250,333,416,499):s.t(x+a*scale,lo-20,str(a),9,'Mono',GRAY,True)
  s.t(x+125*scale,lo+10,'SOF LOW',10,'B',BLACK,True);s.t(x+374*scale,hi+5,'bit 1',10,'B',BLACK,True);s.t(x+457*scale,hi+5,'bit 0',10,'B',BLACK,True);s.t(M,lo-36,'Χρόνος (μs)',9,'Cal',GRAY);s.y=lo-49
 def frame(s):
  s.cap('ΣΧΗΜΑ / 17 BYTE, ΚΑΘΕ BYTE MSB FIRST');x=M;y=s.y-40
  for (a,b,w) in [('Source','0-1',65),('Ver','2',40),('Kind','3',45),('Address','4-5',68),('Seq','6',40),('Payload','7-14',170),('CRC','15-16',77)]:
   w=w*CW/505;s.box(x,y,w,40);s.t(x+w/2,y+23,a,10,'B',BLACK,True);s.t(x+w/2,y+9,b,9,'Mono',GRAY,True);x+=w
  s.y=y-13
 def displays(s):
  s.cap('ΣΧΗΜΑ / ΙΔΙΑ ΛΟΓΙΚΗ HOST, ΔΥΟ INTERFACES');y=s.y;s.box(M,y-34,CW,34,GRAY,GRAY);s.t(W/2,y-21,'PC / Agent IO + πρόγραμμα ρολογιού',12,'B',colors.white,True)
  for i,(a,b) in enumerate([('Node 2 / I²C 0x27','A4 SDA, A5 SCL'),('Node 3 / GPIO','RS, E, RW, DB4-DB7')]):
   w=(CW-12)/2;x=M+i*(w+12);yy=y-83;s.line(x+w/2,y-34,x+w/2,yy+36,GRAY,1);s.box(x,yy,w,36);s.t(x+w/2,yy+21,a,11,'B',BLACK,True);s.t(x+w/2,yy+8,b,9,'Cal',BLACK,True);s.box(x+15,yy-61,w-30,50,GRAY,GRAY);s.box(x+24,yy-53,w-48,34,colors.white,LINE);s.t(x+w/2,yy-32,('LCD I2C 16x2' if i==0 else 'LCD GPIO 16x2'),10.5,'Mono',BLACK,True);s.t(x+w/2,yy-46,('PCF8574 0x27' if i==0 else 'HD44780 4-bit'),10.5,'Mono',BLACK,True)
  s.y=y-157
 def end(s):
  if s.y<55:raise RuntimeError(f'Overflow {s.section} page {s.i}: {s.y:.1f}')
  s.line(M,47,W-M,47,BLACK,.7);s.t(M,30,s.section+'  /  v0.49',9,'B',GRAY);s.c.setFillColor(GRAY);s.c.setFont('B',9);s.c.drawRightString(W-M,30,f'{s.i:02} / {s.total:02}');s.c.showPage()
 def save(s):
  assert s.i==s.total;s.c.save();print(s.section,s.i,'pages')



 def ds18(s):
  s.cap('ΣΧΗΜΑ / ΕΝΔΕΙΚΤΙΚΗ ΣΥΝΔΕΣΗ DS18B20, ΟΧΙ ΜΕΤΡΗΜΕΝΗ ΣΤΗ ΔΟΚΙΜΗ');y=s.y;x1=M+50;x2=W-M-85;yy=y-48
  s.box(x1-25,yy-34,125,62);s.t(x1+37,yy+8,'AVR',11,'B',BLACK,True);s.t(x1+37,yy-10,'Ελεύθερο GPIO',10,'Cal',BLACK,True)
  s.box(x2-40,yy-34,100,62);s.t(x2+10,yy+8,'DS18B20',10.5,'B',BLACK,True);s.t(x2+10,yy-10,'DQ / VDD / GND',9,'Cal',BLACK,True)
  s.line(x1+100,yy,x2-40,yy,BLACK,1);s.t((x1+100+x2-40)/2,yy-13,'DQ',8.8,'B',GRAY,True)
  mid=(x1+100+x2-40)/2;s.line(mid,yy,mid,yy+13,BLACK,1);s.box(mid-5,yy+13,10,19,colors.white,BLACK);s.line(mid,yy+32,mid,yy+42,BLACK,1);s.line(mid,yy+42,x2+10,yy+42,BLACK,1);s.line(x2+10,yy+42,x2+10,yy+28,BLACK,1);s.t(mid+10,yy+25,'4,7 kΩ',9);s.t(mid+10,yy+47,'VDD κατάλληλη',9,'B')
  s.line(x1+37,yy-34,x1+37,yy-43,GRAY,1);s.line(x2+10,yy-34,x2+10,yy-43,GRAY,1);s.line(x1+37,yy-43,x2+10,yy-43,GRAY,1);s.t((x1+37+x2+10)/2,yy-54,'Κοινό GND',8.8,'B',GRAY,True);s.y=yy-62
 def photo(s,name,caption):
  img=Image.open(MEDIA/name).convert('L');iw,ih=img.size;scale=min(CW/iw,160/ih);pw,ph=iw*scale,ih*scale
  from reportlab.lib.utils import ImageReader
  s.c.drawImage(ImageReader(img),M+(CW-pw)/2,s.y-ph,pw,ph,mask='auto');s.y-=ph+3;s.cap(caption)

def process(b,ls):
 i=0
 while i<len(ls):
  l=ls[i].strip();i+=1
  if not l:continue
  if l.startswith('|'):
   rows=[l]
   while i<len(ls) and ls[i].strip().startswith('|'):
    if i+1<len(ls) and ls[i+1].strip().startswith('|---'):break
    rows.append(ls[i]);i+=1
   cols=[[c.strip() for c in r.strip('|').split('|')] for r in rows]; n=len(cols[0]);weights=[1.35]+[1]*(n-1)
   if n==2:weights=[1.3,1.8]
   if n==3:weights=[1,1.1,1.8]
   b.table(cols[0],cols[2:],weights);continue
  if l.startswith('## '):b.h(l[3:]);continue
  if l.startswith('```'):
   code=[]
   while i<len(ls) and not ls[i].strip().startswith('```'):code.append(ls[i]);i+=1
   i+=1;b.code('\n'.join(code));continue
  if l.startswith('@'):
   if l=='@topology':b.topology()
   elif l=='@pins':b.pins()
   elif l=='@flash':b.flash()
   elif l=='@waveform':b.waveform()
   elif l=='@frame':b.frame()
   elif l=='@displays':b.displays()
   elif l=='@flowota':b.flow('ΣΧΗΜΑ / ΕΝΗΜΕΡΩΣΗ ΕΦΑΡΜΟΓΗΣ',[('ENTRY','MAC'),('BEGIN','Manifest'),('PAGE','128 B + MAC'),('FINISH','CRC32')])
   elif l=='@flowbatch':b.flow('ΣΧΗΜΑ / ΣΥΝΑΛΛΑΓΗ',[('QUERY','Ticket'),('OPEN','Header'),('DATA','4 B/slot'),('COMMIT','RESULT')])
   elif l=='@ds18':b.ds18()
   elif l=='@photo1':b.photo('v08-dual-lcd-live.jpg','ΕΙΚΟΝΑ / Φυσικό πρωτότυπο δύο LCD')
   elif l=='@photo2':b.photo('v08-pc-stats-live.jpg','ΕΙΚΟΝΑ / Περιβάλλον ελέγχου Windows')
   elif l=='@semanticflow':b.flow('ΣΧΗΜΑ / ΔΙΑΔΡΟΜΗ ΤΥΠΟΠΟΙΗΜΕΝΗΣ ΕΝΤΟΛΗΣ',[('AI host','Πρόθεση'),('Gateway','Kind 72'),('AVR','Opcode 11'),('Host','Αποτέλεσμα')])
   else:raise ValueError(l)
   continue
  if l.startswith('**') and ':' in l:
   l=l.replace('**',''); title,body_=l.split(':',1); b.note(title,body_.strip());continue
  l=l.replace('**','').replace('`','')
  if l.startswith('- '):l='• '+l[2:]
  b.p(l)

def make(kind,filename,section):
 src=(BASE/(kind+'_GR.md')).read_text(encoding='utf-8-sig');pages=[x.strip() for x in src.split('--- PAGE ---') if x.strip()]
 b=Book(filename,section,len(pages))
 for idx,pg in enumerate(pages,1):
  lines=pg.splitlines();title=lines.pop(0).lstrip('# ');title=title.split(' / ',1)[-1]
  b.page(f'{idx:02} / {section.upper()}',title);process(b,lines);b.end()
 b.save()
 pdf=fitz.open(OUT/filename);qa=QA/kind;qa.mkdir(exist_ok=True)
 thumbs=[]
 for i,page in enumerate(pdf):
  pix=page.get_pixmap(matrix=fitz.Matrix(1.5,1.5),alpha=False);pix.save(qa/f'{i+1:02}.png')
  image=Image.open(qa/f'{i+1:02}.png');image.thumbnail((350,500));thumbs.append(image.copy())
  assert len(page.get_text().strip())>150, i
 rows=(len(thumbs)+2)//3;sheet=Image.new('RGB',(3*350,rows*500),'#dddddd')
 for i,img in enumerate(thumbs):sheet.paste(img,((i%3)*350,(i//3)*500))
 sheet.save(QA/f'{kind}_sheet.png');print('Rendered',len(pdf),'pages',filename)
if __name__=='__main__':
 make('Manual','NLP_BUS_v049_Manual_GR.pdf','Εγχειρίδιο χρήσης')
 make('Protocol','NLP_BUS_v049_Protocol_Reference_GR.pdf','Τεχνική προδιαγραφή')
