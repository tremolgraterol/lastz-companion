"""Captura pages/*.png de la lista de miembros — cierra toasts entre páginas."""
import sys, time, os
import cv2
import pyautogui
import bot

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
OUT = os.path.join(bot.BASE_DIR, 'pages')
os.makedirs(OUT, exist_ok=True)
PANEL = (545, 55, 370, 700)


def sig(img):
    x, y, w, h = PANEL
    return hash(img[y:y + h, x:x + w].tobytes())


def scroll_down(hwnd, px=230):
    x, y, w, h = bot.client_rect(hwnd)
    sx, sy = x + 640, y + 600
    pyautogui.moveTo(sx, sy, duration=0.15)
    pyautogui.dragTo(sx, sy - px, duration=0.55, button='left')
    time.sleep(0.8)


def scroll_top(hwnd):
    x, y, w, h = bot.client_rect(hwnd)
    prev = None
    for _ in range(30):
        img = bot.screenshot(hwnd)
        s = sig(img)
        if s == prev:
            return
        prev = s
        pyautogui.moveTo(x + 640, y + 300, duration=0.1)
        pyautogui.dragTo(x + 640, y + 650, duration=0.4, button='left')
        time.sleep(0.3)


def main():
    hwnd = bot.find_game_window()
    bot.focus(hwnd)
    scroll_top(hwnd)
    x, y, w, h = bot.client_rect(hwnd)
    prev = None
    for i in range(60):
        # cerrar toasts/notificaciones tocando zona vacía del mapa
        pyautogui.click(x + 400, y + 400)
        time.sleep(0.4)
        img = bot.screenshot(hwnd)
        s = sig(img)
        if s == prev:
            break
        prev = s
        cv2.imwrite(os.path.join(OUT, f'page_{i:02d}.png'), img)
        print(f'page_{i:02d}.png')
        scroll_down(hwnd)
    bot.log('captura terminada')


if __name__ == '__main__':
    main()
