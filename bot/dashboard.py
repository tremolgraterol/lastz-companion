"""dashboard.py — panel grafico del bot (tkinter, sin dependencias).

Pestanas:
  Estado     — salud del sistema: juego, watch, miembros online, VS del dia
  Actividad  — presencia.png (mapa dia x hora) + actividad.png (analisis)
  Informes   — informe.png semanal + baremo_cargos.png + botones regenerar
  Logs       — feed en vivo de %TEMP%\\lastz_watch.log (claims/chat/alertas)

Uso: python dashboard.py   (o doble click en dashboard.bat)
"""
import os, re, sys, time, glob, csv, bisect, subprocess, threading
import collections, datetime as dt
import tkinter as tk
from tkinter import ttk
from i18n import _, lang, ABOUT_EN
from intel_tab import IntelTab
import themes as _themes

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
WATCH_HB = os.path.join(os.environ['TEMP'], 'lastz_watch.hb')
WORKER_LOCK = os.path.join(os.environ['TEMP'], 'lastz_worker.lock')
DASH_LOCK = os.path.join(os.environ['TEMP'], 'lastz_dashboard.lock')
GAME = 'Survival.exe'
NO_WIN = ({'creationflags': subprocess.CREATE_NO_WINDOW}
          if hasattr(subprocess, 'CREATE_NO_WINDOW') else {})
MAX_LINES = 500
IMG_W = 500  # ancho de las imagenes en el panel


def proc_alive(name):
    try:
        out = subprocess.run(
            ['tasklist', '/FI', 'IMAGENAME eq ' + name, '/NH'],
            capture_output=True, text=True, encoding='utf-8',
            errors='replace', timeout=5, **NO_WIN).stdout.lower()
        return name.lower() in out
    except Exception:
        return False


_game_misses = 0


def game_state():
    """Debounce: 3 'cerrado' seguidos antes de declarar el juego off —
    un tasklist lento bajo carga no debe mostrar CERRADO en falso."""
    global _game_misses
    if proc_alive(GAME):
        _game_misses = 0
        return True
    _game_misses += 1
    return _game_misses < 3


def _pid_alive(pid):
    try:
        out = subprocess.run(
            ['tasklist', '/FI', 'PID eq %d' % int(pid), '/NH'],
            capture_output=True, text=True, encoding='utf-8',
            errors='replace', timeout=5, **NO_WIN).stdout
        return str(int(pid)) in out
    except Exception:
        return False


def watch_last_age():
    """Segundos desde el ultimo latido real del watch (heartbeat o log)."""
    now = time.time()
    ages = []
    for p in (WATCH_HB, LOG):
        try:
            ages.append(max(0, int(now - os.path.getmtime(p))))
        except Exception:
            pass
    return min(ages) if ages else -1


def watch_alive():
    """Watch vivo = heartbeat (<90s), log reciente (<90s) o PID del worker activo."""
    age = watch_last_age()
    if 0 <= age < 90:
        return True
    try:
        pid = int(open(WORKER_LOCK, encoding='utf-8').read().strip())
        if pid != os.getpid() and _pid_alive(pid):
            return True
    except Exception:
        pass
    return False


def _latest_informe():
    fs = glob.glob(os.path.join(RANK, 'historial', '*', 'informe.png'))
    return max(fs, key=os.path.getmtime) if fs else None


from reports import (
    _ESTADO_ORDER,
    _es_farm,
    _estado_label,
    _norm_key,
    _ov,
    _parse_off_days,
    _pct_against_pool,
    _prev_iso_weeks,
    _rank_pts_100,
    available_weeks,
    day_activity_info,
    former_members_report,
    live_presence,
    live_report,
    live_vs,
    live_vs_4w,
    player_detail,
    player_kpis,
    report_kpi_counts,
    science_advice,
    week_days_schedule,
)


class ScrollImgs(tk.Frame):
    """Lienzo con scroll vertical que muestra varias imagenes apiladas."""

    def __init__(self, parent, bg='#2c313a'):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, width=IMG_W + 64, highlightthickness=0,
                                bg=bg)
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
                                    fill='#61afef', font=('Segoe UI', 10, 'bold'))
            y += 18
            if not path or not os.path.exists(path):
                self.canvas.create_text(W // 2 + 12, y + 30,
                                        text=_('sin imagen — genera el reporte'),
                                        fill='#7f848e')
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
                                        fill='#e06c75', anchor='nw')
                y += 30
        self.canvas.configure(scrollregion=(0, 0, self._maxw + 24, y + 8))
        self.canvas.yview_moveto(0)


def _apply_icon(win):
    """Pone lastz-companion.ico en barra de titulo, barra de tareas y Alt+Tab."""
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            'tr3w0l.lastz.companion')
    except Exception:
        pass
    cands = [
        os.path.join(BASE_DIR, 'lastz-companion.ico'),
        os.path.join(BASE_DIR, 'img', 'lastz-companion.ico'),
        os.path.join(ROOT, 'img', 'lastz-companion.ico'),
    ]
    mp = getattr(sys, '_MEIPASS', None)
    if mp:
        cands.append(os.path.join(mp, 'lastz-companion.ico'))
    ico = next((p for p in cands if os.path.exists(p)), None)
    if not ico:
        return
    try:
        win.iconbitmap(default=ico)
    except Exception:
        try:
            win.iconbitmap(ico)
        except Exception:
            pass

    def _set_win32_icons():
        try:
            import ctypes
            u32 = ctypes.windll.user32
            hwnd = u32.GetParent(win.winfo_id()) or win.winfo_id()
            # LR_LOADFROMFILE=0x10, IMAGE_ICON=1, WM_SETICON=0x80
            h_big = u32.LoadImageW(0, ico, 1, 48, 48, 0x10)
            h_sml = u32.LoadImageW(0, ico, 1, 16, 16, 0x10)
            if h_big:
                u32.SendMessageW(hwnd, 0x80, 1, h_big)
            if h_sml:
                u32.SendMessageW(hwnd, 0x80, 0, h_sml)
            win._hicons = (h_big, h_sml)
        except Exception:
            pass
    win.after(60, _set_win32_icons)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('lastz-companion')
        _apply_icon(self)
        self.geometry('980x810')
        self.minsize(780, 620)
        # Ventana normal por defecto (no tapa navegadores ni otras apps);
        # traer al frente solo al abrir y permitir fijar opcionalmente con 📌.
        self.lift()
        self.after(50, self.focus_force)
        self._all_themes = _themes.list_themes(BASE_DIR)
        self._cur_theme_id = _themes.read_ui_theme_id(BASE_DIR, default='s2_everfrost')
        self.theme = _themes.get_theme(self._cur_theme_id, BASE_DIR)
        self.configure(bg=self.theme['bg'])
        self._style_dark()
        # lockfile: auto_bot lo usa para reiniciar el dashboard tras un
        # git pull (repo actualizado -> codigo nuevo -> relanzar)
        try:
            open(DASH_LOCK, 'w').write(str(os.getpid()))
        except OSError:
            pass
        self.protocol('WM_DELETE_WINDOW', self._on_close)

        # ---------- cabecera de estado (con banner artistico de temporada si existe) ----------
        T = self.theme
        self._banner_img = None
        if T.get('banner_path') and os.path.exists(T['banner_path']):
            try:
                self._banner_img = tk.PhotoImage(file=T['banner_path'])
            except Exception:
                self._banner_img = None

        hdr_bg = '#0e1622' if self._banner_img else T['bg']
        try:
            _ver = open(os.path.join(BASE_DIR, 'VERSION'),
                        encoding='utf-8').read().strip() or '1.0'
        except Exception:
            _ver = '1.0'
        self._lang_map = {'EN': 'en', 'ES': 'es', 'Auto': 'auto'}
        self._lang_rev = {'en': 'EN', 'es': 'ES', 'auto': 'Auto'}
        self._cur_ui_lang = self._read_ui_lang_cfg()
        self.var_hdr_lang = tk.StringVar(
            value=self._lang_rev.get(self._cur_ui_lang, 'Auto'))
        lbl_key = 'name_en' if lang() == 'en' else 'name'
        self._theme_lbl_to_id = {t.get(lbl_key, t['id']): t['id'] for t in self._all_themes}
        self._theme_id_to_lbl = {v: k for k, v in self._theme_lbl_to_id.items()}
        self.var_hdr_theme = tk.StringVar(
            value=self._theme_id_to_lbl.get(self.theme['id'], self.theme.get(lbl_key, self.theme['id'])))
        self.var_pin = tk.BooleanVar(value=False)

        if self._banner_img:
            self._hdr_cv = tk.Canvas(
                self, height=54, bg=hdr_bg, highlightthickness=0, bd=0)
            self._hdr_cv.pack(fill='x', padx=0, pady=(0, 4))
            self._hdr_cv.create_image(0, 0, image=self._banner_img, anchor='nw')
            # Titulo transparente directo sobre el arte de temporada
            self._hdr_cv.create_text(
                14, 27, text='⚔ lastz-companion', anchor='w',
                fill=T['fg'], font=('Segoe UI', 14, 'bold'))
            self._hdr_cv.create_text(
                206, 29, text='v' + _ver, anchor='w',
                fill=T['accent'], font=('Segoe UI', 9, 'bold'))
            # Controles compactos (idioma + tema + pin)
            ctrl = tk.Frame(self._hdr_cv, bg=hdr_bg)
            tk.Label(ctrl, text='🌐', bg=hdr_bg, fg=T['fg'],
                     font=('Segoe UI', 9)).pack(side='left')
            self.cmb_hdr_lang = ttk.Combobox(
                ctrl, textvariable=self.var_hdr_lang, width=4, state='readonly',
                values=['EN', 'ES', 'Auto'])
            self.cmb_hdr_lang.pack(side='left', padx=(2, 6))
            self.cmb_hdr_lang.bind('<<ComboboxSelected>>', self._on_quick_lang)
            tk.Label(ctrl, text='🎨', bg=hdr_bg, fg=T['accent'],
                     font=('Segoe UI', 9)).pack(side='left')
            self.cmb_hdr_theme = ttk.Combobox(
                ctrl, textvariable=self.var_hdr_theme, width=13, state='readonly',
                values=list(self._theme_lbl_to_id.keys()))
            self.cmb_hdr_theme.pack(side='left', padx=(2, 6))
            self.cmb_hdr_theme.bind('<<ComboboxSelected>>', self._on_quick_theme)
            ttk.Checkbutton(
                ctrl, text='📌', variable=self.var_pin, style='Header.TCheckbutton',
                command=lambda: self.attributes('-topmost', self.var_pin.get()),
            ).pack(side='left')
            self._hdr_cv.create_window(264, 27, window=ctrl, anchor='w')

            # Chips de estado transparentes a la derecha sobre las montanas/aurora
            self._chip_vals = {'vs': '—', 'online': '—', 'watch': '—', 'game': '—'}
            self._hdr_chips_tid = self._hdr_cv.create_text(
                946, 27, text='', anchor='e',
                fill='#e6f4ff', font=('Segoe UI', 9, 'bold'))
            self._hdr_cv.bind(
                '<Configure>',
                lambda e: self._hdr_cv.coords(self._hdr_chips_tid, max(540, e.width - 14), 27))

            class _CanvasChip:
                def __init__(self, app, k):
                    self._app = app
                    self._k = k
                def config(self, text=''):
                    self._app._chip_vals[self._k] = text
                    s = '   ·   '.join(
                        self._app._chip_vals[x] for x in ('vs', 'online', 'watch', 'game'))
                    self._app._hdr_cv.itemconfig(self._app._hdr_chips_tid, text=s)

            self.chips = {k: _CanvasChip(self, k) for k in ('game', 'watch', 'online', 'vs')}
        else:
            head = tk.Frame(self, bg=hdr_bg)
            head.pack(fill='x', padx=10, pady=(10, 4))
            tk.Label(head, text='⚔ lastz-companion', bg=hdr_bg, fg=T['fg'],
                     font=('Segoe UI', 14, 'bold')).pack(side='left')
            tk.Label(head, text='v' + _ver, bg=hdr_bg, fg=T['dim'],
                     font=('Segoe UI', 9)).pack(side='left', padx=(6, 8))
            tk.Label(head, text='🌐', bg=hdr_bg, fg=T['fg'],
                     font=('Segoe UI', 10)).pack(side='left')
            self.cmb_hdr_lang = ttk.Combobox(
                head, textvariable=self.var_hdr_lang, width=5, state='readonly',
                values=['EN', 'ES', 'Auto'])
            self.cmb_hdr_lang.pack(side='left', padx=(2, 6))
            self.cmb_hdr_lang.bind('<<ComboboxSelected>>', self._on_quick_lang)
            tk.Label(head, text='🎨', bg=hdr_bg, fg=T['accent'],
                     font=('Segoe UI', 10)).pack(side='left')
            self.cmb_hdr_theme = ttk.Combobox(
                head, textvariable=self.var_hdr_theme, width=13, state='readonly',
                values=list(self._theme_lbl_to_id.keys()))
            self.cmb_hdr_theme.pack(side='left', padx=(2, 6))
            self.cmb_hdr_theme.bind('<<ComboboxSelected>>', self._on_quick_theme)
            ttk.Checkbutton(
                head, text='📌', variable=self.var_pin, style='Header.TCheckbutton',
                command=lambda: self.attributes('-topmost', self.var_pin.get()),
            ).pack(side='left', padx=(0, 4))
            self.chips = {}
            for key, label in (('game', _('🎮 juego')), ('watch', '🤖 watch'),
                               ('online', _('👥 online')), ('vs', _('⚔ VS hoy'))):
                self.chips[key] = tk.Label(
                    head, text='%s: —' % label, bg=hdr_bg, fg=T['fg'],
                    font=('Segoe UI', 9))
                self.chips[key].pack(side='right', padx=5)

        # ---------- barra inferior: SIEMPRE visible (empacada side='bottom' antes del notebook) ----------
        bar = ttk.Frame(self)
        bar.pack(side='bottom', fill='x', padx=8, pady=(2, 8))
        ttk.Button(bar, text=_('↻ Reiniciar bot'),
                   command=self._restart_bot).pack(side='left')
        ttk.Button(bar, text=_('⟳ Reiniciar app'),
                   command=self._restart_app).pack(side='left', padx=6)
        ttk.Button(bar, text=_('Configuración'),
                   command=lambda: subprocess.Popen(self._config_cmd())
                   ).pack(side='left', padx=6)
        ttk.Button(bar, text='☕ Ko-fi',
                   command=self._open_kofi).pack(side='left', padx=6)
        ttk.Button(bar, text=_('Cerrar'), command=self._on_close).pack(side='right')
        ttk.Separator(self, orient='horizontal').pack(
            side='bottom', fill='x', padx=8, pady=(2, 2))

        # ---------- pestanas ----------
        nb = ttk.Notebook(self)
        self.nb = nb
        nb.pack(fill='both', expand=True, padx=8, pady=4)

        self._tab_estado(nb)
        self._tab_actividad(nb)
        self._tab_informes(nb)
        self._tab_tech(nb)
        self._tab_intel(nb)
        self._tab_logs(nb)
        self._tab_about(nb)

        # estado del log (seed inicial desde .watch_state.json para no
        # depender de que el watch re-imprima ally/me/vs tras reiniciar UI)
        self._lines = []
        self._pos = 0
        self._vs = None
        self._online = None
        self._ally = None   # 'NOMBRE | ABR | cur/max | lider'
        self._me = None     # 'nombre | server | poder'
        try:
            import json as _j
            with open(os.path.join(RANK, '.watch_state.json'),
                      encoding='utf-8') as _f:
                st = _j.load(_f)
            if st.get('ally'):
                self._ally = str(st['ally']).replace('|', ' | ')
            if st.get('me'):
                self._me = str(st['me']).replace('|', ' | ')
            if isinstance(st.get('vsme'), (int, float)):
                self._vs = int(st['vsme'])
        except Exception:
            pass
        if hasattr(self, 'intel_tab'):
            self.intel_tab.sync_default_server()
        self._update_status_kpis()
        self._poll()

    def _style_dark(self):
        """Aplica la paleta del tema de temporada activo (themes.py) a todos los ttk."""
        s = ttk.Style(self)
        try:
            s.theme_use('clam')
        except Exception:
            return
        T = getattr(self, 'theme', _themes.BUILTIN_THEMES['classic'])
        BG, PANEL, FIELD = T['bg'], T['panel'], T['field']
        FG, DIM, BORDER = T['fg'], T['dim'], T['border']
        ACCENT, ON_ACCENT = T['accent'], T['on_accent']
        BTN_BG = T.get('btn_bg', FIELD)
        BTN_HOVER = T.get('btn_hover', BORDER)
        BTN_BORDER = T.get('btn_border', BORDER)
        BTN_FG = T.get('btn_fg', FG)
        # En tema 'clam', cualquier widget sin lightcolor/darkcolor hereda
        # biseles 3D blancos/grises gruesos (2px). Fijarlos en '.' y por widget
        # deja bordes planos, finos (1px) y limpios en toda la UI.
        s.configure('.', background=BG, foreground=FG,
                    fieldbackground=FIELD, bordercolor=BORDER,
                    lightcolor=BG, darkcolor=BG, troughcolor=BG,
                    focuscolor=BG)
        s.configure('TFrame', background=BG)
        s.configure('TLabel', background=BG, foreground=FG)
        s.configure('TSeparator', background=BORDER)
        s.configure('TButton', background=BTN_BG, foreground=BTN_FG,
                    padding=(14, 5), borderwidth=1, relief='solid',
                    bordercolor=BTN_BORDER,
                    lightcolor=BTN_BG, darkcolor=BTN_BG,
                    focuscolor=BTN_BG)
        s.map('TButton',
              background=[('active', BTN_HOVER), ('pressed', ACCENT), ('disabled', FIELD)],
              bordercolor=[('active', ACCENT), ('pressed', ACCENT), ('disabled', BORDER)],
              lightcolor=[('active', BTN_HOVER), ('pressed', ACCENT), ('disabled', FIELD)],
              darkcolor=[('active', BTN_HOVER), ('pressed', ACCENT), ('disabled', FIELD)],
              focuscolor=[('active', BTN_HOVER), ('pressed', ACCENT)],
              foreground=[('pressed', ON_ACCENT), ('disabled', DIM)])
        s.configure('TNotebook', background=BG, borderwidth=1,
                    bordercolor=BORDER, lightcolor=BG, darkcolor=BG,
                    tabmargins=(6, 6, 6, 0))
        # clam dibuja borde 3D con lightcolor/darkcolor y da padding
        # distinto a la tab seleccionada -> planas y padding uniforme
        s.configure('TNotebook.Tab', background=PANEL, foreground=DIM,
                    padding=(20, 8), font=('Segoe UI', 10),
                    borderwidth=1, focuscolor=PANEL,
                    lightcolor=PANEL, darkcolor=PANEL,
                    bordercolor=BORDER)
        s.map('TNotebook.Tab',
              background=[('selected', ACCENT), ('active', FIELD)],
              lightcolor=[('selected', ACCENT), ('active', FIELD)],
              darkcolor=[('selected', ACCENT), ('active', FIELD)],
              focuscolor=[('selected', ACCENT), ('active', FIELD)],
              bordercolor=[('selected', ACCENT), ('active', BORDER)],
              foreground=[('selected', ON_ACCENT), ('active', FG)],
              padding=[('selected', (20, 8)), ('!selected', (20, 8))])
        s.configure('Treeview', background=FIELD, fieldbackground=FIELD,
                    foreground=FG, rowheight=24, borderwidth=1,
                    bordercolor=BORDER, lightcolor=FIELD, darkcolor=FIELD)
        s.map('Treeview',
              background=[('selected', ACCENT)],
              foreground=[('selected', ON_ACCENT)])
        s.configure('Heading', background=PANEL, foreground=FG,
                    font=('Segoe UI', 9, 'bold'), relief='flat',
                    borderwidth=1, bordercolor=BORDER,
                    lightcolor=PANEL, darkcolor=PANEL,
                    padding=(4, 5))
        s.map('Heading', background=[('active', FIELD)])
        s.configure('TLabelframe', background=BG, foreground=DIM,
                    borderwidth=1, relief='solid',
                    bordercolor=BORDER, lightcolor=BG, darkcolor=BG)
        s.configure('TLabelframe.Label', background=BG, foreground=DIM,
                    font=('Segoe UI', 9, 'bold'))
        s.configure('TScrollbar', background=PANEL, troughcolor=BG,
                    bordercolor=BG, lightcolor=PANEL, darkcolor=PANEL,
                    arrowcolor=DIM, borderwidth=0)
        s.map('TScrollbar',
              background=[('active', BTN_BG), ('pressed', ACCENT)])
        s.configure('TCombobox', fieldbackground=FIELD,
                    background=PANEL, foreground=FG, arrowcolor=FG,
                    borderwidth=1, bordercolor=BORDER,
                    lightcolor=FIELD, darkcolor=FIELD)
        s.map('TCombobox',
              fieldbackground=[('readonly', FIELD), ('disabled', PANEL)],
              foreground=[('readonly', FG)],
              background=[('readonly', PANEL), ('active', BTN_BG)],
              bordercolor=[('active', ACCENT), ('focus', ACCENT)],
              selectbackground=[('readonly', FIELD)],
              selectforeground=[('readonly', FG)])
        s.configure('TEntry', fieldbackground=FIELD, foreground=FG,
                    insertcolor=FG, borderwidth=1,
                    bordercolor=BORDER, lightcolor=FIELD, darkcolor=FIELD)
        s.map('TEntry', bordercolor=[('focus', ACCENT)])
        s.configure('TCheckbutton', background=BG, foreground=FG,
                    indicatorbackground=FIELD, indicatorforeground=ACCENT,
                    upperbordercolor=BORDER, lowerbordercolor=BORDER,
                    lightcolor=BG, darkcolor=BG, focuscolor=BG)
        s.map('TCheckbutton',
              background=[('active', BG)],
              indicatorbackground=[('selected', BTN_BG), ('active', PANEL)],
              upperbordercolor=[('active', ACCENT)],
              lowerbordercolor=[('active', ACCENT)])
        hdr_bg = FIELD if (T.get('banner_path') and os.path.exists(T['banner_path'])) else BG
        s.configure('Header.TCheckbutton', background=hdr_bg, foreground=FG,
                    indicatorbackground=FIELD, indicatorforeground=ACCENT,
                    upperbordercolor=BORDER, lowerbordercolor=BORDER,
                    lightcolor=hdr_bg, darkcolor=hdr_bg, focuscolor=hdr_bg)
        s.map('Header.TCheckbutton',
              background=[('active', hdr_bg)],
              indicatorbackground=[('selected', BTN_BG), ('active', PANEL)],
              upperbordercolor=[('active', ACCENT)],
              lowerbordercolor=[('active', ACCENT)])
        self.option_add('*TCombobox*Listbox.background', FIELD)
        self.option_add('*TCombobox*Listbox.foreground', FG)
        self.option_add('*TCombobox*Listbox.selectBackground', ACCENT)
        self.option_add('*TCombobox*Listbox.selectForeground', ON_ACCENT)

    def _kofi_url(self):
        try:
            import json
            cfg = json.load(open(os.path.join(BASE_DIR, 'config.json'),
                                 encoding='utf-8'))
            u = (cfg.get('kofi_page') or '').strip()
            if u:
                return u
        except Exception:
            pass
        return 'https://ko-fi.com/tr3w0l'

    def _open_kofi(self):
        import webbrowser
        webbrowser.open(self._kofi_url())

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

    def _read_ui_lang_cfg(self):
        import json as _j
        val = 'auto'
        for fn in ('config.json', 'config.local.json'):
            try:
                d = _j.load(open(os.path.join(BASE_DIR, fn), encoding='utf-8'))
                if 'ui_lang' in d:
                    val = str(d['ui_lang']).lower()
            except Exception:
                pass
        return val if val in ('en', 'es', 'auto') else 'auto'

    def _on_quick_lang(self, _ev=None):
        import json as _j
        chosen = self._lang_map.get(self.var_hdr_lang.get(), 'auto')
        if chosen == self._cur_ui_lang:
            return
        cfg_p = os.path.join(BASE_DIR, 'config.json')
        try:
            d = _j.load(open(cfg_p, encoding='utf-8')) if os.path.exists(cfg_p) else {}
            d['ui_lang'] = chosen
            with open(cfg_p, 'w', encoding='utf-8') as f:
                _j.dump(d, f, indent=2, ensure_ascii=False)
        except Exception:
            pass
        loc_p = os.path.join(BASE_DIR, 'config.local.json')
        if os.path.exists(loc_p):
            try:
                loc = _j.load(open(loc_p, encoding='utf-8'))
                if 'ui_lang' in loc:
                    loc['ui_lang'] = chosen
                    with open(loc_p, 'w', encoding='utf-8') as f:
                        _j.dump(loc, f, indent=2, ensure_ascii=False)
            except Exception:
                pass
        self._cur_ui_lang = chosen
        self._restart_app()

    def _on_quick_theme(self, _ev=None):
        chosen = self._theme_lbl_to_id.get(self.var_hdr_theme.get())
        if not chosen or chosen == self.theme['id']:
            return
        try:
            _themes.save_ui_theme_id(chosen, BASE_DIR)
        except Exception:
            pass
        self._restart_app()

    def _restart_app(self):
        try:
            self.restart_app_hook()
        except Exception:
            # dashboard suelto (exe o .py): se relanza a si mismo
            try:
                cmd = ([sys.executable] if FROZEN
                       else [sys.executable, os.path.abspath(__file__)])
                subprocess.Popen(cmd)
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
        nb.add(f, text=_('  📊 Estado  '))
        T = self.theme
        # Franja atmosferica opcional de temporada (img/themes/<id>/hero.png)
        self._hero_img = None
        if T.get('hero_path') and os.path.exists(T['hero_path']):
            try:
                self._hero_img = tk.PhotoImage(file=T['hero_path'])
            except Exception:
                self._hero_img = None
        if self._hero_img:
            hcv = tk.Canvas(
                f, height=50, bg=T['field'], highlightthickness=1,
                highlightbackground=T['border'], bd=0)
            hcv.pack(fill='x', padx=10, pady=(4, 2))
            hcv.create_image(0, 0, image=self._hero_img, anchor='nw')
            badge_txt = T.get('badge_en' if lang() == 'en' else 'badge') or ''
            if badge_txt:
                hcv.create_text(
                    16, 17, text=badge_txt, anchor='w',
                    fill=T['accent'], font=('Segoe UI', 11, 'bold'))
            hcv.create_text(
                16, 36,
                text=_('Panel táctico de temporada · Datos en vivo + Intel + Rutina'),
                anchor='w', fill=T['fg'], font=('Segoe UI', 8))

        cards = ttk.Frame(f)
        cards.pack(fill='x', padx=10, pady=(4, 3))
        self.card_game = self._card(cards, 0, 0, _('🎮 JUEGO'), fsize=12)
        self.card_watch = self._card(cards, 0, 1, _('🤖 WATCH'), fsize=12)
        self.card_online = self._card(cards, 0, 2, _('👥 ONLINE'), fsize=12)
        self.card_last = self._card(cards, 0, 3, _('📋 ACTIVIDAD'), fsize=12)
        self.card_ally = self._card(cards, 1, 0, _('ALIANZA'), span=2, fsize=12)
        self.card_me = self._card(cards, 1, 2, _('👤 JUGADOR'), span=2, fsize=12)

        # 6 KPIs compactos (no se estiran verticalmente) con badge #pos y barra
        kpi_box = ttk.LabelFrame(
            f, text=_('🏆 MIS KPIs EN LA ALIANZA (posición interna)'))
        kpi_box.pack(fill='x', padx=10, pady=(3, 4))
        self.kpi_vs_day = self._kpi_card(
            kpi_box, 0, 0, _('⚔ VS HOY (alianza)'), '#e5c07b')
        self.kpi_vs_wk = self._kpi_card(
            kpi_box, 0, 1, _('🏆 VS SEMANA (alianza)'), '#e5c07b')
        self.kpi_score = self._kpi_card(
            kpi_box, 0, 2, _('⭐ SCORE GENERAL (alianza)'), '#98c379')
        self.kpi_power = self._kpi_card(
            kpi_box, 1, 0, _('💪 PODER (alianza)'), '#c678dd')
        self.kpi_kills = self._kpi_card(
            kpi_box, 1, 1, _('💀 MATANZAS (alianza)'), '#e06c75')
        self.kpi_contrib = self._kpi_card(
            kpi_box, 1, 2, _('🤝 CONTRIBUCIÓN (alianza)'), '#61afef')
        self.card_vs = self.kpi_vs_day['val']
        self._last_kpi_data = None

        # Panel inferior (2 columnas equilibradas que aprovechan la ventana)
        bottom = ttk.Frame(f)
        bottom.pack(fill='both', expand=True, padx=10, pady=(2, 6))
        bottom.columnconfigure(0, weight=1, uniform='bot')
        bottom.columnconfigure(1, weight=1, uniform='bot')
        bottom.rowconfigure(0, weight=1)

        # --- Izquierda: Duelo VS de hoy (marcador visual + Top 5 alianza) ---
        self.duel_box = ttk.LabelFrame(bottom, text=_('⚔ DUELO VS HOY (alianza)'))
        self.duel_box.grid(row=0, column=0, sticky='nsew', padx=(0, 4))
        duel_in = tk.Frame(self.duel_box, bg=T['panel'])
        duel_in.pack(fill='both', expand=True, padx=4, pady=4)
        self.lbl_duel_hdr = tk.Label(
            duel_in, text=_('Esperando snapshot del duelo de hoy…'),
            font=('Segoe UI', 8), bg=T['panel'], fg=T['dim'], anchor='w')
        self.lbl_duel_hdr.pack(fill='x', padx=8, pady=(6, 2))
        self._duel_ratio = 0.5
        self.cv_duel = tk.Canvas(
            duel_in, height=18, bg=T['field'], highlightthickness=0)
        self.cv_duel.pack(fill='x', padx=8, pady=(2, 2))
        self.cv_duel.bind('<Configure>', lambda _e: self._draw_duel_bar())
        self.lbl_duel_score = tk.Label(
            duel_in, text='—', font=('Segoe UI', 9, 'bold'),
            bg=T['panel'], fg=T['warn'], anchor='w')
        self.lbl_duel_score.pack(fill='x', padx=8, pady=(0, 6))
        self.lbl_duel_top_hdr = tk.Label(
            duel_in, text=_('Top 5 hoy en la alianza:'),
            font=('Segoe UI', 8, 'bold'), bg=T['panel'], fg=T['dim'], anchor='w')
        self.lbl_duel_top_hdr.pack(fill='x', padx=8, pady=(2, 2))
        self.lbl_duel_top = tk.Label(
            duel_in, text='—', justify='left', anchor='nw',
            font=('Consolas', 9), bg=T['field'], fg=T['fg'],
            padx=8, pady=6)
        self.lbl_duel_top.pack(fill='both', expand=True, padx=8, pady=(0, 8))

        # --- Derecha: Salud de la alianza (clicable) + Últimos eventos ---
        health_box = ttk.LabelFrame(
            bottom, text=_('📊 SALUD DE LA ALIANZA + ACTIVIDAD RECIENTE'))
        health_box.grid(row=0, column=1, sticky='nsew', padx=(4, 0))
        h_in = tk.Frame(health_box, bg=T['panel'])
        h_in.pack(fill='both', expand=True, padx=4, pady=4)

        pills_fr = tk.Frame(h_in, bg=T['panel'])
        pills_fr.pack(fill='x', padx=6, pady=(6, 4))
        self._status_health_widgets = {}
        health_defs = [
            ('elite', 'elite', _('Élite'), T['warn']),
            ('eficiente', 'eficiente', _('Eficiente'), T['accent']),
            ('activo', 'activo', _('Activo'), T['ok']),
            ('sin_aporte', 'sin_aporte', _('Sin aporte'), T['danger']),
            ('inactivo', 'inactivo', _('Inactivo'), '#be5046'),
            ('perdida_poder', 'perdida_poder', _('−Poder'), T['danger']),
        ]
        for idx, (fk, ck, title, col) in enumerate(health_defs):
            r_i, c_i = divmod(idx, 3)
            pills_fr.columnconfigure(c_i, weight=1)
            tile = tk.Frame(pills_fr, bg=T['field'], highlightthickness=1,
                            highlightbackground=T['border'], cursor='hand2')
            tile.grid(row=r_i, column=c_i, sticky='nsew', padx=2, pady=2)
            lv = tk.Label(tile, text='0', font=('Segoe UI', 11, 'bold'),
                          bg=T['field'], fg=col, padx=4, pady=1, cursor='hand2')
            lv.pack(fill='x')
            lt = tk.Label(tile, text=title, font=('Segoe UI', 8),
                          bg=T['field'], fg=T['fg'], padx=4, pady=1,
                          cursor='hand2')
            lt.pack(fill='x')
            for w_c in (tile, lv, lt):
                w_c.bind('<Button-1>',
                         lambda _e, k=fk: self._jump_to_report_filter(k))
            self._status_health_widgets[ck] = lv

        tk.Label(
            h_in, text=_('Últimos eventos del bot (en vivo):'),
            font=('Segoe UI', 8, 'bold'), bg=T['panel'], fg=T['dim'], anchor='w'
        ).pack(fill='x', padx=8, pady=(4, 2))
        self.txt_recent = tk.Text(
            h_in, height=4, bg=T['field'], fg=T['fg'],
            font=('Consolas', 8), relief='flat', wrap='word',
            padx=6, pady=3, state='disabled')
        self.txt_recent.tag_configure('ok', foreground=T['ok'])
        self.txt_recent.tag_configure('chat', foreground=T['cyan'])
        self.txt_recent.tag_configure('alert', foreground=T['danger'])
        self.txt_recent.tag_configure('dim', foreground=T['dim'])
        self.txt_recent.pack(fill='both', expand=True, padx=8, pady=(0, 8))

    def _jump_to_report_filter(self, fk):
        """Salta a la pestana Informes filtrando por el KPI elegido."""
        try:
            self._select_inf_filter(fk)
            if hasattr(self, 'nb'):
                self.nb.select(2)
        except Exception:
            pass

    def _card(self, parent, r, c, title, span=1, fsize=12):
        T = self.theme
        fr = ttk.LabelFrame(parent, text=title)
        fr.grid(row=r, column=c, columnspan=span, sticky='nsew',
                padx=3, pady=2)
        for i in range(span):
            parent.columnconfigure(c + i, weight=1)
        val = tk.Label(fr, text='—', font=('Segoe UI', fsize, 'bold'),
                       bg=T['panel'], fg=T['ok'], padx=6, pady=4)
        val.pack(fill='both', expand=True)
        return val

    def _kpi_card(self, parent, r, c, title, color):
        T = self.theme
        parent.columnconfigure(c, weight=1, uniform='kpi')
        box = tk.Frame(parent, bg=T['panel'], highlightthickness=1,
                       highlightbackground=T['border'])
        box.grid(row=r, column=c, sticky='nsew', padx=4, pady=4)
        top = tk.Frame(box, bg=T['panel'])
        top.pack(fill='x', padx=8, pady=(6, 2))
        lbl_t = tk.Label(top, text=title, font=('Segoe UI', 8, 'bold'),
                         bg=T['panel'], fg=T['dim'], anchor='w')
        lbl_t.pack(side='left')
        badge = tk.Label(top, text='—', font=('Segoe UI', 9, 'bold'),
                         bg=T['field'], fg=color, padx=6, pady=1)
        badge.pack(side='right')
        mid = tk.Frame(box, bg=T['panel'])
        mid.pack(fill='x', padx=8, pady=(2, 4))
        val = tk.Label(mid, text='—', font=('Segoe UI', 15, 'bold'),
                       bg=T['panel'], fg=color, anchor='w')
        val.pack(side='left')
        sub = tk.Label(mid, text=_('esperando snapshot…'),
                       font=('Segoe UI', 8), bg=T['panel'], fg=T['fg'],
                       anchor='e')
        sub.pack(side='right', padx=(6, 0))
        bar = tk.Canvas(box, height=5, bg=T['field'], highlightthickness=0)
        bar.pack(fill='x', padx=8, pady=(0, 5))
        card = dict(val=val, sub=sub, badge=badge, bar=bar,
                    color=color, pct=0.0)
        bar.bind('<Configure>', lambda _e, cd=card: self._draw_kpi_bar(cd))
        return card

    def _draw_kpi_bar(self, card):
        cv = card['bar']
        cv.delete('all')
        w = max(cv.winfo_width(), 1)
        pct = max(0.0, min(1.0, float(card.get('pct') or 0.0)))
        if pct > 0:
            cv.create_rectangle(0, 0, max(3, int(w * pct)), 5,
                                fill=card['color'], outline='')

    def _set_kpi(self, card, val_txt, badge_txt, sub_txt, pct=0.0, color=None):
        if color:
            card['color'] = color
            card['val'].config(fg=color)
            card['badge'].config(fg=color)
        card['val'].config(text=val_txt)
        card['badge'].config(text=badge_txt)
        card['sub'].config(text=sub_txt)
        card['pct'] = pct
        self._draw_kpi_bar(card)

    def _draw_duel_bar(self):
        if not hasattr(self, 'cv_duel'):
            return
        cv = self.cv_duel
        cv.delete('all')
        w = max(cv.winfo_width(), 1)
        h = max(cv.winfo_height(), 18)
        r = max(0.05, min(0.95, float(getattr(self, '_duel_ratio', 0.5))))
        split = int(w * r)
        cv.create_rectangle(0, 0, split, h, fill='#98c379', outline='')
        cv.create_rectangle(split, 0, w, h, fill='#e06c75', outline='')
        cv.create_line(split, 0, split, h, fill=self.theme['field'], width=2)

    def _rank_pct(self, rank, total):
        if not rank or not total or total <= 0:
            return 0.0
        if total == 1:
            return 1.0
        return max(0.06, min(1.0, (total - rank + 1) / float(total)))

    def _ally_tag_label(self):
        ally = getattr(self, '_ally', None) or ''
        if not ally:
            try:
                import json as _j
                with open(os.path.join(RANK, '.watch_state.json'),
                          encoding='utf-8') as _f:
                    ally = str(_j.load(_f).get('ally') or '')
            except Exception:
                ally = ''
        parts = [p.strip() for p in ally.split('|')]
        if len(parts) > 1 and parts[1] and parts[1] != '?':
            return '[%s]' % parts[1]
        if parts and parts[0] and parts[0] != '?':
            return parts[0][:10]
        return _('Alianza')

    def _row_alliance(self, r):
        if r.get('estado_key') == 'ex':
            if int(r.get('cur_ban') or 0) > 0:
                return _('Baneado')
            abbr = (r.get('cur_ally_abbr') or '').strip()
            if abbr:
                return '[%s]' % abbr
            if r.get('loc_ts'):
                return _('Sin alianza')
            return '—'
        return self._ally_tag_label()

    def _short_k_val(self, v):
        v = int(v or 0)
        av = abs(v)
        if av >= 1_000_000:
            return '%.1fM' % (v / 1e6)
        if av >= 1_000:
            return '%.1fK' % (v / 1e3)
        return str(v)

    def _update_recent_events(self):
        if not hasattr(self, 'txt_recent'):
            return
        raw = [l for l in getattr(self, '_lines', [])
               if any(k in l for k in self.INTEREST)
               and not l.startswith('[watch] colas cobradas:')]
        # Colapsar lineas consecutivas identicas para evitar spam (ej. radar guardado)
        dedup = []
        for l in raw:
            if dedup and dedup[-1][0] == l:
                dedup[-1][1] += 1
            else:
                dedup.append([l, 1])
        lines = [('%s (x%d)' % (l, n)) if n > 1 else l for l, n in dedup[-7:]]
        self.txt_recent.configure(state='normal')
        self.txt_recent.delete('1.0', 'end')
        if not lines:
            self.txt_recent.insert('end', _('Sin eventos recientes aún…'), 'dim')
        else:
            for l in lines:
                tag = 'dim'
                if 'ATAQUE' in l or 'error' in l.lower() or 'fail' in l.lower():
                    tag = 'alert'
                elif l.startswith(('[alliance]', '[r4r5]')):
                    tag = 'chat'
                elif l.startswith(('[watch]', '[vs->', '[news]')):
                    tag = 'ok'
                self.txt_recent.insert('end', l[:140] + '\n', tag)
        self.txt_recent.see('end')
        self.txt_recent.configure(state='disabled')

    def _update_status_kpis(self):
        if not hasattr(self, 'kpi_vs_day'):
            return
        me_name = ''
        me_val = getattr(self, '_me', None)
        if me_val:
            me_name = me_val.split('|')[0].strip()
        if not me_name:
            try:
                import json as _j
                with open(os.path.join(RANK, '.watch_state.json'),
                          encoding='utf-8') as _f:
                    st = _j.load(_f)
                me_name = str(st.get('me') or '').split('|')[0].strip()
            except Exception:
                me_name = ''
        if not me_name:
            return
        try:
            k = player_kpis(RANK, me_name)
        except Exception:
            return
        self._last_kpi_data = k

        # Salud de la alianza (panel inferior derecho)
        cnt = k.get('counts') or {}
        if hasattr(self, '_status_health_widgets'):
            for ck, lv in self._status_health_widgets.items():
                lv.config(text=str(cnt.get(ck, 0)))

        # 1) VS hoy (en la alianza) — respetar reset diario y cierre dominical
        vs_cur = getattr(self, '_vs', None)
        snap_vs = int(k.get('vs_today') or 0)
        is_settle = bool(k.get('vs_is_settlement'))
        wk_sum = k.get('vs_week_summary')
        day_reset = (vs_cur is not None and snap_vs > 0
                     and vs_cur < int(snap_vs * 0.8))
        if vs_cur is not None:
            vs_live = int(vs_cur)
        else:
            vs_live = snap_vs

        if is_settle and vs_live == 0:
            bdg_s = ('%d–%d' % (wk_sum['days_won'], wk_sum['days_lost'])
                     if wk_sum else '—')
            self._set_kpi(
                self.kpi_vs_day,
                '0',
                bdg_s,
                _('Domingo · cierre semanal VS'),
                pct=0.0,
            )
        elif day_reset:
            self._set_kpi(
                self.kpi_vs_day,
                format(vs_live, ',') if vs_live else '0',
                '—',
                _('nuevo día · esperando snapshot VS'),
                pct=0.0,
            )
        else:
            rk_d = k.get('vs_today_rank', 0) if vs_live > 0 else 0
            n_d = k.get('vs_today_n', 0)
            bdg_d = ('#%d / %d' % (rk_d, n_d)) if rk_d > 0 else '—'
            sub_d = ''
            if k.get('vs_today_team', 0) > 0 and k.get('vs_today_rival', 0) > 0:
                sub_d = '%s %s vs Rival %s' % (
                    self._ally_tag_label(),
                    self._short_k_val(k['vs_today_team']),
                    self._short_k_val(k['vs_today_rival']))
            elif not rk_d:
                sub_d = _('sin puntos aún') if (k.get('vs_today_dia')) else _('esperando snapshot…')
            self._set_kpi(
                self.kpi_vs_day,
                format(vs_live, ',') if vs_live else '0',
                bdg_d, sub_d,
                pct=self._rank_pct(rk_d, n_d),
            )

        # Panel inferior izquierdo: Duelo VS (hoy o cierre semanal en domingo)
        if hasattr(self, 'lbl_duel_hdr'):
            mt = int(k.get('vs_today_team') or 0)
            rt = int(k.get('vs_today_rival') or 0)
            dia = k.get('vs_today_dia') or ''
            tema = k.get('vs_today_tema') or ''
            top5 = k.get('vs_today_top5') or []
            show_week = (is_settle and wk_sum is not None)
            if show_week:
                if hasattr(self, 'duel_box'):
                    self.duel_box.config(text=_('⚔ CIERRE SEMANAL VS (alianza)'))
                if hasattr(self, 'lbl_duel_top_hdr'):
                    self.lbl_duel_top_hdr.config(
                        text=_('Top 5 de la semana en la alianza:'))
                mt = int(wk_sum.get('mia_total') or 0)
                rt = int(wk_sum.get('rival_total') or 0)
                top5 = wk_sum.get('top5') or []
                hdr = _('Cierre %s · Días ganados: %d–%d (%d días)') % (
                    wk_sum.get('semana', ''), wk_sum.get('days_won', 0),
                    wk_sum.get('days_lost', 0), wk_sum.get('n_days', 0))
                self.lbl_duel_hdr.config(text=hdr)
            else:
                if hasattr(self, 'duel_box'):
                    self.duel_box.config(text=_('⚔ DUELO VS HOY (alianza)'))
                if hasattr(self, 'lbl_duel_top_hdr'):
                    self.lbl_duel_top_hdr.config(
                        text=_('Top 5 hoy en la alianza:'))
                if mt > 0 or rt > 0:
                    hdr = _('Último corte: %s') % (
                        ('%s · %s' % (dia, tema)) if (dia and tema) else (dia or tema or '—'))
                    if day_reset:
                        hdr += '  (' + _('nuevo día · esperando snapshot VS') + ')'
                    self.lbl_duel_hdr.config(text=hdr)
                elif is_settle:
                    self.lbl_duel_hdr.config(
                        text=_('Domingo · cierre semanal VS'))
            if mt > 0 or rt > 0:
                self._duel_ratio = (mt / float(mt + rt)) if (mt + rt) > 0 else 0.5
                self._draw_duel_bar()
                diff = mt - rt
                if diff > 0:
                    d_txt = _('Ganando +%s') % self._short_k_val(diff)
                    d_col = '#98c379'
                elif diff < 0:
                    d_txt = _('Abajo -%s') % self._short_k_val(-diff)
                    d_col = '#e06c75'
                else:
                    d_txt = _('Empate')
                    d_col = '#e5c07b'
                self.lbl_duel_score.config(
                    text='%s %s vs Rival %s   |   %s' % (
                        self._ally_tag_label(),
                        self._short_k_val(mt),
                        self._short_k_val(rt),
                        d_txt),
                    fg=d_col)
            if top5:
                lines_t = []
                me_in = False
                for idx, nm, sc in top5:
                    if _norm_key(nm) == _norm_key(me_name):
                        me_in = True
                        mark = ' ◀'
                    else:
                        mark = ''
                    lines_t.append('#%-2d %-18s %10s%s' % (
                        idx, nm[:18], self._short_k_val(sc), mark))
                me_rk_extra = (k.get('vs_sem_rank', 0) if show_week
                               else (0 if day_reset else k.get('vs_today_rank', 0)))
                me_sc_extra = (k.get('vs_sem', 0) if show_week else vs_live)
                if not me_in and me_rk_extra > 5 and me_sc_extra > 0:
                    lines_t.append('─' * 33)
                    lines_t.append('#%-2d %-18s %10s ◀ %s' % (
                        me_rk_extra, me_name[:18],
                        self._short_k_val(me_sc_extra), _('Tú')))
                self.lbl_duel_top.config(text='\n'.join(lines_t))
            else:
                self.lbl_duel_top.config(text=_('Esperando snapshot del duelo de hoy…'))

        if not k.get('found'):
            return

        # 2) VS semana (acumulado en la alianza: tu total + total de la alianza vs rival)
        rk_w, n_w = k.get('vs_sem_rank', 0), k.get('vs_sem_n', 0)
        vs_sem_val = int(k.get('vs_sem') or 0)
        if not day_reset and not is_settle and vs_live > snap_vs:
            vs_sem_val += (vs_live - snap_vs)
        wk_sub = k.get('fecha', '') or ''
        if wk_sum and (wk_sum.get('mia_total', 0) > 0 or wk_sum.get('rival_total', 0) > 0):
            nd = int(wk_sum.get('n_days') or 0)
            wk_sub = '%s %s vs Rival %s%s' % (
                self._ally_tag_label(),
                self._short_k_val(wk_sum.get('mia_total', 0)),
                self._short_k_val(wk_sum.get('rival_total', 0)),
                (' (%dd)' % nd) if nd > 0 else '')
        self._set_kpi(
            self.kpi_vs_wk,
            self._fmt_num(vs_sem_val),
            ('#%d / %d' % (rk_w, n_w)) if rk_w > 0 else '—',
            wk_sub,
            pct=self._rank_pct(rk_w, n_w),
        )

        # 3) Score general (en la alianza)
        est_colors = {
            'elite': '#e5c07b', 'eficiente': '#61afef', 'activo': '#98c379',
            'medio': '#d19a66', 'sin_aporte': '#e06c75', 'inactivo': '#be5046',
            'nuevo': '#c678dd', 'farm': '#7f848e',
        }
        sc_col = est_colors.get(k.get('estado_key', ''), '#98c379')
        rk_s, n_s = k.get('score_rank', 0), k.get('score_n', 0)
        self._set_kpi(
            self.kpi_score,
            '%.1f · %s' % (k.get('score', 0.0), k.get('estado_lbl', '')),
            ('#%d / %d' % (rk_s, n_s)) if rk_s > 0 else '—',
            ('%.1fh' % k['horas_sem']) if k.get('horas_sem', 0.0) > 0 else '',
            pct=max(0.0, min(1.0, float(k.get('score') or 0.0) / 100.0)),
            color=sc_col,
        )

        # 4) Poder (en la alianza)
        rk_p, n_p = k.get('poder_rank', 0), k.get('poder_n', 0)
        dp = int(k.get('delta_poder') or 0)
        dp_s = (('%+.1fM' % (dp / 1e6)) if abs(dp) >= 1_000_000
                else ('%+.0fK' % (dp / 1e3)) if abs(dp) >= 1_000
                else ('%+d' % dp)) if dp != 0 else ''
        self._set_kpi(
            self.kpi_power,
            self._fmt_poder(k.get('poder', 0)),
            ('#%d / %d' % (rk_p, n_p)) if rk_p > 0 else '—',
            dp_s,
            pct=self._rank_pct(rk_p, n_p),
        )

        # 5) Matanzas (en la alianza)
        rk_k, n_k = k.get('kills_rank', 0), k.get('kills_n', 0)
        dk = int(k.get('delta_kills') or 0)
        dk_s = (('+%.1fK' % (dk / 1e3)) if dk >= 1_000
                else ('+%d' % dk)) if dk > 0 else ''
        self._set_kpi(
            self.kpi_kills,
            self._fmt_num(k.get('matanzas', 0)),
            ('#%d / %d' % (rk_k, n_k)) if rk_k > 0 else '—',
            dk_s,
            pct=self._rank_pct(rk_k, n_k),
        )

        # 6) Contribucion semanal (en la alianza)
        rk_c, n_c = k.get('contrib_rank', 0), k.get('contrib_n', 0)
        cd = int(k.get('contrib_dia') or 0)
        cd_s = (_('hoy +%s') % format(cd, ',')) if cd > 0 else ''
        self._set_kpi(
            self.kpi_contrib,
            self._fmt_num(k.get('contrib_sem', 0)),
            ('#%d / %d' % (rk_c, n_c)) if rk_c > 0 else '—',
            cd_s,
            pct=self._rank_pct(rk_c, n_c),
        )

    # ================= TAB ACTIVIDAD (vivo) =================
    ACT_COLS = [
        ('pos', '#', 32),
        ('nombre', _('Jugador'), 155),
        ('estado', _('Estado'), 72),
        ('min_hoy', _('Hoy'), 64),
        ('min_sem', _('Semana'), 68),
        ('min_total', _('Total'), 68),
        ('sesiones', _('Ses.'), 44),
        ('last_ts', _('Última vez'), 92),
        ('vs_sem', _('VS sem'), 84),
    ]
    ACT_FILTERS = [
        ('todos', _('Todos')),
        ('on', _('En línea')),
        ('off', _('Offline')),
    ]

    def _tab_actividad(self, nb):
        f = ttk.Frame(nb)
        nb.add(f, text=_('  👥 Actividad  '))
        top = ttk.Frame(f)
        top.pack(fill='x', padx=10, pady=(8, 4))
        self.lbl_act = ttk.Label(top, text=_('cargando…'), foreground='#7f848e')
        self.lbl_act.pack(side='left')
        ttk.Button(top, text=_('Actualizar'),
                   command=self._load_activity).pack(side='right')

        bar = ttk.Frame(f)
        bar.pack(fill='x', padx=10, pady=(0, 4))
        ttk.Label(bar, text=_('Buscar:')).pack(side='left')
        self.ent_act = ttk.Entry(bar, width=18)
        self.ent_act.pack(side='left', padx=(4, 8))
        self.ent_act.bind('<KeyRelease>', lambda e: self._render_activity())
        ttk.Label(bar, text=_('Estado:')).pack(side='left')
        act_flts = [lbl for _, lbl in self.ACT_FILTERS]
        self.var_act_flt = tk.StringVar(value=act_flts[0])
        self.cmb_act_flt = ttk.Combobox(bar, textvariable=self.var_act_flt,
                                        width=11, state='readonly',
                                        values=act_flts)
        self.cmb_act_flt.pack(side='left', padx=(4, 8))
        self.cmb_act_flt.bind('<<ComboboxSelected>>',
                              lambda e: self._render_activity())
        self.var_act_farm = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text=_('Ocultar farms'),
                        variable=self.var_act_farm,
                        command=self._render_activity).pack(side='left')
        self.lbl_act_cnt = ttk.Label(bar, text='', foreground='#7f848e')
        self.lbl_act_cnt.pack(side='right')

        self._act_rows = []
        self._act_sort = ('min_total', True)
        self.tv_act = self._tree(f, self.ACT_COLS)
        for cid, label, _w in self.ACT_COLS:
            if cid != 'pos':
                self.tv_act.heading(
                    cid, text=label,
                    command=lambda c=cid: self._sort_activity(c))
        self.tv_act.pack(fill='both', expand=True, padx=6, pady=(0, 4))
        self.tv_act.bind('<Double-1>', self._on_act_dblclick)
        self.tv_act.bind('<Return>', self._on_act_dblclick)
        self.tv_act.bind('<Button-3>', self._on_act_rclick)
        self.tv_act.bind('<Control-c>', self._on_act_ctrl_c)
        # imagenes del proyecto DEBAJO — solo si existen (admin local)
        if any(os.path.exists(p) for p, _ in (
                (os.path.join(RANK, 'presencia.png'), ''),
                (os.path.join(RANK, 'actividad.png'), ''))):
            ttk.Label(f, text=_('Reportes imagen (semanal) ↓'),
                      foreground='#7f848e').pack(fill='x', padx=10)
            self.img_act = ScrollImgs(f)
            self.img_act.pack(fill='both', expand=True, padx=6, pady=4)
            self._load_activity_images()
        self._load_activity()

    def _tree(self, parent, cols):
        tv = ttk.Treeview(parent, columns=[c[0] for c in cols],
                          show='headings', height=14)
        tv.tag_configure('on', foreground='#98c379')
        tv.tag_configure('off', foreground='#7f848e')
        for cid, label, w in cols:
            tv.heading(cid, text=label)
            tv.column(cid, width=w, anchor='center',
                      stretch=(cid == 'nombre'))
        return tv

    def _sort_activity(self, col):
        if self._act_sort[0] == col:
            self._act_sort = (col, not self._act_sort[1])
        else:
            self._act_sort = (col, col not in ('nombre', 'estado'))
        self._render_activity()

    def _fmt_last_seen(self, dt_val, estado):
        if estado == 'on':
            return _('ahora')
        if not dt_val:
            return '—'
        try:
            sec = max(0, int((dt.datetime.now() - dt_val).total_seconds()))
            if sec < 3600:
                return _('hace %dm') % max(1, sec // 60)
            if sec < 86400:
                return _('hace %dh') % (sec // 3600)
            return dt_val.strftime('%d/%m %H:%M')
        except Exception:
            return '—'

    def _load_activity(self):
        pres = live_presence(RANK)
        vs = live_vs(RANK)
        on = sum(1 for s in pres.values() if s['estado'] == 'on')
        min_hoy = sum(s['min_hoy'] for s in pres.values())
        min_sem = sum(s['min_sem'] for s in pres.values())
        min_tot = sum(s.get('min_total', s['min_sem']) for s in pres.values())
        self.lbl_act.config(
            text=_('%d online · %.1fh hoy · %.1fh sem · %.1fh acum.')
            % (on, min_hoy / 60, min_sem / 60, min_tot / 60))
        rows = []
        for n, s in pres.items():
            last_dt = s.get('last')
            rows.append(dict(
                nombre=n,
                estado=s['estado'],
                min_hoy=int(s.get('min_hoy') or 0),
                min_sem=int(s.get('min_sem') or 0),
                min_total=int(s.get('min_total', s.get('min_sem') or 0)),
                sesiones=int(s.get('ses_total', s.get('sesiones') or 0)),
                last_dt=last_dt,
                last_ts=last_dt.timestamp() if last_dt else 0.0,
                vs_sem=int(vs.get(n, 0) or 0),
                farm=_es_farm(n),
            ))
        self._act_rows = rows
        self._render_activity()

    def _render_activity(self):
        q = self.ent_act.get().strip().lower() if hasattr(self, 'ent_act') else ''
        hide_farm = self.var_act_farm.get() if hasattr(self, 'var_act_farm') else False
        fk = 'todos'
        if hasattr(self, 'var_act_flt'):
            cur = self.var_act_flt.get()
            for k, lbl in self.ACT_FILTERS:
                if lbl == cur:
                    fk = k
                    break
        rows = [r for r in self._act_rows
                if (not q or q in r['nombre'].lower())
                and not (hide_farm and r['farm'])
                and (fk == 'todos' or r['estado'] == fk)]
        col, desc = self._act_sort
        if col == 'nombre':
            rows.sort(key=lambda r: r['nombre'].lower(), reverse=desc)
        elif col == 'estado':
            rows.sort(key=lambda r: (0 if r['estado'] == 'on' else 1,
                                     -r['min_total']), reverse=desc)
        else:
            rows.sort(key=lambda r: (r.get(col, 0), r['min_sem'], r['vs_sem']),
                      reverse=desc)
        self.tv_act.delete(*self.tv_act.get_children())
        for i, r in enumerate(rows, 1):
            est = _('EN LÍNEA') if r['estado'] == 'on' else 'off'
            vals = (
                i, r['nombre'], est,
                self._fmt_horas(r['min_hoy']),
                self._fmt_horas(r['min_sem']),
                self._fmt_horas(r['min_total']),
                r['sesiones'] or '—',
                self._fmt_last_seen(r['last_dt'], r['estado']),
                self._fmt_num(r['vs_sem']),
            )
            self.tv_act.insert('', 'end', values=vals, tags=(r['estado'],))
        if hasattr(self, 'lbl_act_cnt'):
            self.lbl_act_cnt.config(
                text='%d / %d' % (len(rows), len(self._act_rows)))

    def _load_activity_images(self):
        self.img_act.load([
            (os.path.join(RANK, 'presencia.png'),
             _('PRESENCIA — mapa día × hora (reporte semanal)')),
            (os.path.join(RANK, 'actividad.png'),
             _('ACTIVIDAD — análisis semanal (reporte)')),
        ])

    # ================= TAB INFORMES (seguimiento general + filtro) =================
    INF_COLS = [('pos', '#', 32),
                ('nombre', _('Jugador'), 128),
                ('alianza', _('Alianza'), 76),
                ('rango', _('Rango'), 48),
                ('nivel', 'HQ', 34),
                ('estado_lbl', _('Estado'), 82),
                ('score', _('Score'), 46),
                ('min_sem', _('Horas'), 46),
                ('poder', _('Poder'), 108),
                ('matanzas', _('Matanzas'), 98),
                ('contrib_sem', _('Contrib.'), 76),
                ('vs_sem', _('VS sem'), 78),
                ('dias_off', _('Off'), 36)]

    INF_FILTERS = [
        ('todos', _('Todos')),
        ('elite', _('Élite')),
        ('eficiente', _('Eficiente')),
        ('activo', _('Activo')),
        ('medio', _('Medio')),
        ('nuevo', _('Nuevos')),
        ('sin_aporte', _('Sin aporte')),
        ('inactivo', _('Inactivos')),
        ('perdida_poder', _('Pérdida de poder')),
        ('activos', _('Élite / Activos')),
        ('farm', _('Granjas')),
        ('ex', _('Ex-miembros')),
    ]

    INF_KPI_DEFS = [
        ('todos', 'total', _('Todos'), '#abb2bf'),
        ('elite', 'elite', _('Élite'), '#e5c07b'),
        ('eficiente', 'eficiente', _('Eficiente'), '#61afef'),
        ('activo', 'activo', _('Activo'), '#98c379'),
        ('medio', 'medio', _('Medio'), '#d19a66'),
        ('nuevo', 'nuevo', _('Nuevo'), '#c678dd'),
        ('sin_aporte', 'sin_aporte', _('Sin aporte'), '#e06c75'),
        ('inactivo', 'inactivo', _('Inactivo'), '#be5046'),
        ('perdida_poder', 'perdida_poder', _('−Poder'), '#e06c75'),
        ('farm', 'farm', _('Granjas'), '#7f848e'),
        ('ex', 'ex', _('Ex-miembros'), '#9aa2b1'),
    ]

    def _tab_informes(self, nb):
        f = ttk.Frame(nb)
        nb.add(f, text=_('  📈 Informes  '))
        top = ttk.Frame(f)
        top.pack(fill='x', padx=10, pady=(8, 4))
        self.lbl_inf_title = ttk.Label(
            top,
            text=_('Seguimiento general (Actividad · Deltas · Contribución · VS)'),
            foreground='#7f848e')
        self.lbl_inf_title.pack(side='left')
        ttk.Button(top, text=_('Actualizar'),
                   command=self._load_informe).pack(side='right')
        ttk.Button(top, text=_('Exportar CSV'),
                   command=self._export_report_csv).pack(side='right', padx=(0, 6))
        if not FROZEN:
            ttk.Button(top, text=_('Generar imágenes del domingo'),
                       command=self._gen_informe).pack(side='right', padx=(0, 6))
        if os.path.isdir(RANK):
            ttk.Button(top, text=_('Abrir carpeta'),
                       command=lambda: os.startfile(RANK)).pack(side='right', padx=(0, 6))

        bar = ttk.Frame(f)
        bar.pack(fill='x', padx=10, pady=(0, 4))
        ttk.Label(bar, text=_('Semana:')).pack(side='left')
        wks = available_weeks(RANK)
        self.var_week = tk.StringVar(value=wks[0] if wks else '')
        self.cmb_week = ttk.Combobox(bar, textvariable=self.var_week,
                                     width=9, state='readonly', values=wks)
        self.cmb_week.pack(side='left', padx=(4, 6))
        self.cmb_week.bind('<<ComboboxSelected>>',
                           lambda e: self._on_week_changed())
        ttk.Label(bar, text=_('Día:')).pack(side='left')
        self._day_map = {}
        self._day_meta = {}
        self._inf_day = ''
        self.var_day = tk.StringVar(value=_('Consolidado (sem)'))
        self.cmb_day = ttk.Combobox(bar, textvariable=self.var_day,
                                    width=24, state='readonly',
                                    values=[_('Consolidado (sem)')])
        self.cmb_day.pack(side='left', padx=(4, 6))
        self.cmb_day.bind('<<ComboboxSelected>>',
                          lambda e: self._load_informe())
        ttk.Label(bar, text=_('Filtro:')).pack(side='left')
        flt_labels = [lbl for _, lbl in self.INF_FILTERS]
        self.var_inf_flt = tk.StringVar(value=flt_labels[0])
        self.cmb_inf_flt = ttk.Combobox(bar, textvariable=self.var_inf_flt,
                                        width=15, state='readonly',
                                        values=flt_labels)
        self.cmb_inf_flt.pack(side='left', padx=(4, 6))
        self.cmb_inf_flt.bind('<<ComboboxSelected>>',
                              lambda e: self._on_inf_filter())
        ttk.Label(bar, text=_('Buscar:')).pack(side='left')
        self.ent_inf = ttk.Entry(bar, width=14)
        self.ent_inf.pack(side='left', padx=(4, 6))
        self.ent_inf.bind('<KeyRelease>', lambda e: self._render_vs())
        self.var_inf_farm = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text=_('Ocultar farms'),
                        variable=self.var_inf_farm,
                        command=self._render_vs).pack(side='left')
        self.lbl_inf = ttk.Label(bar, text='', foreground='#7f848e')
        self.lbl_inf.pack(side='right')

        # Barra KPI clickable con conteos por estado
        T = self.theme
        kpi_bar = ttk.Frame(f)
        kpi_bar.pack(fill='x', padx=8, pady=(2, 5))
        self._inf_kpi_widgets = {}
        for idx, (fk, _ck, title, col) in enumerate(self.INF_KPI_DEFS):
            kpi_bar.columnconfigure(idx, weight=1)
            box = tk.Frame(kpi_bar, bg=T['panel'], highlightthickness=1,
                           highlightbackground=T['border'], cursor='hand2')
            box.grid(row=0, column=idx, sticky='nsew', padx=2)
            lv = tk.Label(box, text='0', font=('Segoe UI', 11, 'bold'),
                          bg=T['panel'], fg=col, padx=4, pady=1, cursor='hand2')
            lv.pack(fill='x')
            lt = tk.Label(box, text=title, font=('Segoe UI', 8),
                          bg=T['panel'], fg=T['fg'], padx=4, pady=1, cursor='hand2')
            lt.pack(fill='x')
            for w_click in (box, lv, lt):
                w_click.bind('<Button-1>',
                             lambda _e, k=fk: self._select_inf_filter(k))
            self._inf_kpi_widgets[fk] = (box, lv, lt, col)

        wrap = ttk.Frame(f)
        wrap.pack(fill='both', expand=True, padx=6, pady=(0, 4))
        self.tv_inf = self._tree(wrap, self.INF_COLS)
        self.tv_inf.tag_configure('elite', foreground='#e5c07b')
        self.tv_inf.tag_configure('eficiente', foreground='#61afef')
        self.tv_inf.tag_configure('activo', foreground='#98c379')
        self.tv_inf.tag_configure('sin_aporte', foreground='#e06c75')
        self.tv_inf.tag_configure('inactivo', foreground='#be5046')
        self.tv_inf.tag_configure('nuevo', foreground='#c678dd')
        self.tv_inf.tag_configure('farm', foreground='#7f848e')
        self.tv_inf.tag_configure('ex', foreground='#9aa2b1')
        for cid, _lbl, _w in self.INF_COLS:
            if cid != 'pos':
                self.tv_inf.heading(cid, command=lambda c=cid: self._sort_vs(c))
        sb_inf = ttk.Scrollbar(wrap, command=self.tv_inf.yview)
        self.tv_inf.configure(yscrollcommand=sb_inf.set)
        sb_inf.pack(side='right', fill='y')
        self.tv_inf.pack(side='left', fill='both', expand=True)

        self._inf_row_by_iid = {}
        self.tv_inf.bind('<Double-1>', self._on_inf_dblclick)
        self.tv_inf.bind('<Return>', self._on_inf_dblclick)
        self.tv_inf.bind('<Button-3>', self._on_inf_rclick)
        self.tv_inf.bind('<Control-c>', self._on_inf_ctrl_c)
        self.lbl_inf_hint = ttk.Label(
            f,
            text=_('Doble clic o clic derecho en un jugador para abrir ficha / copiar'),
            foreground='#7f848e', font=('Segoe UI', 8))
        self.lbl_inf_hint.pack(fill='x', padx=10, pady=(0, 3))

        self._vs_rows = []
        self._ex_rows = []
        self._inf_fecha = None
        self._vs_sort = ('score', True)  # (col, descendente)
        self._vs_user_sorted = False
        # --- baremo semanal completo (si hay datos en historial/) ---
        if self._latest_baremo():
            self._tab_baremo(f)
        # imagenes semanales — solo si existen
        if _latest_informe() or os.path.exists(
                os.path.join(ROOT, 'captures', 'baremo_cargos.png')):
            self.img_inf = ScrollImgs(f)
            self.img_inf.pack(fill='both', expand=True, padx=6, pady=4)
            self._load_informe_images()
        self._load_informe()

    def _latest_baremo(self):
        fs = glob.glob(os.path.join(RANK, 'historial', '*', 'baremo.csv'))
        return max(fs, key=os.path.getmtime) if fs else None

    # ---------- baremo: tabla completa con filtros y orden ----------
    BAREMO_COLS = [('miembro', _('Miembro'), 170, 's'),
                   ('score', _('Score'), 56, 'n'),
                   ('sugerencia', _('Cargo'), 64, 's'),
                   ('poder', _('Poder'), 76, 'n'),
                   ('contrib_sem', _('Semanal'), 84, 'n'),
                   ('contrib_hoy', _('Hoy'), 70, 'n'),
                   ('matanzas', _('Matanzas'), 80, 'n'),
                   ('dias_off', _('Días off'), 58, 'n'),
                   ('rk_vs', _('VS'), 44, 'n'),
                   ('farm', _('Farm'), 44, 's'),
                   ('delta', _('Delta'), 56, 'n')]

    def _tab_baremo(self, parent):
        sec = ttk.LabelFrame(parent, text=_('BAREMO SEMANAL — score + datos'))
        sec.pack(fill='both', expand=True, padx=6, pady=(4, 0))
        bar = ttk.Frame(sec)
        bar.pack(fill='x', padx=6, pady=(6, 2))
        ttk.Label(bar, text=_('Buscar:')).pack(side='left')
        self.ent_bm = ttk.Entry(bar, width=18)
        self.ent_bm.pack(side='left', padx=(2, 8))
        self.ent_bm.bind('<KeyRelease>', lambda e: self._render_baremo())
        ttk.Label(bar, text=_('Cargo:')).pack(side='left')
        self.cmb_bm = ttk.Combobox(bar, width=9, state='readonly',
                                   values=[_('Todos'), 'R4', 'R3',
                                            'R1/R2', 'EXENTA'])
        self.cmb_bm.current(0)
        self.cmb_bm.pack(side='left', padx=(2, 8))
        self.cmb_bm.bind('<<ComboboxSelected>>',
                         lambda e: self._render_baremo())
        self.var_bm_farm = tk.BooleanVar(value=True)
        ttk.Checkbutton(bar, text=_('Ocultar farms'),
                        variable=self.var_bm_farm,
                        command=self._render_baremo).pack(side='left')
        self.lbl_bm = ttk.Label(bar, text='', foreground='#7f848e')
        self.lbl_bm.pack(side='right')

        self.tv_bm = ttk.Treeview(
            sec, columns=[c[0] for c in self.BAREMO_COLS],
            show='headings', height=10)
        self.tv_bm.tag_configure('r4', foreground='#e5c07b')
        self.tv_bm.tag_configure('r3', foreground='#98c379')
        self.tv_bm.tag_configure('ex', foreground='#e06c75')
        for cid, label, w, _k in self.BAREMO_COLS:
            self.tv_bm.heading(cid, text=label,
                               command=lambda c=cid: self._bm_sort(c))
            self.tv_bm.column(cid, width=w, anchor='center',
                              stretch=(cid == 'miembro'))
        sb = ttk.Scrollbar(sec, command=self.tv_bm.yview)
        self.tv_bm.configure(yscrollcommand=sb.set)
        sb.pack(side='right', fill='y')
        self.tv_bm.pack(fill='both', expand=True, padx=6, pady=(0, 6))

        path = self._latest_baremo()
        self._bm_all = []
        try:
            for r in csv.DictReader(open(path, encoding='utf-8-sig')):
                def num(k):
                    try:
                        return float(r.get(k) or 0)
                    except Exception:
                        return 0.0
                poder = num('poder')
                try:
                    dl = float(r.get('delta'))
                except Exception:
                    dl = None
                self._bm_all.append(dict(
                    miembro=r.get('miembro', ''),
                    score=num('score'), sugerencia=r.get('sugerencia', ''),
                    poder='%.1fM' % (poder / 1e6) if poder >= 1e6 else
                    format(int(poder), ','),
                    poder_num=poder,
                    contrib_sem=num('contrib_sem'),
                    contrib_hoy=num('contrib_hoy'),
                    matanzas=num('matanzas'), dias_off=num('dias_off'),
                    rk_vs=r.get('rk_vs') or '',
                    farm=r.get('farm', ''), delta=dl))
        except Exception:
            pass
        self._bm_sort_key, self._bm_desc = 'score', True
        self._render_baremo()

    def _bm_sort(self, cid):
        if self._bm_sort_key == cid:
            self._bm_desc = not self._bm_desc
        else:
            self._bm_sort_key, self._bm_desc = cid, True
        self._render_baremo()

    def _bm_val(self, r, cid):
        if cid == 'poder':
            return float(r.get('poder_num') or 0.0)
        v = r.get(cid)
        if cid in ('score', 'contrib_sem', 'contrib_hoy', 'matanzas',
                   'dias_off', 'delta'):
            return float(v) if isinstance(v, (int, float)) else 0.0
        if cid == 'rk_vs':
            try:
                return int(v)
            except Exception:
                return 9999
        return str(v or '').lower()

    def _bm_display(self, r, cid):
        v = r.get(cid)
        if cid == 'score':
            return '%.1f' % v if v else ''
        if cid in ('contrib_sem', 'contrib_hoy', 'matanzas', 'dias_off'):
            return format(int(v), ',') if v else ''
        if cid == 'delta':
            return ('%+.1f' % v) if isinstance(v, (int, float)) else ''
        if cid == 'rk_vs':
            return str(v) if v not in ('', None) else '—'
        return str(v or '')

    def _render_baremo(self):
        if not hasattr(self, 'tv_bm'):
            return
        q = self.ent_bm.get().strip().lower()
        cargo = self.cmb_bm.get()
        if cargo == _('Todos'):
            cargo = ''
        hide_farm = self.var_bm_farm.get()
        rows = [r for r in self._bm_all
                if (not q or q in r['miembro'].lower())
                and (not cargo or r['sugerencia'] == cargo)
                and not (hide_farm and r['farm'] == 'si')]
        rows.sort(key=lambda r: self._bm_val(r, self._bm_sort_key),
                  reverse=self._bm_desc)
        self.tv_bm.delete(*self.tv_bm.get_children())
        for r in rows:
            vals = tuple(self._bm_display(r, cid)
                         for cid, _l, _w, _k in self.BAREMO_COLS)
            tag = {'R4': 'r4', 'R3': 'r3',
                   'EXENTA': 'ex'}.get(r['sugerencia'], '')
            self.tv_bm.insert('', 'end', values=vals, tags=(tag,))
        self.lbl_bm.config(
            text='%d / %d' % (len(rows), len(self._bm_all)))

    def _inf_filter_key(self):
        if not hasattr(self, 'var_inf_flt'):
            return 'todos'
        cur = self.var_inf_flt.get()
        for fk, lbl in self.INF_FILTERS:
            if lbl == cur:
                return fk
        return 'todos'

    def _select_inf_filter(self, fk):
        """Selecciona filtro al hacer clic en una tarjeta KPI de Informes."""
        if fk == 'farm' and hasattr(self, 'var_inf_farm'):
            self.var_inf_farm.set(False)
        for key, lbl in self.INF_FILTERS:
            if key == fk:
                self.var_inf_flt.set(lbl)
                break
        self._on_inf_filter()

    def _on_inf_filter(self):
        fk = self._inf_filter_key()
        if not self._vs_user_sorted:
            if fk == 'perdida_poder':
                self._vs_sort = ('delta_poder', False)
            elif fk == 'sin_aporte':
                self._vs_sort = ('min_sem', True)
            else:
                self._vs_sort = ('score', True)
        self._render_vs()

    def _sort_vs(self, col):
        self._vs_user_sorted = True
        if self._vs_sort[0] == col:
            self._vs_sort = (col, not self._vs_sort[1])
        else:
            self._vs_sort = (col, col not in ('nombre', 'alianza', 'estado_lbl'))
        self._render_vs()

    def _fmt_poder(self, v):
        if not v:
            return '—'
        return '%.1fM' % (v / 1e6) if v >= 1e6 else format(int(v), ',')

    def _fmt_poder_cell(self, r):
        base = self._fmt_poder(r.get('poder', 0))
        if not r.get('has_baseline') or r.get('nuevo'):
            return base
        dv = int(r.get('delta_poder') or 0)
        if dv == 0:
            return base
        if abs(dv) >= 1_000_000:
            ds = '%+.1fM' % (dv / 1e6)
        elif abs(dv) >= 1_000:
            ds = '%+.0fK' % (dv / 1e3)
        else:
            ds = '%+d' % dv
        return '%s (%s)' % (base, ds) if base != '—' else ds

    def _fmt_kills_cell(self, r):
        k = int(r.get('matanzas') or 0)
        base = format(k, ',') if k > 0 else '—'
        if not r.get('has_baseline') or r.get('nuevo'):
            return base
        dk = int(r.get('delta_kills') or 0)
        if dk <= 0:
            return base
        ds = '+%.1fK' % (dk / 1e3) if dk >= 1_000 else '+%d' % dk
        return '%s (%s)' % (base, ds) if base != '—' else ds

    def _fmt_horas(self, mins):
        m = int(mins or 0)
        if m <= 0:
            return '—'
        if m < 60:
            return '%dm' % m
        return '%.1fh' % (m / 60.0)

    def _fmt_num(self, v):
        return format(int(v), ',') if v else '—'

    def _render_vs(self):
        q = self.ent_inf.get().strip().lower() if hasattr(self, 'ent_inf') else ''
        hide_farm = self.var_inf_farm.get() if hasattr(self, 'var_inf_farm') else False
        fk = self._inf_filter_key()

        def _match_flt(r):
            if fk == 'todos':
                return True
            if fk == 'perdida_poder':
                return (r.get('has_baseline') and not r.get('nuevo')
                        and int(r.get('delta_poder') or 0) < 0)
            if fk == 'activos':
                return r.get('estado_key') in ('elite', 'eficiente', 'activo')
            if fk in ('elite', 'eficiente', 'activo', 'medio',
                      'sin_aporte', 'inactivo', 'nuevo', 'farm'):
                return r.get('estado_key') == fk
            return True

        # Actualizar conteos y resalte de la barra KPI de Informes
        if hasattr(self, '_inf_kpi_widgets'):
            T = self.theme
            kcnt = report_kpi_counts(self._vs_rows)
            kcnt['ex'] = len(getattr(self, '_ex_rows', []))
            for k_fk, ck, _ttl, _col in self.INF_KPI_DEFS:
                box, lv, lt, _c = self._inf_kpi_widgets[k_fk]
                lv.config(text=str(kcnt.get(ck, 0)))
                active = (fk == k_fk)
                bg_c = T.get('btn_bg', T['panel']) if active else T['panel']
                box.config(
                    bg=bg_c,
                    highlightbackground=T['accent'] if active else T['border'],
                    highlightthickness=2 if active else 1,
                )
                lv.config(bg=bg_c)
                lt.config(bg=bg_c, fg=T.get('btn_fg', T['fg']) if active else T['fg'])

        def _match_q(r):
            if not q:
                return True
            if q in (r.get('nombre') or '').lower():
                return True
            if q in self._row_alliance(r).lower():
                return True
            if q in (r.get('cur_ally_name') or '').lower():
                return True
            if q in (r.get('cur_name') or '').lower():
                return True
            return False

        if fk == 'ex':
            rows = [r for r in getattr(self, '_ex_rows', [])
                    if _match_q(r)
                    and not (hide_farm and r['farm'])]
        else:
            rows = [r for r in self._vs_rows
                    if _match_q(r)
                    and not (hide_farm and r['farm'])
                    and _match_flt(r)]
            # Si el usuario busca un nombre o alianza que ya salio, incluirlo del historico
            if q and fk == 'todos':
                ex_m = [r for r in getattr(self, '_ex_rows', [])
                        if _match_q(r)
                        and not (hide_farm and r['farm'])]
                rows.extend(ex_m)
        col, desc = self._vs_sort
        if col == 'nombre':
            rows.sort(key=lambda r: r['nombre'].lower(), reverse=desc)
        elif col == 'alianza':
            def _al_key(r):
                al = self._row_alliance(r)
                empty = (al == '—')
                return (1 if empty else 0, al.lower(), -r.get('poder', 0))
            rows.sort(key=_al_key, reverse=desc)
        elif col == 'estado_lbl':
            rows.sort(key=lambda r: (_ESTADO_ORDER.get(r.get('estado_key'), 9),
                                     -r.get('score', 0)), reverse=desc)
        elif col == 'contrib_sem':
            rows.sort(key=lambda r: (r.get('contrib_view', r.get('contrib_sem', 0)),
                                     r.get('poder', 0)), reverse=desc)
        elif col == 'vs_sem':
            rows.sort(key=lambda r: (r.get('vs_view', r.get('vs_sem', 0)),
                                     r.get('poder', 0)), reverse=desc)
        else:
            rows.sort(key=lambda r: (r.get(col, 0), r.get('poder', 0)),
                      reverse=desc)
        self.tv_inf.delete(*self.tv_inf.get_children())
        self._inf_row_by_iid = {}
        for i, r in enumerate(rows, 1):
            al_txt = self._row_alliance(r)
            rg = ('R%d' % r['rango']) if r['rango'] > 0 else '—'
            nv = str(r['nivel']) if r['nivel'] > 0 else '—'
            if fk == 'perdida_poder':
                mp = r.get('motivo_poder')
                est_txt = (_('Guerra') if mp == 'guerra'
                           else _('Abandono') if mp == 'abandono'
                           else r.get('estado_lbl', '—'))
                tag = 'activo' if mp == 'guerra' else 'sin_aporte'
            else:
                est_txt = r.get('estado_lbl', '—')
                tag = r.get('estado_key', '')
            sc_txt = ('%.1f' % r.get('score', 0)
                      if (r.get('score', 0) > 0
                          or r.get('estado_key') in ('sin_aporte', 'inactivo'))
                      else '—')
            off = (r.get('last_conn') or (r.get('last_fecha') or '')[5:] or '—'
                   if r.get('estado_key') == 'ex'
                   else ('ON' if r['online']
                         else ('%dd' % r['dias_off'] if r['dias_off'] > 0 else '0d')))
            ct_val = r.get('contrib_view', r.get('contrib_sem', 0))
            vs_val = r.get('vs_view', r.get('vs_sem', 0))
            vals = (i, r['nombre'], al_txt, rg, nv, est_txt, sc_txt,
                    self._fmt_horas(r.get('min_sem', 0)),
                    self._fmt_poder_cell(r),
                    self._fmt_kills_cell(r),
                    self._fmt_num(ct_val),
                    self._fmt_num(vs_val),
                    off)
            iid = self.tv_inf.insert('', 'end', values=vals,
                                     tags=(tag,) if tag else ())
            self._inf_row_by_iid[iid] = r
        if hasattr(self, 'lbl_inf'):
            has_metrics = any(r['poder'] > 0 or r['matanzas'] > 0
                              or r.get('contrib_view', r['contrib_sem']) > 0
                              or r.get('vs_view', r['vs_sem']) > 0
                              for r in self._vs_rows)
            if fk == 'perdida_poder':
                tot_loss = sum(int(r.get('delta_poder') or 0) for r in rows)
                n_war = sum(1 for r in rows if r.get('motivo_poder') == 'guerra')
                n_ab = sum(1 for r in rows if r.get('motivo_poder') == 'abandono')
                self.lbl_inf.config(
                    text=_('%d · Total: %+.1fM (Guerra: %d · Abandono: %d)')
                    % (len(rows), tot_loss / 1e6, n_war, n_ab))
            elif has_metrics:
                fb = self._vs_rows[0].get('fecha_base', '') if self._vs_rows else ''
                if fb and self._inf_fecha:
                    dt_txt = ' · %s→%s' % (fb[5:], self._inf_fecha[5:])
                elif self._inf_fecha:
                    dt_txt = ' · ' + self._inf_fecha
                else:
                    dt_txt = ''
                n_sa = sum(1 for r in self._vs_rows
                           if r.get('estado_key') == 'sin_aporte')
                n_lp = sum(1 for r in self._vs_rows
                           if r.get('has_baseline') and not r.get('nuevo')
                           and int(r.get('delta_poder') or 0) < 0)
                extra = ''
                if n_sa:
                    extra += _(' · Sin aporte: %d') % n_sa
                if n_lp:
                    extra += _(' · -poder: %d') % n_lp
                self.lbl_inf.config(
                    text='%d / %d%s%s' % (len(rows), len(self._vs_rows),
                                          dt_txt, extra))
            elif self._vs_rows:
                self.lbl_inf.config(
                    text=_('%d jugadores · esperando snapshot de poder/matanzas/contrib (~45s)')
                    % len(rows))
            elif getattr(self, '_inf_day', ''):
                self.lbl_inf.config(
                    text=_('sin datos para %s') % self._inf_day)
            else:
                self.lbl_inf.config(text=_('sin datos aún'))

    def _on_week_changed(self):
        if hasattr(self, 'var_day'):
            self.var_day.set(_('Consolidado (sem)'))
        self._inf_day = ''
        self._load_informe()

    def _selected_inf_day(self):
        if not hasattr(self, 'var_day'):
            return ''
        return self._day_map.get(self.var_day.get(), '')

    def _refresh_day_choices(self, sem):
        if not hasattr(self, 'cmb_day'):
            return ''
        prev_fecha = self._selected_inf_day()
        cons_lbl = _('Consolidado (sem)')
        days = week_days_schedule(RANK, sem, lang=lang()) if sem else []
        vals = [cons_lbl]
        dmap = {cons_lbl: ''}
        dmeta = {}
        keep_lbl = cons_lbl
        for d in days:
            lbl = d['label']
            vals.append(lbl)
            dmap[lbl] = d['fecha']
            dmeta[d['fecha']] = d
            if prev_fecha and d['fecha'] == prev_fecha:
                keep_lbl = lbl
        self._day_map = dmap
        self._day_meta = dmeta
        self.cmb_day['values'] = vals
        self.var_day.set(keep_lbl)
        return dmap.get(keep_lbl, '')

    @staticmethod
    def _rows_degraded(prev_rows, new_rows):
        """True si un refresco automatico devolvio una tabla vacia o perdio
        por completo una columna principal que antes tenia datos (ej. bloqueo
        transitorio de lectura) — evita vaciar la tabla en pantalla."""
        if not prev_rows:
            return False
        if not new_rows:
            return True
        for key in ('poder', 'contrib_sem', 'vs_sem', 'min_sem'):
            had = any((r.get(key) or 0) > 0 for r in prev_rows)
            now_has = any((r.get(key) or 0) > 0 for r in new_rows)
            if had and not now_has:
                return True
        return False

    def _load_informe(self, from_poll=False):
        wks = available_weeks(RANK)
        if hasattr(self, 'cmb_week'):
            self.cmb_week['values'] = wks
            if self.var_week.get() not in wks and wks:
                self.var_week.set(wks[0])
            sem = self.var_week.get() or (wks[0] if wks else None)
        else:
            sem = wks[0] if wks else None
        sel_day = self._refresh_day_choices(sem)
        self._inf_day = sel_day
        new_fecha, new_rows = live_report(
            RANK, sem, fecha=sel_day or None)
        new_ex = former_members_report(RANK)
        cur_key = (sem, sel_day)
        if (from_poll
                and cur_key == getattr(self, '_inf_key', None)
                and self._rows_degraded(getattr(self, '_vs_rows', None),
                                        new_rows)):
            return
        self._inf_key = cur_key
        self._inf_fecha, self._vs_rows = new_fecha, new_rows
        if new_ex or not from_poll or not getattr(self, '_ex_rows', None):
            self._ex_rows = new_ex
        y_prev = None
        if from_poll and hasattr(self, 'tv_inf'):
            try:
                y_prev = self.tv_inf.yview()[0]
            except Exception:
                y_prev = None
        if hasattr(self, 'tv_inf'):
            self.tv_inf.heading(
                'contrib_sem',
                text=_('Contrib. día') if sel_day else _('Contrib.'))
            self.tv_inf.heading(
                'vs_sem',
                text=_('VS día') if sel_day else _('VS sem'))
        if hasattr(self, 'lbl_inf_title'):
            if sel_day:
                meta = self._day_meta.get(sel_day) or day_activity_info(
                    sel_day, lang=lang())
                title_txt = '📅 %s %s · %s' % (
                    meta['day_short'], sel_day, meta['title'])
                if self._vs_rows:
                    mt = int(self._vs_rows[0].get('period_vs_team') or 0)
                    rt = int(self._vs_rows[0].get('period_vs_rival') or 0)
                    if mt > 0 or rt > 0:
                        title_txt += '   |   %s %s vs Rival %s' % (
                            self._ally_tag_label(),
                            self._short_k_val(mt),
                            self._short_k_val(rt))
                else:
                    title_txt += '   |   ' + _('Sin datos registrados para este día')
                self.lbl_inf_title.config(text=title_txt, foreground='#e5c07b')
            else:
                self.lbl_inf_title.config(
                    text=_('Seguimiento general (Actividad · Deltas · Contribución · VS)'),
                    foreground='#7f848e')
        if not self._vs_user_sorted:
            fk = self._inf_filter_key()
            if fk == 'perdida_poder':
                self._vs_sort = ('delta_poder', False)
            elif fk == 'sin_aporte':
                self._vs_sort = ('min_sem', True)
            else:
                has_metrics = any(r['poder'] > 0 or r['matanzas'] > 0
                                  for r in self._vs_rows)
                self._vs_sort = ('score' if has_metrics else 'vs_sem', True)
        self._render_vs()
        if y_prev is not None and hasattr(self, 'tv_inf'):
            try:
                self.tv_inf.yview_moveto(y_prev)
            except Exception:
                pass
        self._update_status_kpis()

    # ---------- Ficha de jugador + copiar nombre/datos ----------
    def _copy_to_clipboard(self, text, feedback_lbl=None):
        if not text:
            return
        try:
            self.clipboard_clear()
            self.clipboard_append(text)
            self.update_idletasks()
            if feedback_lbl is not None:
                feedback_lbl.config(text=_('✓ Copiado al portapapeles'),
                                    fg='#98c379')
            elif hasattr(self, 'lbl_inf_hint'):
                self.lbl_inf_hint.config(
                    text=_('✓ Copiado al portapapeles') + ': ' + text[:60],
                    foreground='#98c379')
                self.after(2800, lambda: self.lbl_inf_hint.config(
                    text=_('Doble clic o clic derecho en un jugador para abrir ficha / copiar'),
                    foreground='#7f848e'))
        except Exception:
            pass

    def _find_player_row_by_name(self, nombre):
        nk = _norm_key(nombre)
        for pool in (getattr(self, '_vs_rows', []), getattr(self, '_ex_rows', [])):
            for r in pool:
                if _norm_key(r.get('nombre') or '') == nk:
                    return r
        return dict(nombre=nombre, rango=0, nivel=0, poder=0, matanzas=0,
                    contrib_sem=0, contrib_dia=0, vs_sem=0, horas_sem=0.0,
                    score=0.0, estado_key='', estado_lbl='—',
                    has_baseline=False, nuevo=False)

    def _selected_inf_row(self):
        sel = self.tv_inf.selection()
        if not sel:
            return None
        return getattr(self, '_inf_row_by_iid', {}).get(sel[0])

    def _selected_act_row(self):
        sel = self.tv_act.selection()
        if not sel:
            return None
        vals = self.tv_act.item(sel[0], 'values')
        if not vals or len(vals) < 2:
            return None
        return self._find_player_row_by_name(str(vals[1]))

    def _on_inf_dblclick(self, _e=None):
        r = self._selected_inf_row()
        if r:
            self._open_player_card(r)

    def _on_inf_ctrl_c(self, _e=None):
        r = self._selected_inf_row()
        if r:
            self._copy_to_clipboard(r.get('nombre', ''))
            return 'break'

    def _on_inf_rclick(self, event):
        iid = self.tv_inf.identify_row(event.y)
        if not iid:
            return
        self.tv_inf.selection_set(iid)
        r = getattr(self, '_inf_row_by_iid', {}).get(iid)
        if r:
            self._show_player_menu(event, r)

    def _on_act_dblclick(self, _e=None):
        r = self._selected_act_row()
        if r:
            self._open_player_card(r)

    def _on_act_ctrl_c(self, _e=None):
        r = self._selected_act_row()
        if r:
            self._copy_to_clipboard(r.get('nombre', ''))
            return 'break'

    def _on_act_rclick(self, event):
        iid = self.tv_act.identify_row(event.y)
        if not iid:
            return
        self.tv_act.selection_set(iid)
        r = self._selected_act_row()
        if r:
            self._show_player_menu(event, r)

    def _show_player_menu(self, event, row):
        T = self.theme
        det = player_detail(RANK, row, lang=lang())
        menu = tk.Menu(self, tearoff=0, bg=T['panel'], fg=T['fg'],
                       activebackground=T.get('btn_bg', T['border']),
                       activeforeground='#ffffff')
        menu.add_command(
            label=_('🔎 Abrir ficha del jugador'),
            command=lambda: self._open_player_card(row))
        menu.add_separator()
        menu.add_command(
            label=_('📋 Copiar nombre'),
            command=lambda: self._copy_to_clipboard(det['nombre']))
        menu.add_command(
            label=_('📄 Copiar ficha'),
            command=lambda: self._copy_to_clipboard(det['summary']))
        menu.add_command(
            label=_('📊 Copiar historial'),
            command=lambda: self._copy_to_clipboard(det['full_text']))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _open_player_card(self, row):
        T = self.theme
        det = player_detail(RANK, row, lang=lang())
        win = tk.Toplevel(self)
        win.title('%s — %s' % (_('Ficha del jugador'), det['nombre']))
        win.configure(bg=T['bg'])
        win.geometry('720x520')
        win.minsize(600, 420)
        win.transient(self)
        win.lift()
        win.focus_force()
        win.bind('<Escape>', lambda _e: win.destroy())
        ico = os.path.join(BASE_DIR, 'lastz-companion.ico')
        if os.path.exists(ico):
            try:
                win.iconbitmap(ico)
            except Exception:
                pass

        # Cabecera del jugador
        hdr = tk.Frame(win, bg=T['field'], highlightthickness=1,
                       highlightbackground=T['border'])
        hdr.pack(fill='x', padx=10, pady=(10, 6))
        top_row = tk.Frame(hdr, bg=T['field'])
        top_row.pack(fill='x', padx=10, pady=(8, 2))
        tk.Label(top_row, text=det['nombre'], font=('Segoe UI', 16, 'bold'),
                 bg=T['field'], fg='#ffffff', anchor='w').pack(side='left')
        est_colors = {
            'elite': '#e5c07b', 'eficiente': '#61afef', 'activo': '#98c379',
            'medio': '#d19a66', 'sin_aporte': '#e06c75', 'inactivo': '#be5046',
            'nuevo': '#c678dd', 'farm': '#7f848e', 'ex': '#9aa2b1',
        }
        ecol = est_colors.get(row.get('estado_key', ''), '#61afef')
        tk.Label(top_row, text=det['estado'], font=('Segoe UI', 10, 'bold'),
                 bg=T['panel'], fg=ecol, padx=8, pady=2).pack(side='right')
        meta_parts = [det['rango'], det['hq']]
        if det['uid']:
            meta_parts.append('UID: %s' % det['uid'])
        if det['last_pres']:
            meta_parts.append('%s %s' % (_('Última presencia:'), det['last_pres']))
        tk.Label(hdr, text='  ·  '.join(meta_parts), font=('Segoe UI', 9),
                 bg=T['field'], fg=T['dim'], anchor='w').pack(
            fill='x', padx=10, pady=(0, 6 if det.get('cur_location') else 8))
        if det.get('cur_location'):
            tk.Label(
                hdr,
                text='📍 %s %s' % (_('Ahora en:'), det['cur_location']),
                font=('Segoe UI', 9, 'bold'), bg=T['field'], fg='#e5c07b',
                anchor='w').pack(fill='x', padx=10, pady=(0, 8))

        # 6 tarjetas KPI del jugador
        is_day_row = (row.get('period_mode') == 'day')
        kpi_fr = ttk.Frame(win)
        kpi_fr.pack(fill='x', padx=10, pady=(0, 6))
        tiles = [
            (_('Score'), det['score'], ecol),
            (_('Horas'), det['horas'], '#61afef'),
            (_('Poder'), det['poder'], '#c678dd'),
            (_('Matanzas'), det['kills'], '#e06c75'),
            (_('Contrib. día') if is_day_row else _('Contrib.'), det['contrib'], '#61afef'),
            (_('VS día') if is_day_row else _('VS sem'), det['vs_sem'], '#e5c07b'),
        ]
        for i, (t_lbl, t_val, t_col) in enumerate(tiles):
            kpi_fr.columnconfigure(i, weight=1, uniform='pk')
            b = tk.Frame(kpi_fr, bg=T['panel'], highlightthickness=1,
                         highlightbackground=T['border'])
            b.grid(row=0, column=i, sticky='nsew', padx=2)
            tk.Label(b, text=t_lbl, font=('Segoe UI', 8), bg=T['panel'],
                     fg=T['dim'], padx=4, pady=2).pack(fill='x')
            tk.Label(b, text=t_val, font=('Segoe UI', 10, 'bold'), bg=T['panel'],
                     fg=t_col, padx=4, pady=3).pack(fill='x')

        # Dos tablas de historial lado a lado
        hist = ttk.Frame(win)
        hist.pack(fill='both', expand=True, padx=10, pady=(0, 6))
        hist.columnconfigure(0, weight=1, uniform='ht')
        hist.columnconfigure(1, weight=1, uniform='ht')
        hist.rowconfigure(0, weight=1)

        # Izquierda: historial de metricas
        m_box = ttk.LabelFrame(hist, text=_('Historial de métricas'))
        m_box.grid(row=0, column=0, sticky='nsew', padx=(0, 4))
        tv_m = ttk.Treeview(m_box, columns=('fecha', 'poder', 'kills', 'contrib'),
                            show='headings', height=8)
        for cid, lbl, cw in (('fecha', _('Fecha'), 78), ('poder', _('Poder'), 72),
                             ('kills', _('Matanzas'), 72), ('contrib', _('Contrib.'), 68)):
            tv_m.heading(cid, text=lbl)
            tv_m.column(cid, width=cw, anchor='center')
        sb_m = ttk.Scrollbar(m_box, command=tv_m.yview)
        tv_m.configure(yscrollcommand=sb_m.set)
        sb_m.pack(side='right', fill='y')
        tv_m.pack(side='left', fill='both', expand=True)
        for m in det['metrics']:
            tv_m.insert('', 'end', values=(
                m['fecha'],
                self._fmt_poder(m['poder']),
                self._fmt_num(m['matanzas']),
                self._fmt_num(m['contrib_sem']),
            ))

        # Derecha: historial VS
        v_box = ttk.LabelFrame(hist, text=_('Historial Duelo VS'))
        v_box.grid(row=0, column=1, sticky='nsew', padx=(4, 0))
        tv_v = ttk.Treeview(v_box, columns=('dia', 'tema', 'score', 'pos'),
                            show='headings', height=8)
        for cid, lbl, cw in (('dia', _('Fecha'), 78), ('tema', _('Tema'), 82),
                             ('score', _('Puntos'), 84), ('pos', _('Pos'), 44)):
            tv_v.heading(cid, text=lbl)
            tv_v.column(cid, width=cw, anchor='center')
        sb_v = ttk.Scrollbar(v_box, command=tv_v.yview)
        tv_v.configure(yscrollcommand=sb_v.set)
        sb_v.pack(side='right', fill='y')
        tv_v.pack(side='left', fill='both', expand=True)
        for v in det['vs']:
            tv_v.insert('', 'end', values=(
                v['dia'], v['tema'],
                format(v['score'], ','),
                ('#%d' % v['pos']) if v['pos'] > 0 else '—',
            ))

        # Barra inferior de copiar y cerrar
        foot = tk.Frame(win, bg=T['bg'])
        foot.pack(fill='x', padx=10, pady=(2, 10))
        lbl_fb = tk.Label(foot, text='', font=('Segoe UI', 9, 'bold'),
                          bg=T['bg'], fg=T['ok'])
        ttk.Button(
            foot, text=_('📋 Copiar nombre'),
            command=lambda: self._copy_to_clipboard(det['nombre'], lbl_fb)
        ).pack(side='left')
        ttk.Button(
            foot, text=_('📄 Copiar ficha'),
            command=lambda: self._copy_to_clipboard(det['summary'], lbl_fb)
        ).pack(side='left', padx=6)
        ttk.Button(
            foot, text=_('📊 Copiar historial'),
            command=lambda: self._copy_to_clipboard(det['full_text'], lbl_fb)
        ).pack(side='left')
        lbl_fb.pack(side='left', padx=10)
        ttk.Button(foot, text=_('Cerrar'), command=win.destroy).pack(side='right')
        return win

    def _export_report_csv(self):
        sem = self.var_week.get() if hasattr(self, 'var_week') else 'reporte'
        sel_day = getattr(self, '_inf_day', '') or ''
        fk = self._inf_filter_key()
        os.makedirs(RANK, exist_ok=True)
        if fk == 'ex':
            out = os.path.join(RANK, 'ex_miembros_%s.csv' % sem)
            rows = sorted(getattr(self, '_ex_rows', []),
                          key=lambda r: (r.get('poder', 0), r.get('nombre', '')),
                          reverse=True)
            actividad = ''
        elif sel_day:
            meta = self._day_meta.get(sel_day) or day_activity_info(
                sel_day, lang=lang())
            out = os.path.join(RANK, 'reporte_%s_%s.csv' % (sel_day, meta['slug']))
            rows = sorted(self._vs_rows,
                          key=lambda r: (r.get('score', 0), r.get('vs_dia', 0),
                                         r.get('poder', 0)),
                          reverse=True)
            actividad = meta['title']
        else:
            out = os.path.join(RANK, 'reporte_%s.csv' % sem)
            rows = sorted(self._vs_rows,
                          key=lambda r: (r.get('score', 0), r.get('poder', 0)),
                          reverse=True)
            actividad = ''
        try:
            with open(out, 'w', newline='', encoding='utf-8-sig') as f:
                w = csv.writer(f)
                w.writerow(['pos', 'periodo', 'actividad', 'nombre', 'alianza',
                            'rango', 'hq', 'estado',
                            'motivo_poder', 'score', 'score_hq', 'score_hq_raw',
                            'produccion', 'horas_sem', 'horas_dia', 'sesiones',
                            'poder_antes', 'poder_ahora', 'delta_poder',
                            'kills_antes', 'kills_ahora', 'delta_kills',
                            'contrib_sem', 'contrib_dia',
                            'vs_dia', 'vs_sem', 'vs_4sem', 'dias_off', 'tipo'])
                per_val = sel_day if (sel_day and fk != 'ex') else sem
                for i, r in enumerate(rows, 1):
                    w.writerow([
                        i, per_val, actividad, r['nombre'], self._row_alliance(r),
                        ('R%d' % r['rango']) if r['rango'] > 0 else '',
                        r['nivel'], r.get('estado_lbl', ''),
                        r.get('motivo_poder', ''),
                        r.get('score', 0), r.get('score_hq', 0),
                        r.get('score_raw', 0), r.get('prod', 0),
                        r.get('horas_sem', 0), r.get('horas_dia', 0),
                        r.get('sesiones', 0),
                        r.get('poder_antes', 0), r['poder'],
                        r.get('delta_poder', 0),
                        r.get('kills_antes', 0), r['matanzas'],
                        r.get('delta_kills', 0),
                        r['contrib_sem'], r['contrib_dia'],
                        r.get('vs_dia', 0), r['vs_sem'], r.get('vs_4w', 0),
                        r['dias_off'],
                        'Granja' if r['farm'] else 'Principal'])
            if hasattr(self, 'lbl_inf'):
                self.lbl_inf.config(
                    text=_('Exportado: %s') % os.path.basename(out))
            os.startfile(out)
        except Exception as e:
            if hasattr(self, 'lbl_inf'):
                self.lbl_inf.config(text='error: %s' % e)

    def _load_informe_images(self):
        self.img_inf.load([
            (_latest_informe(), _('INFORME SEMANAL — baremo + deltas')),
            (os.path.join(ROOT, 'captures', 'baremo_cargos.png'),
             _('BAREMO DE CARGOS — evaluación de oficiales')),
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
        try:
            self._load_activity_images()
        except Exception:
            pass
        try:
            self._load_informe_images()
        except Exception:
            pass
        self._load_activity()
        self._load_informe()

    # ================= TAB TECH (asesor privado — nunca al chat) =================
    TECH_COLS = [
        ('nombre', _('Rama'), 185),
        ('pro', _('Progreso'), 142),
        ('stage', _('Etapa'), 64),
        ('badges_lbl', _('Costo'), 104),
        ('status_lbl', _('Estado'), 98),
        ('note', _('Guía / Prioridad'), 300),
    ]

    def _tab_tech(self, nb):
        T = self.theme
        f = ttk.Frame(nb)
        nb.add(f, text=_('  🔬 Tech  '))
        top = ttk.Frame(f)
        top.pack(fill='x', padx=10, pady=(8, 4))
        self.lbl_tech_meta = ttk.Label(
            top, text=_('Asesor privado de tecnología (nunca se envía al chat)'),
            foreground=T['dim'])
        self.lbl_tech_meta.pack(side='left')
        ttk.Button(top, text=_('Actualizar'),
                   command=self._load_tech).pack(side='right')
        ttk.Button(
            top, text='LastZ.GG Calculators',
            command=lambda: self._open_url('https://lastz.gg/calculators')
        ).pack(side='right', padx=(0, 6))
        ttk.Button(
            top, text='StressWar Planner',
            command=lambda: self._open_url('https://lastz.stresswar.com/research')
        ).pack(side='right', padx=(0, 6))

        # Franja KPI clickable (5 tarjetas con barra de progreso global)
        kpi_fr = ttk.Frame(f)
        kpi_fr.pack(fill='x', padx=10, pady=(2, 6))
        self._tech_filter = 'all'
        self._tech_kpi_widgets = {}
        self._tech_avg_pct = 0.0
        kpi_defs = [
            ('all', _('Progreso global'), T['accent']),
            ('done', _('Completadas'), T['ok']),
            ('priority', _('Prioridad'), T['warn']),
            ('active_hold', _('En curso / Espera'), T['cyan']),
            ('locked', _('Bloqueadas'), T['dim']),
        ]
        for idx, (fk, title, col) in enumerate(kpi_defs):
            kpi_fr.columnconfigure(idx, weight=1, uniform='tkpi')
            box = tk.Frame(kpi_fr, bg=T['panel'], highlightthickness=1,
                           highlightbackground=T['border'], cursor='hand2')
            box.grid(row=0, column=idx, sticky='nsew', padx=3)
            lv = tk.Label(box, text='—', font=('Segoe UI', 13, 'bold'),
                          bg=T['panel'], fg=col, padx=6, pady=0, cursor='hand2')
            lv.pack(fill='x', pady=(4, 0))
            lt = tk.Label(box, text=title, font=('Segoe UI', 8),
                          bg=T['panel'], fg=T['fg'], padx=6, pady=0, cursor='hand2')
            lt.pack(fill='x', pady=(0, 4))
            bar_cv = None
            if fk == 'all':
                bar_cv = tk.Canvas(box, height=5, bg=T['field'], highlightthickness=0)
                bar_cv.pack(fill='x', padx=8, pady=(0, 5))
                bar_cv.bind('<Configure>', lambda _e: self._draw_tech_bar())
                self._tech_bar_cv = bar_cv
            for w_c in (box, lv, lt) + ((bar_cv,) if bar_cv else ()):
                w_c.bind('<Button-1>', lambda _e, k=fk: self._toggle_tech_filter(k))
            self._tech_kpi_widgets[fk] = (box, lv, lt, col)

        rec_box = ttk.LabelFrame(
            f, text=_('Recomendación de hoy (según tus ramas reales y el manual)'))
        rec_box.pack(fill='x', padx=10, pady=(0, 6))
        rec_card = tk.Frame(rec_box, bg=T['panel'], highlightthickness=0)
        rec_card.pack(fill='x', padx=4, pady=4)
        self._tech_rec_bar = tk.Frame(rec_card, bg=T['warn'], width=4)
        self._tech_rec_bar.pack(side='left', fill='y')
        rec_body = tk.Frame(rec_card, bg=T['panel'])
        rec_body.pack(side='left', fill='both', expand=True)
        self.lbl_tech_head = tk.Label(
            rec_body, text='—', anchor='w', justify='left',
            font=('Segoe UI', 10, 'bold'), bg=T['panel'], fg=T['warn'],
            padx=10, pady=2)
        self.lbl_tech_head.pack(fill='x', pady=(4, 0))
        self.lbl_tech_rec = tk.Label(
            rec_body, text='', anchor='nw', justify='left',
            font=('Segoe UI', 9), bg=T['panel'], fg=T['fg'],
            padx=10, pady=2, wraplength=880)
        self.lbl_tech_rec.pack(fill='x', pady=(0, 4))

        self._tech_rows = []
        self._tech_sort = ('order', False)
        wrap = ttk.Frame(f)
        wrap.pack(fill='both', expand=True, padx=10, pady=(0, 6))
        tv = ttk.Treeview(wrap, columns=[c[0] for c in self.TECH_COLS],
                          show='headings', height=13)
        tv.tag_configure('done', foreground=T['ok'])
        tv.tag_configure('priority', foreground=T['warn'])
        tv.tag_configure('active', foreground=T['cyan'])
        tv.tag_configure('hold', foreground='#e59a66')
        tv.tag_configure('open', foreground=T['fg'])
        tv.tag_configure('locked', foreground=T['dim'])
        for cid, label, w in self.TECH_COLS:
            tv.heading(cid, text=label,
                       command=lambda c=cid: self._sort_tech(c))
            tv.column(cid, width=w,
                      anchor='w' if cid in ('nombre', 'pro', 'note') else 'center',
                      stretch=(cid == 'note'))
        sb_t = ttk.Scrollbar(wrap, orient='vertical', command=tv.yview)
        tv.configure(yscrollcommand=sb_t.set)
        sb_t.pack(side='right', fill='y')
        tv.pack(side='left', fill='both', expand=True)
        self.tv_tech = tv
        self._load_tech()

    def _draw_tech_bar(self):
        cv = getattr(self, '_tech_bar_cv', None)
        if not cv:
            return
        cv.delete('all')
        w = max(cv.winfo_width(), 1)
        pct = max(0.0, min(1.0, float(getattr(self, '_tech_avg_pct', 0.0)) / 100.0))
        if pct > 0:
            cv.create_rectangle(0, 0, max(4, int(w * pct)), 5,
                                fill=self.theme['accent'], outline='')

    def _toggle_tech_filter(self, fk):
        if fk == 'all' or self._tech_filter == fk:
            self._tech_filter = 'all'
        else:
            self._tech_filter = fk
        self._render_tech()

    def _open_url(self, url):
        try:
            import webbrowser
            webbrowser.open(url)
        except Exception:
            pass

    def _sort_tech(self, col):
        if self._tech_sort[0] == col:
            self._tech_sort = (col, not self._tech_sort[1])
        else:
            self._tech_sort = (col, col == 'pro')
        self._render_tech()

    def _load_tech(self):
        import json as _j
        T = self.theme
        tabs, hq, ts = {}, 0, 0
        try:
            st = _j.load(open(os.path.join(RANK, '.watch_state.json'),
                              encoding='utf-8'))
            tabs = st.get('tech_tabs') or {}
            hq = int(st.get('tech_hq') or 0)
            ts = float(st.get('tech_ts') or 0)
        except Exception:
            pass
        ui_lang = 'en' if lang() == 'en' else 'es'
        adv = science_advice(tabs, hq_level=hq, lang=ui_lang)
        acc_col = T['ok'] if adv['is_badge_day'] else T['warn']
        self.lbl_tech_head.config(text=adv['headline'], fg=acc_col)
        if hasattr(self, '_tech_rec_bar'):
            self._tech_rec_bar.config(bg=acc_col)
        self.lbl_tech_rec.config(
            text='\n'.join('• ' + r for r in adv['recommendations']))
        if ts > 0:
            tstr = dt.datetime.fromtimestamp(ts).strftime('%H:%M')
            hq_s = ('HQ %d · ' % hq) if hq > 0 else ''
            self.lbl_tech_meta.config(
                text=_('%s%d ramas leídas (%s) · solo privado, nunca al chat')
                % (hq_s, len(tabs), tstr))
        else:
            self.lbl_tech_meta.config(
                text=_('Asesor privado de tecnología (esperando captura del watch)'))
        self._tech_rows = adv['rows']
        self._render_tech()

    def _render_tech(self):
        if not hasattr(self, 'tv_tech'):
            return
        T = self.theme
        all_rows = list(self._tech_rows)
        total = len(all_rows)
        avg_pct = (sum(float(r.get('pro') or 0) for r in all_rows) / total) if total else 0.0
        self._tech_avg_pct = avg_pct
        n_done = sum(1 for r in all_rows if r.get('status_key') == 'done')
        n_prio = sum(1 for r in all_rows if r.get('status_key') == 'priority')
        n_act = sum(1 for r in all_rows if r.get('status_key') in ('active', 'hold', 'open'))
        n_lock = sum(1 for r in all_rows if r.get('status_key') == 'locked')

        # Actualizar tarjetas KPI y borde activo
        if hasattr(self, '_tech_kpi_widgets'):
            vals_map = {
                'all': '%.1f%%' % avg_pct,
                'done': '%d / %d' % (n_done, total) if total else '0',
                'priority': str(n_prio),
                'active_hold': str(n_act),
                'locked': str(n_lock),
            }
            for fk, (box, lv, lt, _col) in self._tech_kpi_widgets.items():
                lv.config(text=vals_map.get(fk, '0'))
                active = (self._tech_filter == fk)
                bg_c = T.get('btn_bg', T['panel']) if active else T['panel']
                box.config(
                    bg=bg_c,
                    highlightbackground=T['accent'] if active else T['border'],
                    highlightthickness=2 if active else 1,
                )
                lv.config(bg=bg_c)
                lt.config(bg=bg_c, fg=T.get('btn_fg', T['fg']) if active else T['fg'])
            self._draw_tech_bar()

        # Aplicar filtro activo de KPI
        flt = getattr(self, '_tech_filter', 'all')
        if flt == 'done':
            rows = [r for r in all_rows if r.get('status_key') == 'done']
        elif flt == 'priority':
            rows = [r for r in all_rows if r.get('status_key') == 'priority']
        elif flt == 'active_hold':
            rows = [r for r in all_rows if r.get('status_key') in ('active', 'hold', 'open')]
        elif flt == 'locked':
            rows = [r for r in all_rows if r.get('status_key') == 'locked']
        else:
            rows = all_rows

        col, desc = self._tech_sort
        if col in ('nombre', 'stage', 'badges_lbl', 'status_lbl', 'note'):
            rows.sort(key=lambda r: str(r.get(col, '')).lower(), reverse=desc)
        else:
            rows.sort(key=lambda r: (r.get(col, 0), r.get('order', 99)),
                      reverse=desc)
        for cid, label, _w in self.TECH_COLS:
            arrow = (' ▼' if desc else ' ▲') if cid == col else ''
            self.tv_tech.heading(cid, text=label + arrow)

        self.tv_tech.delete(*self.tv_tech.get_children())
        for r in rows:
            pct = max(0.0, min(100.0, float(r.get('pro') or 0.0)))
            filled = int(round(pct * 6.0 / 100.0))
            pbar = '%s%s  %5.1f%%' % ('█' * filled, '░' * (6 - filled), pct)
            vals = (
                r['nombre'],
                pbar,
                r['stage'],
                r['badges_lbl'],
                r['status_lbl'],
                r['note'],
            )
            self.tv_tech.insert('', 'end', values=vals, tags=(r['status_key'],))

    # ================= TAB INTEL (AISLADA) =================
    def _tab_intel(self, nb):
        def _my_srv():
            me = getattr(self, '_me', '') or ''
            parts = [p.strip() for p in me.split('|')]
            if len(parts) >= 2 and parts[1].isdigit():
                return int(parts[1])
            return 0
        self.intel_tab = IntelTab(nb, BASE_DIR, RANK, get_my_server=_my_srv, theme=self.theme)
        nb.add(self.intel_tab, text=_('  🛰 Intel  '))

    # ================= TAB LOGS =================
    def _tab_logs(self, nb):
        f = ttk.Frame(nb)
        nb.add(f, text=_('  📜 Logs  '))
        T = self.theme
        self.txt = tk.Text(f, wrap='none', font=('Consolas', 9),
                           bg=T['field'], fg=T['fg'], state='disabled')
        self.txt.tag_config('alert', foreground=T['danger'])
        self.txt.tag_config('ok', foreground=T['ok'])
        self.txt.tag_config('chat', foreground=T['cyan'])
        self.txt.tag_config('dim', foreground=T['dim'])
        sb = ttk.Scrollbar(f, command=self.txt.yview)
        self.txt.configure(yscrollcommand=sb.set)
        sb.pack(side='right', fill='y')
        self.txt.pack(fill='both', expand=True, padx=6, pady=6)

    # ================= TAB ACERCA DE =================
    def _tab_about(self, nb):
        f = ttk.Frame(nb)
        nb.add(f, text=_('  ℹ️ Acerca de  '))
        T = self.theme
        wrap = tk.Frame(f, bg=T['panel'])
        wrap.pack(fill='both', expand=True, padx=10, pady=8)
        txt = tk.Text(wrap, wrap='word', font=('Segoe UI', 10),
                      bg=T['panel'], fg=T['fg'], relief='flat',
                      padx=10, pady=8, state='disabled')
        txt.tag_config('h', foreground='#61afef',
                       font=('Segoe UI', 12, 'bold'))
        txt.tag_config('b', foreground='#c678dd')
        txt.tag_config('dim', foreground='#7f848e')
        txt.tag_config('kofi', foreground='#d19a66')
        sb = ttk.Scrollbar(wrap, command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        sb.pack(side='right', fill='y')
        txt.pack(fill='both', expand=True)

        ver = '?'
        try:
            ver = open(os.path.join(BASE_DIR, 'VERSION'),
                       encoding='utf-8').read().strip() or '?'
        except Exception:
            try:
                import json as _j
                ver = _j.load(open(os.path.join(BASE_DIR, 'config.json'),
                                   encoding='utf-8')).get('version', '1.0')
            except Exception:
                pass

        about = (ABOUT_EN if lang() == 'en' else
                 '⚔ lastz-companion  v%s\n\n'
                 'Bot de rutina para Last Z: Survival Shooter. Automati-\n'
                 'za las tareas diarias dentro del juego por inyeccion\n'
                 'Lua (Frida) — sin macros, sin clicks, sin OCR.\n\n'
                 'QUÉ HACE (solo, mientras el juego esté abierto)\n'
                 '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n'
                 '🤝 Ayuda a todos los aliados (puntos de alianza)\n'
                 '🔧 Repara colas terminadas + cura heridos (hospital)\n'
                 '📬 Reclama correo, regalos, radar, tareas, recursos\n'
                 '💬 Responde chats de alianza / R4-R5 con IA local\n'
                 '🔔 Notificación de Windows + sonido si te atacan\n'
                 '📊 Ranking VS semanal + presencia de miembros\n'
                 '💾 Base de datos local (SQLite) con todo el historial\n\n'
                 'Pestañas\n'
                 '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n'
                 '📊 Estado      salud del bot + tu alianza/jugador\n'
                 '👥 Actividad   quién está online y minutos jugados\n'
                 '📈 Informes    seguimiento semanal, deltas y VS\n'
                 '🔬 Tech        asesor privado de tus 21 ramas tech\n'
                 '🛰 Intel       scouting de servidores/alianzas (API Last Z Radar)\n'
                 '               + pre-screening de solicitudes (solo lectura)\n'
                 '📜 Logs        todo lo que hace el bot, en vivo\n\n'
                 'CONFIGURACIÓN\n'
                 '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n'
                 'Botón "Configuración" → chatbot, LLM, idioma,\n'
                 'alertas, respaldos y API key privada de Intel.\n\n'
                 'DATOS\n'
                 '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n'
                 'ranking/lastz.db        historial local (SQLite)\n'
                 'ranking/intel_cache.db  caché separada de Intel\n'
                 'El watch se reinicia solo si el juego se cierra.\n\n'
                 'Código: github.com/tremolgraterol/lastz-companion\n'
                 'Proyecto de fans — sin afiliación al juego.\n\n'
                 '☕ Si te sirve, puedes apoyar el proyecto:\n'
                 '   Ko-fi:       ko-fi.com/tr3w0l\n'
                 '   PayPal:      paypal.me/jagmediaserv\n'
                 '   Binance Pay: ID 229027053 (app.binance.com/uni-qr/FNRs2Xz9)\n') % ver
        txt.config(state='normal')
        txt.insert('1.0', about)
        txt.config(state='disabled')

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
        game = game_state()
        watch = watch_alive()
        age = watch_last_age()

        self._set_card(self.card_game,
                       _('CORRIENDO') if game else _('CERRADO'),
                       '#98c379' if game else '#7f848e')
        self._set_card(self.card_watch,
                       _('ACTIVO') if watch else _('INACTIVO'),
                       '#98c379' if watch else '#e06c75')
        self.chips['game'].config(
            text=_('juego: ') + ('ON' if game else 'off'))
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
                new_ally = ma.group(1).strip()
                if new_ally != getattr(self, '_ally', None):
                    self._ally = new_ally
                    self._ally_dirty = True
            if '[watch] ex-miembro:' in l:
                self._ex_dirty = True
            mm = re.search(r'\[watch\] me: (.+)', l)
            if mm:
                self._me = mm.group(1).strip()
            if any(k in l for k in self.INTEREST):
                self._lines.append(l)

        if getattr(self, '_ex_dirty', False):
            self._ex_dirty = False
            try:
                self._ex_rows = former_members_report(RANK)
                self._render_vs()
            except Exception:
                pass
        elif getattr(self, '_ally_dirty', False):
            self._ally_dirty = False
            try:
                self._render_vs()
            except Exception:
                pass

        self.chips['vs'].config(
            text=_('VS hoy: ') + (format(self._vs, ',') if self._vs is not None else '—'))
        self.chips['online'].config(
            text='online: ' + (str(self._online) if self._online is not None else '—'))
        # alianza: 'NOMBRE | ABR | cur/max | lider' -> tarjeta compacta
        if self._ally:
            parts = [p.strip() for p in self._ally.split('|')]
            nombre = parts[0] if parts else '?'
            abbr = parts[1] if len(parts) > 1 else ''
            miembros = parts[2] if len(parts) > 2 else ''
            self._set_card(self.card_ally,
                           _('%s [%s]\n%s miembros') % (nombre, abbr, miembros),
                           '#61afef')
        # jugador: 'nombre | server | poder' (+ rango/HQ desde KPI si existe)
        if self._me:
            parts = [p.strip() for p in self._me.split('|')]
            nombre = parts[0] if parts else '?'
            server = parts[1] if len(parts) > 1 else ''
            try:
                poder = int(float(parts[2])) if len(parts) > 2 else 0
                ptxt = '%.1fM' % (poder / 1e6) if poder >= 1e6 else str(poder)
            except Exception:
                ptxt = ''
            kd = getattr(self, '_last_kpi_data', None) or {}
            extra = []
            if kd.get('rango', 0) > 0:
                extra.append('R%d' % kd['rango'])
            if kd.get('nivel', 0) > 0:
                extra.append('HQ%d' % kd['nivel'])
            if server:
                extra.append('srv %s' % server)
            if ptxt:
                extra.append(ptxt)
            self._set_card(self.card_me,
                           '%s\n%s' % (nombre, ' · '.join(extra)),
                           '#c678dd')
        self._set_card(self.card_online,
                       str(self._online) if self._online is not None else '—',
                       '#61afef')
        if self._vs is not None:
            self._set_card(self.card_vs, format(self._vs, ','), '#e5c07b')
            kd = getattr(self, '_last_kpi_data', None) or {}
            snap_vs = int(kd.get('vs_today') or 0)
            if snap_vs > 0 and self._vs < int(snap_vs * 0.8):
                self.kpi_vs_day['badge'].config(text='—')
                self.kpi_vs_day['sub'].config(
                    text=_('nuevo día · esperando snapshot VS'))
                self.kpi_vs_day['pct'] = 0.0
                self._draw_kpi_bar(self.kpi_vs_day)
        self._set_card(self.card_last,
                       _('hace %ds') % age if age >= 0 else _('sin log'),
                       '#7f848e' if age < 90 else '#e06c75')

        if len(self._lines) > MAX_LINES:
            self._lines = self._lines[-MAX_LINES:]
        if new:
            self._update_recent_events()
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
        # auto-refresh de tablas cada ~60s (30 polls x 2s)
        self._tick = getattr(self, '_tick', 0) + 1
        if self._tick % 30 == 0:
            try:
                self._load_activity()
                self._load_informe(from_poll=True)
            except Exception:
                pass
        self.after(2000, self._poll)


if __name__ == '__main__':
    App().mainloop()
