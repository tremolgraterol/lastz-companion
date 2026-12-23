"""Imagen del informe semanal para el grupo: top merito + alertas.

Uso: python -u gen_informe_img.py [--fecha 2025-01-09]
Lee historial/<fecha>/baremo.csv -> historial/<fecha>/informe.png
"""
import csv, sys, os, datetime
from PIL import Image, ImageDraw, ImageFont
import bot

fecha = sys.argv[sys.argv.index('--fecha') + 1] if '--fecha' in sys.argv else datetime.date.today().isoformat()
hdir = os.path.join(bot.BASE_DIR, 'historial', fecha)
rows = list(csv.DictReader(open(os.path.join(hdir, 'baremo.csv'), encoding='utf-8-sig')))

W, H = 1080, 1500
BG, CARD = (22, 24, 34), (32, 35, 50)
GOLD, RED, GREEN, WHITE, GRAY, BLUE = (232, 184, 75), (224, 85, 85), (92, 200, 120), (235, 235, 240), (150, 155, 175), (100, 160, 255)
f = lambda n, s: ImageFont.truetype(rf"C:\Windows\Fonts\{n}", s)
F_T, F_H, F_B, F_N, F_S = f("arialbd.ttf", 54), f("arialbd.ttf", 30), f("arial.ttf", 24), f("arialbd.ttf", 24), f("arial.ttf", 19)
F_B_CJK, F_N_CJK, F_S_CJK = f("malgun.ttf", 24), f("malgunbd.ttf", 24), f("malgun.ttf", 19)


def fonte(base, t):
    """Usa malgun si el texto tiene CJK."""
    if any(ord(c) > 0x2E7F for c in t):
        return {F_B: F_B_CJK, F_N: F_N_CJK, F_S: F_S_CJK}.get(base, base)
    return base


def T(x, y_, t, fo, c):
    d.text((x, y_), t, font=fonte(fo, t), fill=c)

img = Image.new("RGB", (W, H), BG)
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
line(f"INFORME SEMANAL - {fecha}", F_H, WHITE, centered=True)
line("El rango se defiende cada domingo con datos", f("arial.ttf", 22), GRAY, centered=True)
y += 14

card(380)
line("TOP 10 MERITO", F_H, GOLD, x=70)
d.text((80, y), "#", font=F_S, fill=GRAY); d.text((140, y), "Miembro", font=F_S, fill=GRAY)
d.text((470, y), "Score", font=F_S, fill=GRAY); d.text((580, y), "Semanal", font=F_S, fill=GRAY)
d.text((730, y), "Hoy", font=F_S, fill=GRAY); d.text((850, y), "Kills", font=F_S, fill=GRAY)
y += 28
for i, r in enumerate([r for r in rows if r.get('farm') != 'si'][:10], 1):
    c = GOLD if i <= 3 else WHITE
    T(80, y, str(i), F_N, c)
    T(140, y, r['miembro'], F_B, c)
    T(470, y, r['score'], F_N, BLUE)
    T(580, y + 4, f"{int(r['contrib_sem']):,}", F_S, GRAY)
    T(730, y + 4, f"{int(r['contrib_hoy']):,}", F_S, GRAY)
    T(850, y + 4, f"{int(r['matanzas']):,}", F_S, GRAY)
    y += 32
y += 30

cero = [r['miembro'] for r in rows if r['contrib_sem'] == '0' and r.get('sugerencia') != 'EXENTA']
exs = [r['miembro'] for r in rows if r.get('sugerencia') == 'EXENTA']
card(120 + 34 * ((len(cero) + 2) // 3))
line("SIN CONTRIBUCION ESTA SEMANA", F_H, RED, x=70)
for j in range(0, len(cero), 3):
    t = ' - '.join(cero[j:j + 3])
    w = d.textlength(t, font=fonte(F_S, t))
    d.text((80, y), t, font=fonte(F_S, t), fill=GRAY)
    y += F_S.size + 8
line("2 semanas sin aportar -> expulsion cuando llegue reemplazo", F_S, RED, x=80)
y += 44

card(170)
line("RECORDATORIO", F_H, GOLD, x=70)
line("R4: score >=70 y poder >=80M  |  R3: score >=45", F_S, WHITE, x=80)
line("Los cargos rotan: quien aporta sube, quien desaparece baja.", F_S, WHITE, x=80)
line("Proximo informe: domingo que viene.", F_S, GRAY, x=80)
y += 40

d.text((60, y + 10), "ALLIANCE - datos del ranking de alianza", font=f("arial.ttf", 18), fill=GRAY)
img = img.crop((0, 0, W, y + 60))
out = os.path.join(hdir, 'informe.png')
img.save(out)
print(f'ok -> {out}')
