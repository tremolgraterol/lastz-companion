"""
Bot de automatización para Last Z (Survival.exe) - Windows.

Uso:
    python bot.py                # ejecuta routine() en bucle
    python bot.py --shot         # captura la ventana del juego a shot.png
    python bot.py --find X       # busca templates\\X.png y muestra confianza/posición

Tecla ESC detiene el bot en cualquier momento.

Plantillas: recorta PNGs de los botones del juego y guárdalos en .\\templates\\
Luego en routine() los usas por nombre:  click("atacar")  ->  templates\\atacar.png
Consejo: usa --shot para capturar la ventana y recorta desde ahí.
"""

import argparse
import ctypes
import os
import random
import sys
import time

import cv2
import numpy as np
import pyautogui
import win32api
import win32con
import win32gui
import win32process
from PIL import ImageGrab

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")

PROC_NAMES = {"survival.exe", "last z.exe"}
TITLE_HINTS = ("lastz", "last z", "survival")

pyautogui.FAILSAFE = True  # ratón a la esquina superior izquierda = abortar


class AbortBot(Exception):
    pass


# ---------- ventana ----------

def find_game_window():
    """Devuelve el hwnd de la ventana del juego o None. Prioriza el match por proceso."""
    by_proc, by_title = [], []

    def cb(hwnd, _):
        if not win32gui.IsWindowVisible(hwnd) or win32gui.GetWindowTextLength(hwnd) == 0:
            return
        try:
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            h = win32api.OpenProcess(0x0400, False, pid)  # PROCESS_QUERY_INFORMATION
            exe = os.path.basename(win32process.GetModuleFileNameEx(h, 0)).lower()
            win32api.CloseHandle(h)
        except Exception:
            return
        title = win32gui.GetWindowText(hwnd).lower()
        if exe in PROC_NAMES:
            by_proc.append(hwnd)
        elif any(t in title for t in TITLE_HINTS) and exe not in ("devin.exe",):
            by_title.append(hwnd)

    win32gui.EnumWindows(cb, None)
    return (by_proc or by_title or [None])[0]


def focus(hwnd):
    if win32gui.IsIconic(hwnd):
        win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        time.sleep(0.3)
    if win32gui.GetForegroundWindow() == hwnd:
        return
    try:
        # pulsar Alt desbloquea el cambio de foco en Windows
        ctypes.windll.user32.keybd_event(0x12, 0, 0, 0)
        ctypes.windll.user32.keybd_event(0x12, 0, 2, 0)
        cur = win32api.GetCurrentThreadId()
        tgt = win32process.GetWindowThreadProcessId(hwnd)[0]
        ctypes.windll.user32.AttachThreadInput(cur, tgt, True)
        try:
            win32gui.SetForegroundWindow(hwnd)
        finally:
            ctypes.windll.user32.AttachThreadInput(cur, tgt, False)
    except Exception:
        pass  # basta con que sea visible para clicar
    time.sleep(0.4)


def client_rect(hwnd):
    """Posición (x, y, w, h) del área cliente en coordenadas de pantalla."""
    l, t, r, b = win32gui.GetClientRect(hwnd)
    x, y = win32gui.ClientToScreen(hwnd, (l, t))
    return x, y, r - l, b - t


# ---------- captura y matching ----------

def screenshot(hwnd):
    """Captura el área cliente del juego -> imagen BGR (numpy)."""
    x, y, w, h = client_rect(hwnd)
    img = ImageGrab.grab(bbox=(x, y, x + w, y + h), all_screens=True)
    return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)


_templates = {}
_warned = set()


def load_template(name):
    if name not in _templates:
        path = name if os.path.isabs(name) else os.path.join(TEMPLATES_DIR, name + ".png")
        img = cv2.imread(path)
        if img is None:
            raise FileNotFoundError(f"Plantilla no encontrada: {path}")
        _templates[name] = img
    return _templates[name]


def locate_all(hwnd, name, threshold=0.75):
    """Devuelve TODAS las coincidencias de la plantilla [(cx, cy, conf), ...] con NMS."""
    try:
        tpl = load_template(name)
    except FileNotFoundError:
        return []
    screen = screenshot(hwnd)
    th, tw = tpl.shape[:2]
    res = cv2.matchTemplate(screen, tpl, cv2.TM_CCOEFF_NORMED)
    ys, xs = np.where(res >= threshold)
    pts = sorted(zip(xs, ys, res[ys, xs]), key=lambda p: -p[2])
    out = []
    for x, y, c in pts:
        if all(abs(x - ox) > tw // 2 or abs(y - oy) > th // 2 for ox, oy, _ in out):
            out.append((x + tw // 2, y + th // 2, c))
    return out


def locate(hwnd, name, threshold=0.8, scales=(1.0, 0.9, 1.1), region=None):
    """Busca la plantilla en la ventana. Devuelve (cx, cy, conf) en coords de cliente o None.
    region=(x,y,w,h) limita la búsqueda a esa zona."""
    try:
        tpl = load_template(name)
    except FileNotFoundError as e:
        if name not in _warned:
            _warned.add(name)
            print(f"AVISO: {e}")
        return None
    screen = screenshot(hwnd)
    ox, oy = 0, 0
    if region:
        ox, oy, rw, rh = region
        screen = screen[oy:oy + rh, ox:ox + rw]
    best = None
    for s in scales:
        t = cv2.resize(tpl, None, fx=s, fy=s) if s != 1.0 else tpl
        if t.shape[0] > screen.shape[0] or t.shape[1] > screen.shape[1]:
            continue
        res = cv2.matchTemplate(screen, t, cv2.TM_CCOEFF_NORMED)
        _, conf, _, loc = cv2.minMaxLoc(res)
        if best is None or conf > best[0]:
            best = (conf, loc, t.shape[1], t.shape[0])
    if best and best[0] >= threshold:
        conf, (x, y), w, h = best
        return ox + x + w // 2, oy + y + h // 2, conf
    return None


# ---------- acciones ----------

def esc_pressed():
    return ctypes.windll.user32.GetAsyncKeyState(0x1B) & 0x8000


def wait(seconds):
    """Espera abortable con ESC."""
    end = time.time() + seconds
    while time.time() < end:
        if esc_pressed():
            raise AbortBot()
        time.sleep(0.1)


def click_pos(hwnd, cx, cy):
    x, y, _, _ = client_rect(hwnd)
    pyautogui.moveTo(x + cx, y + cy,
                     duration=random.uniform(0.15, 0.35),
                     tween=pyautogui.easeOutQuad)
    wait(random.uniform(0.05, 0.15))
    pyautogui.click()


def tap(hwnd, cx, cy):
    click_pos(hwnd, cx, cy)


def wait_for(hwnd, name, timeout=30, threshold=0.8, poll=0.7, region=None):
    """Espera a que aparezca la plantilla. Devuelve (cx, cy, conf) o None si expira."""
    end = time.time() + timeout
    while time.time() < end:
        if esc_pressed():
            raise AbortBot()
        hit = locate(hwnd, name, threshold, region=region)
        if hit:
            return hit
        time.sleep(poll)
    return None


def click(hwnd, name, timeout=15, threshold=0.8, settle=0.5, region=None):
    """Espera la plantilla y hace clic en su centro. True si tuvo éxito."""
    hit = wait_for(hwnd, name, timeout, threshold, region=region)
    if not hit:
        return False
    wait(settle)
    click_pos(hwnd, hit[0], hit[1])
    return True


def exists(hwnd, name, threshold=0.8, region=None):
    return locate(hwnd, name, threshold, region=region) is not None


# ---------- subrutinas ----------

def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


DELETE_READ_MAIL = True  # poner a False para no borrar correos

def go_back(hwnd, times=1):
    """Pulsa el botón volver/atras genérico si existe."""
    for _ in range(times):
        if click(hwnd, "btn_back", timeout=3, threshold=0.75):
            wait(1.2)
        else:
            break


TOOLBAR = (1340, 590, 100, 240)  # región barra derecha: Alianza..Mundo


def do_mail(hwnd):
    """Correo -> Reclamar Todo -> (opcional) borrar todos -> volver."""
    if not click(hwnd, "icon_mail", timeout=6, region=TOOLBAR):
        return
    wait(2)
    click(hwnd, "mail_claim_all", timeout=3, threshold=0.7)
    wait(1)
    if DELETE_READ_MAIL and click(hwnd, "mail_batch", timeout=3, threshold=0.7):
        wait(1)
        click(hwnd, "mail_sel_all", timeout=3, threshold=0.7)
        wait(0.8)
        click(hwnd, "mail_eliminar", timeout=3, threshold=0.7)
        wait(1.2)
        click(hwnd, "btn_aceptar", timeout=3, threshold=0.7)
        wait(1.5)
    go_back(hwnd)
    log("Correo procesado")


def do_alliance(hwnd):
    """Alianza -> Ayuda (clic en peticiones) -> Regalos -> volver."""
    if not click(hwnd, "icon_alliance", timeout=6, region=TOOLBAR):
        return
    wait(2.5)
    if click(hwnd, "alliance_help", timeout=4, threshold=0.75):
        wait(1.5)
        click(hwnd, "help_all", timeout=3, threshold=0.8)  # botón "Ayudar a Todos"
        wait(0.5)
        go_back(hwnd)
        wait(1)
    if click(hwnd, "alliance_gifts", timeout=4, threshold=0.75):
        wait(2)
        if click(hwnd, "gift_claim_all", timeout=4, threshold=0.75):
            wait(2)
            tap(hwnd, 720, 600)  # cerrar splash de recompensa
            wait(1)
        go_back(hwnd)
        wait(1)
    go_back(hwnd)
    log("Alianza procesada")


BUBBLE_TEMPLATES = ["res_exp", "res_brown", "res_helmet", "res_gold",
                    "res_doc", "res_medic", "res_bolt", "res_flag"]

# zona clicable: excluye bordes con UI (izquierda sidebar, derecha toolbar, abajo)
BUBBLE_ZONE = (60, 60, 1340, 660)


def on_base_view(hwnd):
    """La barra derecha (icono Correo) solo está visible en la vista base."""
    return exists(hwnd, "icon_mail", threshold=0.75, region=TOOLBAR)


def find_bubbles_hough(hwnd):
    """Detecta círculos (burbujas) genéricos en la zona de juego."""
    x0, y0, x1, y1 = BUBBLE_ZONE
    img = screenshot(hwnd)[y0:y1, x0:x1]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gray = cv2.medianBlur(gray, 5)
    circles = cv2.HoughCircles(gray, cv2.HOUGH_GRADIENT, dp=1.2, minDist=45,
                               param1=80, param2=26, minRadius=11, maxRadius=22)
    if circles is None:
        return []
    return [(int(x + x0), int(y + y0)) for x, y, r in circles[0]]


_static_pts = []  # puntos estáticos (techos/decoración) — se ignoran entre ciclos


def _is_static(x, y):
    return any(abs(x - sx) < 35 and abs(y - sy) < 35 for sx, sy in _static_pts)


def do_collect(hwnd):
    """Clic en burbujas de recursos. Plantillas primero, luego círculos genéricos."""
    clicked = 0

    # fase 1: todas las coincidencias de cada plantilla
    for tpl in BUBBLE_TEMPLATES:
        if not on_base_view(hwnd):
            break
        for cx, cy, conf in locate_all(hwnd, tpl, threshold=0.7):
            if _is_static(cx, cy):
                continue
            click_pos(hwnd, cx, cy)
            clicked += 1
            wait(0.8)
            if not on_base_view(hwnd):
                _static_pts.append((cx, cy))  # abrió menú = icono de edificio
                go_back(hwnd)
                wait(0.5)
                break
    log(f"Collect plantillas: {clicked} clics")

    # fase 2: círculos genéricos (burbujas sin plantilla)
    for _ in range(6):
        if not on_base_view(hwnd):
            go_back(hwnd)
            break
        bubbles = [b for b in find_bubbles_hough(hwnd) if not _is_static(*b)]
        if not bubbles:
            break
        for bx, by in bubbles:
            click_pos(hwnd, bx, by)
            clicked += 1
            wait(0.35)
        wait(1.5)
        # los que sigan apareciendo son estáticos
        nuevos = find_bubbles_hough(hwnd)
        _static_pts.extend(b for b in bubbles if any(
            abs(b[0] - n[0]) < 20 and abs(b[1] - n[1]) < 20 for n in nuevos))
    if clicked:
        log(f"Recursos: {clicked} clics en burbujas")
    go_back(hwnd)  # por si quedó un menú de edificio abierto


HOSPITAL_POS = None  # (x, y) del hospital en la ventana; ej. (1057, 500)


def do_heal(hwnd):
    """Toca el hospital (si HOSPITAL_POS está definido) y pulsa Curar si aparece."""
    if not HOSPITAL_POS:
        return
    tap(hwnd, *HOSPITAL_POS)
    wait(1.5)
    click(hwnd, "heal_btn", timeout=3, threshold=0.7)
    wait(1)
    go_back(hwnd)


# ---------- rutina principal ----------

def routine(hwnd):
    """Un ciclo completo. Garantiza empezar en vista base antes de actuar."""
    for _ in range(3):
        if on_base_view(hwnd):
            break
        go_back(hwnd)
        wait(1)
    if not on_base_view(hwnd):
        log("No hay vista base (¿menú/chat abierto?). Esperando...")
        wait(30)
        return
    do_collect(hwnd)
    do_mail(hwnd)
    do_alliance(hwnd)
    do_heal(hwnd)
    wait(60)  # pausa entre ciclos


# ---------- main ----------

def main():
    ctypes.windll.user32.SetProcessDPIAware()  # coords correctas con escalado de pantalla

    ap = argparse.ArgumentParser()
    ap.add_argument("--shot", action="store_true", help="captura la ventana a shot.png y sale")
    ap.add_argument("--find", metavar="NOMBRE", help="busca templates\\NOMBRE.png y reporta")
    ap.add_argument("--loop", type=float, default=0, help="segundos de pausa entre ciclos de rutina")
    ap.add_argument("--crop", metavar="X,Y,W,H,NOMBRE[;...]",
                    help="recorta plantillas de shot.png (o en vivo con --live)")
    ap.add_argument("--live", action="store_true", help="con --crop, captura en vivo en vez de shot.png")
    ap.add_argument("--src", metavar="FILE", help="con --crop, recorta de FILE en vez de shot.png")
    args = ap.parse_args()

    print("Buscando ventana del juego...")
    hwnd = find_game_window()
    if not hwnd:
        sys.exit("No encuentro la ventana del juego. ¿Está abierto Last Z?")
    print(f"Ventana: '{win32gui.GetWindowText(hwnd)}' hwnd={hwnd}")

    focus(hwnd)

    if args.shot:
        out = os.path.join(BASE_DIR, "shot.png")
        cv2.imwrite(out, screenshot(hwnd))
        print(f"Captura guardada en {out}")
        return

    if args.crop:
        # recorta del último shot.png (o captura en vivo con --live)
        src = args.src or os.path.join(BASE_DIR, "shot.png")
        img = screenshot(hwnd) if args.live else cv2.imread(src)
        if img is None:
            sys.exit(f"No hay captura en {src}; usa --shot primero o --live")
        for spec in args.crop.split(";"):
            x, y, w, h, name = spec.split(",", 4)
            crop = img[int(y):int(y) + int(h), int(x):int(x) + int(w)]
            out = os.path.join(TEMPLATES_DIR, name + ".png")
            cv2.imwrite(out, crop)
            print(f"Plantilla guardada: {out} ({crop.shape[1]}x{crop.shape[0]})")
        return

    if args.find:
        hit = locate(hwnd, args.find, threshold=0.6)
        if hit:
            print(f"Encontrado en ({hit[0]}, {hit[1]}) conf={hit[2]:.2f}")
        else:
            print("No encontrado (o confianza < 0.6)")
        return

    print("Bot iniciado. Pulsa ESC para detener.")
    try:
        while True:
            routine(hwnd)
            if args.loop:
                wait(args.loop)
    except AbortBot:
        print("\nDetenido por ESC.")
    except pyautogui.FailSafeException:
        print("\nDetenido: ratón en la esquina de la pantalla (failsafe).")
    except KeyboardInterrupt:
        print("\nDetenido.")


if __name__ == "__main__":
    main()
