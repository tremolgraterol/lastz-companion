"""themes.py — Sistema modular de templates/temas visuales de temporada para lastz-companion.

Cada temporada vive en img/themes/<id>/ con:
  - theme.json  (paleta de colores + nombre + badge de temporada)
  - banner.png  (opcional: franja artistica para la cabecera de la app)
  - hero.png    (opcional: fondo atmosferico sutil para Estado / Acerca de)

Para agregar Temporada 3 o eventos especiales solo se anade una carpeta nueva en
img/themes/ sin recompilar codigo.
"""
import json
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_FROZEN = getattr(sys, 'frozen', False)
_BASE_DIR = os.path.dirname(sys.executable) if _FROZEN else _HERE
_ROOT_DIR = _BASE_DIR if _FROZEN else os.path.abspath(os.path.join(_HERE, '..'))

BUILTIN_THEMES = {
    'classic': {
        'id': 'classic',
        'order': 10,
        'name': 'Clásico',
        'name_en': 'Classic',
        'badge': '',
        'badge_en': '',
        'bg': '#282c34',
        'panel': '#2c313a',
        'field': '#21252b',
        'fg': '#abb2bf',
        'dim': '#7f848e',
        'border': '#3e4451',
        'accent': '#61afef',
        'on_accent': '#282c34',
        'btn_bg': '#323844',
        'btn_hover': '#3e4656',
        'btn_border': '#4e586b',
        'btn_fg': '#e6ebf5',
        'ok': '#98c379',
        'warn': '#e5c07b',
        'danger': '#e06c75',
        'purple': '#c678dd',
        'cyan': '#56b6c2',
    },
    's2_everfrost': {
        'id': 's2_everfrost',
        'order': 20,
        'name': '❄ S2 Everfrost',
        'name_en': '❄ S2 Everfrost',
        'badge': '❄ TEMPORADA 2 · EVERFROST ERA',
        'badge_en': '❄ SEASON 2 · EVERFROST ERA',
        'bg': '#121b27',
        'panel': '#182435',
        'field': '#0d1520',
        'fg': '#d5e4f2',
        'dim': '#7b95b0',
        'border': '#28405c',
        'accent': '#5ce1e6',
        'on_accent': '#0c1520',
        'btn_bg': '#1f3b5c',
        'btn_hover': '#2b517a',
        'btn_border': '#4582b5',
        'btn_fg': '#eaf6ff',
        'ok': '#6ee7b7',
        'warn': '#f5c97a',
        'danger': '#f27885',
        'purple': '#c49bff',
        'cyan': '#5ce1e6',
    },
}


def _theme_search_dirs(base_dir=None):
    b = base_dir or _BASE_DIR
    cands = [
        os.path.join(b, 'img', 'themes'),
        os.path.join(_ROOT_DIR, 'img', 'themes'),
    ]
    mp = getattr(sys, '_MEIPASS', None)
    if mp:
        cands.append(os.path.join(mp, 'img', 'themes'))
    seen = set()
    out = []
    for p in cands:
        ap = os.path.abspath(p)
        if ap not in seen and os.path.isdir(ap):
            seen.add(ap)
            out.append(ap)
    return out


def list_themes(base_dir=None):
    """Devuelve lista ordenada de temas disponibles (built-in + carpetas img/themes/*)."""
    merged = {k: dict(v, banner_path='', hero_path='') for k, v in BUILTIN_THEMES.items()}
    # Buscar en orden de menor a mayor prioridad para que editable junto al exe gane
    for tdir in reversed(_theme_search_dirs(base_dir)):
        try:
            entries = sorted(os.listdir(tdir))
        except OSError:
            continue
        for sub in entries:
            full = os.path.join(tdir, sub)
            if not os.path.isdir(full):
                continue
            tj = os.path.join(full, 'theme.json')
            data = {}
            if os.path.exists(tj):
                try:
                    with open(tj, encoding='utf-8') as f:
                        loaded = json.load(f)
                    if isinstance(loaded, dict):
                        data = loaded
                except Exception:
                    data = {}
            tid = str(data.get('id') or sub).strip()
            base = dict(BUILTIN_THEMES.get(tid) or BUILTIN_THEMES['classic'])
            base.update(data)
            base['id'] = tid
            bp = os.path.join(full, 'banner.png')
            hp = os.path.join(full, 'hero.png')
            base['banner_path'] = bp if os.path.exists(bp) else merged.get(tid, {}).get('banner_path', '')
            base['hero_path'] = hp if os.path.exists(hp) else merged.get(tid, {}).get('hero_path', '')
            merged[tid] = base
    return sorted(merged.values(), key=lambda x: (int(x.get('order', 50)), str(x.get('id', ''))))


def get_theme(theme_id='s2_everfrost', base_dir=None):
    """Devuelve el dict completo del tema pedido (con fallback seguro a classic)."""
    all_t = {t['id']: t for t in list_themes(base_dir)}
    if theme_id in all_t:
        return all_t[theme_id]
    return all_t.get('s2_everfrost') or all_t['classic']


def read_ui_theme_id(base_dir=None, default='s2_everfrost'):
    """Lee ui_theme desde config.local.json / config.json."""
    b = base_dir or _BASE_DIR
    for fn in ('config.local.json', 'config.json'):
        p = os.path.join(b, fn)
        if os.path.exists(p):
            try:
                with open(p, encoding='utf-8') as f:
                    d = json.load(f)
                v = str(d.get('ui_theme') or '').strip()
                if v:
                    return v
            except Exception:
                pass
    return default


def save_ui_theme_id(theme_id, base_dir=None):
    """Guarda ui_theme en config.json (y en config.local.json si ya lo sobreescribia)."""
    b = base_dir or _BASE_DIR
    for fn, create in (('config.json', True), ('config.local.json', False)):
        p = os.path.join(b, fn)
        if not create and not os.path.exists(p):
            continue
        data = {}
        if os.path.exists(p):
            try:
                with open(p, encoding='utf-8') as f:
                    data = json.load(f)
            except Exception:
                data = {}
        if not create and 'ui_theme' not in data:
            continue
        data['ui_theme'] = str(theme_id).strip()
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
