"""Extrae la lista de miembros (fichas nombre+nivel+poder) via OCR.

Uso: python -u scrape_members.py
Asume: Alianza > Miembros abierto, grupos R4/R3/R2/R1 ya desplegados.
Genera miembros_<ts>.csv: nombre, nivel, poder, ultima_conexion.
"""
import sys, re, time, csv, datetime, os
import pyautogui
from rapidocr_onnxruntime import RapidOCR
import bot

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ocr = RapidOCR()

# panel de miembros (coords cliente)
PANEL = (545, 55, 370, 700)


def ocr_tiles(img):
    x0, y0, w, h = PANEL
    crop = img[y0:y0 + h, x0:x0 + w]
    res, _ = ocr(crop)
    items = []
    for box, text, conf in (res or []):
        cx = sum(p[0] for p in box) / 4
        cy = sum(p[1] for p in box) / 4
        t = text.strip()
        if t:
            items.append((cx, cy, t))
    return items


def parse_members(items):
    """Cada ficha: nombre (linea 1), 'Lv/icono N' + poder (linea 2), estado (linea 3)."""
    members = {}
    # poder: token tipo 95.6M / 48.6K / 1,234,567
    for cx, cy, t in items:
        m = re.fullmatch(r'[\d.,]+[KkMm]', t)
        if m and cx > 60:            # poder va tras el nivel
            key = round(cy)
            members.setdefault(key, {})['power'] = t
    # nombre: linea encima del poder (~14px arriba), texto no numerico
    for cx, cy, t in items:
        if re.fullmatch(r'[\d.,KMkm]+', t) or re.fullmatch(r'\d+', t):
            continue
        if t.lower().startswith(('en linea', 'hace')):
            continue
        key = None
        for ry in members:
            if 6 < ry - cy < 30 and abs(cx - 0) < 200:
                key = ry
                break
        if key is not None:
            row = members[key]
            row['name'] = (row.get('name', '') + ' ' + t).strip()
    return [(r.get('name'), r['power'], ry) for ry, r in sorted(members.items()) if r.get('name')]


def scroll_down(hwnd, px=300):
    x, y, w, h = bot.client_rect(hwnd)
    sx, sy = x + 720, y + 600
    pyautogui.moveTo(sx, sy, duration=0.15)
    pyautogui.dragTo(sx, sy - px, duration=0.6, button='left')
    time.sleep(0.8)


def main():
    hwnd = bot.find_game_window()
    bot.focus(hwnd)
    seen = {}
    order = []
    last = None
    stuck = 0

    for _ in range(30):
        img = bot.screenshot(hwnd)
        rows = parse_members(ocr_tiles(img))
        sig = tuple((n, p) for n, p, _ in rows)
        if sig == last:
            stuck += 1
            if stuck >= 3:
                break
        else:
            stuck = 0
        last = sig
        for name, power, _ in rows:
            if name not in seen:
                seen[name] = power
                order.append(name)
        bot.log(f'filas={len(rows)} total={len(order)} -> {sig}')
        scroll_down(hwnd)

    ts = datetime.datetime.now().strftime('%H%M%S')
    path = os.path.join(bot.BASE_DIR, f'miembros_{ts}.csv')
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        wcsv = csv.writer(f)
        wcsv.writerow(['nombre', 'poder'])
        for n in order:
            wcsv.writerow([n, seen[n]])
            print(f'{n:<22} {seen[n]}')
    bot.log(f'guardado {path} ({len(order)} miembros)')


if __name__ == '__main__':
    main()
