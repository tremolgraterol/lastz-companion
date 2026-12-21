"""dashboard.py — panel grafico del bot (tkinter, sin dependencias).

Pestanas:
  Estado     — salud del sistema: juego, watch, miembros online, VS del dia
  Actividad  — presencia.png (mapa dia x hora) + actividad.png (analisis)
  Informes   — informe.png semanal + baremo_cargos.png + botones regenerar
  Logs       — feed en vivo de %TEMP%\\lastz_watch.log (claims/chat/alertas)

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
FROZEN = getattr(sys, 'frozen', False)
# En exe: paquete = carpeta del exe; los scripts .py del ranking no van
# en el paquete (solo el admin los usa) — se desactiva "generar imagenes".
BASE_DIR = os.path.dirname(sys.executable) if FROZEN else HERE
ROOT = BASE_DIR if FROZEN else os.path.abspath(os.path.join(HERE, '..'))
RANK = os.path.join(ROOT, 'ranking')
LOG = os.path.join(os.environ['TEMP'], 'lastz_watch.log')
DASH_LOCK = os.path.join(os.environ['TEMP'], 'lastz_dashboard.lock')
GAME = 'Survival.exe'
NO_WIN = ({'creationflags': subprocess.CREATE_NO_WINDOW}
          if hasattr(subprocess, 'CREATE_NO_WINDOW') else {})
MAX_LINES = 500
IMG_W = 500  # ancho de las imagenes en el panel


def proc_alive(name):
    try:
        out = subprocess.run(['tasklist', '/NH'], capture_output=True,
                             text=True, timeout=5, **_NO_WIN).stdout.lower()
        return name.lower() in out
    except Exception:
        return False


def watch_alive():
    try:
        return time.time() - os.path.getmtime(LOG) < 90
    except Exception:
        return False


def _latest_informe():
    fs = glob.glob(os.path.join(RANK, 'historial', '*', 'informe.png'))
    return max(fs, key=os.path.getmtime) if fs else None


class ScrollImgs(tk.Frame):
    """Lienzo con scroll vertical que muestra varias imagenes apiladas."""

    def __init__(self, parent):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, width=IMG_W + 64, highlightthickness=0,
                                bg='#161b22')
        sb = ttk.Scrollbar(self, orient='vertical', command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=sb.set)
        sb.pack(side='right', fill='y')
        self.canvas.pack(side='left', fill='both', expand=True)
        self._refs = []

    def load(self, items):
        """items = [(path, titulo), ...] — se dibujan apiladas."""
        self.canvas.delete('all')
        self._refs = []
        self._maxw = 0
        y = 8
        W = IMG_W
        for path, title in items:
            self.canvas.create_text(W // 2 + 12, y, text=title,
                                    fill='#58a6ff', font=('Segoe UI', 10, 'bold'))
            y += 18
            if not path or not os.path.exists(path):
                self.canvas.create_text(W // 2 + 12, y + 30,
                                        text='sin imagen — genera el reporte',
                                        fill='#8b949e')
                y += 70
                continue
            try:
                # PhotoImage nativo (Tk 8.6 lee PNG) + subsample para
                # reducir — sin dependencia de PIL en el exe
                im = tk.PhotoImage(file=path)
                factor = max(1, im.width() // (W + 40))
                if factor > 1:
                    im = im.subsample(factor, factor)
                w, h = im.width(), im.height()
                self._maxw = max(getattr(self, '_maxw', 0), w)
                self._refs.append(im)
                self.canvas.create_image(12, y, image=im, anchor='nw')
                y += h + 16
            except Exception as e:
                self.canvas.create_text(12, y, text='error: %s' % e,
                                        fill='#f85149', anchor='nw')
                y += 30
        self.canvas.configure(scrollregion=(0, 0, self._maxw + 24, y + 8))
        self.canvas.yview_moveto(0)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('lastz-companion')
        self.geometry('600x640')
        self.minsize(520, 480)
        self.attributes('-topmost', True)
        # lockfile: auto_bot lo usa para reiniciar el dashboard tras un
        # git pull (repo actualizado -> codigo nuevo -> relanzar)
        try:
            open(DASH_LOCK, 'w').write(str(os.getpid()))
        except OSError:
            pass
        self.protocol('WM_DELETE_WINDOW', self._on_close)

        # ---------- cabecera de estado ----------
        head = ttk.Frame(self)
        head.pack(fill='x', padx=10, pady=(10, 4))
        ttk.Label(head, text='lastz-companion',
                  font=('Segoe UI', 13, 'bold')).pack(side='left')
        self.chips = {}
        for key, label in (('game', 'juego'), ('watch', 'watch'),
                           ('online', 'online'), ('vs', 'VS hoy')):
            self.chips[key] = ttk.Label(head, text='%s: —' % label)
            self.chips[key].pack(side='right', padx=6)

        # ---------- pestanas ----------
        nb = ttk.Notebook(self)
        nb.pack(fill='both', expand=True, padx=8, pady=4)

        self._tab_estado(nb)
        self._tab_actividad(nb)
        self._tab_informes(nb)
        self._tab_logs(nb)

        # ---------- barra inferior: reinicios ----------
        bar = ttk.Frame(self)
        bar.pack(fill='x', padx=8, pady=(0, 8))
        ttk.Button(bar, text='↻ Reiniciar bot',
                   command=self._restart_bot).pack(side='left')
        ttk.Button(bar, text='⟳ Reiniciar app',
                   command=self._restart_app).pack(side='left', padx=6)
        ttk.Button(bar, text='Cerrar', command=self._on_close).pack(side='right')

        # estado del log
        self._lines = []
        self._pos = 0
        self._vs = None
        self._online = None
        self._ally = None   # 'NOMBRE | ABR | cur/max | lider'
        self._me = None     # 'nombre | server | poder'
        self._poll()

    def _on_close(self):
        try:
            os.remove(DASH_LOCK)
        except OSError:
            pass
        self.destroy()

    def _restart_bot(self):
        if getattr(self, 'restart_hook', None):
            try:
                self.restart_hook()
            except Exception:
                pass
            return
        # fallback (dashboard suelto): matar procesos lastz_agent —
        # el watchdog los relanza con codigo fresco
        try:
            subprocess.run(
                ['powershell', '-NoProfile', '-Command',
                 "Get-CimInstance Win32_Process -Filter \"Name like 'python%'\" | "
                 "Where-Object {$_.CommandLine -match 'lastz_agent'} | "
                 "ForEach-Object {Stop-Process -Id $_.ProcessId -Force}"],
                capture_output=True, timeout=15, **NO_WIN)
        except Exception:
            pass

    def _restart_app(self):
        try:
            self.restart_app_hook()
        except Exception:
            # dashboard.exe suelto: se relanza a si mismo
            try:
                subprocess.Popen([sys.executable])
            except Exception:
                pass
            self._on_close()

    def _config_cmd(self):
        """Como abrir la config: exe unico (--config) o config_gui.exe."""
        if FROZEN:
            if 'companion' in os.path.basename(sys.executable).lower():
                return [sys.executable, '--config']
            return [os.path.join(BASE_DIR, 'config_gui.exe')]
        return [sys.executable, os.path.join(HERE, 'config_gui.py')]

    # ================= TAB ESTADO =================
    def _tab_estado(self, nb):
        f = ttk.Frame(nb)
        nb.add(f, text='  Estado  ')
        cards = ttk.Frame(f)
        cards.pack(fill='x', padx=10, pady=10)
        self.card_game = self._card(cards, 0, 0, 'JUEGO')
        self.card_watch = self._card(cards, 0, 1, 'WATCH (bot)')
        self.card_ally = self._card(cards, 1, 0, 'ALIANZA')
        self.card_me = self._card(cards, 1, 1, 'JUGADOR')
        self.card_online = self._card(cards, 2, 0, 'MIEMBROS ONLINE')
        self.card_vs = self._card(cards, 2, 1, 'VS HOY')
        self.card_last = self._card(cards, 3, 0, 'ULTIMA ACTIVIDAD', span=2)

        info = ttk.LabelFrame(f, text='Qué hace el bot ahora')
        info.pack(fill='both', expand=True, padx=10, pady=(0, 10))
        self.lbl_info = tk.Label(info, justify='left', anchor='nw',
                                 font=('Segoe UI', 9), bg='#161b22',
                                 fg='#c9d1d9', padx=10, pady=8)
        self.lbl_info.pack(fill='both', expand=True)
        self._info_text = (
            'El watch trabaja solo cada ~45s:\n\n'
            '• Ayuda a todos los aliados (puntos de alianza)\n'
            '• Repara colas terminadas + cura heridos del hospital\n'
            '• Reclama correo, regalos, radar, tareas, recursos\n'
            '• Responde chats de alianza / R4-R5 (según config)\n'
            '• Avisa si te atacan (notificación Windows + sonido)\n'
            '• Guarda snapshots VS para el ranking semanal\n\n'
            'Todo se ve en vivo en la pestaña Logs.')
        self.lbl_info.config(text=self._info_text)

    def _card(self, parent, r, c, title, span=1):
        fr = ttk.LabelFrame(parent, text=title)
        fr.grid(row=r, column=c, columnspan=span, sticky='nsew',
                padx=4, pady=4)
        parent.rowconfigure(r, weight=1)
        for i in range(span):
            parent.columnconfigure(c + i, weight=1)
        val = tk.Label(fr, text='—', font=('Segoe UI', 16, 'bold'),
                       bg='#161b22', fg='#3fb950', padx=8, pady=6)
        val.pack(fill='both', expand=True)
        return val

    # ================= TAB ACTIVIDAD =================
    def _tab_actividad(self, nb):
        f = ttk.Frame(nb)
        nb.add(f, text='  Actividad  ')
        self.img_act = ScrollImgs(f)
        self.img_act.pack(fill='both', expand=True, padx=6, pady=6)
        ttk.Label(f, text='Presencia: quién se conecta y cuándo '
                  '(día × hora). Actividad: análisis semanal por miembro. '
                  'Se regeneran con los scripts gen_*_img.py',
                  foreground='#8b949e').pack(fill='x', padx=10, pady=(0, 8))
        self._load_activity_tab()

    def _load_activity_tab(self):
        self.img_act.load([
            (os.path.join(RANK, 'presencia.png'),
             'PRESENCIA — mapa día × hora + más conectados'),
            (os.path.join(RANK, 'actividad.png'),
             'ACTIVIDAD — bandas, top 15, farms aparte, inactivos >24h'),
        ])

    # ================= TAB INFORMES =================
    def _tab_informes(self, nb):
        f = ttk.Frame(nb)
        nb.add(f, text='  Informes  ')
        top = ttk.Frame(f)
        top.pack(fill='x', padx=10, pady=8)
        if not FROZEN:
            ttk.Button(top, text='Generar imágenes del domingo',
                       command=self._gen_informe).pack(side='left')
        ttk.Button(top, text='Configuración',
                   command=lambda: subprocess.Popen(self._config_cmd())
                   ).pack(side='left', padx=6)
        if os.path.isdir(RANK):
            ttk.Button(top, text='Abrir carpeta',
                       command=lambda: os.startfile(RANK)).pack(side='left')
        self.img_inf = ScrollImgs(f)
        self.img_inf.pack(fill='both', expand=True, padx=6, pady=(0, 6))
        self._load_informe_tab()
        ttk.Label(f, text='Informe semanal (baremo + deltas) — '
                  'historial/<fecha>/informe.png',
                  foreground='#8b949e').pack(fill='x', padx=10, pady=(0, 8))

    def _load_informe_tab(self):
        self.img_inf.load([
            (_latest_informe(), 'INFORME SEMANAL — baremo + deltas'),
            (os.path.join(ROOT, 'captures', 'baremo_cargos.png'),
             'BAREMO DE CARGOS — evaluación de oficiales'),
        ])

    def _gen_informe(self):
        self.lbl_status = getattr(self, 'lbl_status', None)
        def work():
            for s in (['gen_informe_img.py'], ['gen_baremo_img.py'],
                      ['gen_presencia_img.py'], ['gen_actividad_img.py']):
                subprocess.run([sys.executable, '-X', 'utf8', '-u'] + s,
                               cwd=RANK, capture_output=True, timeout=300)
            self.after(0, self._reload_images)
        threading.Thread(target=work, daemon=True).start()

    def _reload_images(self):
        self._load_activity_tab()
        self._load_informe_tab()

    # ================= TAB LOGS =================
    def _tab_logs(self, nb):
        f = ttk.Frame(nb)
        nb.add(f, text='  Logs  ')
        self.txt = tk.Text(f, wrap='none', font=('Consolas', 9),
                           bg='#0d1117', fg='#c9d1d9', state='disabled')
        self.txt.tag_config('alert', foreground='#ff7b72')
        self.txt.tag_config('ok', foreground='#3fb950')
        self.txt.tag_config('chat', foreground='#79c0ff')
        self.txt.tag_config('dim', foreground='#8b949e')
        sb = ttk.Scrollbar(f, command=self.txt.yview)
        self.txt.configure(yscrollcommand=sb.set)
        sb.pack(side='right', fill='y')
        self.txt.pack(fill='both', expand=True, padx=6, pady=6)

    # ---------- polling ----------
    INTEREST = ('[watch]', '[alliance]', '[r4r5]', '[chat->', '[sugerido',
                '[auto-cooldown', '[vs->', '[alert->', '[news]', 'ATAQUE',
                'ERROR', 'error', 'fail', 'VS hoy', 'VS:')

    def _read_new(self):
        try:
            size = os.path.getsize(LOG)
        except OSError:
            return []
        if size < self._pos:
            self._pos = 0
        if size == self._pos:
            return []
        with open(LOG, 'r', encoding='utf-8', errors='replace') as f:
            f.seek(self._pos)
            chunk = f.read()
            self._pos = f.tell()
        return chunk.splitlines()

    def _set_card(self, widget, text, color):
        widget.config(text=text, fg=color)

    def _poll(self):
        game = proc_alive(GAME)
        watch = watch_alive()
        now = time.time()
        try:
            age = int(now - os.path.getmtime(LOG))
        except Exception:
            age = -1

        self._set_card(self.card_game,
                       'CORRIENDO' if game else 'CERRADO',
                       '#3fb950' if game else '#8b949e')
        self._set_card(self.card_watch,
                       'ACTIVO' if watch else 'INACTIVO',
                       '#3fb950' if watch else '#f85149')
        self.chips['game'].config(
            text='juego: ' + ('ON' if game else 'off'))
        self.chips['watch'].config(
            text='watch: ' + ('ON' if watch else 'off'))

        new = [l for l in self._read_new() if l.strip()]
        for l in new:
            m = re.search(r'VS hoy: yo=(\d+)', l) or \
                re.search(r'VS: \+?-?\d+ pts \(hoy=(\d+)', l)
            if m:
                self._vs = int(m.group(1))
            m2 = re.search(r'presencia: (\d+) conectados', l)
            if m2:
                self._online = int(m2.group(1))
            ma = re.search(r'\[watch\] ally: (.+)', l)
            if ma:
                self._ally = ma.group(1).strip()
            mm = re.search(r'\[watch\] me: (.+)', l)
            if mm:
                self._me = mm.group(1).strip()
            if any(k in l for k in self.INTEREST):
                self._lines.append(l)

        self.chips['vs'].config(
            text='VS hoy: ' + (format(self._vs, ',') if self._vs is not None else '—'))
        self.chips['online'].config(
            text='online: ' + (str(self._online) if self._online is not None else '—'))
        # alianza: 'NOMBRE | ABR | cur/max | lider' -> tarjeta compacta
        if self._ally:
            parts = [p.strip() for p in self._ally.split('|')]
            nombre = parts[0] if parts else '?'
            abbr = parts[1] if len(parts) > 1 else ''
            miembros = parts[2] if len(parts) > 2 else ''
            self._set_card(self.card_ally,
                           '%s [%s]\n%s miembros' % (nombre, abbr, miembros),
                           '#58a6ff')
        # jugador: 'nombre | server | poder'
        if self._me:
            parts = [p.strip() for p in self._me.split('|')]
            nombre = parts[0] if parts else '?'
            server = parts[1] if len(parts) > 1 else ''
            try:
                poder = int(float(parts[2])) if len(parts) > 2 else 0
                ptxt = '%.1fM' % (poder / 1e6) if poder >= 1e6 else str(poder)
            except Exception:
                ptxt = ''
            self._set_card(self.card_me,
                           '%s\nsrv %s · %s' % (nombre, server, ptxt),
                           '#d2a8ff')
        self._set_card(self.card_online,
                       str(self._online) if self._online is not None else '—',
                       '#58a6ff')
        self._set_card(self.card_vs,
                       format(self._vs, ',') if self._vs is not None else '—',
                       '#d29922')
        self._set_card(self.card_last,
                       'hace %ds' % age if age >= 0 else 'sin log',
                       '#8b949e' if age < 90 else '#f85149')

        if len(self._lines) > MAX_LINES:
            self._lines = self._lines[-MAX_LINES:]
        if new:
            self.txt.configure(state='normal')
            shown = 0
            for l in self._lines[-len(new):]:
                if not any(k in l for k in self.INTEREST):
                    continue
                tag = 'dim'
                if 'ATAQUE' in l or 'error' in l.lower() or 'fail' in l.lower():
                    tag = 'alert'
                elif l.startswith(('[alliance]', '[r4r5]')):
                    tag = 'chat'
                elif l.startswith(('[watch]', '[vs->', '[news]')):
                    tag = 'ok'
                self.txt.insert('end', l[:200] + '\n', tag)
                shown += 1
            self.txt.see('end')
            self.txt.configure(state='disabled')
        self.after(2000, self._poll)


if __name__ == '__main__':
    App().mainloop()
