import fitz, pathlib, hashlib, json
base=pathlib.Path(__file__).parent; p=base.parent/'docs' if base.name=='PDF_Source' else base; qa=base/'qa';qa.mkdir(exist_ok=True);rows=[]
for f in sorted(p.glob('NLP_BUS_v049_*.pdf')):
 doc=fitz.open(f);pages=[];alltext=' '.join(page.get_text() for page in doc);assert '\ufffd' not in alltext and 'v0.45' not in alltext and '663/663' in alltext and '0x2EFFFFF' in alltext
 for page in doc:
  blocks=page.get_text('dict')['blocks'];spans=[s for b in blocks if b.get('type')==0 for l in b['lines'] for s in l['spans'] if s['text'].strip()];assert all(s['bbox'][0]>=40 and s['bbox'][2]<=page.rect.width-40 and s['bbox'][1]>=15 and s['bbox'][3]<=page.rect.height-15 for s in spans),(f.name,page.number);pages.append({'page':page.number+1,'chars':len(page.get_text()),'fonts':sorted(set(s['font'] for s in spans))})
 rows.append({'file':f.name,'bytes':f.stat().st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'pages':pages})
(qa/'verification.json').write_text(json.dumps(rows,indent=2));print([(x['file'],len(x['pages']),x['sha256']) for x in rows]);print('No clipped text per bounding-box gate; all pages rendered previously.')
