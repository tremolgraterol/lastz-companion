"""Configuracion grafica de lastz-companion (tkinter, sin dependencias).

Edita bot/config.json: LLM on/off, modelo, ruta de lms.exe, modo del
chatbot, briefing VS, cooldown. Boton para descargar el modelo y probar
la conexion con LM Studio.

Uso: python config_gui.py   (o doble click en config_gui.bat)
"""
import json, os, subprocess, sys, threading
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from i18n import _

HERE = os.path.dirname(os.path.abspath(__file__))
FROZEN = getattr(sys, 'frozen', False)
BASE_DIR = os.path.dirname(sys.executable) if FROZEN else HERE
CFG_FILE = os.path.join(BASE_DIR, 'config.json')
LOCAL_CFG_FILE = os.path.join(BASE_DIR, 'config.local.json')

DEFAULTS = {
    'llm_enabled': True,
    'lms_path': r'~\.lmstudio\bin\lms.exe',
    'llm_model': 'qwen/qwen3.5-9b',
    'chat_mode': 'suggest',
    'vs_briefing': True,
    'vs_as_announce': True,
    'vs_day_speedups': True,
    'svs_save_week': False,
    'radar_save_days': True,
    'attack_alerts': True,
    'auto_cooldown_sec': 120,
    'chat_rooms': ['alliance', 'r4r5'],
    'donate_gold_cap': 0,
    'lang': 'auto',
    'ui_lang': 'auto',
    'heal_speedup': True,
}
_SYNC_LOCAL_KEYS = (
    'ui_lang', 'lang', 'chat_mode', 'llm_enabled', 'vs_briefing',
    'vs_as_announce', 'vs_day_speedups', 'svs_save_week',
    'heal_speedup', 'radar_save_days', 'attack_alerts',
)
LANGS = ['auto', 'es', 'en', 'pt', 'vi', 'tr', 'ru', 'de', 'fr', 'id']
MODE_LABELS = {
    'suggest': _('suggest — sugiere en consola (no envia)'),
    'auto': _('auto — responde solo + briefing VS diario'),
    'off': _('off — no lee ni responde chats'),
}
UI_LANGS = ['auto', 'es', 'en']


def load():
    cfg = DEFAULTS.copy()
    try:
        cfg.update(json.load(open(CFG_FILE, encoding='utf-8')))
    except Exception:
        pass
    # claves editables que pudieran estar en config.local.json —
    # reflejar el valor efectivo en la UI sin copiar secretos a config.json
    try:
        loc = json.load(open(LOCAL_CFG_FILE, encoding='utf-8'))
        for k in _SYNC_LOCAL_KEYS:
            if k in loc:
                cfg[k] = loc[k]
    except Exception:
        pass
    return cfg


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(_('lastz-companion — Configuración'))
        for p in (os.path.join(BASE_DIR, 'lastz-companion.ico'),
                  os.path.join(BASE_DIR, 'img', 'lastz-companion.ico'),
                  os.path.join(os.path.dirname(HERE), 'img', 'lastz-companion.ico'),
                  os.path.join(getattr(sys, '_MEIPASS', ''), 'lastz-companion.ico')):
            if p and os.path.exists(p):
                try:
                    self.iconbitmap(p)
                    break
                except Exception:
                    pass
        self.resizable(False, False)
        # Pulso breve de topmost solo para abrir encima del dashboard,
        # sin quedarse bloqueando otras aplicaciones.
        self.attributes('-topmost', True)
        self.lift()
        self.after(50, self.focus_force)
        self.after(300, lambda: self.attributes('-topmost', False))
        cfg = load()

        self.var_lms = tk.StringVar(value=cfg['lms_path'])
        self.var_model = tk.StringVar(value=cfg['llm_model'])
        self.var_llm = tk.BooleanVar(value=cfg['llm_enabled'])
        self.var_svs_save = tk.BooleanVar(value=cfg.get('svs_save_week', False))
        self.var_vs = tk.BooleanVar(value=cfg['vs_briefing'])
        self.var_vs_ann = tk.BooleanVar(value=cfg.get('vs_as_announce', True))
        self.var_vs_su = tk.BooleanVar(value=cfg.get('vs_day_speedups', True))
        self.var_healsu = tk.BooleanVar(value=cfg.get('heal_speedup', True))
        self.var_radar_save = tk.BooleanVar(value=cfg.get('radar_save_days', True))
        self.var_atk_alert = tk.BooleanVar(value=cfg.get('attack_alerts', True))
        self.var_cool = tk.IntVar(value=cfg['auto_cooldown_sec'])
        self.var_goldcap = tk.IntVar(value=cfg['donate_gold_cap'])
        self.var_kofi = tk.StringVar(value=cfg.get('kofi_token', ''))
        self.var_kofiv = tk.StringVar(value=cfg.get('kofi_verify', ''))
        self.var_kofipoll = tk.IntVar(value=cfg.get('kofi_poll_secs', 900))
        self.var_kofithanks = tk.BooleanVar(
            value=cfg.get('kofi_thanks', False))
        self.var_rooms = tk.StringVar(value=', '.join(cfg['chat_rooms']))
        label_to_mode = {v: k for k, v in MODE_LABELS.items()}
        cur = MODE_LABELS.get(cfg['chat_mode'], MODE_LABELS['suggest'])
        self.var_mode = tk.StringVar(value=cur)
        self._label_to_mode = label_to_mode

        pad = {'padx': 10, 'pady': 4}
        f = ttk.Frame(self)
        f.pack(fill='x', **pad)

        ttk.Label(f, text=_('LM Studio (lms.exe):')).grid(row=0, column=0, sticky='w')
        ttk.Entry(f, textvariable=self.var_lms, width=42).grid(row=0, column=1)
        ttk.Button(f, text='...', width=3,
                   command=self._browse).grid(row=0, column=2, padx=4)

        ttk.Label(f, text=_('Modelo LLM:')).grid(row=1, column=0, sticky='w')
        ttk.Entry(f, textvariable=self.var_model, width=42).grid(row=1, column=1)

        ttk.Label(f, text=_('Modo chatbot:')).grid(row=2, column=0, sticky='w')
        ttk.Combobox(f, textvariable=self.var_mode, width=40, state='readonly',
                     values=list(MODE_LABELS.values())).grid(row=2, column=1, columnspan=2, sticky='w')

        ttk.Label(f, text=_('Cooldown auto (seg):')).grid(row=3, column=0, sticky='w')
        ttk.Spinbox(f, textvariable=self.var_cool, from_=30, to=3600,
                    width=8).grid(row=3, column=1, sticky='w')

        ttk.Label(f, text=_('Salas de chat:')).grid(row=4, column=0, sticky='w')
        ttk.Entry(f, textvariable=self.var_rooms, width=42).grid(row=4, column=1)

        ttk.Label(f, text=_('Idioma del bot (briefings/noticias):')).grid(
            row=5, column=0, sticky='w')
        self.var_lang = tk.StringVar(value=cfg.get('lang', 'auto'))
        ttk.Combobox(f, textvariable=self.var_lang, width=8,
                     state='readonly', values=LANGS).grid(
                         row=5, column=1, sticky='w')

        ttk.Label(f, text=_('Idioma de la interfaz:')).grid(
            row=5, column=2, sticky='e', padx=(8, 0))
        self.var_uileg = tk.StringVar(value=cfg.get('ui_lang', 'auto'))
        ttk.Combobox(f, textvariable=self.var_uileg, width=6,
                     state='readonly', values=UI_LANGS).grid(
                         row=5, column=3, sticky='w')

        ttk.Label(f, text=_('Tope donación con diamantes/día:')).grid(
            row=6, column=0, sticky='w')
        ttk.Spinbox(f, textvariable=self.var_goldcap, from_=0, to=100000,
                    increment=50, width=8).grid(row=6, column=1, sticky='w')

        ttk.Checkbutton(f, text=_('LLM habilitado (responder preguntas)'),
                        variable=self.var_llm).grid(row=7, column=0, columnspan=4, sticky='w')

        # Seccion dedicada a VS / SvS y defensa (recarga en caliente sin recompilar)
        svs = ttk.LabelFrame(self, text=_('🛡️ Automatización VS / SvS (aplica en caliente)'))
        svs.pack(fill='x', **pad)
        ttk.Checkbutton(
            svs,
            text=_('🛡️ Semana de ahorro / Defensa SvS (pausa briefings y speedups VS)'),
            variable=self.var_svs_save,
            command=self._sync_svs_state,
        ).grid(row=0, column=0, columnspan=2, sticky='w', padx=6, pady=(4, 2))
        self.chk_vs = ttk.Checkbutton(
            svs, text=_('Briefing diario del VS en el chat'),
            variable=self.var_vs)
        self.chk_vs.grid(row=1, column=0, sticky='w', padx=6, pady=2)
        self.chk_vs_ann = ttk.Checkbutton(
            svs, text=_('Publicar briefing VS en tablón'),
            variable=self.var_vs_ann)
        self.chk_vs_ann.grid(row=1, column=1, sticky='w', padx=6, pady=2)
        self.chk_vs_su = ttk.Checkbutton(
            svs, text=_('Speedups auto en días VS (Mié/Vie)'),
            variable=self.var_vs_su)
        self.chk_vs_su.grid(row=2, column=0, sticky='w', padx=6, pady=2)
        ttk.Checkbutton(
            svs, text=_('Acelerar curas del hospital con speedups'),
            variable=self.var_healsu).grid(row=2, column=1, sticky='w', padx=6, pady=2)
        ttk.Checkbutton(
            svs, text=_('Guardar radar en Jue/Dom (para Vie/Lun)'),
            variable=self.var_radar_save).grid(row=3, column=0, sticky='w', padx=6, pady=(2, 4))
        ttk.Checkbutton(
            svs, text=_('Alertas de ataque entrante (toast + sonido)'),
            variable=self.var_atk_alert).grid(row=3, column=1, sticky='w', padx=6, pady=(2, 4))
        self._sync_svs_state()

        kf = ttk.Frame(self)
        kf.pack(fill='x', **pad)
        ttk.Label(kf, text='Ko-fi token (webhook.site):').grid(
            row=0, column=0, sticky='w')
        ttk.Entry(kf, textvariable=self.var_kofi, width=42).grid(
            row=0, column=1, columnspan=2, sticky='w')
        ttk.Label(kf, text='Ko-fi verify token:').grid(
            row=1, column=0, sticky='w')
        ttk.Entry(kf, textvariable=self.var_kofiv, width=42).grid(
            row=1, column=1, columnspan=2, sticky='w')
        ttk.Label(kf, text=_('Ko-fi poll (seg):')).grid(
            row=2, column=0, sticky='w')
        ttk.Spinbox(kf, textvariable=self.var_kofipoll, from_=60, to=86400,
                    increment=60, width=8).grid(row=2, column=1, sticky='w')
        ttk.Checkbutton(kf, text=_('Agradecer donaciones Ko-fi en el chat'),
                        variable=self.var_kofithanks).grid(
            row=3, column=0, columnspan=3, sticky='w')

        btns = ttk.Frame(self)
        btns.pack(fill='x', **pad)
        ttk.Button(btns, text=_('Guardar'), command=self._save).pack(side='left')
        ttk.Button(btns, text=_('Descargar modelo'),
                   command=self._download).pack(side='left', padx=6)
        ttk.Button(btns, text=_('Probar LLM'),
                   command=self._test).pack(side='left')
        ttk.Button(btns, text='Abrir game_knowledge.md',
                   command=lambda: os.startfile(os.path.join(
                       BASE_DIR, 'game_knowledge.md'))).pack(side='left', padx=6)

        data = ttk.LabelFrame(self, text=_('Recursos generados'))
        data.pack(fill='x', **pad)
        ttk.Button(data, text=_('Exportar métricas (rank)'),
                   command=self._export_rank).pack(side='left', padx=4, pady=4)
        ttk.Button(data, text=_('Informe de presencia'),
                   command=self._export_pres).pack(side='left', padx=4)
        if not FROZEN:
            ttk.Button(data, text=_('Abrir carpeta de datos'),
                       command=self._open_data).pack(side='left', padx=4)

        self.lbl = ttk.Label(self, text='', foreground='#555')
        self.lbl.pack(fill='x', padx=10, pady=(0, 8))

    def _sync_svs_state(self):
        st = 'disabled' if self.var_svs_save.get() else 'normal'
        for w in (self.chk_vs, self.chk_vs_ann, self.chk_vs_su):
            w.configure(state=st)

    def _browse(self):
        p = filedialog.askopenfilename(
            title=_('Ubica lms.exe'),
            filetypes=[('lms.exe', 'lms.exe'), (_('Ejecutable'), '*.exe')])
        if p:
            self.var_lms.set(p)

    def _lms(self):
        return os.path.expanduser(self.var_lms.get().strip())

    def _cfg_dict(self):
        mode = self._label_to_mode.get(self.var_mode.get(), 'suggest')
        d = {
            'llm_enabled': bool(self.var_llm.get()),
            'lms_path': self.var_lms.get().strip(),
            'llm_model': self.var_model.get().strip(),
            'chat_mode': mode,
            'svs_save_week': bool(self.var_svs_save.get()),
            'vs_briefing': bool(self.var_vs.get()),
            'vs_as_announce': bool(self.var_vs_ann.get()),
            'vs_day_speedups': bool(self.var_vs_su.get()),
            'radar_save_days': bool(self.var_radar_save.get()),
            'attack_alerts': bool(self.var_atk_alert.get()),
            'auto_cooldown_sec': int(self.var_cool.get()),
            'chat_rooms': [r.strip() for r in self.var_rooms.get().split(',') if r.strip()],
            'donate_gold_cap': int(self.var_goldcap.get()),
            'lang': self.var_lang.get(),
            'ui_lang': self.var_uileg.get(),
            'heal_speedup': bool(self.var_healsu.get()),
            'kofi_token': self.var_kofi.get().strip(),
            'kofi_verify': self.var_kofiv.get().strip(),
            'kofi_poll_secs': int(self.var_kofipoll.get()),
            'kofi_thanks': bool(self.var_kofithanks.get()),
        }
        # preserva claves que la GUI no edita (alert_webhook, kofi_page...)
        try:
            old = json.load(open(CFG_FILE, encoding='utf-8'))
            for k, v in old.items():
                d.setdefault(k, v)
        except Exception:
            pass
        return d

    def _save(self):
        cfg = self._cfg_dict()
        with open(CFG_FILE, 'w', encoding='utf-8') as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
        # si config.local.json sobreescribia ui_lang/lang/chat_mode,
        # actualizarlo ahi tambien para que el cambio grafico surta efecto
        if os.path.exists(LOCAL_CFG_FILE):
            try:
                with open(LOCAL_CFG_FILE, encoding='utf-8') as f:
                    loc = json.load(f)
                changed = False
                for k in _SYNC_LOCAL_KEYS:
                    if k in loc and loc[k] != cfg[k]:
                        loc[k] = cfg[k]
                        changed = True
                if changed:
                    with open(LOCAL_CFG_FILE, 'w', encoding='utf-8') as f:
                        json.dump(loc, f, indent=2, ensure_ascii=False)
            except Exception:
                pass
        self.lbl.config(
            text=_('Guardado — el watch aplica los cambios automáticamente (~15s).'))

    def _run_bg(self, cmd, done_msg):
        def work():
            try:
                p = subprocess.run(cmd, capture_output=True, text=True,
                                   timeout=300, encoding='utf-8', errors='replace')
                out = (p.stdout or p.stderr or '').strip()[-400:]
            except FileNotFoundError:
                out = _('No se encontro lms.exe — revisa la ruta.')
            except Exception as e:
                out = str(e)
            self.after(0, lambda: self.lbl.config(
                text=done_msg + ' ' + out.replace('\n', ' ')[:220]))
        threading.Thread(target=work, daemon=True).start()
        self.lbl.config(text=_('Ejecutando...'))

    def _download(self):
        self._run_bg([self._lms(), 'get', self.var_model.get().strip(), '-y'],
                     _('Descarga:'))

    def _test(self):
        self._run_bg([self._lms(), 'chat', self.var_model.get().strip(),
                      '-p', 'responde solo: OK', '--reasoning', 'off', '-y'],
                     _('Prueba:'))

    def _agent_cmd(self, *args):
        if FROZEN:
            if 'companion' in os.path.basename(sys.executable).lower():
                return [sys.executable, '--agent'] + list(args)
            return [os.path.join(BASE_DIR, 'lastz_agent.exe')] + list(args)
        return [sys.executable, '-u',
                os.path.join(HERE, 'lastz_agent.py')] + list(args)

    def _data_dir(self):
        return os.path.join(BASE_DIR, 'ranking')

    def _open_data(self):
        os.startfile(os.path.abspath(self._data_dir()))

    def _export_rank(self):
        self._run_bg(self._agent_cmd('rank'), 'Rank:')

    def _export_pres(self):
        self._run_bg(self._agent_cmd('presencia'), _('Presencia:'))


if __name__ == '__main__':
    App().mainloop()
