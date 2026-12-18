"""Parsea las paginas capturadas de una pestana de ranking -> CSV por rank.

Uso:
  python -u parse_ranking.py historial/2025-01-09/poder  ->  ranking_poder.csv
  python -u parse_ranking.py historial/2025-01-09/matanzas --out X.csv

Dedup por numero de rango (la columna de ranking siempre sale bien en OCR).
Los nombres ilegibles se cruzan con alias.csv y con el roster; los que queden
sin resolver quedan marcados '??rankN' para revision manual.
"""
import sys, os, re, csv, glob
import cv2
from rapidocr_onnxruntime import RapidOCR
import bot

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ocr = RapidOCR()
PANEL = (545, 140, 365, 590)

ALIAS_FILE = os.path.join(bot.BASE_DIR, 'alias.csv')
ALIASES = {}
if os.path.exists(ALIAS_FILE):
    for row in csv.reader(open(ALIAS_FILE, encoding='utf-8-sig')):
        if len(row) >= 2:
            ALIASES[row[0]] = row[1]


def norm(s):
    return re.sub(r'[\s\-_/√]+', '', s.lower())


def ocr_page(path):
    img = cv2.imread(path)
    x0, y0, w, h = PANEL
    crop = img[y0:y0 + h, x0:x0 + w]
    res, _ = ocr(crop)
    items = []  # (cy, kind, val) — luego se agrupan por proximidad en y
    for box, text, conf in (res or []):
        cx = sum(p[0] for p in box) / 4
        cy = sum(p[1] for p in box) / 4
        t = text.strip()
        if not t:
            continue
        if cx < 55 and re.fullmatch(r'\d{1,3}', t):
            items.append((cy, 'rank', int(t)))
        elif cx > 260 and re.fullmatch(r'[\d.,;:KMkm]+', t) and any(c.isdigit() for c in t):
            items.append((cy, 'value', t))
        elif 90 < cx < 270 and not re.fullmatch(r'[\d.,;:]+', t):
            items.append((cy, 'name', t))
    items.sort()
    rows, cur, last_cy = [], {}, -1e9
    for cy, kind, val in items:
        if cy - last_cy > 20 and cur:
            rows.append(cur)
            cur = {}
        cur[kind] = (cur.get('name', '') + ' ' + val).strip() if kind == 'name' else val
        last_cy = cy
    if cur:
        rows.append(cur)
    return [(r.get('rank'), r.get('name', ''), r.get('value', '')) for r in rows]


def fix_name(raw, roster):
    n = ALIASES.get(raw, raw)
    if n in roster:
        return n, ''
    nn = norm(n)
    cands = [r for r in roster if norm(r) == nn]
    if cands:
        return cands[0], ''
    cands = [r for r in roster if nn and (nn in norm(r) or norm(r) in nn) and min(len(nn), len(norm(r))) >= 4]
    if cands:
        return cands[0], 'fuzzy'
    return n, 'OCR?'


def main():
    folder = sys.argv[1]
    out = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else None
    roster = {r['nombre'] for r in csv.DictReader(
        open(os.path.join(bot.BASE_DIR, 'miembros_todos.csv'), encoding='utf-8-sig'))}
    roster |= set(ALIASES.values())

    raw = [ocr_page(p) for p in sorted(glob.glob(os.path.join(folder, '*.png')))]

    # fila anclada (del usuario): se repite como ULTIMA fila de cada pagina.
    # se salta solo en esa posicion — el usuario tambien puede estar en la lista real
    from collections import Counter
    last_rows = Counter((r[-1][1], r[-1][2]) for r in raw if r)
    pinned_nv = last_rows.most_common(1)[0][0] if last_rows and last_rows.most_common(1)[0][1] >= 2 else None
    if pinned_nv:
        pinned_nv = (pinned_nv[0], re.sub(r'\D', '', pinned_nv[1]))

    HEADERS = {'nombredelsuperviviente', 'ranking', 'contribucion', 'contribución',
               'diario', 'semanal', 'poder', 'matanzas', 'donar', 'recompensa'}

    by_rank = {}
    seen_nv = set()
    last_rank = 0
    for rows in raw:
        for i, (rank, name, value) in enumerate(rows):
            nv = (name, re.sub(r'\D', '', value))
            if norm(name) in HEADERS or norm(value) in HEADERS:
                continue
            if nv == pinned_nv and i == len(rows) - 1:
                if rank and value:
                    by_rank.setdefault(rank, (name, value))
                continue
            if rank:
                if value:
                    by_rank.setdefault(rank, (name, value))
                last_rank = rank
            elif nv not in seen_nv and (name or value):
                last_rank += 1
                by_rank[last_rank] = (name, value)
            seen_nv.add(nv)

    rows = sorted(by_rank.items())
    if not out:
        out = os.path.join(bot.BASE_DIR, f'{os.path.basename(folder)}_{os.path.basename(os.path.dirname(folder))}.csv')
    w = csv.writer(open(out, 'w', newline='', encoding='utf-8-sig'))
    w.writerow(['rank', 'nombre', 'valor'])
    warn = []
    for rank, (name, value) in rows:
        fixed, flag = fix_name(name, roster)
        if flag == 'OCR?':
            warn.append((rank, name))
        w.writerow([rank, fixed, value])
        print(f'{rank:>3} {fixed:<20} {value:>12} {flag}')
    print(f'\n{len(rows)} rangos -> {out}')
    if warn:
        print('SIN RESOLVER (revisar paginas):', warn)


if __name__ == '__main__':
    main()
