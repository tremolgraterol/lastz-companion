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


def watch_alive():
    try:
        return time.time() - os.path.getmtime(LOG) < 90
    except Exception:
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
    live_presence,
    live_report,
    live_vs,
    live_vs_4w,
    player_kpis,
    report_kpi_counts,
    science_advice,
)


class ScrollImgs(tk.Frame):
    """Lienzo con scroll vertical que muestra varias imagenes apiladas."""

    def __init__(self, parent):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, width=IMG_W + 64, highlightthickness=0,
                                bg='#2c313a')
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
        self.geometry('940x740')
        self.minsize(780, 560)
        # Ventana normal por defecto (no tapa navegadores ni otras apps);
        # traer al frente solo al abrir y permitir fijar opcionalmente con 📌.
        self.lift()
        self.after(50, self.focus_force)
        self.configure(bg='#282c34')
        self._style_dark()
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
        ttk.Label(head, text='⚔ lastz-companion',
                  font=('Segoe UI', 14, 'bold')).pack(side='left')
        try:
            _ver = open(os.path.join(BASE_DIR, 'VERSION'),
                        encoding='utf-8').read().strip() or '1.0'
        except Exception:
            _ver = '1.0'
        ttk.Label(head, text='v' + _ver, foreground='#7f848e',
                  font=('Segoe UI', 9)).pack(side='left', padx=(8, 10))
        # selector rapido de idioma visible en cabecera (1 clic -> guarda y reinicia)
        self._lang_map = {'EN': 'en', 'ES': 'es', 'Auto': 'auto'}
        self._lang_rev = {'en': 'EN', 'es': 'ES', 'auto': 'Auto'}
        self._cur_ui_lang = self._read_ui_lang_cfg()
        self.var_hdr_lang = tk.StringVar(
            value=self._lang_rev.get(self._cur_ui_lang, 'Auto'))
        ttk.Label(head, text='🌐', font=('Segoe UI', 10)).pack(side='left')
        self.cmb_hdr_lang = ttk.Combobox(
            head, textvariable=self.var_hdr_lang, width=5, state='readonly',
            values=['EN', 'ES', 'Auto'])
        self.cmb_hdr_lang.pack(side='left', padx=(2, 6))
        self.cmb_hdr_lang.bind('<<ComboboxSelected>>', self._on_quick_lang)
        self.var_pin = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            head, text='📌', variable=self.var_pin,
            command=lambda: self.attributes('-topmost', self.var_pin.get()),
        ).pack(side='left', padx=(0, 4))
        self.chips = {}
        for key, label in (('game', _('🎮 juego')), ('watch', '🤖 watch'),
                           ('online', _('👥 online')), ('vs', _('⚔ VS hoy'))):
            self.chips[key] = ttk.Label(head, text='%s: —' % label)
            self.chips[key].pack(side='right', padx=6)

        # ---------- pestanas ----------
        nb = ttk.Notebook(self)
        nb.pack(fill='both', expand=True, padx=8, pady=4)

        self._tab_estado(nb)
        self._tab_actividad(nb)
        self._tab_informes(nb)
        self._tab_tech(nb)
        self._tab_logs(nb)
        self._tab_about(nb)

        # ---------- barra inferior: reinicios ----------
        bar = ttk.Frame(self)
        bar.pack(fill='x', padx=8, pady=(0, 8))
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
            fill='x', padx=8, pady=(0, 4))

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
            st = _j.load(open(os.path.join(RANK, '.watch_state.json'),
                              encoding='utf-8'))
            if st.get('ally'):
                self._ally = str(st['ally']).replace('|', ' | ')
            if st.get('me'):
                self._me = str(st['me']).replace('|', ' | ')
            if isinstance(st.get('vsme'), (int, float)):
                self._vs = int(st['vsme'])
        except Exception:
            pass
        self._poll()

    def _style_dark(self):
        """Tema oscuro moderno (One Dark) para todos los widgets ttk."""
        s = ttk.Style(self)
        try:
            s.theme_use('clam')
        except Exception:
            return
        BG, PANEL, FIELD = '#282c34', '#2c313a', '#21252b'
        FG, DIM, BORDER = '#abb2bf', '#7f848e', '#3e4451'
        ACCENT, ON_ACCENT = '#61afef', '#282c34'
        s.configure('.', background=BG, foreground=FG,
                    fieldbackground=FIELD, bordercolor=BORDER)
        s.configure('TFrame', background=BG)
        s.configure('TLabel', background=BG, foreground=FG)
        s.configure('TButton', background=FIELD, foreground=FG,
                    padding=(14, 6), borderwidth=1,
                    lightcolor=FIELD, darkcolor=FIELD)
        s.map('TButton',
              background=[('active', BORDER), ('pressed', ACCENT)],
              lightcolor=[('active', BORDER), ('pressed', ACCENT)],
              darkcolor=[('active', BORDER), ('pressed', ACCENT)],
              foreground=[('pressed', ON_ACCENT)])
        s.configure('TNotebook', background=BG, borderwidth=0,
                    bordercolor=BORDER, tabmargins=(6, 6, 6, 0))
        # clam dibuja borde 3D con lightcolor/darkcolor y da padding
        # distinto a la tab seleccionada -> planas y padding uniforme
        s.configure('TNotebook.Tab', background=PANEL, foreground=DIM,
                    padding=(20, 9), font=('Segoe UI', 10),
                    lightcolor=PANEL, darkcolor=PANEL,
                    bordercolor=BORDER)
        s.map('TNotebook.Tab',
              background=[('selected', ACCENT), ('active', FIELD)],
              lightcolor=[('selected', ACCENT), ('active', FIELD)],
              darkcolor=[('selected', ACCENT), ('active', FIELD)],
              bordercolor=[('selected', ACCENT)],
              foreground=[('selected', ON_ACCENT), ('active', FG)],
              padding=[('selected', (20, 9)), ('!selected', (20, 9))])
        s.configure('Treeview', background=FIELD, fieldbackground=FIELD,
                    foreground=FG, rowheight=24, borderwidth=0)
        s.map('Treeview',
              background=[('selected', ACCENT)],
              foreground=[('selected', ON_ACCENT)])
        s.configure('Heading', background=PANEL, foreground=FG,
                    font=('Segoe UI', 9, 'bold'), relief='flat',
                    padding=(4, 5))
        s.map('Heading', background=[('active', FIELD)])
        s.configure('TLabelframe', background=BG, foreground=DIM,
                    bordercolor=BORDER)
        s.configure('TLabelframe.Label', background=BG, foreground=DIM,
                    font=('Segoe UI', 9, 'bold'))
        s.configure('TScrollbar', background=PANEL, troughcolor=BG,
                    bordercolor=BG, arrowcolor=FG)
        s.configure('TCombobox', fieldbackground=FIELD,
                    background=PANEL, foreground=FG, arrowcolor=FG,
                    bordercolor=BORDER, lightcolor=PANEL, darkcolor=PANEL)
        s.map('TCombobox',
              fieldbackground=[('readonly', FIELD), ('disabled', PANEL)],
              foreground=[('readonly', FG)],
              background=[('readonly', PANEL), ('active', BORDER)],
              selectbackground=[('readonly', FIELD)],
              selectforeground=[('readonly', FG)])
        s.configure('TEntry', fieldbackground=FIELD, foreground=FG,
                    insertcolor=FG, bordercolor=BORDER)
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
        cards = ttk.Frame(f)
        cards.pack(fill='x', padx=10, pady=(8, 4))
        self.card_game = self._card(cards, 0, 0, _('🎮 JUEGO'), fsize=13)
        self.card_watch = self._card(cards, 0, 1, _('🤖 WATCH'), fsize=13)
        self.card_online = self._card(cards, 0, 2, _('👥 ONLINE'), fsize=13)
        self.card_last = self._card(cards, 0, 3, _('📋 ACTIVIDAD'), fsize=13)
        self.card_ally = self._card(cards, 1, 0, _('🛡️ ALIANZA'), span=2, fsize=13)
        self.card_me = self._card(cards, 1, 2, _('👤 JUGADOR'), span=2, fsize=13)

        kpi_box = ttk.LabelFrame(
            f, text=_('🏆 MIS KPIs EN LA ALIANZA (posición interna)'))
        kpi_box.pack(fill='both', expand=True, padx=10, pady=(4, 4))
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
        self.card_vs = self.kpi_vs_day[0]
        self._last_kpi_data = None

        ttk.Label(
            f,
            text=_('Watch activo cada ~45s: ayudas · hospital · correo · '
                   'regalos · radar · chat · alertas · VS  |  Detalle en vivo → Logs'),
            foreground='#7f848e',
            font=('Segoe UI', 8),
        ).pack(fill='x', padx=12, pady=(0, 8))

    def _card(self, parent, r, c, title, span=1, fsize=16):
        fr = ttk.LabelFrame(parent, text=title)
        fr.grid(row=r, column=c, columnspan=span, sticky='nsew',
                padx=4, pady=3)
        parent.rowconfigure(r, weight=1)
        for i in range(span):
            parent.columnconfigure(c + i, weight=1)
        val = tk.Label(fr, text='—', font=('Segoe UI', fsize, 'bold'),
                       bg='#2c313a', fg='#98c379', padx=8, pady=5)
        val.pack(fill='both', expand=True)
        return val

    def _kpi_card(self, parent, r, c, title, color):
        fr = ttk.LabelFrame(parent, text=title)
        fr.grid(row=r, column=c, sticky='nsew', padx=5, pady=5)
        parent.rowconfigure(r, weight=1)
        parent.columnconfigure(c, weight=1)
        inner = tk.Frame(fr, bg='#2c313a')
        inner.pack(fill='both', expand=True)
        val = tk.Label(inner, text='—', font=('Segoe UI', 16, 'bold'),
                       bg='#2c313a', fg=color, padx=8, pady=4)
        val.pack(expand=True, pady=(6, 0))
        sub = tk.Label(inner, text=_('esperando snapshot…'),
                       font=('Segoe UI', 9), bg='#2c313a', fg='#abb2bf',
                       padx=8, pady=3)
        sub.pack(pady=(0, 6))
        return val, sub

    def _short_k_val(self, v):
        v = int(v or 0)
        av = abs(v)
        if av >= 1_000_000:
            return '%.1fM' % (v / 1e6)
        if av >= 1_000:
            return '%.1fK' % (v / 1e3)
        return str(v)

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

        # 1) VS hoy (en la alianza)
        vs_cur = getattr(self, '_vs', None)
        vs_live = vs_cur if (vs_cur is not None and vs_cur > k.get('vs_today', 0)) else k.get('vs_today', 0)
        self.kpi_vs_day[0].config(
            text=format(int(vs_live), ',') if vs_live else '—')
        parts_d = []
        if k.get('vs_today_rank', 0) > 0:
            parts_d.append('#%d / %d' % (k['vs_today_rank'], k['vs_today_n']))
        if k.get('vs_today_team', 0) > 0 and k.get('vs_today_rival', 0) > 0:
            parts_d.append(_('Nos %s vs %s') % (
                self._short_k_val(k['vs_today_team']),
                self._short_k_val(k['vs_today_rival'])))
        self.kpi_vs_day[1].config(
            text=' · '.join(parts_d) if parts_d else _('esperando snapshot…'))

        if not k.get('found'):
            return

        # 2) VS semana (acumulado en la alianza)
        self.kpi_vs_wk[0].config(text=self._fmt_num(k.get('vs_sem', 0)))
        self.kpi_vs_wk[1].config(
            text=('#%d / %d' % (k['vs_sem_rank'], k['vs_sem_n']))
            if k.get('vs_sem_rank', 0) > 0 else '—')

        # 3) Score general (en la alianza)
        est_colors = {
            'elite': '#e5c07b', 'eficiente': '#61afef', 'activo': '#98c379',
            'medio': '#d19a66', 'sin_aporte': '#e06c75', 'inactivo': '#be5046',
            'nuevo': '#c678dd', 'farm': '#7f848e',
        }
        sc_col = est_colors.get(k.get('estado_key', ''), '#98c379')
        self.kpi_score[0].config(
            text='%.1f · %s' % (k.get('score', 0.0), k.get('estado_lbl', '')),
            fg=sc_col)
        sc_sub = []
        if k.get('score_rank', 0) > 0:
            sc_sub.append('#%d / %d' % (k['score_rank'], k['score_n']))
        if k.get('horas_sem', 0.0) > 0:
            sc_sub.append('%.1fh' % k['horas_sem'])
        self.kpi_score[1].config(text=' · '.join(sc_sub) or '—')

        # 4) Poder (en la alianza)
        self.kpi_power[0].config(text=self._fmt_poder(k.get('poder', 0)))
        pw_sub = []
        if k.get('poder_rank', 0) > 0:
            pw_sub.append('#%d / %d' % (k['poder_rank'], k['poder_n']))
        dp = int(k.get('delta_poder') or 0)
        if dp != 0:
            pw_sub.append(('%+.1fM' % (dp / 1e6)) if abs(dp) >= 1_000_000
                          else ('%+.0fK' % (dp / 1e3)) if abs(dp) >= 1_000
                          else ('%+d' % dp))
        self.kpi_power[1].config(text=' · '.join(pw_sub) or '—')

        # 5) Matanzas (en la alianza)
        self.kpi_kills[0].config(text=self._fmt_num(k.get('matanzas', 0)))
        kl_sub = []
        if k.get('kills_rank', 0) > 0:
            kl_sub.append('#%d / %d' % (k['kills_rank'], k['kills_n']))
        dk = int(k.get('delta_kills') or 0)
        if dk > 0:
            kl_sub.append(('+%.1fK' % (dk / 1e3)) if dk >= 1_000 else ('+%d' % dk))
        self.kpi_kills[1].config(text=' · '.join(kl_sub) or '—')

        # 6) Contribucion semanal (en la alianza)
        self.kpi_contrib[0].config(text=self._fmt_num(k.get('contrib_sem', 0)))
        ct_sub = []
        if k.get('contrib_rank', 0) > 0:
            ct_sub.append('#%d / %d' % (k['contrib_rank'], k['contrib_n']))
        cd = int(k.get('contrib_dia') or 0)
        if cd > 0:
            ct_sub.append(_('hoy +%s') % format(cd, ','))
        self.kpi_contrib[1].config(text=' · '.join(ct_sub) or '—')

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
                ('nombre', _('Jugador'), 130),
                ('rango', _('Rango'), 44),
                ('nivel', 'HQ', 34),
                ('estado_lbl', _('Estado'), 82),
                ('score', _('Score'), 48),
                ('min_sem', _('Horas'), 48),
                ('poder', _('Poder'), 112),
                ('matanzas', _('Matanzas'), 102),
                ('contrib_sem', _('Contrib.'), 72),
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
    ]

    def _tab_informes(self, nb):
        f = ttk.Frame(nb)
        nb.add(f, text=_('  📈 Informes  '))
        top = ttk.Frame(f)
        top.pack(fill='x', padx=10, pady=(8, 4))
        ttk.Label(top, text=_('Seguimiento general (Actividad · Deltas · Contribución · VS)'),
                  foreground='#7f848e').pack(side='left')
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
                                     width=10, state='readonly', values=wks)
        self.cmb_week.pack(side='left', padx=(4, 8))
        self.cmb_week.bind('<<ComboboxSelected>>',
                           lambda e: self._load_informe())
        ttk.Label(bar, text=_('Filtro:')).pack(side='left')
        flt_labels = [lbl for _, lbl in self.INF_FILTERS]
        self.var_inf_flt = tk.StringVar(value=flt_labels[0])
        self.cmb_inf_flt = ttk.Combobox(bar, textvariable=self.var_inf_flt,
                                        width=16, state='readonly',
                                        values=flt_labels)
        self.cmb_inf_flt.pack(side='left', padx=(4, 8))
        self.cmb_inf_flt.bind('<<ComboboxSelected>>',
                              lambda e: self._on_inf_filter())
        ttk.Label(bar, text=_('Buscar:')).pack(side='left')
        self.ent_inf = ttk.Entry(bar, width=15)
        self.ent_inf.pack(side='left', padx=(4, 8))
        self.ent_inf.bind('<KeyRelease>', lambda e: self._render_vs())
        self.var_inf_farm = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text=_('Ocultar farms'),
                        variable=self.var_inf_farm,
                        command=self._render_vs).pack(side='left')
        self.lbl_inf = ttk.Label(bar, text='', foreground='#7f848e')
        self.lbl_inf.pack(side='right')

        # Barra KPI clickable con conteos por estado
        kpi_bar = ttk.Frame(f)
        kpi_bar.pack(fill='x', padx=8, pady=(2, 5))
        self._inf_kpi_widgets = {}
        for idx, (fk, _ck, title, col) in enumerate(self.INF_KPI_DEFS):
            kpi_bar.columnconfigure(idx, weight=1)
            box = tk.Frame(kpi_bar, bg='#2c313a', highlightthickness=1,
                           highlightbackground='#3b4048', cursor='hand2')
            box.grid(row=0, column=idx, sticky='nsew', padx=2)
            lv = tk.Label(box, text='0', font=('Segoe UI', 11, 'bold'),
                          bg='#2c313a', fg=col, padx=4, pady=1, cursor='hand2')
            lv.pack(fill='x')
            lt = tk.Label(box, text=title, font=('Segoe UI', 8),
                          bg='#2c313a', fg='#abb2bf', padx=4, pady=1, cursor='hand2')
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
        for cid, _lbl, _w in self.INF_COLS:
            if cid != 'pos':
                self.tv_inf.heading(cid, command=lambda c=cid: self._sort_vs(c))
        sb_inf = ttk.Scrollbar(wrap, command=self.tv_inf.yview)
        self.tv_inf.configure(yscrollcommand=sb_inf.set)
        sb_inf.pack(side='right', fill='y')
        self.tv_inf.pack(side='left', fill='both', expand=True)

        self._vs_rows = []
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
            self._vs_sort = (col, col not in ('nombre', 'estado_lbl'))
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
            kcnt = report_kpi_counts(self._vs_rows)
            for k_fk, ck, _ttl, _col in self.INF_KPI_DEFS:
                box, lv, lt, _c = self._inf_kpi_widgets[k_fk]
                lv.config(text=str(kcnt.get(ck, 0)))
                active = (fk == k_fk)
                box.config(
                    highlightbackground='#61afef' if active else '#3b4048',
                    highlightthickness=2 if active else 1,
                )

        rows = [r for r in self._vs_rows
                if (not q or q in r['nombre'].lower())
                and not (hide_farm and r['farm'])
                and _match_flt(r)]
        col, desc = self._vs_sort
        if col == 'nombre':
            rows.sort(key=lambda r: r['nombre'].lower(), reverse=desc)
        elif col == 'estado_lbl':
            rows.sort(key=lambda r: (_ESTADO_ORDER.get(r.get('estado_key'), 9),
                                     -r.get('score', 0)), reverse=desc)
        else:
            rows.sort(key=lambda r: (r.get(col, 0), r.get('poder', 0)),
                      reverse=desc)
        self.tv_inf.delete(*self.tv_inf.get_children())
        for i, r in enumerate(rows, 1):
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
            off = ('ON' if r['online']
                   else ('%dd' % r['dias_off'] if r['dias_off'] > 0 else '0d'))
            vals = (i, r['nombre'], rg, nv, est_txt, sc_txt,
                    self._fmt_horas(r.get('min_sem', 0)),
                    self._fmt_poder_cell(r),
                    self._fmt_kills_cell(r),
                    self._fmt_num(r['contrib_sem']),
                    self._fmt_num(r['vs_sem']),
                    off)
            self.tv_inf.insert('', 'end', values=vals,
                               tags=(tag,) if tag else ())
        if hasattr(self, 'lbl_inf'):
            has_metrics = any(r['poder'] > 0 or r['matanzas'] > 0
                              or r['contrib_sem'] > 0 for r in self._vs_rows)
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
            else:
                self.lbl_inf.config(text=_('sin datos aún'))

    def _load_informe(self):
        wks = available_weeks(RANK)
        if hasattr(self, 'cmb_week'):
            self.cmb_week['values'] = wks
            if self.var_week.get() not in wks and wks:
                self.var_week.set(wks[0])
            sem = self.var_week.get() or (wks[0] if wks else None)
        else:
            sem = wks[0] if wks else None
        self._inf_fecha, self._vs_rows = live_report(RANK, sem)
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
        self._update_status_kpis()

    def _export_report_csv(self):
        sem = self.var_week.get() if hasattr(self, 'var_week') else 'reporte'
        os.makedirs(RANK, exist_ok=True)
        out = os.path.join(RANK, 'reporte_%s.csv' % sem)
        rows = sorted(self._vs_rows,
                      key=lambda r: (r.get('score', 0), r.get('poder', 0)),
                      reverse=True)
        try:
            with open(out, 'w', newline='', encoding='utf-8-sig') as f:
                w = csv.writer(f)
                w.writerow(['pos', 'nombre', 'rango', 'hq', 'estado',
                            'motivo_poder', 'score', 'score_hq', 'score_hq_raw',
                            'produccion', 'horas_sem', 'sesiones',
                            'poder_antes', 'poder_ahora', 'delta_poder',
                            'kills_antes', 'kills_ahora', 'delta_kills',
                            'contrib_sem', 'contrib_dia',
                            'vs_sem', 'vs_4sem', 'dias_off', 'tipo'])
                for i, r in enumerate(rows, 1):
                    w.writerow([
                        i, r['nombre'],
                        ('R%d' % r['rango']) if r['rango'] > 0 else '',
                        r['nivel'], r.get('estado_lbl', ''),
                        r.get('motivo_poder', ''),
                        r.get('score', 0), r.get('score_hq', 0),
                        r.get('score_raw', 0), r.get('prod', 0),
                        r.get('horas_sem', 0), r.get('sesiones', 0),
                        r.get('poder_antes', 0), r['poder'],
                        r.get('delta_poder', 0),
                        r.get('kills_antes', 0), r['matanzas'],
                        r.get('delta_kills', 0),
                        r['contrib_sem'], r['contrib_dia'],
                        r['vs_sem'], r.get('vs_4w', 0),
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
        ('pro', _('Progreso'), 68),
        ('stage', _('Etapa'), 64),
        ('badges_lbl', _('Costo'), 102),
        ('status_lbl', _('Estado'), 92),
        ('note', _('Guía / Prioridad'), 300),
    ]

    def _tab_tech(self, nb):
        f = ttk.Frame(nb)
        nb.add(f, text=_('  🔬 Tech  '))
        top = ttk.Frame(f)
        top.pack(fill='x', padx=10, pady=(8, 4))
        self.lbl_tech_meta = ttk.Label(
            top, text=_('Asesor privado de tecnología (nunca se envía al chat)'),
            foreground='#7f848e')
        self.lbl_tech_meta.pack(side='left')
        ttk.Button(top, text=_('Actualizar'),
                   command=self._load_tech).pack(side='right')
        ttk.Button(
            top, text='StressWar Planner',
            command=lambda: self._open_url('https://lastz.stresswar.com/research')
        ).pack(side='right', padx=(0, 6))

        rec_box = ttk.LabelFrame(f, text=_('Recomendación de hoy (según tus ramas reales y el manual)'))
        rec_box.pack(fill='x', padx=10, pady=(2, 6))
        self.lbl_tech_head = tk.Label(
            rec_box, text='—', anchor='w', justify='left',
            font=('Segoe UI', 10, 'bold'), bg='#2c313a', fg='#e5c07b',
            padx=10, pady=4)
        self.lbl_tech_head.pack(fill='x', pady=(2, 0))
        self.lbl_tech_rec = tk.Label(
            rec_box, text='', anchor='nw', justify='left',
            font=('Segoe UI', 9), bg='#2c313a', fg='#abb2bf',
            padx=10, pady=4, wraplength=860)
        self.lbl_tech_rec.pack(fill='x', pady=(0, 4))

        self._tech_rows = []
        self._tech_sort = ('order', False)
        tv = ttk.Treeview(f, columns=[c[0] for c in self.TECH_COLS],
                          show='headings', height=13)
        tv.tag_configure('done', foreground='#98c379')
        tv.tag_configure('priority', foreground='#e5c07b')
        tv.tag_configure('active', foreground='#61afef')
        tv.tag_configure('hold', foreground='#d19a66')
        tv.tag_configure('open', foreground='#abb2bf')
        tv.tag_configure('locked', foreground='#5c6370')
        for cid, label, w in self.TECH_COLS:
            tv.heading(cid, text=label,
                       command=lambda c=cid: self._sort_tech(c))
            tv.column(cid, width=w,
                      anchor='w' if cid in ('nombre', 'note') else 'center',
                      stretch=(cid == 'note'))
        tv.pack(fill='both', expand=True, padx=6, pady=(0, 6))
        self.tv_tech = tv
        self._load_tech()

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
        self.lbl_tech_head.config(
            text=adv['headline'],
            fg='#98c379' if adv['is_badge_day'] else '#e5c07b')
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
        rows = list(self._tech_rows)
        col, desc = self._tech_sort
        if col in ('nombre', 'stage', 'badges_lbl', 'status_lbl', 'note'):
            rows.sort(key=lambda r: str(r.get(col, '')).lower(), reverse=desc)
        else:
            rows.sort(key=lambda r: (r.get(col, 0), r.get('order', 99)),
                      reverse=desc)
        self.tv_tech.delete(*self.tv_tech.get_children())
        for r in rows:
            vals = (
                r['nombre'],
                '%.1f%%' % r['pro'],
                r['stage'],
                r['badges_lbl'],
                r['status_lbl'],
                r['note'],
            )
            self.tv_tech.insert('', 'end', values=vals, tags=(r['status_key'],))

    # ================= TAB LOGS =================
    def _tab_logs(self, nb):
        f = ttk.Frame(nb)
        nb.add(f, text=_('  📜 Logs  '))
        self.txt = tk.Text(f, wrap='none', font=('Consolas', 9),
                           bg='#21252b', fg='#abb2bf', state='disabled')
        self.txt.tag_config('alert', foreground='#e06c75')
        self.txt.tag_config('ok', foreground='#98c379')
        self.txt.tag_config('chat', foreground='#56b6c2')
        self.txt.tag_config('dim', foreground='#7f848e')
        sb = ttk.Scrollbar(f, command=self.txt.yview)
        self.txt.configure(yscrollcommand=sb.set)
        sb.pack(side='right', fill='y')
        self.txt.pack(fill='both', expand=True, padx=6, pady=6)

    # ================= TAB ACERCA DE =================
    def _tab_about(self, nb):
        f = ttk.Frame(nb)
        nb.add(f, text=_('  ℹ️ Acerca de  '))
        wrap = tk.Frame(f, bg='#2c313a')
        wrap.pack(fill='both', expand=True, padx=10, pady=8)
        txt = tk.Text(wrap, wrap='word', font=('Segoe UI', 10),
                      bg='#2c313a', fg='#abb2bf', relief='flat',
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
                 '📈 Informes    puntos VS semanales por jugador\n'
                 '📜 Logs        todo lo que hace el bot, en vivo\n\n'
                 'CONFIGURACIÓN\n'
                 '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n'
                 'Botón "Configuración" → chatbot, LLM, idioma,\n'
                 'alertas y ajustes de donaciones Ko-fi.\n\n'
                 'DATOS\n'
                 '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n'
                 'ranking/lastz.db  todo se guarda solo (SQLite)\n'
                 'El watch se reinicia solo si el juego se cierra.\n\n'
                 'Código: github.com/tremolgraterol/lastz-companion\n'
                 'Proyecto de fans — sin afiliación al juego.\n\n'
                 '☕ Si te sirve, puedes invitarme un café:\n'
                 '   ko-fi.com/tr3w0l\n') % ver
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
        now = time.time()
        try:
            age = int(now - os.path.getmtime(LOG))
        except Exception:
            age = -1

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
                self._ally = ma.group(1).strip()
            mm = re.search(r'\[watch\] me: (.+)', l)
            if mm:
                self._me = mm.group(1).strip()
            if any(k in l for k in self.INTEREST):
                self._lines.append(l)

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
            kd = getattr(self, '_last_kpi_data', None) or {}
            if self._vs >= int(kd.get('vs_today') or 0):
                self._set_card(self.card_vs, format(self._vs, ','), '#e5c07b')
        self._set_card(self.card_last,
                       _('hace %ds') % age if age >= 0 else _('sin log'),
                       '#7f848e' if age < 90 else '#e06c75')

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
        # auto-refresh de tablas cada ~60s (30 polls x 2s)
        self._tick = getattr(self, '_tick', 0) + 1
        if self._tick % 30 == 0:
            try:
                self._load_activity()
                self._load_informe()
            except Exception:
                pass
        self.after(2000, self._poll)


if __name__ == '__main__':
    App().mainloop()
