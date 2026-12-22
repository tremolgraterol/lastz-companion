"""reports.py — Modelo de negocio de analitica e informes de alianza.

Sin dependencia de Tkinter ni Frida: calcula presencia semanal, puntos VS
(semanal y rolling 4 semanas), deltas Antes vs Ahora, score general
ponderado por actividad efectiva (0-100), score HQ y diagnostico de estado.
"""
import bisect
import collections
import csv
import datetime as dt
import glob
import os
import re
import time

from i18n import _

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


