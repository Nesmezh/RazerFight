import json,hashlib
from pathlib import Path
from PIL import ImageFont
R=Path(__file__).resolve().parents[1];r=json.loads((R/'analysis/font_report.json').read_text());assert len(r)==11
for n,v in r.items():
 p=R/v['file'];assert p.is_file(),f'Missing {n}: recreate complete 0.18.0 package';b=p.read_bytes();assert len(b)==v['bytes'] and hashlib.sha256(b).hexdigest()==v['sha256'];ImageFont.truetype(str(p),24).getmask('Shadow Fight 0123')
print('11 original font payloads match SHA-256 and load with FreeType')
