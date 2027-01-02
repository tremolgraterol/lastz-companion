"""config.py — Rutas, configuracion editable y cargadores estaticos del bot.

Modulo sin dependencia de Frida ni Tkinter: puede importarse desde cualquier
capa (chatbot, alliance_data, reports, transport, tests) sin levantar GUI ni
requerir el proceso del juego.
"""
import json
import os
import subprocess
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
FROZEN = getattr(sys, 'frozen', False)
# En exe (PyInstaller): BASE_DIR = carpeta del exe (archivos editables);
# BUNDLE_DIR = _MEIPASS con los datos empaquetados de solo-lectura.
BASE_DIR = os.path.dirname(sys.executable) if FROZEN else _HERE
BUNDLE_DIR = getattr(sys, '_MEIPASS', _HERE) if FROZEN else _HERE


def _data_file(*parts):
    """Ruta a un archivo de datos: primero junto al exe/script (editable),
    si no existe cae al bundle de PyInstaller."""
    p = os.path.join(BASE_DIR, *parts)
    if os.path.exists(p):
        return p
    return os.path.join(BUNDLE_DIR, *parts)


AGENT_JS = _data_file('agent', 'agent.js')
if not os.path.exists(AGENT_JS):  # fallback al workspace de desarrollo
    AGENT_JS = os.path.join(_HERE, '..', '..', 'il2cpp_tools', 'agent.js')

# ranking/ = datos del bot (vs/, presencia_log, historial, lastz.db)
_RANK_DIR = os.path.join(BASE_DIR if FROZEN else os.path.join(_HERE, '..'),
                         'ranking')
GAME_PROC = 'Survival.exe'
CMD_FILE = os.path.join(os.environ['TEMP'], 'lastz_bot_cmd_v10.lua')

# lms.exe es app de consola: bajo pythonw cada subprocess.run abre una
# ventana nueva que parpadea. CREATE_NO_WINDOW lo evita en Windows.
_NO_WIN = ({'creationflags': subprocess.CREATE_NO_WINDOW}
           if hasattr(subprocess, 'CREATE_NO_WINDOW') else {})

SUPPORTED_BOT_LANGS = ('es', 'en', 'pt', 'vi', 'tr', 'ru', 'de', 'fr', 'id')


def _load_config():
    """Config editable en bot/config.json (config_gui.py la edita con UI)."""
    defaults = {
        'llm_enabled': True, 'lms_path': r'~\.lmstudio\bin\lms.exe',
        'llm_model': 'qwen/qwen3.5-9b', 'chat_mode': 'suggest',
        'vs_briefing': True, 'vs_as_announce': True,
        'vs_day_speedups': True, 'svs_save_week': False,
        'radar_save_days': True, 'attack_alerts': True,
        'auto_cooldown_sec': 120,
        'chat_rooms': ['alliance', 'r4r5'], 'lang': 'auto',
        'donate_gold_cap': 0, 'heal_speedup': True,
        'heal_batch_mins': 60, 'heal_su_wait_help_secs': 120,
        'heal_su_reserve_mins': 360, 'heal_su_max_mins': 60,
        'r5_assistant': True, 'r5_auto_send': True,
        'bot_aliases': ['skynet', 'bot'],
    }
    try:
        p = os.path.join(BASE_DIR, 'config.json')
        cfg = defaults.copy()
        with open(p, encoding='utf-8') as f:
            cfg.update(json.load(f))
        # override local con secretos/datos privados — NO se versiona
        lp = os.path.join(BASE_DIR, 'config.local.json')
        if os.path.exists(lp):
            with open(lp, encoding='utf-8') as f:
                cfg.update(json.load(f))
        return cfg
    except Exception:
        return defaults


def _cfg_mtimes():
    out = []
    for fn in ('config.json', 'config.local.json'):
        p = os.path.join(BASE_DIR, fn)
        try:
            out.append(os.path.getmtime(p))
        except OSError:
            out.append(0.0)
    return tuple(out)


CFG = _load_config()
_CFG_MTIMES = _cfg_mtimes()
LMS = os.path.expanduser(CFG['lms_path'])
LMS_MODEL = CFG['llm_model']


def reload_config_if_changed(force=False):
    """Recarga config.json + config.local.json en caliente mutando CFG in-place
    cuando cambia el mtime de alguno de los dos archivos.
    Devuelve dict {clave: nuevo_valor} de lo que cambio (vacio si nada cambio)."""
    global _CFG_MTIMES, LMS, LMS_MODEL
    mt = _cfg_mtimes()
    if not force and mt == _CFG_MTIMES:
        return {}
    _CFG_MTIMES = mt
    new_cfg = _load_config()
    changed = {k: v for k, v in new_cfg.items() if CFG.get(k) != v}
    CFG.clear()
    CFG.update(new_cfg)
    LMS = os.path.expanduser(CFG['lms_path'])
    LMS_MODEL = CFG['llm_model']
    return changed

TECH_NAMES_FILE = _data_file('tech_names.json')
GAME_API_DOC = _data_file('game_api.md')


def _bot_lang():
    """Idioma de los textos fijos (briefings/alertas/noticias).
    'auto' = idioma de Windows (UI); o un codigo soportado."""
    l = CFG.get('lang', 'auto')
    if l in SUPPORTED_BOT_LANGS:
        return l
    try:
        import ctypes
        lid = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF
        loc = {0x09: 'en', 0x0a: 'es', 0x16: 'pt', 0x2a: 'vi',
               0x1f: 'tr', 0x19: 'ru', 0x07: 'de', 0x0c: 'fr',
               0x21: 'id'}.get(lid, '')
    except Exception:
        loc = ''
    return loc if loc in SUPPORTED_BOT_LANGS else 'en'


def _tech_names():
    """id(str) -> nombre legible de la tech de alianza. Editable sin codigo."""
    try:
        with open(TECH_NAMES_FILE, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}


def _load_game_knowledge():
    """Conocimiento del juego editable sin tocar codigo (game_knowledge.md)."""
    try:
        p = _data_file('game_knowledge.md')
        with open(p, encoding='utf-8') as f:
            return f.read()
    except Exception:
        return ''


def _lua_literal(v):
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, (int, float)):
        return repr(v)
    s = (str(v)
         .replace('\\', '\\\\')
         .replace("'", "\\'")
         .replace('\r\n', '\\n')
         .replace('\n', '\\n')
         .replace('\r', ''))
    return "'%s'" % s
