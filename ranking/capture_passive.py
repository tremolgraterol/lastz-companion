"""Captura pasiva: guarda pages/page_NN.png cada vez que el panel cambie.
El USUARIO scrollea la lista manualmente. Escribe 'fin' + Enter para parar.
"""
import sys, time, os, threading
import cv2
import bot

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
OUT = os.path.join(bot.BASE_DIR, 'pages')
os.makedirs(OUT, exist_ok=True)
PANEL = (545, 55, 370, 700)

stop = False

def wait_input():
    global stop
    input()
    stop = True

threading.Thread(target=wait_input, daemon=True).start()

hwnd = bot.find_game_window()
prev = None
i = 0
while not stop and i < 300:
    img = bot.screenshot(hwnd)
    x, y, w, h = PANEL
    s = hash(img[y:y + h, x:x + w].tobytes())
    if s != prev:
        prev = s
        cv2.imwrite(os.path.join(OUT, f'page_{i:03d}.png'), img)
        print(f'page_{i:03d}.png', flush=True)
        i += 1
    time.sleep(0.6)
print('fin')
