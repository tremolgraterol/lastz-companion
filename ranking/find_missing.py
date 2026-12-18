"""Encuentra fichas con poder valido pero nombre vacio/basura (miembros perdidos)."""
import sys, re, os
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from parse_members import ocr_page, parse_power, PAGES

for f in sorted(os.listdir(PAGES)):
    if not f.endswith('.png'):
        continue
    tokens = ocr_page(os.path.join(PAGES, f))
    for cx, cy, t in tokens:
        p, lvl = parse_power(t)
        if not p:
            continue
        near = [(tx, ty, tt) for tx, ty, tt in tokens
                if 4 < cy - ty < 26 and abs(tx - cx) < 110]
        name = ' '.join(tt for _, _, tt in sorted(near)).strip()
        name = re.sub(r"^[\u2640\u2642\d\s\-:;.,'/\\]+", '', name)
        if len(name) < 2:
            print(f'{f} cy={cy:.0f} poder={p}M | raw_name={[tt for _,_,tt in sorted(near)]}')
