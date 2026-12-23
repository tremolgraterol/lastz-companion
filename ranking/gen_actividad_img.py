"""Informe de actividad del equipo (imagen, farms separadas).

Uso: python -u gen_actividad_img.py
Fuentes:
  ../bot/miembros_ot.txt  — uid|nombre|rank|power|online|offLineTime (dump vivo)
  presencia_log.csv       — minutos online observados
  baremo_cargos.csv       — flag farm=si
Salida: actividad.png
"""
import csv, os, sys, datetime
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
NOW = datetime.datetime.now().timestamp() * 1000

# ---- miembros (ultima conexion real del juego)
mems = []
for ln in open(os.path.join(HERE, '..', 'bot', 'miembros_ot.txt'),
               encoding='utf-8', errors='replace'):
    p = ln.strip().split('|')
    if len(p) != 6 or not p[0].isdigit():
        continue
    uid, nm, rk, pw, on, ot = p
    mems.append(dict(nm=nm, rk=int(rk), pw=int(pw) / 1e6,
                     on=on == '1', ot=float(ot)))

# ---- farms (flag farm=si en TODOS los baremos disponibles)
farms = set()
for fb in [os.path.join(HERE, 'baremo_cargos.csv'),
           os.path.join(HERE, 'historial', '2026-12-18', 'baremo.csv')]:
    if os.path.exists(fb):
        for r in csv.DictReader(open(fb, encoding='utf-8-sig')):
            if r.get('farm') == 'si':
                farms.add(r['miembro'])

# ---- minutos online observados (presencia_log)
ev = {}
plog = os.path.join(HERE, 'presencia_log.csv')
if os.path.exists(plog):
    for r in csv.DictReader(open(plog, encoding='utf-8-sig')):
        try:
            ts = datetime.datetime.fromisoformat(r['ts'])
        except Exception:
            continue
        ev.setdefault(r['nombre'], []).append((ts, r['evento']))
t_end = datetime.datetime.now()
mins = {}
for nm, evs in ev.items():
    evs.sort()
    ot = None
    tot = 0
    for ts, e in evs:
        if e in ('conecto', 'base'):
            ot = ot or ts
        elif e == 'desconecto' and ot:
            tot += (ts - ot).total_seconds() / 60
            ot = None
    if ot:
        tot += (t_end - ot).total_seconds() / 60
    mins[nm] = tot
obs_min = max(mins.values(), default=1) or 1   # ventana de observacion


def hrs_off(m):
    if m['on'] or m['ot'] <= 0:
        return 0.0
    return (NOW - m['ot']) / 3600000


players = [m for m in mems if m['nm'] not in farms]
farml = [m for m in mems if m['nm'] in farms]

# ---- bandas de actividad (SIN farms)
BANDS = [('MUY ACTIVOS', 20, 1e9), ('ACTIVOS', 5, 20),
         ('CASUALES', 1, 5), ('APENAS', 0.01, 1)]
banded = {b[0]: [] for b in BANDS}
inactivos = []
for m in players:
    if hrs_off(m) >= 24:
        inactivos.append(m)
        continue
    h = mins.get(m['nm'], 0) / 60
    for label, lo, hi in BANDS:
        if lo <= h < hi:
            banded[label].append(m)
            break
    else:
        banded['APENAS'].append(m)
inactivos.sort(key=lambda m: -hrs_off(m))
top = sorted(players, key=lambda m: -mins.get(m['nm'], 0))[:15]

# ---------- imagen ----------
W = 1080
BG, CARD = (22, 24, 34), (32, 35, 50)
GOLD, RED, GREEN, WHITE, GRAY, BLUE, ORANGE = (232, 184, 75), (224, 85, 85), \
    (92, 200, 120), (235, 235, 240), (150, 155, 175), (100, 160, 255), \
    (240, 150, 60)
f = lambda n, s: ImageFont.truetype(rf"C:\Windows\Fonts\{n}", s)
F_T, F_H, F_B, F_N, F_S = f("arialbd.ttf", 54), f("arialbd.ttf", 30), \
    f("arial.ttf", 24), f("arialbd.ttf", 24), f("arial.ttf", 19)
F_S_CJK = f("malgun.ttf", 19)


def fonte(base, t):
    if any(ord(c) > 0x2E7F for c in t):
        return {F_B: f("malgun.ttf", 24), F_N: f("malgunbd.ttf", 24),
                F_S: F_S_CJK}.get(base, base)
    return base


def T(x, y_, t, fo, c):
    d.text((x, y_), t, font=fonte(fo, t), fill=c)


img = Image.new("RGB", (W, 1600), BG)
d = ImageDraw.Draw(img)
y = 40


def line(t, fo, c, x=60, dy=None, centered=False):
    global y
    w = d.textlength(t, font=fo)
    d.text(((W - w) / 2 if centered else x, y), t, font=fo, fill=c)
    y += dy if dy else fo.size + 8


def card(h):
    global y
    d.rounded_rectangle([40, y, W - 40, y + h], radius=14, fill=CARD)
    y += 14


line("ALLIANCE", F_T, GOLD, centered=True)
line("ACTIVIDAD DEL EQUIPO", F_H, WHITE, centered=True)
line("Ventana observada: %.0fh — datos de %d miembros"
     % (obs_min / 60, len(players)), f("arial.ttf", 22), GRAY, centered=True)
y += 16

# ---- card 1: bandas
BCOL = {'MUY ACTIVOS': GOLD, 'ACTIVOS': GREEN, 'CASUALES': BLUE,
        'APENAS': GRAY}
card(80 + 4 * 46 + 30)
line("DISTRIBUCION (sin farms)", F_H, GOLD, x=70)
y += 6
mx = max(len(v) for v in banded.values()) or 1
for label, lo, hi in BANDS:
    n = len(banded[label])
    T(80, y, label, F_N, BCOL[label])
    d.rounded_rectangle([300, y + 6, 300 + int(560 * n / mx), y + 28],
                        radius=4, fill=BCOL[label])
    T(880, y + 2, str(n), F_N, WHITE)
    T(930, y + 4, '(%s)' % ('20h+' if hi > 100 else '%g-%gh' % (lo, hi)),
      F_S, GRAY)
    y += 46
y += 20
line('sin conexion >24h: %d' % len(inactivos), F_S, RED, x=80)
y += 40

# ---- card 2: top conectados
card(80 + len(top) * 36 + 10)
line("TOP 15 CONECTADOS", F_H, GOLD, x=70)
y += 4
for i, m in enumerate(top, 1):
    h = mins.get(m['nm'], 0) / 60
    c = GOLD if i <= 3 else WHITE
    T(80, y, f'{i:2}', F_N, c)
    T(140, y, m['nm'], F_B, c)
    T(560, y + 4, 'R%d' % m['rk'], F_S, GRAY)
    T(640, y + 4, '%.0fM' % m['pw'], F_S, GRAY)
    T(760, y + 4, '%.0fh' % h, F_S, BLUE)
    if m['on']:
        T(860, y + 4, 'ONLINE', F_S, GREEN)
    else:
        T(860, y + 4, 'hace %.1fh' % hrs_off(m), F_S, GRAY)
    y += 36
y += 24

# ---- card 3: farms aparte
card(80 + len(farml) * 36 + 10)
line("FARMS (aparte del conteo)", F_H, ORANGE, x=70)
y += 4
for m in sorted(farml, key=lambda m: -mins.get(m['nm'], 0)):
    T(80, y, m['nm'], F_B, ORANGE)
    T(560, y + 4, 'R%d' % m['rk'], F_S, GRAY)
    T(640, y + 4, '%.0fM' % m['pw'], F_S, GRAY)
    T(760, y + 4, '%.0fh' % (mins.get(m['nm'], 0) / 60), F_S, BLUE)
    T(860, y + 4, 'ONLINE' if m['on'] else 'hace %.1fh' % hrs_off(m),
      F_S, GREEN if m['on'] else GRAY)
    y += 36
y += 24

# ---- card 4: inactivos >24h
if inactivos:
    card(80 + len(inactivos) * 36 + 10)
    line("SIN CONEXION >24h", F_H, RED, x=70)
    y += 4
    for m in inactivos:
        T(80, y, m['nm'], F_B, WHITE)
        T(560, y + 4, 'R%d' % m['rk'], F_S, GRAY)
        T(640, y + 4, '%.0fM' % m['pw'], F_S, GRAY)
        T(760, y + 4, '%.1f dias' % (hrs_off(m) / 24), F_S, RED)
        y += 36
    y += 24

d.text((60, y + 10),
       "H observada = horas online vistas por el bot - ALLIANCE",
       font=f("arial.ttf", 18), fill=GRAY)
img = img.crop((0, 0, W, y + 60))
out = os.path.join(HERE, 'actividad.png')
img.save(out)
print('ok -> %s' % out)
