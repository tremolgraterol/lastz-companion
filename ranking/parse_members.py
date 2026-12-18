"""Parsea pages/*.png -> miembros_todos.csv

Ficha: nombre (sup) / 'LvN' + poder (medio) / 'Hace X' (inf).
El OCR une nivel+poder -> regla: poder = ultimos '\d{1,3}.\d' antes de M/K.
"""
import sys, re, os, csv
import cv2
from rapidocr_onnxruntime import RapidOCR
import bot

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ocr = RapidOCR()

PANEL = (545, 55, 370, 700)
PAGES = os.path.join(bot.BASE_DIR, 'pages')

SKIP_PREFIX = ('hace', 'en lin', 'recluta', 'mayordom', 'lider', 'miembro',
               'gesti', 'mundo', 'correo', 'almac', 'poder personal')

# correcciones manuales de OCR (variantes -> nombre canonico)
FIX = {
    'qloveyouna': 'LOVE YOU NA', "o'loveyouna": 'LOVE YOU NA',
    'loveyouna': 'LOVE YOU NA', 'o’doarleo': 'Doar Leo', "o'doarleo": 'Doar Leo',
    'vindspollenil': 'Vindspollen II', 'vindspollenll': 'Vindspollen II',
    'towflegend': 'WF LEGEND', 'wflegend': 'WF LEGEND',
    'piirili': 'Piiriii', 'pilirili': 'Piiriii',
    'gusink': 'gus ink', 'alambaka': 'Alam baka',
    'tomonnata': 'tom lionhata', 'tomlionhata': 'tom lion hata',
    'ev-lyn': 'EV - Lyn', 'mrjinho': 'mr jin ho',
    'szomj4s': 'szomj4s', 'gangstarvij': 'Gangstar Viji',
    'gangstarviji': 'Gangstar Viji', 'sxsxcherryf': 'SXSX Cherry F',
    'arunnl': 'Arun nl', "arunn!": 'Arun nl', 'motr': 'mOTT',
    "'tacticz": 'TACTICZ', "'totakeke": 'Totakeke', "'tomixs": 'Tomixs',
    "'leech": 'LeecH', 'tojonipl': 'Joni PL', 'jonipl': 'Joni PL',
    'emotionless/': 'EMOTIONLESs', 'emotionless': 'EMOTIONLESs',
    '野球x棒球': '野球×棒球', 'lionel24dni': 'Lione124dni', 'lione124dni': 'Lione124dni',
    'qp1m3tt': 'P1m3tt', 'beardedchief': 'Bearded Chief',
    'lasth4cki31last': 'h4cki31', 'lasth4cki32': 'h4cki32',
    'ingloriousf4rm': 'Inglorious F4rm', 'sophias-farm': 'SOPHiAs-Farm',
}


def parse_power(t):
    """devuelve (poder_M, nivel|None) de un token tipo '2695.8M' (=Lv26+95.8M)."""
    t = t.strip().replace(' ', '')
    m = re.search(r'(\d+)\.(\d)([KkMm])$', t)
    if not m:
        return None, None
    digs, dec, unit = m.group(1), m.group(2), m.group(3).upper()
    for cand in (digs, digs[-3:], digs[-2:], digs[-1:]):
        v = float(cand + '.' + dec)
        p = v * 1000 if unit == 'K' else v
        if 3 < p < 130:
            head = digs[:len(digs) - len(cand)]
            lvl = int(head) if head.isdigit() and 1 <= int(head) <= 35 else None
            return p, lvl
    return None, None


def normkey(name):
    return re.sub(r'[^0-9a-z\u3040-\u30ff\u4e00-\u9fff]+', '', name.lower())


def is_junk(name):
    tl = name.lower()
    if any(tl.startswith(p) for p in SKIP_PREFIX):
        return True
    if re.fullmatch(r'[\d.,KMkm\s]+', name):
        return True
    return len(name.strip()) < 2


def ocr_page(path):
    img = cv2.imread(path)
    x, y, w, h = PANEL
    crop = img[y:y + h, x:x + w]
    big = cv2.resize(crop, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    res, _ = ocr(big)
    tokens = []
    for box, text, conf in (res or []):
        cx = sum(p[0] for p in box) / 4 / 2
        cy = sum(p[1] for p in box) / 4 / 2
        t = text.strip()
        if t:
            tokens.append((cx, cy, t))
    return tokens


def page_members(path):
    tokens = ocr_page(path)
    anchors = []
    for cx, cy, t in tokens:
        p, lvl = parse_power(t)
        if p:
            anchors.append((cx, cy, p, lvl))
    out = []
    for cx, cy, p, lvl in anchors:
        name_parts = [(tx, ty, t) for tx, ty, t in tokens
                      if 4 < cy - ty < 26 and abs(tx - cx) < 110]
        name_parts.sort()
        name = ' '.join(t for _, _, t in name_parts)
        name = re.sub(r"^[♀♂\d\s\-:;.,'/\\]+", '', name).strip()
        last_parts = [t for tx, ty, t in tokens
                      if 4 < ty - cy < 26 and abs(tx - cx) < 110]
        last = ' '.join(last_parts).strip()
        if name and not is_junk(name):
            out.append((name, lvl, p, last, cy))
    return out


def canonical(name):
    key = normkey(name)
    if key in FIX:
        return FIX[key]
    # intento de correccion: si el nombre contiene uno conocido
    for k, v in FIX.items():
        if len(k) > 6 and k in key:
            return v
    return name


def clean_name(name):
    """quita basura de iconos de genero OCR-leida antes del nombre."""
    name = re.sub(r"^[\W_]{1,3}", '', name).strip()
    name = re.sub(r"^(go|o|c|q|io|t|to|g0|ol|子)\s*['\s]?\s*(?=[A-ZÁÉÍÓÚ0-9])",
                  '', name, flags=re.I).strip()
    return re.sub(r'\s+', ' ', name)


DROP_KEYS = {'doramon1234sarge702', 'vacantebeardedchiefdoramon1234',
             'pn'}      # filas fusionadas / fragmentos


def same_member(a, b):
    """mismo poder y un nombre contiene al otro -> mismo miembro."""
    if abs(a['poder'] - b['poder']) > 0.05:
        return False
    ka, kb = normkey(a['nombre']), normkey(b['nombre'])
    if not ka or not kb:
        return False
    return (ka in kb or kb in ka) and min(len(ka), len(kb)) >= 4


def main():
    seen = {}
    for f in sorted(os.listdir(PAGES)):
        if not f.endswith('.png'):
            continue
        rows = page_members(os.path.join(PAGES, f))
        for name, lvl, p, last, cy in rows:
            name = clean_name(name)
            if not name or is_junk(name):
                continue
            cname = canonical(name)
            key = normkey(cname)
            if not key or key in DROP_KEYS:
                continue
            if key not in seen:
                seen[key] = {'nombre': cname, 'nivel': lvl, 'poder': p,
                             'ultima': last}
            else:
                r = seen[key]
                if r['nivel'] is None:
                    r['nivel'] = lvl
                if p > (r['poder'] or 0):
                    r['poder'] = p

    # fusionar variantes OCR del mismo miembro (mismo poder, nombre contenido)
    keys = list(seen)
    merged = set()
    for i, ka in enumerate(keys):
        if ka in merged:
            continue
        for kb in keys[i + 1:]:
            if kb in merged:
                continue
            if same_member(seen[ka], seen[kb]):
                keep = ka if len(ka) >= len(kb) else kb
                drop = kb if keep == ka else ka
                d = seen[drop]
                k = seen[keep]
                if k['nivel'] is None:
                    k['nivel'] = d['nivel']
                if not k['ultima']:
                    k['ultima'] = d['ultima']
                merged.add(drop)

    rows = sorted((seen[k] for k in keys if k not in merged),
                  key=lambda r: -(r['poder'] or 0))
    path = os.path.join(bot.BASE_DIR, 'miembros_todos.csv')
    with open(path, 'w', newline='', encoding='utf-8-sig') as fo:
        w = csv.writer(fo)
        w.writerow(['nombre', 'nivel', 'poder_M', 'ultima_conexion'])
        for r in rows:
            w.writerow([r['nombre'], r['nivel'] or '', f"{r['poder']:.1f}",
                        r['ultima']])
    print(f'{len(rows)} miembros -> {path}')


if __name__ == '__main__':
    main()
