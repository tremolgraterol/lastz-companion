"""Extrae el ranking de la alianza (Poder / Matanzas / Contribucion) via OCR.

Uso:
  python -u scrape_ranking.py                    # scrapea la pestana visible
  python -u scrape_ranking.py --top 40           # cuantas filas intentar recoger

Asume que el panel 'Estadisticas de ranking' esta abierto en la pestana deseada.
Genera ranking_<ts>.csv con: rank, nombre, valor.
"""
import sys, re, time, csv, datetime, os
import cv2
import pyautogui
from rapidocr_onnxruntime import RapidOCR
import bot

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ocr = RapidOCR()
PANEL = (545, 140, 365, 590)   # x,y,w,h zona de filas dentro del panel
TARGET = 30


def ocr_rows(img):
    """Devuelve [(rank|None, nombre, valor), ...] parseando filas visibles."""
    x0, y0, w, h = PANEL
    crop = img[y0:y0 + h, x0:x0 + w]
    res, _ = ocr(crop)
    rows = {}
    for box, text, conf in (res or []):
        cx = sum(p[0] for p in box) / 4
        cy = sum(p[1] for p in box) / 4
        t = text.strip()
        if not t:
            continue
        # columna de ranking (izquierda): solo digitos
        if cx < 55 and re.fullmatch(r'\d{1,3}', t):
            rows.setdefault(round(cy), {})['rank'] = int(t)
        # columna de valor (derecha): 18,960 / 116,601,752
        elif cx > 260 and re.fullmatch(r'[\d.,KMkm]+', t) and any(c.isdigit() for c in t):
            rows.setdefault(round(cy), {})['value'] = t
        # columna de nombre (centro)
        elif 90 < cx < 270 and not re.fullmatch(r'[\d.,]+', t):
            row = rows.setdefault(round(cy), {})
            row['name'] = (row.get('name', '') + ' ' + t).strip()

    out = []
    for cy in sorted(rows):
        r = rows[cy]
        if r.get('name') and r.get('value'):
            out.append((r.get('rank'), r['name'], r['value'], cy))
    return out


def scroll_down(hwnd, px=250):
    x, y, w, h = bot.client_rect(hwnd)
    sx, sy = x + 720, y + 560
    pyautogui.moveTo(sx, sy, duration=0.15)
    pyautogui.dragTo(sx, sy - px, duration=0.7, button='left')
    time.sleep(0.9)


def main():
    top = TARGET
    if '--top' in sys.argv:
        top = int(sys.argv[sys.argv.index('--top') + 1])

    hwnd = bot.find_game_window()
    bot.focus(hwnd)

    # subir al tope: arrastrar hacia abajo hasta que la vista deje de cambiar
    x, y, w, h = bot.client_rect(hwnd)
    prev = None
    for _ in range(20):
        img = bot.screenshot(hwnd)
        sig = hash(img[180:700, 545:905].tobytes())
        if sig == prev:
            break
        prev = sig
        pyautogui.moveTo(x + 720, y + 250, duration=0.1)
        pyautogui.dragTo(x + 720, y + 620, duration=0.4, button='left')
        time.sleep(0.3)

    collected = {}          # nombre -> (valor, primero_visto)
    order = []
    last_sig = None
    stuck = 0

    for _ in range(25):     # max 25 pantallas de seguridad
        img = bot.screenshot(hwnd)
        rows = ocr_rows(img)
        sig = tuple((n, v) for _, n, v, _ in rows)
        if sig == last_sig:
            stuck += 1
            if stuck >= 3:
                break
        else:
            stuck = 0
        last_sig = sig

        for rank, name, value, cy in rows:
            if name not in collected:
                collected[name] = value
                order.append(name)

        bot.log(f'filas={len(rows)} total={len(order)} -> {sig}')
        if len(order) >= top:
            break
        scroll_down(hwnd)

    # ordenar por valor numerico desc
    def num(v):
        s = v.replace(',', '').replace('.', '')
        mult = 1
        if v.upper().endswith('K'):
            mult, s = 1000, s[:-1]
        elif v.upper().endswith('M'):
            mult, s = 1_000_000, s[:-1]
        try:
            return float(s) * mult
        except ValueError:
            return 0.0

    order.sort(key=lambda n: -num(collected[n]))

    ts = datetime.datetime.now().strftime('%H%M%S')
    path = os.path.join(bot.BASE_DIR, f'ranking_{ts}.csv')
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        wcsv = csv.writer(f)
        wcsv.writerow(['rank', 'nombre', 'valor'])
        for i, n in enumerate(order, 1):
            wcsv.writerow([i, n, collected[n]])
            print(f'{i:>2}. {n:<22} {collected[n]}')
    bot.log(f'guardado {path} ({len(order)} filas)')


if __name__ == '__main__':
    main()
