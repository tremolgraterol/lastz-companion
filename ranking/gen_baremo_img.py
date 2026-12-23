"""Genera infografia del baremo de cargos para compartir en el grupo."""
import sys
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1560
BG = (22, 24, 34)
CARD = (32, 35, 50)
GOLD = (232, 184, 75)
RED = (224, 85, 85)
GREEN = (92, 200, 120)
WHITE = (235, 235, 240)
GRAY = (150, 155, 175)
BLUE = (100, 160, 255)

f = lambda name, s: ImageFont.truetype(rf"C:\Windows\Fonts\{name}", s)
F_TITLE = f("arialbd.ttf", 54)
F_H = f("arialbd.ttf", 30)
F_B = f("arial.ttf", 24)
F_BS = f("arial.ttf", 21)
F_NUM = f("arialbd.ttf", 24)
F_SMALL = f("arial.ttf", 18)

img = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(img)
y = 40

def line(text, font, color, x=60, dy=None, centered=False):
    global y
    w = d.textlength(text, font=font)
    d.text(((W - w) / 2 if centered else x, y), text, font=font, fill=color)
    y += dy if dy else font.size + 8

def card(h, x0=40, x1=W - 40, pad_top=14):
    global y
    d.rounded_rectangle([x0, y, x1, y + h], radius=14, fill=CARD)
    y += pad_top

# ---------- header ----------
line("ALLIANCE", F_TITLE, GOLD, centered=True)
line("REESTRUCTURA DE CARGOS", F_H, WHITE, centered=True)
line("El rango se gana con datos, no se regala", F_B, GRAY, centered=True)
y += 14

# ---------- baremo ----------
card(250)
line("EL BAREMO  (score 0-100)", F_H, GOLD, x=70)
rows = [
    ("Contribucion semanal", "40 pts", "esfuerzo sostenido"),
    ("Matanzas", "20 pts", "combate"),
    ("Contribucion diaria", "15 pts", "dona hoy"),
    ("Actividad", "15 pts", "hoy=15 / 1d=10 / 2d=5"),
    ("Poder", "10 pts", "capacidad, no merito"),
]
for name, pts, note in rows:
    d.text((80, y), name, font=F_B, fill=WHITE)
    d.text((430, y), pts, font=F_NUM, fill=BLUE)
    d.text((540, y + 4), note, font=F_SMALL, fill=GRAY)
    y += 34
d.text((80, y), "Requisito: conectado <48h y contribucion semanal >0", font=F_BS, fill=GREEN)
y += 28
d.text((80, y), "R4 = score >=70 y poder >=80M   |   R3 = score >=45", font=F_BS, fill=GOLD)
y += 52

# ---------- top 10 ----------
card(410)
line("TOP 10 POR MERITO", F_H, GOLD, x=70)
d.text((80, y), "#", font=F_BS, fill=GRAY)
d.text((140, y), "Miembro", font=F_BS, fill=GRAY)
d.text((470, y), "Score", font=F_BS, fill=GRAY)
d.text((610, y), "Dato clave", font=F_BS, fill=GRAY)
y += 30
top = [
    ("Tmw77", "91.4", "100M - top-10 en todo"),
    ("khonglamphien", "90.9", "109M - #8 kills"),
    ("szomj4s", "90.1", "113M - #8 semanal"),
    ("Arun nl", "87.7", "#1 donacion hoy"),
    ("Bane979", "87.4", "#2 matanzas"),
    ("Makina", "87.1", "Nv26 - #7 semanal"),
    ("LOVE YOU NA", "86.2", "#3 semanal"),
    ("Dustboy2", "84.1", "111M - #4 semanal"),
    ("Doramon1234", "81.8", "105M - constante"),
    ("Morris Joan", "80.7", "#1 semanal"),
]
for i, (n, s, key) in enumerate(top, 1):
    c = GOLD if i <= 3 else WHITE
    d.text((80, y), str(i), font=F_NUM, fill=c)
    d.text((140, y), n, font=F_B, fill=c)
    d.text((470, y), s, font=F_NUM, fill=BLUE)
    d.text((610, y + 4), key, font=F_SMALL, fill=GRAY)
    y += 34
y += 30

# ---------- decisiones ----------
card(340)
line("DECISIONES", F_H, GOLD, x=70)
dec = [
    ("Morris Joan -> R4 RECLUTADOR", GREEN, "#1 contrib. semanal (74,500) - el miembro mas constante"),
    ("Bane979 -> R4 (GUERRA)", GREEN, "#2 matanzas (478,821) y top-20 donacion"),
    ("WF LEGEND -> R4 (PODER)", GREEN, "Nv26 - 88.7M, #17 kills y donacion constante - score 77.6"),
    ("Sammy bC -> fuera de R4", RED, "#93 en matanzas (ultimo) y #82 donacion - score 24.9"),
]
for t, c, note in dec:
    d.text((80, y), t, font=F_B, fill=c)
    y += 32
    d.text((105, y), note, font=F_SMALL, fill=GRAY)
    y += 40
d.text((80, y), "Los cargos rotan: se revisan con datos cada semana.", font=F_BS, fill=WHITE)
y += 46

# ---------- aviso ----------
card(190)
line("AVISO A INACTIVOS", F_H, RED, x=70)
line("7 miembros con CERO contribucion semanal:", F_BS, WHITE, x=80)
line("Corbs1 (12d) - EMOTIONLESs (5d) - oMagojo (3d)", F_BS, GRAY, x=80)
line("GuRu - TACTICZ - JSTIVENCC - mehdimoradi", F_BS, GRAY, x=80)
line("Sin conexion ni donacion -> proxima revision: expulsion", F_BS, RED, x=80)
y += 44

d.text((60, H - 56), "ALLIANCE - datos extraidos del ranking de alianza", font=F_SMALL, fill=GRAY)
img.save("baremo_cargos.png")
print("ok -> baremo_cargos.png")
