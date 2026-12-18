"""Busca tokens de nombre que no tienen un ancla de poder ~18px debajo."""
import sys, re, os
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from parse_members import ocr_page, parse_power, PAGES, is_junk

seen = set()
for f in sorted(os.listdir(PAGES)):
    if not f.endswith('.png'):
        continue
    toks = ocr_page(os.path.join(PAGES, f))
    anchors = [cy for cx, cy, t in toks if parse_power(t)[0]]
    for cx, cy, t in toks:
        if not any(4 < a - cy < 26 for a in anchors):
            # candidato a nombre sin poder
            if not is_junk(t) and not re.fullmatch(r'[\d.,KMkm\s]+', t):
                key = t.lower().strip()
                if key not in seen:
                    seen.add(key)
                    print(f'{f} cy={cy:.0f} {t!r}')
