"""dashboard.py — ventana de estado del bot (tkinter, sin dependencias).

Muestra en vivo lo que hace el watch: estado del juego/watch, ultimas
acciones (claims, VS, chat, alertas de ataque) leyendo %TEMP%\\lastz_watch.log.

Uso: python dashboard.py   (o doble click en dashboard.bat)
"""
import os, re, sys, time, glob, subprocess, threading
import tkinter as tk
from tkinter import ttk

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(os.environ['TEMP'], 'lastz_watch.log')
GAME = 'Survival.exe'
NO_WIN = ({'creationflags': subprocess.CREATE_NO_WINDOW}
          if hasattr(subprocess, 'CREATE_NO_WINDOW') else {})
MAX_LINES = 400


def proc_alive(name):
    try:
        out = subprocess.run(['tasklist', '/NH'], capture_output=True,
                             text=True, timeout=5, **NO_WIN).stdout.lower()
        return name.lower() in out
    except Exception:
        return False


def watch_alive():
    """Watch vivo = log escrito hace <90s (mas fiable que tasklist con pythonw)."""
    try:
        return time.time() - os.path.getmtime(LOG) < 90
    except Exception:
        return False


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('lastz-companion — Estado')
        self.geometry('560x460')
        self.attributes('-topmost', True)

        top = ttk.Frame(self)
        top.pack(fill='x', padx=8, pady=(8, 4))
        self.lbl_game = ttk.Label(top, text='🟡 juego: ...')
        self.lbl_game.pack(side='left')
        self.lbl_watch = ttk.Label(top, text='🟡 watch: ...')
        self.lbl_watch.pack(side='left', padx=12)
        self.lbl_vs = ttk.Label(top, text='VS hoy: —')
        self.lbl_vs.pack(side='right')

        self.txt = tk.Text(self, wrap='none', font=('Consolas', 9),
                           bg='#1e1e1e', fg='#d4d4d4', state='disabled')
        self.txt.tag_config('alert', foreground='#ff6b6b')
        self.txt.tag_config('ok', foreground='#7ee787')
        self.txt.tag_config('chat', foreground='#79c0ff')
        self.txt.tag_config('dim', foreground='#8b949e')
        sb = ttk.Scrollbar(self, command=self.txt.yview)
        self.txt.configure(yscrollcommand=sb.set)
        self.txt.pack(fill='both', expand=True, padx=8)
        sb.place(relx=1.0, rely=0.05, relheight=0.9, anchor='ne')

        btns = ttk.Frame(self)
        btns.pack(fill='x', padx=8, pady=6)
        ttk.Button(btns, text='Configuración',
                   command=lambda: subprocess.Popen(
                       [sys.executable, os.path.join(HERE, 'config_gui.py')])).pack(side='left')
        ttk.Button(btns, text='Carpeta de datos',
                   command=lambda: os.startfile(os.path.abspath(
                       os.path.join(HERE, '..', 'ranking')))).pack(side='left', padx=6)
        ttk.Button(btns, text='Cerrar', command=self.destroy).pack(side='right')

        self._lines = []
        self._pos = 0
        self._poll()

    # ---------- log tail ----------
    def _read_new(self):
        try:
            size = os.path.getsize(LOG)
        except OSError:
            return []
        if size < self._pos:
            self._pos = 0  # log rotado
        if size == self._pos:
            return []
        with open(LOG, 'r', encoding='utf-8', errors='replace') as f:
            f.seek(self._pos)
            chunk = f.read()
        self._pos = f.tell() if False else size
        return chunk.splitlines()

    INTEREST = ('[watch]', '[alliance]', '[r4r5]', '[chat->', '[sugerido',
                '[auto-cooldown', '[vs->', '[alert->', '[news]', 'ATAQUE',
                'ERROR', 'error', 'fail', 'VS hoy', 'VS:')

    def _poll(self):
        game = proc_alive(GAME)
        watch = watch_alive()
        self.lbl_game.config(text='🟢 juego: corriendo' if game else '⚫ juego: cerrado',
                             foreground='#3fb950' if game else '#8b949e')
        self.lbl_watch.config(text='🟢 watch: activo' if watch else '🔴 watch: inactivo',
                              foreground='#3fb950' if watch else '#f85149')

        new = [l for l in self._read_new() if l.strip()]
        vs_today = None
        for l in new:
            m = re.search(r'VS hoy: yo=(\d+)', l) or re.search(r'VS: \+?-?\d+ pts \(hoy=(\d+)', l)
            if m:
                vs_today = int(m.group(1))
            if any(k in l for k in self.INTEREST):
                self._lines.append(l)
        if vs_today is not None:
            self._vs = vs_today
        if hasattr(self, '_vs'):
            self.lbl_vs.config(text='VS hoy: %s' % format(self._vs, ','))

        if len(self._lines) > MAX_LINES:
            self._lines = self._lines[-MAX_LINES:]
        if new:
            self.txt.configure(state='normal')
            for l in self._lines[-len(new):]:
                tag = 'dim'
                if 'ATAQUE' in l or 'error' in l.lower() or 'fail' in l.lower():
                    tag = 'alert'
                elif l.startswith('[alliance]') or l.startswith('[r4r5]'):
                    tag = 'chat'
                elif l.startswith('[watch]') or '[vs->' in l:
                    tag = 'ok'
                self.txt.insert('end', l[:200] + '\n', tag)
            self.txt.see('end')
            self.txt.configure(state='disabled')
        self.after(2000, self._poll)


if __name__ == '__main__':
    App().mainloop()
