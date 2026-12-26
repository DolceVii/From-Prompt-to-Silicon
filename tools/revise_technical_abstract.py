from pathlib import Path
import fitz,io
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph
P=Path(__file__).resolve().parents[1]/'docs/NLP_BUS_Experimental_Report_20261225.pdf';d=fitz.open(P);pg=d[0];W,H=A4
pdfmetrics.registerFont(TTFont('Times',str(Path('C:/Windows/Fonts/times.ttf'))))
style=ParagraphStyle('Body',fontName='Times',fontSize=10.4,leading=12.8,alignment=TA_JUSTIFY)
pg.add_redact_annot(fitz.Rect(39,406,292,498),fill=(1,1,1));pg.apply_redactions(images=0,graphics=0,text=0)
b=io.BytesIO();c=canvas.Canvas(b,pagesize=A4,pageCompression=1)
t='Οι δοκιμές RTC/peer κατέγραψαν κόστος κίνησης. Στα 52 kbit/s μια συναλλαγή απέτυχε δύο φορές· στα 48 kbit/s ολοκληρώθηκε με πλαίσιο 64 B και CRC OK σε 34,839 ms. Η συμπληρωματική E19 έδειξε 32/32 μεταφορές και 24/24 ανταγωνιστικές CAS· η E20 960 αιτήματα χωρίς τελική απώλεια, χωρίς τεκμηριωμένη υπεροχή TinyML.'
q=Paragraph(t,style);_,h=q.wrap(251.2,1000);assert 406+h<=498;q.drawOn(c,40,H-406-h);c.showPage();c.save();o=fitz.open(stream=b.getvalue(),filetype='pdf');pg.show_pdf_page(pg.rect,o,0,overlay=True);o.close()
tmp=P.with_suffix('.tmp.pdf');d.save(tmp,garbage=4,deflate=True);d.close();tmp.replace(P)
print('Technical abstract includes E19/E20')

