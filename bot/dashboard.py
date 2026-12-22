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


# ================= DATOS VIVOS (CSV del watch — no imagenes) =================

def _ov(a, b, c, d):
    """Minutos de solape entre sesiones [a,b) y ventana [c,d)."""
    return max(0.0, (min(b, d) - max(a, c)).total_seconds() / 60)


def live_presence(ranking_dir, semana=None):
    """-> {nombre: {estado,min_hoy,min_sem,sesiones,last,uid}} desde lastz.db
    (SQLite) con fallback a presencia_log.csv.

    estado='on' si su ultima sesion sigue abierta. min_hoy = minutos
    online hoy; min_sem = minutos en la semana ISO indicada (o actual);
    sesiones = numero de sesiones que tocaron esa semana.
    """
    hoy = dt.date.today()
    if semana:
        try:
            ini_sem = dt.datetime.fromisocalendar(
                int(semana[:4]), int(semana[6:]), 1)
        except Exception:
            iso = hoy.isocalendar()
            ini_sem = dt.datetime.fromisocalendar(iso[0], iso[1], 1)
    else:
        iso = hoy.isocalendar()
        ini_sem = dt.datetime.fromisocalendar(iso[0], iso[1], 1)
    fin_sem = ini_sem + dt.timedelta(days=7)
    ini_dia = dt.datetime.combine(hoy, dt.time.min)
    ahora = dt.datetime.now()

    por_uid = None
    try:
        import db as _db
        por_uid = _db.presence_events(ranking_dir)
    except Exception:
        por_uid = None
    if por_uid is None:
        # fallback: CSV
        pres = os.path.join(ranking_dir, 'presencia_log.csv')
        por_uid = collections.defaultdict(list)
        if os.path.exists(pres):
            try:
                with open(pres, encoding='utf-8-sig') as _f:
                    for e in csv.DictReader(_f):
                        try:
                            t = dt.datetime.fromisoformat(e['ts'])
                        except Exception:
                            continue
                        por_uid[e['uid']].append((t, e.get('nombre', '?'),
                                                  e.get('evento', '')))
            except Exception:
                pass

    out = {}
    for uid, evs in por_uid.items():
        evs.sort()
        nombre = evs[-1][1] or '?'
        segs, abierto = [], None
        for t, _, ev in evs:
            if ev in ('conecto', 'base'):
                if abierto is None:
                    abierto = t
            elif ev == 'desconecto' and abierto:
                segs.append((abierto, t))
                abierto = None
        estado = 'off'
        if abierto:
            fin_ab = min(ahora, fin_sem)
            if abierto < fin_ab:
                segs.append((abierto, fin_ab))
            estado = 'on'
        mh = ms = 0.0
        ses = 0
        for a, b in segs:
            mh += _ov(a, b, ini_dia, ahora)
            ov_s = _ov(a, b, ini_sem, fin_sem)
            if ov_s > 0:
                ms += ov_s
                ses += 1
        out[nombre] = dict(estado=estado, min_hoy=round(mh),
                           min_sem=round(ms), sesiones=ses,
                           last=evs[-1][0], uid=uid)
    return out


def live_vs(ranking_dir, semana=None):
    """Puntos VS de la semana ISO indicada (default: actual) por jugador.
    Fuente: lastz.db; fallback a ranking/vs/<semana>/*.csv."""
    if not semana:
        iso = dt.date.today().isocalendar()
        semana = '%04d-W%02d' % (iso[0], iso[1])
    try:
        import db as _db
        tot = _db.vs_scores(ranking_dir, semana)
        if tot is not None:
            return tot
    except Exception:
        pass
    vdir = os.path.join(ranking_dir, 'vs', semana)
    tot = collections.defaultdict(int)
    for f in glob.glob(os.path.join(vdir, '*.csv')):
        if os.path.basename(f) == 'resumen.json':
            continue
        try:
            for r in csv.DictReader(open(f, encoding='utf-8-sig')):
                if (r.get('alianza') or '').strip().lower() == 'mia':
                    tot[r['nombre']] += int(
                        re.sub(r'\D', '', r.get('score') or '0') or 0)
        except Exception:
            pass
    return dict(tot)


def _prev_iso_weeks(semana, count=4):
    mon = dt.date.fromisocalendar(int(semana[:4]), int(semana[6:]), 1)
    out = []
    for k in range(count):
        d = mon - dt.timedelta(days=7 * k)
        iso = d.isocalendar()
        out.append('%04d-W%02d' % (iso[0], iso[1]))
    return out


def live_vs_4w(ranking_dir, semana=None):
    """-> ({nombre: score_4sem}, semanas_con_datos) para las ultimas 4
    semanas ISO terminando en `semana`."""
    if not semana:
        iso = dt.date.today().isocalendar()
        semana = '%04d-W%02d' % (iso[0], iso[1])
    try:
        import db as _db
        tot, nw = _db.vs_scores_4weeks(ranking_dir, semana)
        if tot or nw:
            return tot, nw
    except Exception:
        pass
    tot = collections.defaultdict(int)
    nw = 0
    for w in _prev_iso_weeks(semana, 4):
        sc = live_vs(ranking_dir, w)
        if sc:
            nw += 1
            for nm, v in sc.items():
                tot[nm] += int(v or 0)
    return dict(tot), nw


def _rank_pts_100(rows, field):
    """Asigna de 100 pts (mejor) a 1 pt (peor) por orden en `field`.
    Empates reciben el mismo rango; valor <= 0 recibe 1.0 pt."""
    n = len(rows)
    if n == 0:
        return {}
    ordered = sorted(rows, key=lambda r: -int(r.get(field) or 0))
    pts = {}
    prev_val = None
    prev_rank = 1
    for i, r in enumerate(ordered, 1):
        val = int(r.get(field) or 0)
        if val <= 0:
            pts[r['nombre']] = 1.0
            continue
        rank = prev_rank if (prev_val is not None and val == prev_val) else i
        prev_val = val
        prev_rank = rank
        p = 100.0 if n == 1 else (100.0 - (rank - 1) * 99.0 / (n - 1))
        pts[r['nombre']] = round(max(1.0, min(100.0, p)), 1)
    return pts


def available_weeks(ranking_dir):
    """Semanas ISO 'YYYY-Www' disponibles en SQLite o carpetas vs/historial."""
    iso = dt.date.today().isocalendar()
    weeks = {'%04d-W%02d' % (iso[0], iso[1])}
    try:
        import db as _db
        weeks.update(_db.available_weeks(ranking_dir))
    except Exception:
        pass
    for d in glob.glob(os.path.join(ranking_dir, 'vs', '*-W*')):
        if os.path.isdir(d):
            weeks.add(os.path.basename(d))
    for d in glob.glob(os.path.join(ranking_dir, 'historial', '*')):
        if os.path.isdir(d):
            try:
                w = dt.date.fromisoformat(os.path.basename(d)).isocalendar()
                weeks.add('%04d-W%02d' % (w[0], w[1]))
            except Exception:
                pass
    return sorted(weeks, reverse=True)


def _es_farm(nombre):
    nk = (nombre or '').replace('\xa0', ' ').strip().lower()
    if 'farm' in nk or 'f4rm' in nk:
        return True
    return len(nk) >= 2 and nk[-1] == 'f' and not nk[-2].isalpha()


def _norm_key(nombre):
    return re.sub(r'\s+', '', (nombre or '').strip().lower())


def _parse_off_days(conn):
    s = (conn or '').strip().lower()
    if not s or 'linea' in s or 'línea' in s or 'min' in s or 'h' in s:
        return 0
    m = re.search(r'(\d+)\s*d', s)
    return int(m.group(1)) if m else 0


def _pct_against_pool(rows, pool, field):
    """Percentil 0..100 calculado contra el universo de cuentas principales
    (`pool`, sin farms). Valor <= 0 recibe 0.0 (no regala puntos)."""
    vals = sorted(int(r.get(field) or 0) for r in pool
                  if int(r.get(field) or 0) > 0)
    if not vals:
        return {r['nombre']: 0.0 for r in rows}
    n = len(vals)
    out = {}
    for r in rows:
        v = int(r.get(field) or 0)
        if v <= 0:
            out[r['nombre']] = 0.0
        else:
            out[r['nombre']] = round(
                min(100.0, bisect.bisect_right(vals, v) * 100.0 / n), 1)
    return out


_ESTADO_ORDER = {
    'elite': 1, 'eficiente': 2, 'activo': 3, 'medio': 4,
    'sin_aporte': 5, 'inactivo': 6, 'nuevo': 7, 'farm': 8,
}


def _estado_label(key):
    return {
        'elite': _('Élite'),
        'eficiente': _('Eficiente'),
        'activo': _('Activo'),
        'medio': _('Medio'),
        'sin_aporte': _('Sin aporte'),
        'inactivo': _('Inactivo'),
        'nuevo': _('Nuevo'),
        'farm': _('Granja'),
    }.get(key, key or '—')


def live_report(ranking_dir, semana=None):
    """Reporte unificado de seguimiento general para la semana ISO indicada:
    Antes vs Ahora (deltas de poder y matanzas), presencia (horas y sesiones),
    contribucion, VS semanal/4sem, score general (0-100 ponderado por
    actividad efectiva) y diagnostico automatico de estado.
    Fuente: SQLite (member_metrics + vs_snapshots + presence_events),
    con fallback a ranking/historial/<fecha>/*.csv + miembros_todos.csv."""
    if not semana:
        iso = dt.date.today().isocalendar()
        semana = '%04d-W%02d' % (iso[0], iso[1])
    fecha, metrics = None, []
    fecha_base, base_metrics = None, []
    try:
        import db as _db
        fecha, metrics = _db.member_metrics_for_week(ranking_dir, semana)
        if fecha:
            fecha_base, base_metrics = _db.member_metrics_baseline_for_week(
                ranking_dir, semana, fecha)
    except Exception:
        fecha, metrics = None, []
        fecha_base, base_metrics = None, []

    base_by_uid = {}
    base_by_key = {}
    for bm in base_metrics:
        u = str(bm.get('uid') or '')
        if u and not u.startswith('csv:'):
            base_by_uid[u] = bm
        base_by_key[_norm_key(bm.get('nombre') or '')] = bm
    has_baseline = bool(base_metrics)

    now_s = time.time()
    by_key = {}

    if metrics:
        for m in metrics:
            nm = m.get('nombre') or '?'
            uid = str(m.get('uid') or '')
            kk = _norm_key(nm)
            on = bool(m.get('online'))
            off_ms = int(m.get('offline_ms') or 0)
            if on:
                doff = 0
            elif off_ms > 0:
                doff = int(max(0, now_s - off_ms / 1000.0) // 86400)
            else:
                doff = 0
            bm = (base_by_uid.get(uid) if uid and not uid.startswith('csv:')
                  else None) or base_by_key.get(kk)
            nuevo = bool(has_baseline and bm is None)
            pw = int(m.get('poder') or 0)
            kl = int(m.get('matanzas') or 0)
            pw_prev = int(bm.get('poder') or 0) if bm else 0
            kl_prev = int(bm.get('matanzas') or 0) if bm else 0
            dpw = (pw - pw_prev) if (bm is not None) else 0
            dkl = max(0, kl - kl_prev) if (bm is not None) else 0
            by_key[kk] = dict(
                uid=uid,
                nombre=nm,
                rango=int(m.get('rango') or 0),
                nivel=int(m.get('nivel') or 0),
                poder=pw,
                poder_antes=pw_prev,
                delta_poder=dpw,
                matanzas=kl,
                kills_antes=kl_prev,
                delta_kills=dkl,
                contrib_sem=int(m.get('contrib_sem') or 0),
                contrib_dia=int(m.get('contrib_dia') or 0),
                vs_sem=0,
                dias_off=doff,
                online=on,
                farm=_es_farm(nm),
                nuevo=nuevo,
                has_baseline=has_baseline,
                fecha_base=fecha_base or '',
            )
    else:
        # fallback: leer historial/<fecha>/ dentro de la semana ISO elegida
        try:
            ini = dt.date.fromisocalendar(int(semana[:4]), int(semana[6:]), 1)
            fin = ini + dt.timedelta(days=7)
        except Exception:
            ini = fin = None
        hdirs = []
        for d in sorted(glob.glob(os.path.join(ranking_dir, 'historial', '*'))):
            if not os.path.isdir(d):
                continue
            try:
                dd = dt.date.fromisoformat(os.path.basename(d))
            except Exception:
                continue
            if ini is None or (ini <= dd < fin):
                hdirs.append(d)
        hdir = hdirs[-1] if hdirs else None
        if hdir:
            fecha = os.path.basename(hdir)

        def _csv_map(path):
            out = {}
            if not path or not os.path.exists(path):
                return out
            try:
                with open(path, encoding='utf-8-sig') as _f:
                    for r in csv.DictReader(_f):
                        nm = (r.get('nombre') or '').strip()
                        if not nm:
                            continue
                        v = int(re.sub(r'\D', '', r.get('valor') or '0') or 0)
                        out[_norm_key(nm)] = (nm, v)
            except Exception:
                pass
            return out

        m_pow = _csv_map(os.path.join(hdir, 'poder.csv')) if hdir else {}
        m_kil = _csv_map(os.path.join(hdir, 'matanzas.csv')) if hdir else {}
        m_sem = _csv_map(os.path.join(hdir, 'semanal.csv')) if hdir else {}
        m_dia = _csv_map(os.path.join(hdir, 'diario.csv')) if hdir else {}

        roster_path = os.path.join(ranking_dir, 'miembros_todos.csv')
        iso_now = dt.date.today().isocalendar()
        cur_week = '%04d-W%02d' % (iso_now[0], iso_now[1])
        if semana == cur_week and os.path.exists(roster_path):
            try:
                with open(roster_path, encoding='utf-8-sig') as _f:
                    for r in csv.DictReader(_f):
                        nm = (r.get('nombre') or '').strip()
                        if not nm:
                            continue
                        kk = _norm_key(nm)
                        conn = r.get('ultima_conexion') or ''
                        on = 'linea' in conn.lower() or 'línea' in conn.lower()
                        try:
                            pw = int(float(r.get('poder_M') or 0))
                        except Exception:
                            pw = 0
                        try:
                            nv = int(float(r.get('nivel') or 0))
                        except Exception:
                            nv = 0
                        by_key[kk] = dict(
                            uid='', nombre=nm, rango=0, nivel=nv,
                            poder=m_pow.get(kk, (nm, pw))[1],
                            poder_antes=0, delta_poder=0,
                            matanzas=m_kil.get(kk, (nm, 0))[1],
                            kills_antes=0, delta_kills=0,
                            contrib_sem=m_sem.get(kk, (nm, 0))[1],
                            contrib_dia=m_dia.get(kk, (nm, 0))[1],
                            vs_sem=0, dias_off=0 if on else _parse_off_days(conn),
                            online=on, farm=_es_farm(nm), nuevo=False,
                            has_baseline=False, fecha_base='',
                        )
            except Exception:
                pass

        for src, field in ((m_pow, 'poder'), (m_kil, 'matanzas'),
                           (m_sem, 'contrib_sem'), (m_dia, 'contrib_dia')):
            for kk, (nm, val) in src.items():
                row = by_key.setdefault(kk, dict(
                    uid='', nombre=nm, rango=0, nivel=0,
                    poder=0, poder_antes=0, delta_poder=0,
                    matanzas=0, kills_antes=0, delta_kills=0,
                    contrib_sem=0, contrib_dia=0, vs_sem=0, dias_off=0,
                    online=False, farm=_es_farm(nm), nuevo=False,
                    has_baseline=False, fecha_base=''))
                row[field] = val

    has_roster = bool(by_key)
    vs = live_vs(ranking_dir, semana)
    for nm, sc in vs.items():
        kk = _norm_key(nm)
        row = by_key.get(kk)
        if row is not None:
            row['vs_sem'] = int(sc or 0)
        elif not has_roster:
            by_key[kk] = dict(
                uid='', nombre=nm, rango=0, nivel=0,
                poder=0, poder_antes=0, delta_poder=0,
                matanzas=0, kills_antes=0, delta_kills=0,
                contrib_sem=0, contrib_dia=0, vs_sem=int(sc or 0),
                vs_4w=0, dias_off=0, online=False, farm=_es_farm(nm),
                nuevo=False, has_baseline=False, fecha_base='',
            )

    vs4, nw4 = live_vs_4w(ranking_dir, semana)
    for r in by_key.values():
        r.setdefault('vs_4w', 0)
    for nm, sc in vs4.items():
        kk = _norm_key(nm)
        row = by_key.get(kk)
        if row is not None:
            row['vs_4w'] = int(sc or 0)
        elif not has_roster:
            by_key[kk] = dict(
                uid='', nombre=nm, rango=0, nivel=0,
                poder=0, poder_antes=0, delta_poder=0,
                matanzas=0, kills_antes=0, delta_kills=0,
                contrib_sem=0, contrib_dia=0, vs_sem=0,
                vs_4w=int(sc or 0), dias_off=0, online=False,
                farm=_es_farm(nm), nuevo=False,
                has_baseline=False, fecha_base='',
            )

    # Cruce con presencia semanal (horas online + sesiones) por uid o nombre
    pres = live_presence(ranking_dir, semana)
    pres_by_uid = {str(s.get('uid') or ''): s for s in pres.values()
                   if s.get('uid')}
    pres_by_key = {_norm_key(nm): s for nm, s in pres.items()}
    for r in by_key.values():
        ps = (pres_by_uid.get(str(r.get('uid') or ''))
              if r.get('uid') else None) or pres_by_key.get(_norm_key(r['nombre']))
        if ps:
            r['min_sem'] = int(ps.get('min_sem') or 0)
            r['sesiones'] = int(ps.get('sesiones') or 0)
            if ps.get('estado') == 'on':
                r['online'] = True
                r['dias_off'] = 0
        else:
            r['min_sem'] = 0
            r['sesiones'] = 0
        r['horas_sem'] = round(r['min_sem'] / 60.0, 1)

    rows = list(by_key.values())

    # 1) Formula esfuerzo HQ (preservada para CSV y compatibilidad):
    #    raw = (kills + 4weeks_vs + weekly_vs + weekly_contrib) * HQ_level
    pk = _rank_pts_100(rows, 'matanzas')
    p4 = _rank_pts_100(rows, 'vs_4w')
    p1 = _rank_pts_100(rows, 'vs_sem')
    pc = _rank_pts_100(rows, 'contrib_sem')
    max_raw = 0.0
    for r in rows:
        nm = r['nombre']
        r['pts_kills'] = pk.get(nm, 1.0)
        r['pts_vs4w'] = p4.get(nm, 1.0)
        r['pts_vs1w'] = p1.get(nm, 1.0)
        r['pts_contrib'] = pc.get(nm, 1.0)
        hq = r['nivel'] if r['nivel'] > 0 else 1
        raw = round(
            (r['pts_kills'] + r['pts_vs4w']
             + r['pts_vs1w'] + r['pts_contrib']) * hq, 1)
        r['score_raw'] = raw
        if raw > max_raw:
            max_raw = raw
        r['vs_4w_wks'] = nw4
    for r in rows:
        r['score_hq'] = (round(r['score_raw'] * 100.0 / max_raw, 1)
                         if max_raw > 0 else 0.0)

    # 2) Formula Seguimiento General (0..100) — "te conectas, pero que hiciste?"
    #    Percentiles sobre principales (excluye granjas de la curva).
    #    Bloques de produccion (85 pts):
    #      VS sem (25) + VS 4sem (5) + Contrib sem (22) + Contrib dia (8)
    #      + Combate dKills (15) + Progreso dPoder (10)
    #    Actividad efectiva (15 pts):
    #      presencia_0_100 * (produccion_0_100 / 100) -> conectarse SIN
    #      produccion suma 0 puntos.
    pool = [r for r in rows if not r['farm']] or rows
    has_vs = any(r['vs_sem'] > 0 for r in pool)
    has_vs4 = any(r['vs_4w'] > 0 for r in pool)
    has_csem = any(r['contrib_sem'] > 0 for r in pool)
    has_cdia = any(r['contrib_dia'] > 0 for r in pool)
    use_dkills = has_baseline and any(r['delta_kills'] > 0 for r in pool)
    use_dpoder = has_baseline and any(r['delta_poder'] != 0 for r in pool)
    # Con baseline activo, si nadie hizo kills en el periodo (dias pacificos),
    # redistribuir ese peso a VS/Contrib/dPoder en vez de premiar kills viejos.
    has_kills = use_dkills or (not has_baseline
                               and any(r['matanzas'] > 0 for r in pool))
    has_poder = use_dpoder or (not has_baseline
                               and any(r['poder'] > 0 for r in pool))
    has_pres = any(r['min_sem'] > 0 for r in rows)

    g_vs = _pct_against_pool(rows, pool, 'vs_sem') if has_vs else {}
    g_vs4 = _pct_against_pool(rows, pool, 'vs_4w') if has_vs4 else {}
    g_csem = _pct_against_pool(rows, pool, 'contrib_sem') if has_csem else {}
    g_cdia = _pct_against_pool(rows, pool, 'contrib_dia') if has_cdia else {}
    g_kl = (_pct_against_pool(rows, pool, 'delta_kills') if use_dkills
            else (_pct_against_pool(rows, pool, 'matanzas') if has_kills else {}))
    g_pw = (_pct_against_pool(rows, pool, 'delta_poder') if use_dpoder
            else (_pct_against_pool(rows, pool, 'poder') if has_poder else {}))

    w_prod_total = (
        (25.0 if has_vs else 0.0)
        + (5.0 if has_vs4 else 0.0)
        + (22.0 if has_csem else 0.0)
        + (8.0 if has_cdia else 0.0)
        + (15.0 if has_kills else 0.0)
        + (10.0 if has_poder else 0.0)
    )

    for r in rows:
        nm = r['nombre']
        p_vs = g_vs.get(nm, 0.0)
        p_vs4 = g_vs4.get(nm, 0.0)
        p_cs = g_csem.get(nm, 0.0)
        p_cd = g_cdia.get(nm, 0.0)
        p_kl = g_kl.get(nm, 0.0)
        p_pw = g_pw.get(nm, 0.0)
        # No penalizar perdida de poder si hubo combate/aporte (quemada en guerra)
        if use_dpoder and r['delta_poder'] < 0 and (
                r['delta_kills'] > 0 or p_vs >= 40.0 or p_cs >= 50.0):
            p_pw = 50.0

        prod_pts = (
            (25.0 * p_vs / 100.0 if has_vs else 0.0)
            + (5.0 * p_vs4 / 100.0 if has_vs4 else 0.0)
            + (22.0 * p_cs / 100.0 if has_csem else 0.0)
            + (8.0 * p_cd / 100.0 if has_cdia else 0.0)
            + (15.0 * p_kl / 100.0 if has_kills else 0.0)
            + (10.0 * p_pw / 100.0 if has_poder else 0.0)
        )
        prod_100 = (prod_pts * 100.0 / w_prod_total) if w_prod_total > 0 else 0.0
        r['prod'] = round(prod_100, 1)

        # Presencia (0..100) modulada por produccion real
        doff = r['dias_off']
        msem = r['min_sem']
        if r['online'] or (has_pres and msem >= 120) or doff == 0:
            act_raw = 100.0
        elif (has_pres and msem >= 30) or doff == 1:
            act_raw = 60.0
        elif doff == 2:
            act_raw = 25.0
        else:
            act_raw = 0.0
        act_eff = act_raw * (prod_100 / 100.0)

        sc_gen = round(prod_100 * 0.85 + act_eff * 0.15, 1)
        r['score_gen'] = sc_gen
        r['score'] = sc_gen

        # Motivo de perdida de poder (para filtro "Perdida de poder")
        if has_baseline and not r['nuevo'] and r['delta_poder'] < 0:
            r['motivo_poder'] = ('guerra' if (r['delta_kills'] > 0
                                              or prod_100 >= 30.0)
                                 else 'abandono')
        else:
            r['motivo_poder'] = ''

        # Diagnostico automatico de estado
        connected = (r['online'] or r['sesiones'] >= 1
                     or msem >= 15 or doff == 0)
        if r['farm']:
            est = 'farm'
        elif r['nuevo']:
            est = 'nuevo'
        elif doff >= 3 or (prod_100 < 10.0 and msem == 0 and doff >= 2):
            est = 'inactivo'
        elif connected and (
            (prod_100 < 25.0 and r['vs_sem'] < 200_000
             and r['contrib_sem'] < 4_000 and r['delta_kills'] == 0)
            or (msem >= 180 and prod_100 < 25.0 and r['vs_sem'] < 1_000_000)
        ):
            est = 'sin_aporte'
        elif sc_gen >= 75.0:
            est = 'elite'
        elif sc_gen >= 55.0 and 0 < msem <= 180:
            est = 'eficiente'
        elif sc_gen >= 50.0:
            est = 'activo'
        else:
            est = 'medio'
        r['estado_key'] = est
        r['estado_lbl'] = _estado_label(est)

    return fecha, rows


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
        cards.pack(fill='x', padx=10, pady=10)
        self.card_game = self._card(cards, 0, 0, _('🎮 JUEGO'))
        self.card_watch = self._card(cards, 0, 1, '🤖 WATCH (bot)')
        self.card_ally = self._card(cards, 1, 0, _('🛡️ ALIANZA'))
        self.card_me = self._card(cards, 1, 1, _('👤 JUGADOR'))
        self.card_online = self._card(cards, 2, 0, _('👥 MIEMBROS ONLINE'))
        self.card_vs = self._card(cards, 2, 1, _('⚔ VS HOY'))
        self.card_last = self._card(cards, 3, 0, _('📋 ÚLTIMA ACTIVIDAD'), span=2)

        info = ttk.LabelFrame(f, text=_('Qué hace el bot ahora'))
        info.pack(fill='both', expand=True, padx=10, pady=(0, 10))
        self.lbl_info = tk.Label(info, justify='left', anchor='nw',
                                 font=('Segoe UI', 9), bg='#2c313a',
                                 fg='#abb2bf', padx=10, pady=8)
        self.lbl_info.pack(fill='both', expand=True)
        self._info_text = _(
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
                       bg='#2c313a', fg='#98c379', padx=8, pady=6)
        val.pack(fill='both', expand=True)
        return val

    # ================= TAB ACTIVIDAD (vivo) =================
    def _tab_actividad(self, nb):
        f = ttk.Frame(nb)
        nb.add(f, text=_('  👥 Actividad  '))
        top = ttk.Frame(f)
        top.pack(fill='x', padx=10, pady=8)
        self.lbl_act = ttk.Label(top, text=_('cargando…'), foreground='#7f848e')
        self.lbl_act.pack(side='left')
        ttk.Button(top, text=_('Actualizar'),
                   command=self._load_activity).pack(side='right')
        cols = [('pos', '#', 34), ('nombre', _('Jugador'), 170),
                ('estado', _('Estado'), 60), ('min_hoy', _('Min hoy'), 70),
                ('min_sem', _('Min sem'), 70), ('vs', _('VS sem'), 90)]
        self.tv_act = self._tree(f, cols)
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

    def _load_activity(self):
        pres = live_presence(RANK)
        vs = live_vs(RANK)
        on = sum(1 for s in pres.values() if s['estado'] == 'on')
        min_hoy = sum(s['min_hoy'] for s in pres.values())
        self.lbl_act.config(
            text=_('%d online ahora · %.1fh hoy entre todos · datos vivos '
                   '(presencia_log + vs/)') % (on, min_hoy / 60))
        rows = []
        for n, s in pres.items():
            rows.append(dict(vals=(0, n,
                                   _('EN LÍNEA') if s['estado'] == 'on' else 'off',
                                   s['min_hoy'], s['min_sem'],
                                   format(vs.get(n, 0), ',')),
                             sort=(s['min_sem'], vs.get(n, 0))))
        rows.sort(key=lambda r: (-r['sort'][0], -r['sort'][1]))
        self.tv_act.delete(*self.tv_act.get_children())
        for i, r in enumerate(rows, 1):
            v = list(r['vals']); v[0] = i
            tag = 'on' if r['vals'][2] == _('EN LÍNEA') else 'off'
            self.tv_act.insert('', 'end', values=tuple(v), tags=(tag,))

    def _load_activity_images(self):
        self.img_act.load([
            (os.path.join(RANK, 'presencia.png'),
             _('PRESENCIA — mapa día × hora (reporte semanal)')),
            (os.path.join(RANK, 'actividad.png'),
             _('ACTIVIDAD — análisis semanal (reporte)')),
        ])

    # ================= TAB INFORMES (seguimiento general + filtro) =================
    INF_COLS = [('pos', '#', 32),
                ('nombre', _('Jugador'), 135),
                ('rango', _('Rango'), 48),
                ('nivel', 'HQ', 34),
                ('estado_lbl', _('Estado'), 88),
                ('score', _('Score'), 52),
                ('min_sem', _('Horas'), 52),
                ('delta_poder', _('ΔPoder'), 72),
                ('delta_kills', _('ΔKills'), 66),
                ('contrib_sem', _('Contrib.'), 76),
                ('vs_sem', _('VS sem'), 80),
                ('dias_off', _('Off'), 38)]

    INF_FILTERS = [
        ('todos', _('Todos')),
        ('sin_aporte', _('Sin aporte')),
        ('perdida_poder', _('Pérdida de poder')),
        ('activos', _('Élite / Activos')),
        ('inactivo', _('Inactivos')),
        ('nuevo', _('Nuevos')),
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

        self.tv_bm = ttk.Treeview(sec, show='headings', height=10)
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

    def _fmt_delta_poder(self, r):
        if not r.get('has_baseline') or r.get('nuevo'):
            return '—'
        v = int(r.get('delta_poder') or 0)
        if v == 0:
            return '0'
        if abs(v) >= 1_000_000:
            return '%+.1fM' % (v / 1e6)
        if abs(v) >= 1_000:
            return '%+.0fK' % (v / 1e3)
        return '%+d' % v

    def _fmt_delta_kills(self, r):
        if not r.get('has_baseline') or r.get('nuevo'):
            return '—'
        v = int(r.get('delta_kills') or 0)
        if v == 0:
            return '0'
        return ('+%s' % format(v, ',')) if v > 0 else format(v, ',')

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
            if fk == 'sin_aporte':
                return r.get('estado_key') == 'sin_aporte'
            if fk == 'perdida_poder':
                return (r.get('has_baseline') and not r.get('nuevo')
                        and int(r.get('delta_poder') or 0) < 0)
            if fk == 'activos':
                return r.get('estado_key') in ('elite', 'eficiente', 'activo')
            if fk == 'inactivo':
                return r.get('estado_key') == 'inactivo'
            if fk == 'nuevo':
                return r.get('estado_key') == 'nuevo'
            return True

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
                    self._fmt_delta_poder(r),
                    self._fmt_delta_kills(r),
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
                           '#c678dd')
        self._set_card(self.card_online,
                       str(self._online) if self._online is not None else '—',
                       '#61afef')
        self._set_card(self.card_vs,
                       format(self._vs, ',') if self._vs is not None else '—',
                       '#e5c07b')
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
