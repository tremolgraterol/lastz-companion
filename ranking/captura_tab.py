"""Captura automatica de una pestana del panel 'Estadisticas de ranking'.

Uso:
  python -u captura_tab.py poder          # captura pestana Poder
  python -u captura_tab.py matanzas
  python -u captura_tab.py diario
  python -u captura_tab.py semanal

Requisito: el panel de ranking abierto EN la pestana correcta, arriba del todo.
El script sube al tope por si acaso, luego scrollea guardando cada pantalla
en historial/<fecha>/<tab>/page_NN.png. Para cuando la vista no cambia
(fin de lista) o llega a --pages.
"""
import sys, os, time, datetime
import cv2
import pyautogui
import bot

PAGES_MAX = 20


def sig(img):
    return hash(img[180:700, 545:905].tobytes())


def main():
    tab = sys.argv[1] if len(sys.argv) > 1 else 'poder'
    fecha = datetime.date.today().isoformat()
    outdir = os.path.join(bot.BASE_DIR, 'historial', fecha, tab)
    os.makedirs(outdir, exist_ok=True)

    hwnd = bot.find_game_window()
    bot.focus(hwnd)
    x, y0, w, h = bot.client_rect(hwnd)

    # subir al tope hasta que la vista no cambie
    prev = None
    for _ in range(20):
        img = bot.screenshot(hwnd)
        s = sig(img)
        if s == prev:
            break
        prev = s
        pyautogui.moveTo(x + 720, y0 + 250, duration=0.1)
        pyautogui.dragTo(x + 720, y0 + 620, duration=0.4, button='left')
        time.sleep(0.4)

    time.sleep(0.6)
    last = None
    same = 0
    for i in range(PAGES_MAX):
        img = bot.screenshot(hwnd)
        s = sig(img)
        if s == last:
            same += 1
            if same >= 2:
                break
        else:
            same = 0
        last = s
        cv2.imwrite(os.path.join(outdir, f'page_{i:02d}.png'), img)
        bot.log(f'{tab} page_{i:02d}')
        pyautogui.moveTo(x + 720, y0 + 560, duration=0.1)
        pyautogui.dragTo(x + 720, y0 + 290, duration=0.45, button='left')
        time.sleep(0.7)
    bot.log(f'{tab}: {i} paginas en {outdir}')


if __name__ == '__main__':
    main()
