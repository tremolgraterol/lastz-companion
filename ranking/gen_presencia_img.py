"""Imagen de presencia del equipo: mapa de calor dia x hora + top solape.

Uso: python -u gen_presencia_img.py [--yo Tr3w0L]
Lee presencia_log.csv (ts,uid,nombre,evento) -> presencia.png
OJO: solo se observa presencia mientras el juego propio esta abierto —
los datos reflejan 'cuando coinciden contigo', no el online absoluto.
"""
import csv, sys, os, datetime
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
YO = sys.argv[sys.argv.index('--yo') + 1] if '--yo' in sys.argv else 'Tr3w0L'
rows = list(csv.DictReader(open(
    os.path.join(HERE, 'presencia_log.csv'), encoding='utf-8-sig')))

# ---- sesiones por usuario (misma logica que presencia_report):
# 'conecto' y 'base' ABREN una sesion (base = ya estaba online en el
# snapshot del watch), 'desconecto' la cierra. Abierta al final = dura
# hasta ahora. Varios 'base' seguidos no reabren (open_t or ts).
t_end = datetime.datetime.now()
ev_by = {}
for r in rows:
    try:
        ts = datetime.datetime.fromisoformat(r['ts'])
    except Exception:
        continue
    ev_by.setdefault(r['nombre'], []).append((ts, r['evento']))
sessions = {}          # name -> [(start,end)]
for nm, evs in ev_by.items():
    evs.sort()
    open_t = None
    for ts, ev in evs:
        if ev in ('conecto', 'base'):
            open_t = open_t or ts
        elif ev == 'desconecto' and open_t:
            sessions.setdefault(nm, []).append((open_t, ts))
            open_t = None
    if open_t:
        sessions.setdefault(nm, []).append((open_t, t_end))

# ---- mapa de calor: minutos online por (dia, hora)
grid = [[0.0] * 24 for _ in range(7)]
for nm, ses in sessions.items():
    for a, b in ses:
        t = a
        while t < b:
            nxt = min(b, t.replace(minute=0, second=0, microsecond=0)
                      + datetime.timedelta(hours=1))
            grid[t.weekday()][t.hour] += (nxt - t).total_seconds() / 60
            t = nxt
mx = max((v for row in grid for v in row), default=1) or 1

# ---- presencia general: minutos online de cada uno durante la ventana
# de observacion (lo que el watch pudo ver = mis sesiones). El ranking
# NO es solape conmigo — es el tiempo conectado observado del equipo.
my_min = sum((b - a).total_seconds() / 60
             for a, b in sessions.get(YO, [])) or 1
online = {}
for nm, ses in sessions.items():
    if nm == YO:
        continue
    tot = sum((b - a).total_seconds() / 60 for a, b in ses)
    if tot >= 5:
        online[nm] = tot
top = sorted(online.items(), key=lambda x: -x[1])[:10]
tmax = top[0][1] if top else 1

# ---------- imagen ----------
W = 1080
BG, CARD = (22, 24, 34), (32, 35, 50)
GOLD, RED, GREEN, WHITE, GRAY, BLUE = (232, 184, 75), (224, 85, 85), \
    (92, 200, 120), (235, 235, 240), (150, 155, 175), (100, 160, 255)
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


img = Image.new("RGB", (W, 1400), BG)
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


line("OMEGA", F_T, GOLD, centered=True)
line("PRESENCIA DEL EQUIPO", F_H, WHITE, centered=True)
line("Minutos conectados observados por dia y hora", f("arial.ttf", 22),
     GRAY, centered=True)
y += 16

# ---- card 1: mapa de calor dia x hora
DIAS = ['Lun', 'Mar', 'Mie', 'Jue', 'Vie', 'Sab', 'Dom']
CW, CH, X0, YLBL = 38, 34, 120, 40
card(80 + 7 * CH + 60)
line("CUANDO SE CONECTAN", F_H, GOLD, x=70)
y += 8
# etiquetas hora
for h in range(0, 24, 3):
    T(X0 + h * CW, y, f'{h:02d}', F_S, GRAY)
y += 26
for dow in range(7):
    T(70, y + 4, DIAS[dow], F_S, GRAY)
    for h in range(24):
        v = grid[dow][h] / mx
        if v <= 0:
            col = (40, 43, 60)
        else:
            # azul frio -> dorado caliente segun minutos
            col = (int(60 + 172 * v), int(90 + 104 * v), int(120 - 70 * v))
        d.rounded_rectangle([X0 + h * CW + 1, y + 1, X0 + (h + 1) * CW - 2,
                             y + CH - 2], radius=4, fill=col)
    y += CH
y += 8
line("oscuro = nadie, dorado = muchos conectados (hora de tu reloj)",
     F_S, GRAY, x=80)
y += 44

# ---- card 2: los mas conectados (tiempo observado)
card(90 + len(top) * 40 + 20)
line("LOS MAS CONECTADOS", F_H, GOLD, x=70)
y += 6
for i, (nm, mn) in enumerate(top, 1):
    T(80, y, f'{i:2}', F_N, GOLD if i <= 3 else WHITE)
    T(140, y, nm, F_B, WHITE)
    bw = int(460 * mn / tmax)
    d.rounded_rectangle([430, y + 6, 430 + bw, y + 26], radius=4,
                        fill=GREEN if i <= 3 else BLUE)
    pct = mn * 100 / my_min
    T(920, y + 2, f'{mn / 60:.0f}h {pct:.0f}%', F_S, GRAY)
    y += 40
y += 24

d.text((60, y + 10),
       "%% = del tiempo observado (ventana: %.0fh) - OMEGA Nv.13"
       % (my_min / 60),
       font=f("arial.ttf", 18), fill=GRAY)
img = img.crop((0, 0, W, y + 60))
out = os.path.join(HERE, 'presencia.png')
img.save(out)
print('ok -> %s' % out)
