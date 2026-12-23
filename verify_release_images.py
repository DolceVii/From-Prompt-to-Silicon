"""Validate the two public app-only v49 HEX images, not device firmware."""
from pathlib import Path
import hashlib,json
from nlp_upload import to_image
ROOT=Path(__file__).parent
PINNED={
 'size_compact_peer_agent_12k':('2f79f8783a746ab0b48d53905bc21a577bb6262ff271992b20141d781bff50aa','0e8b937d37d87404e7e21ef08f4a9c9ffb0398b33799fedb8f5ecdeffcd59834',27964),
 'pb_size_compact_peer_agent_12k':('63f97f8338db35089c0a10567abb2316f65f1fed6c33dea22c3ef21348615bb2','aa30549c9aafc595e4d199c36e53f61d2d9a49c9327c9a323ac16a03065eeb40',28294),
}
for p,(h,raw,n) in PINNED.items():
 d=ROOT/'firmware'/p;f=d/'application.hex';m=json.loads((d/'manifest.json').read_text());image=to_image(f)
 assert hashlib.sha256(f.read_bytes()).hexdigest()==h==m['hex_sha256'] and hashlib.sha256(image).hexdigest()==raw and len(image)==n==m['flash']
 assert m['phy_bps']==12000 and m['feature_mask']==0x2efffff and m['flash_free']>=256 and m['static_sram']==974
 print(p,'PASS')
