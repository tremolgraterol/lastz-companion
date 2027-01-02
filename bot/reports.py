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


def _local_utc_offset():
    """Desplazamiento actual local - UTC (ej. -4h en UTC-4)."""
    try:
        off = dt.datetime.now().astimezone().utcoffset()
        return off if off is not None else dt.timedelta(0)
    except Exception:
        return dt.timedelta(0)


def _game_utc_offset():
    """Offset de Hora del Apocalipsis del juego respecto a UTC (default UTC-2,
    reset diario a las 02:00 UTC / 22:00 UTC-4)."""
    try:
        from config import CFG
        return dt.timedelta(hours=float(CFG.get('game_utc_offset', -2)))
    except Exception:
        return dt.timedelta(hours=-2)


def live_presence(ranking_dir, semana=None, fecha=None):
    """-> {nombre: {estado,min_hoy,min_sem,min_dia,sesiones,last,uid}} desde
    lastz.db (SQLite) con fallback a presencia_log.csv.

    estado='on' si su ultima sesion sigue abierta. min_hoy = minutos
    online hoy (dia del juego Apocalipsis UTC-2); min_sem = minutos en la
    ventana activa (semana ISO o dia `fecha` del juego convertido a hora
    local del PC); sesiones = numero de sesiones que tocaron esa ventana.
    """
    game_off = _game_utc_offset()
    game_shift = _local_utc_offset() - game_off
    hoy = (dt.datetime.now(dt.timezone.utc) + game_off).date()
    day_mode = False
    if fecha:
        try:
            d_obj = dt.date.fromisoformat(fecha)
            ini_sem = dt.datetime.combine(d_obj, dt.time.min) + game_shift
            fin_sem = ini_sem + dt.timedelta(days=1)
            day_mode = True
        except Exception:
            fecha = None
    if not day_mode:
        if semana:
            try:
                ini_sem = dt.datetime.fromisocalendar(
                    int(semana[:4]), int(semana[6:]), 1) + game_shift
            except Exception:
                iso = hoy.isocalendar()
                ini_sem = dt.datetime.fromisocalendar(
                    iso[0], iso[1], 1) + game_shift
        else:
            iso = hoy.isocalendar()
            ini_sem = dt.datetime.fromisocalendar(
                iso[0], iso[1], 1) + game_shift
        fin_sem = ini_sem + dt.timedelta(days=7)
    ini_dia = dt.datetime.combine(hoy, dt.time.min) + game_shift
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

    # Agrupar snapshots 'base' de cada arranque del watch (oleadas <=15s):
    # si un jugador tenia sesion abierta antes de una oleada y NO aparece en
    # esa oleada, se desconecto mientras el watch estaba reiniciando -> cerrar
    # su sesion para evitar falsos "EN LINEA" y horas fantasma.
    base_evs = []
    for uid, evs in por_uid.items():
        for t, _, ev in evs:
            if ev == 'base':
                base_evs.append((t, uid))
    base_evs.sort()
    waves = []  # [(t_start, set_uids)]
    for t, uid in base_evs:
        if not waves or (t - waves[-1][0]).total_seconds() > 15:
            waves.append([t, {uid}])
        else:
            waves[-1][1].add(uid)

    out = {}
    for uid, evs in por_uid.items():
        evs.sort()
        nombre = evs[-1][1] or '?'
        last_real = evs[-1][0]
        # Mezclar eventos reales del uid con oleadas donde estuvo ausente
        stream = [(t, ev) for t, _, ev in evs]
        first_t = evs[0][0]
        for wt, wu in waves:
            if wt > first_t and uid not in wu:
                stream.append((wt, '__absent__'))
        stream.sort(key=lambda x: (x[0], 0 if x[1] != '__absent__' else 1))

        segs, abierto, last_seen = [], None, None
        for t, ev in stream:
            if ev in ('conecto', 'base'):
                if abierto is None:
                    abierto = t
                last_seen = t
            elif ev == 'desconecto' and abierto is not None:
                if t > abierto:
                    segs.append((abierto, t))
                abierto = None
            elif ev == '__absent__' and abierto is not None and last_seen is not None:
                if (t - last_seen).total_seconds() > 15:
                    # Tope 30m si el watch estuvo apagado horas: no inventar tiempo
                    t_end = min(t, last_seen + dt.timedelta(minutes=30))
                    if t_end > abierto:
                        segs.append((abierto, t_end))
                    abierto = None

        estado = 'off'
        segs_tot = list(segs)
        if abierto is not None:
            fin_ab = min(ahora, fin_sem)
            if abierto < fin_ab:
                segs.append((abierto, fin_ab))
            if abierto < ahora:
                segs_tot.append((abierto, ahora))
            estado = 'on'
        mh = ms = mtot = 0.0
        ses = 0
        for a, b in segs:
            mh += _ov(a, b, ini_dia, ahora)
            ov_s = _ov(a, b, ini_sem, fin_sem)
            if ov_s > 0:
                ms += ov_s
                ses += 1
        for a, b in segs_tot:
            mtot += max(0.0, (b - a).total_seconds() / 60.0)
        out[nombre] = dict(estado=estado, min_hoy=round(mh),
                           min_sem=round(ms),
                           min_dia=round(ms if day_mode else mh),
                           min_total=round(mtot),
                           sesiones=ses, ses_total=len(segs_tot),
                           last=last_real, uid=uid)
    return out


VS_DAY_SCHEDULE = {
    'es': {
        0: ('Lun', 'Día 1 · Vehículo', 'Vehículo', 'vehiculo'),
        1: ('Mar', 'Día 2 · Edificios', 'Edificios', 'edificios'),
        2: ('Mié', 'Día 3 · Ciencia', 'Ciencia', 'ciencia'),
        3: ('Jue', 'Día 4 · Héroes', 'Héroes', 'heroes'),
        4: ('Vie', 'Día 5 · Crecimiento', 'Crecimiento', 'crecimiento'),
        5: ('Sáb', 'Día 6 · Combate', 'Combate', 'combate'),
        6: ('Dom', 'Día 7 · Preparación', 'Preparación', 'prep'),
    },
    'en': {
        0: ('Mon', 'Day 1 · Vehicle', 'Vehicle', 'vehiculo'),
        1: ('Tue', 'Day 2 · Buildings', 'Buildings', 'edificios'),
        2: ('Wed', 'Day 3 · Science', 'Science', 'ciencia'),
        3: ('Thu', 'Day 4 · Heroes', 'Heroes', 'heroes'),
        4: ('Fri', 'Day 5 · Growth', 'Growth', 'crecimiento'),
        5: ('Sat', 'Day 6 · Combat', 'Combat', 'combate'),
        6: ('Sun', 'Day 7 · Prep', 'Prep', 'prep'),
    },
}


def day_activity_info(fecha, lang='es'):
    """Metadata de actividad especifica del juego (Duelo VS / Preparacion)
    para una fecha 'YYYY-MM-DD'."""
    d = dt.date.fromisoformat(fecha)
    wd = d.weekday()
    tbl = VS_DAY_SCHEDULE.get('en' if lang == 'en' else 'es', VS_DAY_SCHEDULE['es'])
    day_short, title, theme, slug = tbl[wd]
    return dict(
        fecha=fecha,
        mmdd=fecha[5:],
        weekday=wd,
        day_short=day_short,
        title=title,
        theme=theme,
        slug=slug,
    )


def week_days_schedule(ranking_dir, semana, lang='es'):
    """Devuelve los 7 dias (Lun..Dom) de la semana ISO `semana` con su
    actividad especifica y banderas reales de datos disponibles en DB/CSV."""
    try:
        ini = dt.date.fromisocalendar(int(semana[:4]), int(semana[6:]), 1)
    except Exception:
        iso = dt.date.today().isocalendar()
        ini = dt.date.fromisocalendar(iso[0], iso[1], 1)
        semana = '%04d-W%02d' % (iso[0], iso[1])

    db_days = {}
    try:
        import db as _db
        db_days = _db.available_days_for_week(ranking_dir, semana)
    except Exception:
        db_days = {}

    # Fallback CSVs si no estuvieran aun en SQLite
    vdir = os.path.join(ranking_dir, 'vs', semana)
    for f in glob.glob(os.path.join(vdir, '*.csv')):
        bn = os.path.basename(f)
        if bn == 'resumen.json':
            continue
        dia, _, tema = bn[:-4].partition('_')
        if len(dia) == 10:
            slot = db_days.setdefault(
                dia, dict(vs=False, metrics=False, presence=False, tema=''))
            slot['vs'] = True
            if tema and not slot['tema']:
                slot['tema'] = tema
    for k in range(7):
        fd = (ini + dt.timedelta(days=k)).isoformat()
        hdir = os.path.join(ranking_dir, 'historial', fd)
        if os.path.isdir(hdir) and any(
                os.path.exists(os.path.join(hdir, fn))
                for fn in ('poder.csv', 'matanzas.csv', 'diario.csv', 'semanal.csv')):
            slot = db_days.setdefault(
                fd, dict(vs=False, metrics=False, presence=False, tema=''))
            slot['metrics'] = True

    out = []
    for k in range(7):
        fd = (ini + dt.timedelta(days=k)).isoformat()
        meta = day_activity_info(fd, lang=lang)
        st = db_days.get(fd) or {}
        has_vs = bool(st.get('vs'))
        has_m = bool(st.get('metrics'))
        has_p = bool(st.get('presence'))
        has_data = has_vs or has_m or has_p
        base_lbl = '%s %s · %s' % (meta['day_short'], meta['mmdd'], meta['theme'])
        lbl = base_lbl if has_data else ('%s (—)' % base_lbl)
        meta.update(
            has_vs=has_vs,
            has_metrics=has_m,
            has_presence=has_p,
            has_data=has_data,
            db_tema=st.get('tema') or '',
            label=lbl,
        )
        out.append(meta)
    return out


def live_vs_day(ranking_dir, fecha):
    """-> ({nombre: score}, tema, mia_total, rival_total) para el dia exacto
    `fecha` ('YYYY-MM-DD'). Fuente: lastz.db; fallback a ranking/vs/<sem>/*.csv."""
    try:
        import db as _db
        sc, tema, mtot, rtot = _db.vs_scores_for_day(ranking_dir, fecha)
        if sc or mtot or rtot:
            return sc, tema, mtot, rtot
    except Exception:
        pass
    try:
        iso = dt.date.fromisoformat(fecha).isocalendar()
        semana = '%04d-W%02d' % (iso[0], iso[1])
    except Exception:
        return {}, '', 0, 0
    vdir = os.path.join(ranking_dir, 'vs', semana)
    files = sorted(
        f for f in glob.glob(os.path.join(vdir, '%s_*.csv' % fecha))
        if os.path.basename(f) != 'resumen.json'
    )
    if not files:
        return {}, '', 0, 0
    fpath = files[-1]
    _, _, tema = os.path.basename(fpath)[:-4].partition('_')
    tot = {}
    rtot = 0
    try:
        with open(fpath, encoding='utf-8-sig') as _f:
            for r in csv.DictReader(_f):
                al = (r.get('alianza') or '').strip().lower()
                val = int(re.sub(r'\D', '', r.get('score') or '0') or 0)
                if al == 'mia':
                    tot[r['nombre']] = val
                elif al == 'rival':
                    rtot += val
    except Exception:
        return {}, '', 0, 0
    return tot, tema, sum(tot.values()), rtot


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


def live_vs_today(ranking_dir, fecha=None):
    """Ranking VS del dia (`fecha` o ultimo dia de la semana ISO actual).
    Fuente: lastz.db; fallback a ranking/vs/<semana>/*.csv."""
    try:
        import db as _db
        res = _db.vs_today(ranking_dir, fecha)
        if res is not None:
            return res
    except Exception:
        pass
    iso = dt.date.today().isocalendar()
    semana = '%04d-W%02d' % (iso[0], iso[1])
    vdir = os.path.join(ranking_dir, 'vs', semana)
    files = sorted(f for f in glob.glob(os.path.join(vdir, '*.csv'))
                   if os.path.basename(f) != 'resumen.json')
    if fecha:
        files = [f for f in files if os.path.basename(f).startswith(fecha)]
    if not files:
        return None
    fpath = files[-1]
    fname = os.path.basename(fpath)[:-4]
    dia, _, tema = fname.partition('_')
    mia, rival = [], []
    try:
        with open(fpath, encoding='utf-8-sig') as _f:
            for r in csv.DictReader(_f):
                al = (r.get('alianza') or '').strip().lower()
                sc = int(re.sub(r'\D', '', r.get('score') or '0') or 0)
                try:
                    pos = int(r.get('pos') or 0)
                except ValueError:
                    pos = 0
                item = (pos, r.get('nombre') or '?', sc)
                if al == 'mia':
                    mia.append(item)
                elif al == 'rival':
                    rival.append(item)
    except Exception:
        return None
    mia.sort(key=lambda x: (-x[2], x[0]))
    rival.sort(key=lambda x: (-x[2], x[0]))
    return dict(
        dia=dia, tema=tema, ts='',
        mia=mia, rival=rival,
        mia_total=sum(x[2] for x in mia),
        rival_total=sum(x[2] for x in rival),
    )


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


def _row_id(uid, nombre):
    """Clave unica de miembro: usa uid real cuando existe para evitar que dos
    jugadores distintos cuyo nombre solo difiere en espacios (ej. 'Alpha One'
    vs 'AlphaOne') colisionen al normalizar con _norm_key()."""
    u = str(uid or '').strip()
    if u and not u.startswith('csv:'):
        return 'uid:' + u
    return 'nk:' + _norm_key(nombre)


def _build_name_lookup(by_key):
    """Indice auxiliar (exacto -> casefold -> norm_key) sobre `by_key` para
    cruzar nombres de VS/CSV/presencia sin perder miembros con nombres similares."""
    exact, lower, norm = {}, {}, {}
    for row in by_key.values():
        nm = (row.get('nombre') or '').strip()
        if not nm:
            continue
        exact.setdefault(nm, row)
        lower.setdefault(nm.lower(), row)
        nk = _norm_key(nm)
        if nk:
            norm.setdefault(nk, []).append(row)
    return exact, lower, norm


def _find_by_name(lookup, nm):
    exact, lower, norm = lookup
    s = (nm or '').strip()
    if not s:
        return None
    if s in exact:
        return exact[s]
    sl = s.lower()
    if sl in lower:
        return lower[sl]
    cands = norm.get(_norm_key(s)) or []
    return cands[0] if len(cands) == 1 else None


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
    'sin_aporte': 5, 'inactivo': 6, 'nuevo': 7, 'farm': 8, 'ex': 9,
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
        'ex': _('Ex-miembro'),
    }.get(key, key or '—')


def live_report(ranking_dir, semana=None, fecha=None):
    """Reporte unificado de seguimiento general para la semana ISO indicada
    (consolidado semanal cuando `fecha` es None) o para un dia especifico de
    la semana (`fecha='YYYY-MM-DD'`, con sus actividades VS, contribucion
    diaria, presencia del dia y deltas vs dia anterior).
    Fuente: SQLite (member_metrics + vs_snapshots + presence_events),
    con fallback a ranking/historial/<fecha>/*.csv + miembros_todos.csv."""
    day_mode = bool(fecha)
    if day_mode:
        try:
            d_obj = dt.date.fromisoformat(fecha)
            if not semana:
                iso_d = d_obj.isocalendar()
                semana = '%04d-W%02d' % (iso_d[0], iso_d[1])
        except Exception:
            day_mode = False
            fecha = None
    if not semana:
        iso = dt.date.today().isocalendar()
        semana = '%04d-W%02d' % (iso[0], iso[1])

    rep_fecha, metrics = None, []
    fecha_base, base_metrics = None, []
    has_day_metrics = False
    roster_fallback = False
    vs_day_map, vs_day_tema, vs_day_team, vs_day_rival = {}, '', 0, 0

    if day_mode:
        try:
            import db as _db
            rep_fecha, metrics = _db.member_metrics_for_day(ranking_dir, fecha)
            if rep_fecha and metrics:
                has_day_metrics = True
                fecha_base, base_metrics = _db.member_metrics_baseline_for_day(
                    ranking_dir, fecha)
        except Exception:
            rep_fecha, metrics = None, []
            fecha_base, base_metrics = None, []
        vs_day_map, vs_day_tema, vs_day_team, vs_day_rival = live_vs_day(
            ranking_dir, fecha)
    else:
        try:
            import db as _db
            rep_fecha, metrics = _db.member_metrics_for_week(ranking_dir, semana)
            if rep_fecha:
                fecha_base, base_metrics = _db.member_metrics_baseline_for_week(
                    ranking_dir, semana, rep_fecha)
        except Exception:
            rep_fecha, metrics = None, []
            fecha_base, base_metrics = None, []

    base_by_uid = {}
    base_by_key = {}
    for bm in base_metrics:
        u = str(bm.get('uid') or '')
        if u and not u.startswith('csv:'):
            base_by_uid[u] = bm
        base_by_key[_norm_key(bm.get('nombre') or '')] = bm
    has_baseline = bool(base_metrics)

    today_iso = dt.date.today().isoformat()
    if day_mode and fecha < today_iso:
        try:
            ref_s = dt.datetime.combine(
                dt.date.fromisoformat(fecha), dt.time(23, 59, 59)).timestamp()
        except Exception:
            ref_s = time.time()
    else:
        ref_s = time.time()
    by_key = {}

    if metrics:
        for m in metrics:
            nm = m.get('nombre') or '?'
            uid = str(m.get('uid') or '')
            kk = _norm_key(nm)
            rk = _row_id(uid, nm)
            on = bool(m.get('online'))
            off_ms = int(m.get('offline_ms') or 0)
            m_ref_s = ref_s
            if day_mode and fecha < today_iso and m.get('ts'):
                try:
                    m_ref_s = dt.datetime.fromisoformat(m['ts']).timestamp()
                except Exception:
                    pass
            if on:
                doff = 0
            elif off_ms > 0:
                doff = int(max(0, m_ref_s - off_ms / 1000.0) // 86400)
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
            by_key[rk] = dict(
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
                vs_dia=0,
                dias_off=doff,
                online=on,
                farm=_es_farm(nm),
                nuevo=nuevo,
                has_baseline=has_baseline,
                fecha_base=fecha_base or '',
            )
    elif day_mode:
        # Dia sin snapshot en SQLite: probar historial/<fecha>/ CSV primero
        hdir = os.path.join(ranking_dir, 'historial', fecha)
        if os.path.isdir(hdir):
            def _csv_day(path):
                out = {}
                if not os.path.exists(path):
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

            m_pow = _csv_day(os.path.join(hdir, 'poder.csv'))
            m_kil = _csv_day(os.path.join(hdir, 'matanzas.csv'))
            m_sem = _csv_day(os.path.join(hdir, 'semanal.csv'))
            m_dia = _csv_day(os.path.join(hdir, 'diario.csv'))
            if m_pow or m_kil or m_sem or m_dia:
                rep_fecha = fecha
                has_day_metrics = True
                for src, field in ((m_pow, 'poder'), (m_kil, 'matanzas'),
                                   (m_sem, 'contrib_sem'), (m_dia, 'contrib_dia')):
                    for kk, (nm, val) in src.items():
                        row = by_key.setdefault(kk, dict(
                            uid='', nombre=nm, rango=0, nivel=0,
                            poder=0, poder_antes=0, delta_poder=0,
                            matanzas=0, kills_antes=0, delta_kills=0,
                            contrib_sem=0, contrib_dia=0, vs_sem=0, vs_dia=0,
                            dias_off=0, online=False, farm=_es_farm(nm),
                            nuevo=False, has_baseline=False, fecha_base=''))
                        row[field] = val
        # Si el dia tiene VS o presencia pero no member_metrics propio, enriquecer
        # solo identidad/roster (sin atribuir deltas ni contribucion de otro dia)
        if not by_key:
            pres_probe = live_presence(ranking_dir, semana, fecha=fecha)
            has_day_pres = any(int(s.get('min_dia') or 0) > 0
                               for s in pres_probe.values())
            if not vs_day_map and not has_day_pres:
                return fecha, []
            ref_metrics = []
            try:
                import db as _db
                _, ref_metrics = _db.member_metrics_baseline_for_day(
                    ranking_dir, fecha, lookback_days=7)
                if not ref_metrics:
                    _, ref_metrics = _db.member_metrics_for_week(
                        ranking_dir, semana)
            except Exception:
                ref_metrics = []
            rep_fecha = fecha
            for m in ref_metrics:
                nm = m.get('nombre') or '?'
                uid = str(m.get('uid') or '')
                by_key[_row_id(uid, nm)] = dict(
                    uid=uid,
                    nombre=nm,
                    rango=int(m.get('rango') or 0),
                    nivel=int(m.get('nivel') or 0),
                    poder=int(m.get('poder') or 0),
                    poder_antes=0, delta_poder=0,
                    matanzas=int(m.get('matanzas') or 0),
                    kills_antes=0, delta_kills=0,
                    contrib_sem=0, contrib_dia=0,
                    vs_sem=0, vs_dia=0,
                    dias_off=0, online=False,
                    farm=_es_farm(nm), nuevo=False,
                    has_baseline=False, fecha_base='',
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
            rep_fecha = os.path.basename(hdir)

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
                            vs_sem=0, vs_dia=0,
                            dias_off=0 if on else _parse_off_days(conn),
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
                    contrib_sem=0, contrib_dia=0, vs_sem=0, vs_dia=0,
                    dias_off=0, online=False, farm=_es_farm(nm),
                    nuevo=False, has_baseline=False, fecha_base=''))
                row[field] = val

        # Si la nueva semana ISO acaba de arrancar (ej. cambio de semana UTC
        # antes del primer rank_snapshot), poblar el roster activo desde el
        # ultimo snapshot de los 7 dias previos para no mostrar '—' ni mezclar
        # ex-miembros de vs_4w.
        if not by_key and ini is not None:
            ref_metrics = []
            ref_fecha = None
            try:
                import db as _db
                ref_fecha, ref_metrics = _db.member_metrics_baseline_for_day(
                    ranking_dir, ini.isoformat(), lookback_days=7)
            except Exception:
                ref_metrics = []
            if ref_metrics:
                roster_fallback = True
                rep_fecha = ref_fecha
                for m in ref_metrics:
                    nm = m.get('nombre') or '?'
                    uid = str(m.get('uid') or '')
                    on = bool(m.get('online'))
                    off_ms = int(m.get('offline_ms') or 0)
                    if on:
                        doff = 0
                    elif off_ms > 0:
                        doff = int(max(0, ref_s - off_ms / 1000.0) // 86400)
                    else:
                        doff = 0
                    by_key[_row_id(uid, nm)] = dict(
                        uid=uid,
                        nombre=nm,
                        rango=int(m.get('rango') or 0),
                        nivel=int(m.get('nivel') or 0),
                        poder=int(m.get('poder') or 0),
                        poder_antes=0, delta_poder=0,
                        matanzas=int(m.get('matanzas') or 0),
                        kills_antes=0, delta_kills=0,
                        contrib_sem=0, contrib_dia=0,
                        vs_sem=0, vs_dia=0,
                        dias_off=doff, online=on,
                        farm=_es_farm(nm), nuevo=False,
                        has_baseline=False, fecha_base='',
                    )

    has_roster = bool(by_key)
    name_lkp = _build_name_lookup(by_key)
    vs = live_vs(ranking_dir, semana)
    for nm, sc in vs.items():
        row = _find_by_name(name_lkp, nm)
        if row is not None:
            row['vs_sem'] = int(sc or 0)
        elif not has_roster and not day_mode:
            kk = _row_id('', nm)
            by_key[kk] = dict(
                uid='', nombre=nm, rango=0, nivel=0,
                poder=0, poder_antes=0, delta_poder=0,
                matanzas=0, kills_antes=0, delta_kills=0,
                contrib_sem=0, contrib_dia=0, vs_sem=int(sc or 0),
                vs_dia=0, vs_4w=0, dias_off=0, online=False,
                farm=_es_farm(nm), nuevo=False,
                has_baseline=False, fecha_base='',
            )
            name_lkp = _build_name_lookup(by_key)

    if day_mode:
        for nm, sc in vs_day_map.items():
            row = _find_by_name(name_lkp, nm)
            if row is not None:
                row['vs_dia'] = int(sc or 0)
            elif not has_roster:
                kk = _row_id('', nm)
                by_key[kk] = dict(
                    uid='', nombre=nm, rango=0, nivel=0,
                    poder=0, poder_antes=0, delta_poder=0,
                    matanzas=0, kills_antes=0, delta_kills=0,
                    contrib_sem=0, contrib_dia=0, vs_sem=0,
                    vs_dia=int(sc or 0), vs_4w=0, dias_off=0,
                    online=False, farm=_es_farm(nm), nuevo=False,
                    has_baseline=False, fecha_base='',
                )
                name_lkp = _build_name_lookup(by_key)

    vs4, nw4 = live_vs_4w(ranking_dir, semana)
    for r in by_key.values():
        r.setdefault('vs_4w', 0)
        r.setdefault('vs_dia', 0)
    # vs_4w abarca 4 semanas (puede incluir ex-miembros): SOLO enriquecer
    # filas existentes, nunca crear miembros activos fantasma.
    for nm, sc in vs4.items():
        row = _find_by_name(name_lkp, nm)
        if row is not None:
            row['vs_4w'] = int(sc or 0)

    # Cruce con presencia del periodo (semana o dia exacto) por uid o nombre
    pres = live_presence(ranking_dir, semana, fecha=fecha if day_mode else None)
    pres_by_uid = {str(s.get('uid') or ''): s for s in pres.values()
                   if s.get('uid')}
    pres_by_exact = {nm.strip(): s for nm, s in pres.items()}
    pres_by_key = {_norm_key(nm): s for nm, s in pres.items()}
    is_today_view = (not day_mode) or (fecha == today_iso)
    for r in by_key.values():
        ps = ((pres_by_uid.get(str(r.get('uid') or ''))
               if r.get('uid') else None)
              or pres_by_exact.get((r['nombre'] or '').strip())
              or pres_by_key.get(_norm_key(r['nombre'])))
        if ps:
            m_win = int(ps.get('min_dia' if day_mode else 'min_sem') or 0)
            r['min_sem'] = m_win
            r['min_dia'] = m_win if day_mode else int(ps.get('min_hoy') or 0)
            r['sesiones'] = int(ps.get('sesiones') or 0)
            if is_today_view and ps.get('estado') == 'on':
                r['online'] = True
                r['dias_off'] = 0
            elif day_mode and not is_today_view and m_win > 0:
                r['dias_off'] = 0
        else:
            r['min_sem'] = 0
            r['min_dia'] = 0
            r['sesiones'] = 0
        r['horas_sem'] = round(r['min_sem'] / 60.0, 1)
        r['horas_dia'] = round(r['min_dia'] / 60.0, 1)
        r['period_mode'] = 'day' if day_mode else 'week'
        r['period_fecha'] = fecha if day_mode else (rep_fecha or '')
        r['period_tema'] = vs_day_tema if day_mode else ''
        r['period_vs_team'] = vs_day_team if day_mode else 0
        r['period_vs_rival'] = vs_day_rival if day_mode else 0
        r['contrib_view'] = r['contrib_dia'] if day_mode else r['contrib_sem']
        r['vs_view'] = r['vs_dia'] if day_mode else r['vs_sem']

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
    pool = [r for r in rows if not r['farm']] or rows
    has_pres = any(r['min_sem'] > 0 for r in rows)

    if day_mode:
        # Modo diario: evalua exclusivamente el aporte del dia seleccionado
        # (VS del dia 35 + Contribucion diaria 25 + dKills 15 + dPoder 10 = 85%)
        # + Actividad efectiva del dia (15%).
        has_vs_d = any(r['vs_dia'] > 0 for r in pool)
        has_cdia = has_day_metrics and any(r['contrib_dia'] > 0 for r in pool)
        use_dkills = has_day_metrics and has_baseline and any(
            r['delta_kills'] > 0 for r in pool)
        use_dpoder = has_day_metrics and has_baseline and any(
            r['delta_poder'] != 0 for r in pool)

        g_vs = _pct_against_pool(rows, pool, 'vs_dia') if has_vs_d else {}
        g_cd = _pct_against_pool(rows, pool, 'contrib_dia') if has_cdia else {}
        g_kl = _pct_against_pool(rows, pool, 'delta_kills') if use_dkills else {}
        g_pw = _pct_against_pool(rows, pool, 'delta_poder') if use_dpoder else {}

        w_prod_total = (
            (35.0 if has_vs_d else 0.0)
            + (25.0 if has_cdia else 0.0)
            + (15.0 if use_dkills else 0.0)
            + (10.0 if use_dpoder else 0.0)
        )

        for r in rows:
            nm = r['nombre']
            p_vs = g_vs.get(nm, 0.0)
            p_cd = g_cd.get(nm, 0.0)
            p_kl = g_kl.get(nm, 0.0)
            p_pw = g_pw.get(nm, 0.0)
            if use_dpoder and r['delta_poder'] < 0 and (
                    r['delta_kills'] > 0 or p_vs >= 40.0 or p_cd >= 50.0):
                p_pw = 50.0

            prod_pts = (
                (35.0 * p_vs / 100.0 if has_vs_d else 0.0)
                + (25.0 * p_cd / 100.0 if has_cdia else 0.0)
                + (15.0 * p_kl / 100.0 if use_dkills else 0.0)
                + (10.0 * p_pw / 100.0 if use_dpoder else 0.0)
            )
            prod_100 = (prod_pts * 100.0 / w_prod_total) if w_prod_total > 0 else 0.0
            r['prod'] = round(prod_100, 1)

            doff = r['dias_off']
            mdia = r['min_dia']
            if (is_today_view and r['online']) or (has_pres and mdia >= 30):
                act_raw = 100.0
            elif (has_pres and (mdia >= 10 or r['sesiones'] >= 1)):
                act_raw = 60.0
            elif not has_pres:
                act_raw = 100.0 if doff == 0 else (60.0 if doff == 1 else (25.0 if doff == 2 else 0.0))
            else:
                act_raw = 0.0
            act_eff = act_raw * (prod_100 / 100.0)

            sc_gen = round(prod_100 * 0.85 + act_eff * 0.15, 1)
            r['score_gen'] = sc_gen
            r['score'] = sc_gen

            if has_day_metrics and has_baseline and not r['nuevo'] and r['delta_poder'] < 0:
                r['motivo_poder'] = ('guerra' if (r['delta_kills'] > 0
                                                  or prod_100 >= 30.0)
                                     else 'abandono')
            else:
                r['motivo_poder'] = ''

            connected = ((is_today_view and r['online']) or r['sesiones'] >= 1
                         or mdia >= 10 or (not has_pres and doff == 0))
            if r['farm']:
                est = 'farm'
            elif r['nuevo']:
                est = 'nuevo'
            elif has_day_metrics and (doff >= 3 or (prod_100 < 10.0 and mdia == 0 and doff >= 2)):
                est = 'inactivo'
            elif connected and w_prod_total > 0 and (
                prod_100 < 25.0 and r['vs_dia'] < 50_000
                and r['contrib_dia'] < 1_000 and r['delta_kills'] == 0
            ):
                est = 'sin_aporte'
            elif sc_gen >= 75.0:
                est = 'elite'
            elif sc_gen >= 55.0 and 0 < mdia <= 60:
                est = 'eficiente'
            elif sc_gen >= 50.0:
                est = 'activo'
            else:
                est = 'medio'
            r['estado_key'] = est
            r['estado_lbl'] = _estado_label(est)
        return rep_fecha or fecha, rows

    # Modo consolidado semanal (original):
    #    Bloques de produccion (85 pts):
    #      VS sem (25) + VS 4sem (5) + Contrib sem (22) + Contrib dia (8)
    #      + Combate dKills (15) + Progreso dPoder (10)
    #    Actividad efectiva (15 pts):
    #      presencia_0_100 * (produccion_0_100 / 100) -> conectarse SIN
    #      produccion suma 0 puntos.
    has_vs = any(r['vs_sem'] > 0 for r in pool)
    has_vs4 = any(r['vs_4w'] > 0 for r in pool)
    has_csem = any(r['contrib_sem'] > 0 for r in pool)
    has_cdia = any(r['contrib_dia'] > 0 for r in pool)
    use_dkills = has_baseline and any(r['delta_kills'] > 0 for r in pool)
    use_dpoder = has_baseline and any(r['delta_poder'] != 0 for r in pool)
    # Con baseline activo, si nadie hizo kills en el periodo (dias pacificos),
    # redistribuir ese peso a VS/Contrib/dPoder en vez de premiar kills viejos.
    # Si el roster viene de fallback de la semana previa (sin snapshot propio
    # de la semana nueva), tampoco puntuar por poder/kills acumulados historicos.
    has_kills = use_dkills or (not has_baseline and not roster_fallback
                               and any(r['matanzas'] > 0 for r in pool))
    has_poder = use_dpoder or (not has_baseline and not roster_fallback
                               and any(r['poder'] > 0 for r in pool))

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

    return rep_fecha, rows


def former_members_report(ranking_dir):
    """Lista consultable de ex-miembros con su ultimo snapshot guardado en
    SQLite + total VS de su ultima semana ISO + ubicacion actual (si existe)."""
    try:
        import db as _db
        raw = _db.former_members(ranking_dir)
        locs = _db.former_locations(ranking_dir)
    except Exception:
        raw, locs = [], {}
    if not raw:
        return []
    vs_cache = {}
    out = []
    for m in raw:
        f = m.get('fecha') or ''
        sem = ''
        try:
            iso = dt.date.fromisoformat(f).isocalendar()
            sem = '%04d-W%02d' % (iso[0], iso[1])
        except Exception:
            sem = ''
        if sem and sem not in vs_cache:
            vs_cache[sem] = live_vs(ranking_dir, sem)
        vs_map = vs_cache.get(sem, {})
        nm = m.get('nombre') or '?'
        nk = _norm_key(nm)
        vs_val = 0
        for vnm, vsc in vs_map.items():
            if _norm_key(vnm) == nk:
                vs_val = int(vsc or 0)
                break
        off_ms = int(m.get('offline_ms') or 0)
        last_conn = ''
        if off_ms > 0:
            try:
                last_conn = dt.datetime.fromtimestamp(
                    off_ms / 1000.0).strftime('%m-%d')
            except Exception:
                last_conn = ''
        tag_dt = f[5:] if len(f) >= 10 else f
        uid_s = str(m.get('uid') or '')
        loc = locs.get(uid_s) or {}
        cur_abbr = (loc.get('al_abbr') or '').strip()
        cur_aname = (loc.get('al_name') or '').strip()
        cur_name = (loc.get('nombre_now') or '').strip()
        cur_srv = int(loc.get('server_id') or 0)
        cur_ban = int(loc.get('ban_type') or 0)
        if cur_ban > 0:
            est_lbl = '%s · %s' % (_('Ex'), _('Baneado'))
        elif tag_dt:
            est_lbl = '%s (%s)' % (_('Ex'), tag_dt)
        else:
            est_lbl = _('Ex-miembro')
        out.append(dict(
            uid=uid_s,
            nombre=nm,
            rango=int(m.get('rango') or 0),
            nivel=int(m.get('nivel') or 0),
            poder=int(m.get('poder') or 0),
            poder_antes=0, delta_poder=0,
            matanzas=int(m.get('matanzas') or 0),
            kills_antes=0, delta_kills=0,
            contrib_sem=int(m.get('contrib_sem') or 0),
            contrib_dia=int(m.get('contrib_dia') or 0),
            vs_sem=vs_val, vs_4w=vs_val,
            min_sem=0, sesiones=0, horas_sem=0.0,
            dias_off=0, online=False,
            farm=_es_farm(nm), nuevo=False,
            has_baseline=False, fecha_base='',
            score=0.0, score_gen=0.0, score_hq=0.0, score_raw=0.0, prod=0.0,
            motivo_poder='',
            estado_key='ex',
            estado_lbl=est_lbl,
            last_fecha=f,
            last_conn=last_conn,
            cur_ally_abbr=cur_abbr,
            cur_ally_name=cur_aname,
            cur_name=cur_name,
            cur_server=cur_srv,
            cur_poder=int(loc.get('poder') or 0),
            cur_kills=int(loc.get('matanzas') or 0),
            cur_rank=int(loc.get('rango') or 0),
            cur_hq=int(loc.get('nivel') or 0),
            cur_ban=cur_ban,
            loc_ts=loc.get('ts') or '',
        ))
    return out


def player_detail(ranking_dir, row, lang='es'):
    """Construye la ficha detallada de un jugador (activo o ex-miembro)
    junto con su historial diario y textos listos para copiar."""
    en = (lang == 'en')
    nm = row.get('nombre') or '?'
    uid = row.get('uid') or ''
    tl = dict(uid='', metrics=[], vs=[], last_pres='')
    try:
        import db as _db
        tl = _db.member_timeline(ranking_dir, uid=uid, nombre=nm)
    except Exception:
        pass
    real_uid = tl.get('uid') or (uid if uid and not str(uid).startswith('csv:') else '')
    is_ex = (row.get('estado_key') == 'ex')
    rg = ('R%d' % row['rango']) if row.get('rango', 0) > 0 else '—'
    hq = ('HQ%d' % row['nivel']) if row.get('nivel', 0) > 0 else '—'
    est = row.get('estado_lbl') or '—'
    pw_s = _short_num(row.get('poder', 0)) if row.get('poder', 0) > 0 else '—'
    kl_s = format(int(row.get('matanzas') or 0), ',') if row.get('matanzas', 0) > 0 else '0'
    if row.get('has_baseline') and not row.get('nuevo'):
        if int(row.get('delta_poder') or 0) != 0:
            pw_s += ' (%s)' % _short_delta(row['delta_poder'])
        if int(row.get('delta_kills') or 0) > 0:
            kl_s += ' (%s)' % _short_delta(row['delta_kills'])
    is_day = (row.get('period_mode') == 'day')
    ct_raw = row.get('contrib_view', row.get('contrib_dia' if is_day else 'contrib_sem', 0))
    vs_raw = row.get('vs_view', row.get('vs_dia' if is_day else 'vs_sem', 0))
    ct_s = format(int(ct_raw or 0), ',') if ct_raw else '0'
    vs_s = format(int(vs_raw or 0), ',') if vs_raw else '0'
    sc_s = ('%.1f' % row.get('score', 0)) if (not is_ex and row.get('score', 0) > 0) else '—'
    hr_s = ('%.1fh' % row.get('horas_sem', 0.0)) if row.get('horas_sem', 0.0) > 0 else '—'
    vs_lbl_en = 'VS day' if is_day else 'VS wk'
    vs_lbl_es = 'VS día' if is_day else 'VS sem'

    if en:
        summary = (
            f"{nm} [{rg} · {hq}] {est} | Score {sc_s} | Hours {hr_s} | "
            f"Power {pw_s} | Kills {kl_s} | Contrib {ct_s} | {vs_lbl_en} {vs_s}"
        )
    else:
        summary = (
            f"{nm} [{rg} · {hq}] {est} | Score {sc_s} | Horas {hr_s} | "
            f"Poder {pw_s} | Matanzas {kl_s} | Contrib {ct_s} | {vs_lbl_es} {vs_s}"
        )
    if real_uid:
        summary += f" | UID {real_uid}"

    # Ubicacion actual en vivo (para ex-miembros con UID consultado)
    cur_loc = ''
    if is_ex:
        loc_ts = row.get('loc_ts') or ''
        c_abbr = (row.get('cur_ally_abbr') or '').strip()
        c_anm = (row.get('cur_ally_name') or '').strip()
        c_nm = (row.get('cur_name') or '').strip()
        c_srv = int(row.get('cur_server') or 0)
        c_pw = int(row.get('cur_poder') or 0)
        c_rg = int(row.get('cur_rank') or 0)
        c_hq = int(row.get('cur_hq') or 0)
        c_ban = int(row.get('cur_ban') or 0)
        if not loc_ts and real_uid:
            try:
                import db as _db
                loc = _db.former_locations(ranking_dir).get(real_uid) or {}
                loc_ts = loc.get('ts') or ''
                c_abbr = (loc.get('al_abbr') or '').strip()
                c_anm = (loc.get('al_name') or '').strip()
                c_nm = (loc.get('nombre_now') or '').strip()
                c_srv = int(loc.get('server_id') or 0)
                c_pw = int(loc.get('poder') or 0)
                c_rg = int(loc.get('rango') or 0)
                c_hq = int(loc.get('nivel') or 0)
                c_ban = int(loc.get('ban_type') or 0)
            except Exception:
                pass
        if loc_ts:
            if c_ban > 0:
                ally_txt = 'Banned' if en else 'Baneado'
            elif c_abbr:
                ally_txt = f"[{c_abbr}] {c_anm}".strip() if c_anm else f"[{c_abbr}]"
            else:
                ally_txt = 'No alliance' if en else 'Sin alianza'
            parts_l = [ally_txt]
            if c_rg > 0:
                parts_l.append(f"R{c_rg}")
            if c_hq > 0:
                parts_l.append(f"HQ{c_hq}")
            if c_pw > 0:
                parts_l.append(_short_num(c_pw))
            if c_srv > 0:
                parts_l.append(f"srv {c_srv}")
            if c_nm and _norm_key(c_nm) != _norm_key(nm):
                parts_l.append(('renamed → %s' if en else 'renombrado → %s') % c_nm)
            cur_loc = ' · '.join(parts_l)
            summary += (' | Now in: ' if en else ' | Ahora en: ') + cur_loc

    # Texto completo con historial para pegar en reportes/Discord
    lines = [summary]
    if tl.get('metrics'):
        lines.append('')
        lines.append('History (Date | Power | Kills | Contrib):' if en
                     else 'Historial (Fecha | Poder | Matanzas | Contrib):')
        for m in tl['metrics'][:10]:
            mpw = _short_num(m['poder']) if m['poder'] > 0 else '—'
            mkl = format(m['matanzas'], ',') if m['matanzas'] > 0 else '0'
            mct = format(m['contrib_sem'], ',') if m['contrib_sem'] > 0 else '0'
            lines.append(f"  {m['fecha']} | {mpw} | {mkl} | {mct}")
    if tl.get('vs'):
        lines.append('')
        lines.append('VS Duel History (Date | Theme | Score | Rank):' if en
                     else 'Historial VS (Fecha | Tema | Puntos | Pos):')
        for v in tl['vs'][:10]:
            vsc = format(v['score'], ',')
            vpos = f"#{v['pos']}" if v['pos'] > 0 else '—'
            lines.append(f"  {v['dia']} | {v['tema']} | {vsc} | {vpos}")

    return dict(
        nombre=nm,
        uid=real_uid,
        rango=rg,
        hq=hq,
        estado=est,
        is_ex=is_ex,
        score=sc_s,
        horas=hr_s,
        poder=pw_s,
        kills=kl_s,
        contrib=ct_s,
        vs_sem=vs_s,
        cur_location=cur_loc,
        last_pres=tl.get('last_pres') or '',
        metrics=tl.get('metrics') or [],
        vs=tl.get('vs') or [],
        summary=summary,
        full_text='\n'.join(lines),
    )


def report_kpi_counts(rows):
    """Conteos por estado y perdida de poder para la barra KPI de Informes."""
    rows = rows or []
    cnt = collections.Counter(r.get('estado_key') for r in rows)
    loss = sum(
        1 for r in rows
        if r.get('has_baseline') and not r.get('nuevo')
        and int(r.get('delta_poder') or 0) < 0
    )
    return dict(
        total=len(rows),
        principals=sum(1 for r in rows if not r.get('farm')),
        elite=cnt.get('elite', 0),
        eficiente=cnt.get('eficiente', 0),
        activo=cnt.get('activo', 0),
        medio=cnt.get('medio', 0),
        nuevo=cnt.get('nuevo', 0),
        sin_aporte=cnt.get('sin_aporte', 0),
        inactivo=cnt.get('inactivo', 0),
        farm=cnt.get('farm', 0),
        perdida_poder=loss,
    )


def _alliance_rank(rows, key_fn, target_norm):
    """Posicion 1-based dentro de la alianza (solo alianza, nunca global)."""
    if not rows or not target_norm:
        return 0, len(rows)
    ordered = sorted(rows, key=key_fn, reverse=True)
    for i, r in enumerate(ordered, 1):
        if _norm_key(r.get('nombre') or '') == target_norm:
            return i, len(ordered)
    return 0, len(ordered)


def player_kpis(ranking_dir, player_name, semana=None):
    """KPIs personales con posicion exacta DENTRO DE LA ALIANZA:
    VS hoy, VS semana, Score general, Poder (+delta), Matanzas (+delta) y
    Contribucion semanal/diaria."""
    tkey = _norm_key(player_name)
    fecha, rows = live_report(ranking_dir, semana)
    me_row = None
    if tkey:
        for r in rows:
            if _norm_key(r.get('nombre') or '') == tkey:
                me_row = r
                break

    # VS de hoy (posicion dentro de 'mia' = mi alianza)
    vt = live_vs_today(ranking_dir)
    vs_today = 0
    vs_today_rank = 0
    vs_today_n = 0
    vs_today_team = 0
    vs_today_rival = 0
    vs_today_tema = ''
    vs_today_dia = ''
    vs_today_top5 = []
    vs_is_settlement = False
    vs_week_summary = None
    if vt and vt.get('mia'):
        mia = sorted(vt['mia'], key=lambda x: (-int(x[2] or 0), int(x[0] or 0)))
        vs_today_n = len(mia)
        vs_today_team = int(vt.get('mia_total') or 0)
        vs_today_rival = int(vt.get('rival_total') or 0)
        vs_today_tema = (vt.get('tema') or '').strip()
        vs_today_dia = (vt.get('dia') or '').strip()
        vs_today_top5 = [
            (idx, nm, int(sc or 0))
            for idx, (_p, nm, sc) in enumerate(mia[:5], 1)
            if int(sc or 0) > 0
        ]
        # Domingo (prep) con 0 vs 0 = cierre/resultados de la semana (no hay duelo diario)
        is_sun = False
        if vs_today_dia:
            try:
                is_sun = (dt.date.fromisoformat(vs_today_dia).weekday() == 6)
            except Exception:
                is_sun = False
        if vs_today_team == 0 and vs_today_rival == 0 and (
                vs_today_tema.lower() == 'prep' or is_sun):
            vs_is_settlement = True
        if tkey:
            for idx, (_p, nm, sc) in enumerate(mia, 1):
                if _norm_key(nm) == tkey:
                    vs_today = int(sc or 0)
                    # Nunca asignar posicion arbitraria (ej. #40/98) cuando score == 0
                    vs_today_rank = idx if vs_today > 0 else 0
                    break

    sem_eff = semana
    if not sem_eff:
        ref_d = vs_today_dia or fecha or dt.date.today().isoformat()
        try:
            iso_r = dt.date.fromisoformat(ref_d).isocalendar()
            sem_eff = '%04d-W%02d' % (iso_r[0], iso_r[1])
        except Exception:
            sem_eff = None
    if sem_eff:
        try:
            import db as _db
            vs_week_summary = _db.vs_week_duel_summary(ranking_dir, sem_eff)
        except Exception:
            vs_week_summary = None

    counts = report_kpi_counts(rows)
    if not me_row:
        return dict(
            found=False, fecha=fecha or '', counts=counts,
            vs_today=vs_today, vs_today_rank=vs_today_rank, vs_today_n=vs_today_n,
            vs_today_team=vs_today_team, vs_today_rival=vs_today_rival,
            vs_today_tema=vs_today_tema, vs_today_dia=vs_today_dia,
            vs_today_top5=vs_today_top5,
            vs_is_settlement=vs_is_settlement,
            vs_week_summary=vs_week_summary,
        )

    principals = [r for r in rows if not r.get('farm')] or rows
    score_pool = rows if me_row.get('farm') else principals

    vs_sem_rk, vs_sem_n = _alliance_rank(
        rows, lambda r: (int(r.get('vs_sem') or 0), float(r.get('score') or 0)), tkey)
    sc_rk, sc_n = _alliance_rank(
        score_pool, lambda r: (float(r.get('score') or 0), int(r.get('vs_sem') or 0)), tkey)
    pw_rk, pw_n = _alliance_rank(
        rows, lambda r: (int(r.get('poder') or 0), int(r.get('matanzas') or 0)), tkey)
    kl_rk, kl_n = _alliance_rank(
        rows, lambda r: (int(r.get('matanzas') or 0), int(r.get('poder') or 0)), tkey)
    ct_rk, ct_n = _alliance_rank(
        rows, lambda r: (int(r.get('contrib_sem') or 0), int(r.get('contrib_dia') or 0)), tkey)

    has_d = bool(me_row.get('has_baseline') and not me_row.get('nuevo'))
    return dict(
        found=True,
        fecha=fecha or '',
        counts=counts,
        nombre=me_row.get('nombre') or player_name,
        rango=int(me_row.get('rango') or 0),
        nivel=int(me_row.get('nivel') or 0),
        estado_key=me_row.get('estado_key') or '',
        estado_lbl=me_row.get('estado_lbl') or '',
        horas_sem=float(me_row.get('horas_sem') or 0.0),
        vs_today=vs_today, vs_today_rank=vs_today_rank, vs_today_n=vs_today_n,
        vs_today_team=vs_today_team, vs_today_rival=vs_today_rival,
        vs_today_tema=vs_today_tema, vs_today_dia=vs_today_dia,
        vs_today_top5=vs_today_top5,
        vs_is_settlement=vs_is_settlement,
        vs_week_summary=vs_week_summary,
        vs_sem=int(me_row.get('vs_sem') or 0),
        vs_sem_rank=vs_sem_rk, vs_sem_n=vs_sem_n,
        score=float(me_row.get('score') or 0.0),
        score_rank=sc_rk, score_n=sc_n,
        poder=int(me_row.get('poder') or 0),
        delta_poder=int(me_row.get('delta_poder') or 0) if has_d else 0,
        poder_rank=pw_rk, poder_n=pw_n,
        matanzas=int(me_row.get('matanzas') or 0),
        delta_kills=int(me_row.get('delta_kills') or 0) if has_d else 0,
        kills_rank=kl_rk, kills_n=kl_n,
        contrib_sem=int(me_row.get('contrib_sem') or 0),
        contrib_dia=int(me_row.get('contrib_dia') or 0),
        contrib_rank=ct_rk, contrib_n=ct_n,
    )


# ================= DISPARADORES DE REPORTES EN CHAT (R4/R5) =================

_ES_CMDS = {
    '!reporte': 'reporte', '!resumen': 'reporte',
    '!sinaporte': 'sinaporte',
    '!bajas': 'bajas', '!poder': 'bajas',
    '!inactivos': 'inactivos',
    '!jugador': 'jugador', '!miembro': 'jugador',
    '!comandos': 'comandos',
    '!metodo': 'metodo', '!formula': 'metodo', '!score': 'metodo',
    '!duelo': 'vs_today', '!vshoy': 'vs_today', '!hoy': 'vs_today',
}
_EN_CMDS = {
    '!report': 'reporte', '!summary': 'reporte',
    '!nooutput': 'sinaporte',
    '!loss': 'bajas', '!powerloss': 'bajas',
    '!inactive': 'inactivos',
    '!player': 'jugador', '!member': 'jugador',
    '!cmds': 'comandos',
    '!method': 'metodo', '!scoring': 'metodo',
    '!duel': 'vs_today', '!vstoday': 'vs_today', '!today': 'vs_today',
}
_NEUTRAL_CMDS = {
    '!top': 'top', '!vs': 'vs',
}
CHAT_REPORT_CMDS = {**_ES_CMDS, **_EN_CMDS, **_NEUTRAL_CMDS}

_NAT_ASCII = str.maketrans('áéíóúüñäöàâçèêëîïôùû', 'aeiouunaoaaceeeiiouu')
_NAT_ASK_RE = re.compile(
    r"\b(want|show|give|see|check|get|list|who|what|how|where|anyone|"
    r"can we|could you|ver|dame|muestra|muestrame|quiero|pasa|pasame|"
    r"como va|quien va|quienes|cual es|cuanto|voir|qui est|comment va|"
    r"classement)\b"
)
_NAT_DUEL_RE = re.compile(r"\b(duel|duelo|vs|alliance duel)\b")
_NAT_RANK_RE = re.compile(
    r"\b(rank|ranks|ranking|rankings|top|score|scores|point|points|"
    r"puntaje|puntos|tabla|standing|standings|leaderboard|classement|"
    r"posicion|posiciones|marcador|primero|ganando|winning|leading|"
    r"first|va|vamos|van)\b"
)
_NAT_TODAY_RE = re.compile(
    r"\b(today|todays|hoy|daily|diario|del dia|aujourd|now|ahora|"
    r"actual|current)\b"
)
_NAT_WEEK_RE = re.compile(r"\b(week|weekly|semana|semanal|semaine)\b")
_NAT_ES_HINT = re.compile(
    r"\b(hoy|duelo|como|quien|quienes|puntos|puntaje|tabla|marcador|"
    r"diario|dia|semana|semanal|inactivos|inactivo|sin aporte|bajas|"
    r"poder|reporte|resumen|alianza|ver|dame|quiero)\b"
)


_RICH_TAG_RE = re.compile(r'<[^>]+>')
_MENTION_PREFIX_RE = re.compile(r'^@\S+\s+')
_MULTI_CMD_MAP = {
    'sin aporte': '!sinaporte',
    'no output': '!nooutput',
    'power loss': '!loss',
    'perdida de poder': '!bajas',
}


_WEEKDAY_ALIASES = {
    'lun': 0, 'lunes': 0, 'mon': 0, 'monday': 0,
    'vehiculo': 0, 'vehicle': 0, 'd1': 0, 'dia1': 0, 'day1': 0,
    'mar': 1, 'martes': 1, 'tue': 1, 'tues': 1, 'tuesday': 1,
    'edificio': 1, 'edificios': 1, 'building': 1, 'buildings': 1,
    'd2': 1, 'dia2': 1, 'day2': 1,
    'mie': 2, 'miercoles': 2, 'wed': 2, 'wednesday': 2,
    'ciencia': 2, 'science': 2, 'badges': 2, 'insignias': 2,
    'd3': 2, 'dia3': 2, 'day3': 2,
    'jue': 3, 'jueves': 3, 'thu': 3, 'thur': 3, 'thurs': 3, 'thursday': 3,
    'hero': 3, 'heroes': 3, 'd4': 3, 'dia4': 3, 'day4': 3,
    'vie': 4, 'viernes': 4, 'fri': 4, 'friday': 4,
    'crecimiento': 4, 'growth': 4, 'd5': 4, 'dia5': 4, 'day5': 4,
    'sab': 5, 'sabado': 5, 'sat': 5, 'saturday': 5,
    'combate': 5, 'combat': 5, 'guerra': 5, 'war': 5,
    'd6': 5, 'dia6': 5, 'day6': 5,
    'dom': 6, 'domingo': 6, 'sun': 6, 'sunday': 6,
    'prep': 6, 'preparacion': 6, 'd7': 6, 'dia7': 6, 'day7': 6,
}


def _resolve_day_token(ranking_dir, token, semana=None):
    """Resuelve un token de dia ('lunes', 'wed', 'ciencia', 'd3', '2026-12-23')
    a una fecha ISO 'YYYY-MM-DD' dentro de `semana` (o semana mas reciente)."""
    tok = (token or '').strip()
    if not tok:
        return None
    if re.match(r'^\d{4}-\d{2}-\d{2}$', tok):
        try:
            dt.date.fromisoformat(tok)
            return tok
        except Exception:
            return None
    low = tok.lower().translate(_NAT_ASCII)
    wd = _WEEKDAY_ALIASES.get(low)
    if wd is None:
        return None
    sem = semana
    if not sem:
        wks = available_weeks(ranking_dir)
        # Preferir la semana mas reciente donde ese dia de la semana ya
        # ocurrio (<= hoy en UTC/local) y/o tiene datos en DB, evitando
        # resolver 'miercoles' a un miercoles futuro sin datos.
        hoy_ref = max(dt.date.today(), dt.datetime.now(dt.timezone.utc).date())
        first_valid = None
        for w in wks:
            try:
                ini = dt.date.fromisocalendar(int(w[:4]), int(w[6:]), 1)
                cand = ini + dt.timedelta(days=wd)
            except Exception:
                continue
            if first_valid is None:
                first_valid = cand.isoformat()
            if cand <= hoy_ref:
                try:
                    import db as _db
                    dm = _db.available_days_for_week(ranking_dir, w)
                    if dm:
                        return cand.isoformat()
                except Exception:
                    return cand.isoformat()
        if first_valid:
            return first_valid
        sem = wks[0] if wks else None
    if not sem:
        iso = dt.date.today().isocalendar()
        sem = '%04d-W%02d' % (iso[0], iso[1])
    try:
        ini = dt.date.fromisocalendar(int(sem[:4]), int(sem[6:]), 1)
        return (ini + dt.timedelta(days=wd)).isoformat()
    except Exception:
        return None


def normalize_report_cmd(text, allow_bare=False):
    """Normaliza variantes humanas de comandos de reporte a su forma canonica
    con prefijo '!' (ej. '!reporte', '/reporte', 'Reporte!', '¡Reporte!',
    '@Officer reporte', o palabra suelta 'reporte' en sala r4r5).
    Devuelve el comando canonico o None."""
    s = _RICH_TAG_RE.sub('', text or '').strip()
    s = _MENTION_PREFIX_RE.sub('', s).strip()
    if not s:
        return None
    has_marker = (s[0] in ('!', '/', '¡') or s.endswith('!'))
    cleaned = s.lstrip('!/¡¿').rstrip('!?.').strip()
    if not cleaned:
        return None
    low_ascii = cleaned.lower().translate(_NAT_ASCII)
    for phrase, canon in _MULTI_CMD_MAP.items():
        if low_ascii == phrase:
            return canon if (has_marker or allow_bare) else None
    parts = cleaned.split()
    head = parts[0].lower().translate(_NAT_ASCII)
    rest = ' '.join(parts[1:]).strip()
    cand = '!' + head
    if cand not in CHAT_REPORT_CMDS:
        return None
    if has_marker:
        return (cand + (' ' + rest if rest else '')).strip()
    if allow_bare:
        kind = CHAT_REPORT_CMDS[cand]
        if not rest:
            return cand
        if kind == 'jugador' and len(parts) <= 4:
            return cand + ' ' + rest
        if kind in ('top', 'vs', 'vs_today') and len(parts) <= 3:
            sub0 = parts[1].lower().translate(_NAT_ASCII)
            if (sub0.isdigit() or sub0 in (
                    'hoy', 'today', 'daily', 'dia',
                    'sem', 'semana', 'semanal', 'week', 'weekly')
                    or sub0 in _WEEKDAY_ALIASES
                    or re.match(r'^\d{4}-\d{2}-\d{2}$', sub0)):
                return cand + ' ' + rest
        if kind == 'reporte':
            sub0 = parts[1].lower().translate(_NAT_ASCII)
            if (re.match(r'^\d{4}-W\d{2}$', rest, re.I)
                    or sub0 in _WEEKDAY_ALIASES
                    or re.match(r'^\d{4}-\d{2}-\d{2}$', sub0)):
                return cand + ' ' + rest
    return None


def is_report_cmd(text, allow_bare=False):
    """True si el mensaje es un disparador de reporte reconocido."""
    return normalize_report_cmd(text, allow_bare=allow_bare) is not None


def is_public_report_cmd(text):
    """True para reportes de datos publicos del juego (duelo/VS), que no
    exponen metricas internas de gestion (inactivos, sin aporte, bajas)."""
    canon = normalize_report_cmd(text, allow_bare=True) or (text or '').strip()
    parts = canon.split()
    if not parts:
        return False
    kind = CHAT_REPORT_CMDS.get(parts[0].lower())
    return kind in ('vs_today', 'vs')


def detect_natural_report_cmd(text):
    """Detecta peticiones claras en lenguaje natural (sin '!') y devuelve
    el comando canonico equivalente (ej. '!vs today', '!vs hoy', '!inactive'),
    o None si es charla normal. Conservador para evitar falsos positivos."""
    raw = (text or '').strip()
    if len(raw) < 6 or raw.startswith('!'):
        return None
    low = raw.lower().translate(_NAT_ASCII)
    low_clean = re.sub(r"['’]", '', low)
    has_ask = ('?' in raw) or bool(_NAT_ASK_RE.search(low_clean))
    if not has_ask:
        return None
    es = bool(_NAT_ES_HINT.search(low_clean))

    # 1) Duelo / VS de hoy o semanal
    if _NAT_DUEL_RE.search(low_clean) and _NAT_RANK_RE.search(low_clean):
        if _NAT_TODAY_RE.search(low_clean):
            return '!vs hoy' if es else '!vs today'
        if _NAT_WEEK_RE.search(low_clean):
            return '!vs sem' if es else '!vs week'

    # 2) Reportes de gestion (seran filtrados por rol R4/R5 en el caller)
    if re.search(r"\b(no output|sin aporte|no aportan|no contribuyen|zero output)\b", low_clean):
        return '!sinaporte' if es else '!nooutput'
    if re.search(r"\b(power loss|lost power|perdida de poder|perdio poder|perdieron poder|bajas de poder)\b", low_clean):
        return '!bajas' if es else '!loss'
    if re.search(r"\b(inactivos|inactivo|inactive|sin conectar)\b", low_clean) and re.search(
            r"\b(who|quien|quienes|list|lista|show|ver|dame|report|reporte|players|members|miembros|jugadores)\b",
            low_clean):
        return '!inactivos' if es else '!inactive'
    if re.search(r"\b(alliance report|weekly report|reporte de alianza|reporte semanal|resumen semanal)\b", low_clean):
        return '!reporte' if es else '!report'
    return None


def member_rank(ranking_dir, sender, leader_name=''):
    """Devuelve el rango de alianza (1..5) de `sender` segun el ultimo snapshot
    en SQLite (o 5 si coincide con `leader_name` en vivo)."""
    key = _norm_key(sender)
    if not key:
        return 0
    if leader_name and _norm_key(leader_name) == key:
        return 5
    try:
        import db as _db
        _, metrics = _db.latest_member_metrics(ranking_dir)
    except Exception:
        return 0
    for m in metrics:
        if _norm_key(m.get('nombre') or '') == key:
            return int(m.get('rango') or 0)
    return 0


def roster_tier_summary(ranking_dir):
    """Resumen compacto de tiers de HQ actuales en la alianza para contexto del
    redactor de ordenes R5 (ej. '98 members: 51 HQ27+ (T9/T10), 46 HQ24-26 (T8)')."""
    try:
        import db as _db
        _, metrics = _db.latest_member_metrics(ranking_dir)
    except Exception:
        return ''
    if not metrics:
        return ''
    t9 = sum(1 for m in metrics if int(m.get('nivel') or 0) >= 27)
    t8 = sum(1 for m in metrics if 24 <= int(m.get('nivel') or 0) <= 26)
    low = sum(1 for m in metrics if 0 < int(m.get('nivel') or 0) < 24)
    return ('Alliance roster (%d members): %d HQ27+ (T9/T10), %d HQ24-26 (T8), %d HQ23-'
            % (len(metrics), t9, t8, low))


def is_officer(ranking_dir, sender):
    """True si `sender` figura como R4 o R5 (rango >= 4) en el ultimo
    snapshot de member_metrics en SQLite."""
    return member_rank(ranking_dir, sender) >= 4


def _short_num(v):
    v = int(v or 0)
    av = abs(v)
    if av >= 1_000_000:
        return '%.1fM' % (v / 1e6)
    if av >= 1_000:
        return '%.1fK' % (v / 1e3)
    return str(v)


def _short_delta(v):
    v = int(v or 0)
    if v == 0:
        return '0'
    s = '+' if v > 0 else '-'
    av = abs(v)
    if av >= 1_000_000:
        return '%s%.1fM' % (s, av / 1e6)
    if av >= 1_000:
        return '%s%.1fK' % (s, av / 1e3)
    return '%s%d' % (s, av)


def _short_h(mins, dias_off=0):
    m = int(mins or 0)
    if m >= 60:
        return '%.1fh' % (m / 60.0)
    if m > 0:
        return '%dm' % m
    return '%dd' % int(dias_off or 0)


def _pack_chunks(header, items, sep=', ', max_len=255, max_msgs=4):
    """Empaqueta `items` en mensajes <= max_len chars (max `max_msgs`)."""
    if not items:
        return [header[:max_len]]
    out = []
    cur = header
    for it in items:
        piece = (' ' + it) if cur == header else (sep + it)
        if len(cur) + len(piece) <= max_len:
            cur += piece
        else:
            out.append(cur[:max_len])
            if len(out) >= max_msgs:
                return out
            cur = it[:max_len]
    if cur and len(out) < max_msgs:
        out.append(cur[:max_len])
    return out


_EST_LABEL_LANG = {
    'es': {
        'elite': 'Élite', 'eficiente': 'Eficiente', 'activo': 'Activo',
        'medio': 'Medio', 'sin_aporte': 'Sin aporte', 'inactivo': 'Inactivo',
        'nuevo': 'Nuevo', 'farm': 'Granja',
    },
    'en': {
        'elite': 'Elite', 'eficiente': 'Efficient', 'activo': 'Active',
        'medio': 'Mid', 'sin_aporte': 'No output', 'inactivo': 'Inactive',
        'nuevo': 'New', 'farm': 'Farm',
    },
}


def format_chat_report(ranking_dir, text, default_lang='es'):
    """Procesa un comando de reporte en chat y devuelve una lista de mensajes
    cortos (<= 255 chars cada uno) listos para enviar, o None si no aplica.

    Comandos:
      !reporte / !report [YYYY-Www]
      !top / !vs [N]
      !sinaporte / !nooutput
      !bajas / !poder / !loss
      !inactivos / !inactive
      !jugador / !player <nombre>
      !comandos / !cmds
    """
    parts = (text or '').strip().split()
    if not parts:
        return None
    raw_cmd = parts[0].lower()
    kind = CHAT_REPORT_CMDS.get(raw_cmd)
    if not kind:
        return None
    lang = ('es' if raw_cmd in _ES_CMDS else
            'en' if raw_cmd in _EN_CMDS else
            ('es' if default_lang == 'es' else 'en'))
    en = (lang == 'en')
    arg = ' '.join(parts[1:]).strip()

    if kind == 'comandos':
        return [(
            'Commands (R4/R5): !report | !duel | !vs | !top | !nooutput | !loss | !inactive | !player <name> | !method'
            if en else
            'Comandos (R4/R5): !reporte | !duelo | !vs | !top | !sinaporte | !bajas | !inactivos | !jugador <nombre> | !metodo'
        )]

    if kind == 'metodo':
        if en:
            return [
                'Score (0-100, main accounts): 85% Output [VS wk 25 + Contrib wk 22 + ΔKills 15 + ΔPower 10 + Contrib day 8 + VS 4w 5] + 15% Effective Activity [online time × Output%].',
                'Being online with 0 output adds 0 pts (No output). War power loss with combat/VS is not penalized. Commands: !top=Score 0-100 | !vs=Weekly VS | !duel=Today VS.',
            ]
        return [
            'Score (0-100, sin granjas): 85% Producción [VS sem 25 + Contrib sem 22 + ΔKills 15 + ΔPoder 10 + Contrib día 8 + VS 4sem 5] + 15% Actividad efectiva [horas × Prod%].',
            'Conectarse sin aportar suma 0 (Sin aporte). Bajar poder peleando en guerra no penaliza. !top=Score 0-100 | !vs=VS semanal | !duelo=VS de hoy.',
        ]

    # Sub-modos de !vs: "!vs today [N]" / "!vs hoy [N]" / "!vs <dia> [N]" -> vs_today;
    # "!vs week [N]" / "!vs sem [N]" -> semanal fijando idioma
    vs_day_fecha = None
    if kind == 'vs' and arg:
        sub = arg.split()
        s0 = sub[0].lower().translate(_NAT_ASCII)
        if s0 in ('today', 'daily', 'hoy', 'dia'):
            kind = 'vs_today'
            if s0 in ('today', 'daily'):
                lang, en = 'en', True
            else:
                lang, en = 'es', False
            arg = ' '.join(sub[1:]).strip()
        elif s0 in ('week', 'weekly', 'sem', 'semana', 'semanal'):
            if s0 in ('week', 'weekly'):
                lang, en = 'en', True
            else:
                lang, en = 'es', False
            arg = ' '.join(sub[1:]).strip()
        else:
            fd = _resolve_day_token(ranking_dir, sub[0])
            if fd:
                kind = 'vs_today'
                vs_day_fecha = fd
                if s0 in ('mon', 'monday', 'tue', 'tues', 'tuesday', 'wed',
                          'wednesday', 'thu', 'thur', 'thurs', 'thursday',
                          'fri', 'friday', 'sat', 'saturday', 'sun', 'sunday',
                          'vehicle', 'building', 'buildings', 'science',
                          'hero', 'growth', 'combat', 'war'):
                    lang, en = 'en', True
                elif s0 in ('lun', 'lunes', 'mar', 'martes', 'mie', 'miercoles',
                            'jue', 'jueves', 'vie', 'viernes', 'sab', 'sabado',
                            'dom', 'domingo', 'vehiculo', 'edificio', 'edificios',
                            'ciencia', 'insignias', 'crecimiento', 'combate',
                            'guerra', 'preparacion'):
                    lang, en = 'es', False
                arg = ' '.join(sub[1:]).strip()

    if kind == 'vs_today':
        n = 8
        if arg:
            sub = arg.split()
            if not vs_day_fecha:
                fd = _resolve_day_token(ranking_dir, sub[0])
                if fd:
                    vs_day_fecha = fd
                    sub = sub[1:]
            if sub and sub[0].isdigit():
                n = max(3, min(15, int(sub[0])))
        vt = live_vs_today(ranking_dir, fecha=vs_day_fecha)
        if not vt or not vt.get('mia'):
            if vs_day_fecha:
                di = day_activity_info(vs_day_fecha, lang='en' if en else 'es')
                return [('No VS data recorded for %s %s (%s).' % (
                    di['day_short'], vs_day_fecha, di['theme'])) if en else
                    ('Sin datos VS registrados para %s %s (%s).' % (
                        di['day_short'], vs_day_fecha, di['theme']))]
            return ['No daily VS ranking captured yet.' if en
                    else 'Sin datos del ranking VS de hoy aún.']
        dia = vt.get('dia') or ''
        tema_raw = (vt.get('tema') or '').strip()
        tema_map = (
            {'vehiculo': 'Vehicle', 'edificios': 'Buildings',
             'ciencia': 'Science', 'heroes': 'Heroes',
             'crecimiento': 'Growth', 'combate': 'Combat',
             'prep': 'Prep', 'dia': 'Duel'} if en else
            {'vehiculo': 'Vehículo', 'edificios': 'Edificios',
             'ciencia': 'Ciencia', 'heroes': 'Héroes',
             'crecimiento': 'Crecimiento', 'combate': 'Combate',
             'prep': 'Prep', 'dia': 'Duelo'}
        )
        tema = tema_map.get(tema_raw.lower(), tema_raw)
        mtot = int(vt.get('mia_total') or 0)
        rtot = int(vt.get('rival_total') or 0)
        tag = (' %s' % dia) + ((' · %s' % tema) if tema else '')
        if rtot > 0:
            score_s = (('Us %s vs Rival %s' if en else 'Nos %s vs Rival %s')
                       % (_short_num(mtot), _short_num(rtot)))
        else:
            score_s = 'Total %s' % _short_num(mtot)
        hdr = '[VS%s | %s]' % (tag, score_s)
        top_mia = [x for x in vt['mia'] if x[2] > 0][:n] or vt['mia'][:n]
        items = ['%d.%s(%s)' % (i, nm, _short_num(sc))
                 for i, (_, nm, sc) in enumerate(top_mia, 1)]
        return _pack_chunks(hdr, items, sep=' | ', max_len=255, max_msgs=3)

    # Semana o dia opcional: !reporte 2026-W52 | !reporte miercoles | !reporte 2026-12-23
    sem = None
    rep_day = None
    if arg:
        if re.match(r'^\d{4}-W\d{2}$', arg, re.I):
            sem = arg.upper()
        elif kind == 'reporte':
            rep_day = _resolve_day_token(ranking_dir, arg.split()[0])
            if rep_day:
                try:
                    iso_r = dt.date.fromisoformat(rep_day).isocalendar()
                    sem = '%04d-W%02d' % (iso_r[0], iso_r[1])
                except Exception:
                    pass
    if not sem:
        wks = available_weeks(ranking_dir)
        # Si la semana calendario recien arranco sin datos propios aun,
        # usar la semana mas reciente que si tenga snapshots reales.
        for w in wks:
            try:
                import db as _db
                if _db.available_days_for_week(ranking_dir, w):
                    sem = w
                    break
            except Exception:
                break
        if not sem:
            sem = wks[0] if wks else None

    fecha, rows = live_report(ranking_dir, sem, fecha=rep_day)
    if not rows:
        if rep_day:
            di = day_activity_info(rep_day, lang='en' if en else 'es')
            return [('No report data for %s %s (%s).' % (
                di['day_short'], rep_day, di['theme'])) if en else
                ('Sin datos de reporte para %s %s (%s).' % (
                    di['day_short'], rep_day, di['theme']))]
        return ['No report data yet.' if en else 'Sin datos de reporte aún.']

    est_map = _EST_LABEL_LANG[lang]
    principals = [r for r in rows if not r.get('farm')]

    if kind == 'reporte':
        cnt = collections.Counter(r.get('estado_key') for r in rows)
        fb = rows[0].get('fecha_base', '')
        dt_s = (' %s→%s' % (fb[5:], fecha[5:]) if (fb and fecha)
                else (' ' + fecha if fecha else ''))
        loss = [r for r in rows if r.get('has_baseline') and not r.get('nuevo')
                and int(r.get('delta_poder') or 0) < 0]
        if rep_day:
            di = day_activity_info(rep_day, lang='en' if en else 'es')
            per_hdr = '%s %s · %s' % (di['day_short'], rep_day, di['theme'])
        else:
            per_hdr = (sem or '') + dt_s
        if en:
            m1 = ('[Report %s] %d members | Elite:%d Eff:%d Act:%d Mid:%d | '
                  'NoOut:%d Inact:%d | -Pwr:%d'
                  % (per_hdr, len(rows), cnt['elite'], cnt['eficiente'],
                     cnt['activo'], cnt['medio'], cnt['sin_aporte'],
                     cnt['inactivo'], len(loss)))
        else:
            m1 = ('[Reporte %s] %d miembros | Élite:%d Efic:%d Act:%d Med:%d | '
                  'SinAp:%d Inact:%d | -Pod:%d'
                  % (per_hdr, len(rows), cnt['elite'], cnt['eficiente'],
                     cnt['activo'], cnt['medio'], cnt['sin_aporte'],
                     cnt['inactivo'], len(loss)))
        top_sc = sorted(principals,
                        key=lambda r: (r.get('score', 0), r.get('poder', 0)),
                        reverse=True)[:5]
        m2 = ('Top Score: ' + ' '.join(
            '%d.%s(%.1f)' % (i, r['nombre'], r.get('score', 0))
            for i, r in enumerate(top_sc, 1)))[:255]
        vs_key = 'vs_dia' if rep_day else 'vs_sem'
        top_vs = sorted(principals,
                        key=lambda r: (r.get(vs_key, 0), r.get('score', 0)),
                        reverse=True)[:5]
        if any(r.get(vs_key, 0) > 0 for r in top_vs):
            m3 = ('Top VS: ' + ' '.join(
                '%d.%s(%s)' % (i, r['nombre'], _short_num(r.get(vs_key, 0)))
                for i, r in enumerate(top_vs, 1)))[:255]
            return [m1[:255], m2, m3]
        return [m1[:255], m2]

    if kind in ('top', 'vs'):
        n = 10
        if arg.isdigit():
            n = max(3, min(15, int(arg)))
        if kind == 'vs':
            ordered = sorted(principals,
                             key=lambda r: (r.get('vs_sem', 0), r.get('score', 0)),
                             reverse=True)[:n]
            hdr = 'Top %d VS (%s):' % (len(ordered), sem or '')
            items = ['%d.%s(%s)' % (i, r['nombre'], _short_num(r.get('vs_sem', 0)))
                     for i, r in enumerate(ordered, 1)]
        else:
            ordered = sorted(principals,
                             key=lambda r: (r.get('score', 0), r.get('vs_sem', 0)),
                             reverse=True)[:n]
            hdr = (
                'Top %d Score (0-100 · VS+Contrib+Kills+ΔPwr+Act · %s):'
                if en else
                'Top %d Score (0-100 · VS+Contrib+Kills+ΔPod+Act · %s):'
            ) % (len(ordered), sem or '')
            items = ['%d.%s %.1f(VS:%s|%s)'
                     % (i, r['nombre'], r.get('score', 0),
                        _short_num(r.get('vs_sem', 0)),
                        _short_h(r.get('min_sem', 0), r.get('dias_off', 0)))
                     for i, r in enumerate(ordered, 1)]
        return _pack_chunks(hdr, items, sep=' | ', max_len=255, max_msgs=3)

    if kind == 'sinaporte':
        sa = sorted([r for r in rows if r.get('estado_key') == 'sin_aporte'],
                    key=lambda r: (-int(r.get('min_sem') or 0),
                                   r.get('score', 0)))
        if not sa:
            return ['No "No output" players right now.' if en
                    else 'Sin jugadores en "Sin aporte" ahora.']
        hdr = ('[No output · %d]' % len(sa)) if en else ('[Sin aporte · %d]' % len(sa))
        items = ['%s(%s|C:%s|VS:%s)'
                 % (r['nombre'],
                    _short_h(r.get('min_sem', 0), r.get('dias_off', 0)),
                    _short_num(r.get('contrib_sem', 0)),
                    _short_num(r.get('vs_sem', 0)))
                 for r in sa[:20]]
        return _pack_chunks(hdr, items, sep=', ', max_len=255, max_msgs=4)

    if kind == 'bajas':
        loss = sorted(
            [r for r in rows if r.get('has_baseline') and not r.get('nuevo')
             and int(r.get('delta_poder') or 0) < 0],
            key=lambda r: int(r.get('delta_poder') or 0))
        if not loss:
            return ['No power losses recorded in this period.' if en
                    else 'Sin pérdidas de poder registradas en este periodo.']
        tot = sum(int(r.get('delta_poder') or 0) for r in loss)
        n_w = sum(1 for r in loss if r.get('motivo_poder') == 'guerra')
        n_a = sum(1 for r in loss if r.get('motivo_poder') == 'abandono')
        if en:
            hdr = ('[Power loss · %d | %s | War:%d Drop:%d]'
                   % (len(loss), _short_delta(tot), n_w, n_a))
            items = ['%s(%s %s)' % (
                r['nombre'], _short_delta(r['delta_poder']),
                'War' if r.get('motivo_poder') == 'guerra' else 'Drop')
                for r in loss[:16]]
        else:
            hdr = ('[Pérdida poder · %d | %s | Guerra:%d Aband:%d]'
                   % (len(loss), _short_delta(tot), n_w, n_a))
            items = ['%s(%s %s)' % (
                r['nombre'], _short_delta(r['delta_poder']),
                'Guerra' if r.get('motivo_poder') == 'guerra' else 'Aband')
                for r in loss[:16]]
        return _pack_chunks(hdr, items, sep=', ', max_len=255, max_msgs=4)

    if kind == 'inactivos':
        ina = sorted([r for r in rows if r.get('estado_key') == 'inactivo'],
                     key=lambda r: (-int(r.get('dias_off') or 0),
                                    r.get('score', 0)))
        if not ina:
            return ['No inactive players right now.' if en
                    else 'Sin jugadores inactivos ahora.']
        hdr = ('[Inactive · %d]' % len(ina)) if en else ('[Inactivos · %d]' % len(ina))
        items = ['%s(%dd|S:%.0f)' % (r['nombre'], int(r.get('dias_off') or 0),
                                     r.get('score', 0))
                 for r in ina[:20]]
        return _pack_chunks(hdr, items, sep=', ', max_len=255, max_msgs=3)

    if kind == 'jugador':
        if not arg:
            return ['Usage: !player <name>' if en else 'Uso: !jugador <nombre>']
        q = arg.lower()
        hits = [r for r in rows if q in r['nombre'].lower()]
        if not hits:
            # Fallback historico: consultar ex-miembros guardados en SQLite
            ex_rows = former_members_report(ranking_dir)
            ex_hits = [r for r in ex_rows if q in r['nombre'].lower()]
            if not ex_hits:
                return [('Player not found: %s' % arg) if en
                        else ('Jugador no encontrado: %s' % arg)]
            ex_hits.sort(key=lambda r: (0 if r['nombre'].lower() == q
                                        else 1 if r['nombre'].lower().startswith(q)
                                        else 2, r.get('last_fecha', '')),
                         reverse=False)
            r = ex_hits[0]
            rg = ('R%d·' % r['rango']) if r.get('rango', 0) > 0 else ''
            hq = ('HQ%d' % r['nivel']) if r.get('nivel', 0) > 0 else 'HQ?'
            lf = (r.get('last_fecha') or '')[5:]
            pw_s = _short_num(r.get('poder', 0)) if r.get('poder', 0) > 0 else '—'
            kl_s = _short_num(r.get('matanzas', 0)) if r.get('matanzas', 0) > 0 else '0'
            lc = r.get('last_conn') or lf or '—'
            c_abbr = (r.get('cur_ally_abbr') or '').strip()
            now_s = (f' → [{c_abbr}]' if c_abbr
                     else ((' → No ally' if en else ' → Sin alianza')
                           if r.get('loc_ts') else ''))
            if en:
                line = ('%s [%s%s] Former(%s)%s | Pwr %s | Kills %s | '
                        'Contrib %s | VS %s | Last %s'
                        % (r['nombre'], rg, hq, lf, now_s, pw_s, kl_s,
                           _short_num(r.get('contrib_sem', 0)),
                           _short_num(r.get('vs_sem', 0)), lc))
            else:
                line = ('%s [%s%s] Ex(%s)%s | Pod %s | Kills %s | '
                        'Contrib %s | VS %s | Últ %s'
                        % (r['nombre'], rg, hq, lf, now_s, pw_s, kl_s,
                           _short_num(r.get('contrib_sem', 0)),
                           _short_num(r.get('vs_sem', 0)), lc))
            return [line[:255]]
        # preferir coincidencia exacta o prefijo
        hits.sort(key=lambda r: (0 if r['nombre'].lower() == q
                                 else 1 if r['nombre'].lower().startswith(q)
                                 else 2, -r.get('score', 0)))
        r = hits[0]
        rg = ('R%d·' % r['rango']) if r.get('rango', 0) > 0 else ''
        hq = ('HQ%d' % r['nivel']) if r.get('nivel', 0) > 0 else 'HQ?'
        est = est_map.get(r.get('estado_key'), r.get('estado_lbl', ''))
        pw_s = _short_num(r.get('poder', 0)) if r.get('poder', 0) > 0 else '—'
        kl_s = _short_num(r.get('matanzas', 0)) if r.get('matanzas', 0) > 0 else '0'
        if r.get('has_baseline') and not r.get('nuevo'):
            if int(r.get('delta_poder') or 0) != 0:
                pw_s += '(%s)' % _short_delta(r['delta_poder'])
            if int(r.get('delta_kills') or 0) > 0:
                kl_s += '(%s)' % _short_delta(r['delta_kills'])
        off = 'ON' if r.get('online') else ('%dd' % int(r.get('dias_off') or 0))
        if en:
            line = ('%s [%s%s] %s | Score %.1f | %s | Pwr %s | Kills %s | '
                    'Contrib %s | VS %s | Off %s'
                    % (r['nombre'], rg, hq, est, r.get('score', 0),
                       _short_h(r.get('min_sem', 0), r.get('dias_off', 0)),
                       pw_s, kl_s, _short_num(r.get('contrib_sem', 0)),
                       _short_num(r.get('vs_sem', 0)), off))
        else:
            line = ('%s [%s%s] %s | Score %.1f | %s | Pod %s | Kills %s | '
                    'Contrib %s | VS %s | Off %s'
                    % (r['nombre'], rg, hq, est, r.get('score', 0),
                       _short_h(r.get('min_sem', 0), r.get('dias_off', 0)),
                       pw_s, kl_s, _short_num(r.get('contrib_sem', 0)),
                       _short_num(r.get('vs_sem', 0)), off))
        return [line[:255]]

    return None


# ================= ASESOR PRIVADO DE TECNOLOGIA (NUNCA AL CHAT) =================

# Catalogo verificado via Localization.GetString en Last Z (21 ramas reales).
# tab_id -> metadatos de prioridad segun manuales (lastzguides + StressWar Planner).
SCIENCE_TABS = {
    1:  dict(en='New Home',              es='Nuevo Hogar',                  stage='early', badges=False, order=1,
             note_es='Base inicial sin insignias (solo recursos; completar 100%).',
             note_en='Early foundation, no badges (resources only; complete 100%).'),
    6:  dict(en='Shelter Building',      es='Construcción de Refugio',      stage='early', badges=False, order=2,
             note_es='Sin insignias — 100% desbloquea Gestión de la Sede General.',
             note_en='No badges — 100% unlocks HQ Management.'),
    7:  dict(en='Elite Troops',          es='Tropas de Élite',              stage='early', badges=False, order=3,
             note_es='Sin insignias — 100% obligatorio para desbloquear Estrategias Militares.',
             note_en='No badges — 100% required to unlock Military Strategies.'),
    22: dict(en='Hero Training',         es='Entrenamiento de héroes',      stage='mid',   badges=True,  order=4,
             note_es='Subir solo hasta Cabina/Cockpit (~50%) — NO gastar insignias en maxearla aún.',
             note_en='Push to Cockpit (~50%) only — do NOT waste badges maxing yet.'),
    8:  dict(en='HQ Management',         es='Gestión de la Sede General',   stage='mid',   badges=False, order=5,
             note_es='Sin insignias (solo recursos) — ideal días sin VS ciencia; 100% desbloquea Construcción rápida.',
             note_en='No badges (resources only) — great on non-Wednesday days; 100% unlocks Rapid Growth.'),
    9:  dict(en='Military Strategies',   es='Estrategias Militares',        stage='mid',   badges=True,  order=6,
             note_es='Subir a 45% (HP de tropas de tu facción) para desbloquear Escudo de Paz.',
             note_en='Push to 45% (your faction Troop HP) to unlock Peace Shield.'),
    10: dict(en='Siege to Seize',        es='Asedio para Tomar',            stage='late',  badges=True,  order=7,
             note_es='Costosa (~270K insignias) — dejar para después de Escudo de Paz.',
             note_en='Expensive (~270K badges) — save for after Peace Shield.'),
    11: dict(en='Peace Shield',          es='Escudo de Paz',                stage='mid',   badges=True,  order=8,
             note_es='Priorizar Rescate Urgente (-20% bajas); 100% desbloquea Desarrollo Militar.',
             note_en='Prioritize Urgent Rescue (-20% deaths); 100% unlocks Army Building.'),
    12: dict(en='Rapid Growth',          es='Construcción rápida',          stage='mid',   badges=False, order=9,
             note_es='Sin insignias (req Lab 22 + 100% Gestión Sede) — acelera construcción.',
             note_en='No badges (req Lab 22 + 100% HQ Management) — boosts building speed.'),
    13: dict(en='Field Research',        es='Campo',                        stage='late',  badges=True,  order=10,
             note_es='PvP avanzado (+600K insignias; req Lab 22 + 100% Asedio para Tomar).',
             note_en='Late PvP (600K+ badges; req Lab 22 + 100% Siege to Seize).'),
    14: dict(en='Army Building',         es='Desarrollo Militar',           stage='late',  badges=True,  order=11,
             note_es='Camino a tropas T10 (req Lab 25 + 100% Escudo de Paz).',
             note_en='Path to T10 troops (req Lab 25 + 100% Peace Shield).'),
    4:  dict(en='Alliance Recognition',  es='Reconocimiento de la alianza', stage='mid',   badges=True,  order=12,
             note_es='Prioridad #1 en insignias (miércoles): cofres 4–9 y +300% puntos VS.',
             note_en='#1 badge priority (Wednesday): chests 4–9 & +300% VS pts.'),
    5:  dict(en='Fully Armed Alliance',  es='Alianza Totalmente Armada',    stage='late',  badges=True,  order=13,
             note_es='Combate de alianza — subir después de Reconocimiento y Escudo de Paz.',
             note_en='Alliance combat — level after Alliance Recognition & Peace Shield.'),
    21: dict(en='Unit Special Training', es='Entrenamiento de Soldados',    stage='late',  badges=True,  order=14,
             note_es='Camino T10 (~1.5M insignias, req Lab 30).',
             note_en='T10 path (~1.5M badges, req Lab 30).'),
    28: dict(en='Army Expansion',        es='Expansión del ejército',       stage='late',  badges=True,  order=18,
             note_es='Endgame HQ 33+ (req Lab 33 + 50% Construcción rápida).',
             note_en='Endgame HQ 33+ (req Lab 33 + 50% Rapid Growth).'),
    23: dict(en='Rider Training',        es='Entrenamiento de Motoristas',  stage='late',  badges=True,  order=19,
             note_es='Solo si tu facción principal usa Motoristas (Guard of Order).',
             note_en='Only if your main faction uses Riders (Guard of Order).'),
    24: dict(en='Assaulter Training',    es='Entrenamiento de Asaltantes',  stage='late',  badges=True,  order=20,
             note_es='Solo si tu facción principal usa Asaltantes (Blood Rose).',
             note_en='Only if your main faction uses Assaulters (Blood Rose).'),
    25: dict(en='Shooter Training',      es='Entrenamiento de Tiradores',   stage='late',  badges=True,  order=21,
             note_es='Solo si tu facción principal usa Tiradores (Wings of Dawn).',
             note_en='Only if your main faction uses Shooters (Wings of Dawn).'),
    26: dict(en='Age of Steel',          es='Era de Acero',                 stage='late',  badges=True,  order=22,
             note_es='Desbloquea en HQ/Lab 30 (no consume acero).',
             note_en='Unlocks at HQ/Lab 30 (does not consume steel).'),
    27: dict(en='Master Tactician',      es='Maestro Táctico',              stage='late',  badges=True,  order=23,
             note_es='Endgame HQ 31+ (req Lab 31 + 100% Desarrollo Militar).',
             note_en='Endgame HQ 31+ (req Lab 31 + 100% Army Building).'),
    29: dict(en="Leader's Will",         es='Voluntad del líder',           stage='late',  badges=True,  order=24,
             note_es='Endgame HQ 35 (req Lab 35 + 80% Maestro Táctico).',
             note_en='Endgame HQ 35 (req Lab 35 + 80% Master Tactician).'),
}


def parse_science_dump(raw):
    """Parsea la salida de LUA_SCIENCE_DUMP -> dict(hq, cur, tabs)."""
    hq = 0
    cur = None
    tabs = {}
    for ln in (raw or '').splitlines():
        p = ln.split('\t')
        if not p:
            continue
        if p[0] == 'HQ' and len(p) >= 2:
            try:
                hq = int(float(p[1]))
            except Exception:
                pass
        elif p[0] == 'CUR' and len(p) >= 3:
            cur = dict(id=p[1], level=p[2])
        elif len(p) >= 5 and p[0].isdigit():
            tid = int(p[0])
            try:
                pro = float(p[1])
            except Exception:
                pro = 0.0
            try:
                st = int(p[2])
            except Exception:
                st = 0
            try:
                order = int(p[4])
            except Exception:
                order = 99
            gname = p[5].strip() if len(p) >= 6 else ''
            tabs[str(tid)] = dict(
                pro=round(pro * 100.0, 1),
                st=st,
                ulv=p[3],
                order=order,
                name=gname,
            )
    return dict(hq=hq, cur=cur, tabs=tabs)


def science_advice(tabs, hq_level=0, weekday=None, lang='es'):
    """Motor privado de recomendaciones de tecnologia (basado en los manuales
    lastzguides + StressWar Planner y el progreso real de cada rama).

    Args:
      tabs: dict {str(tab_id) o int(tab_id): {'pro': 0..100, 'st': int, 'ulv': str, 'name': str}}
      hq_level: nivel HQ actual (0 si desconocido)
      weekday: 0=Lun..6=Dom (default: hoy); 2=Miercoles (Dia de Insignias/Badges VS)
      lang: 'es' o 'en'

    Returns:
      dict(is_badge_day, headline, recommendations=[str,...], rows=[dict,...])
    """
    en = (lang == 'en')
    wd = dt.date.today().weekday() if weekday is None else int(weekday)
    is_badge_day = (wd == 2)  # Miercoles = VS Dia 3 Ciencia

    norm = {}
    for k, v in (tabs or {}).items():
        try:
            tid = int(k)
        except Exception:
            continue
        pro = float(v.get('pro', 0.0) or 0.0)
        if pro <= 1.0 and pro > 0.0 and v.get('_raw_ratio'):
            pro *= 100.0
        norm[tid] = dict(
            pro=round(max(0.0, min(100.0, pro)), 1),
            st=int(v.get('st', 0) or 0),
            ulv=str(v.get('ulv') or ''),
            order=int(v.get('order', SCIENCE_TABS.get(tid, {}).get('order', 99)) or 99),
            name=str(v.get('name') or '').strip(),
        )

    def _pct(tid):
        return norm.get(tid, {}).get('pro', 0.0)

    def _unlocked(tid):
        return norm.get(tid, {}).get('st', 0) == 1

    def _tname(tid):
        live_nm = norm.get(tid, {}).get('name')
        meta = SCIENCE_TABS.get(tid, {})
        if en:
            return meta.get('en') or live_nm or ('Branch #%d' % tid)
        return live_nm or meta.get('es') or ('Rama #%d' % tid)

    # Calcular prioridades concretas segun manuales y estado real
    recs = []
    priority_ids = set()
    hold_ids = set()

    # 1) Ramas SIN insignias incompletas (solo recursos — ideales dias que NO son miercoles)
    non_badge_open = []
    for tid in (1, 6, 7, 8, 12):
        if _unlocked(tid) and _pct(tid) < 100.0:
            non_badge_open.append(tid)

    # 2) Ramas CON insignias prioritarias (en orden estricto de los manuales)
    badge_targets = []
    if _unlocked(4) and _pct(4) < 100.0:
        badge_targets.append((
            4,
            ('%s (%.1f%%): #1 ROI — push Event Expert / Super Rewards for chests 4–9 & +300%% VS pts.'
             if en else
             '%s (%.1f%%): prioridad #1 — sube para cofres 4–9 y +300%% puntos en el VS.')
            % (_tname(4), _pct(4))
        ))
    if _unlocked(22) and _pct(22) < 50.0:
        badge_targets.append((
            22,
            ('%s (%.1f%%): push up to Cockpit (~50%%) and stop there.'
             if en else
             '%s (%.1f%%): sube hasta Cabina/Cockpit (~50%%) y frena ahí.')
            % (_tname(22), _pct(22))
        ))
    elif _unlocked(22) and 50.0 <= _pct(22) < 100.0:
        hold_ids.add(22)

    if _unlocked(9) and _pct(9) < 45.0:
        badge_targets.append((
            9,
            ('%s (%.1f%% → 45%%): focus your main faction Troop HP to unlock Peace Shield.'
             if en else
             '%s (%.1f%% → 45%%): sube HP de tropas de tu facción para desbloquear Escudo de Paz.')
            % (_tname(9), _pct(9))
        ))
    if _unlocked(11) and _pct(11) < 100.0:
        badge_targets.append((
            11,
            ('%s (%.1f%%): prioritize Urgent Rescue (-20%% combat losses), then 100%% for Army Building.'
             if en else
             '%s (%.1f%%): prioriza Rescate Urgente (-20%% bajas), luego 100%% para Desarrollo Militar.')
            % (_tname(11), _pct(11))
        ))
    if _unlocked(14) and _pct(14) < 100.0:
        badge_targets.append((
            14,
            ('%s (%.1f%%): direct path toward T10 troops.'
             if en else
             '%s (%.1f%%): camino directo hacia tropas T10.')
            % (_tname(14), _pct(14))
        ))
    # Ramas costosas en insignias que conviene pausar antes de Reconocimiento/Escudo de Paz
    if _unlocked(10) and _pct(10) < 100.0 and (_pct(11) < 100.0 or _pct(9) < 45.0):
        hold_ids.add(10)
    elif _unlocked(10) and _pct(10) < 100.0:
        badge_targets.append((
            10,
            ('%s (%.1f%%): push to 100%% only if going for late-game Field Research PvP.'
             if en else
             '%s (%.1f%%): sube a 100%% solo si vas por Campo (PvP avanzado).')
            % (_tname(10), _pct(10))
        ))
    if _unlocked(5) and _pct(5) < 100.0 and (_pct(4) < 80.0 or _pct(11) < 50.0):
        hold_ids.add(5)

    if is_badge_day:
        headline = (
            'WEDNESDAY (VS Science Day) — Best day to spend Badges + Research Speedups'
            if en else
            'MIÉRCOLES (VS Día 3 Ciencia) — Hoy SÍ conviene gastar Insignias de investigación y aceleradores'
        )
        if 7 in non_badge_open:
            priority_ids.add(7)
            recs.append(
                ('Finish %s (%.1f%% → 100%%, no badges) to unlock Military Strategies.'
                 if en else
                 'Completa %s (%.1f%% → 100%%, solo recursos) para desbloquear Estrategias Militares.')
                % (_tname(7), _pct(7))
            )
        for tid, msg in badge_targets[:3]:
            priority_ids.add(tid)
            recs.append(msg)
    else:
        day_names = (
            ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
            if en else
            ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo']
        )
        dnm = day_names[wd % 7]
        headline = (
            '%s — SAVE Research Badges for Wednesday (VS Science); use resource-only trees today' % dnm
            if en else
            '%s — GUARDA tus Insignias de investigación para el miércoles (VS Ciencia); hoy usa ramas solo de recursos' % dnm
        )
        if non_badge_open:
            for tid in non_badge_open[:2]:
                priority_ids.add(tid)
                meta = SCIENCE_TABS[tid]
                recs.append(
                    ('Today (resources only): %s (%.1f%%) — %s'
                     if en else
                     'Hoy (solo recursos, sin insignias): %s (%.1f%%) — %s')
                    % (_tname(tid), _pct(tid), meta['note_en'] if en else meta['note_es'])
                )
        if badge_targets:
            _, msg0 = badge_targets[0]
            recs.append(
                ('Save badges for Wednesday → %s' if en else 'Guarda insignias para el miércoles → %s')
                % msg0
            )
            if len(badge_targets) > 1 and len(recs) < 4:
                _, msg1 = badge_targets[1]
                recs.append(
                    ('Next Wednesday priority → %s' if en else 'Siguiente prioridad de miércoles → %s')
                    % msg1
                )

    if 22 in hold_ids and len(recs) < 4:
        recs.append(
            ('Note: %s is at %.1f%% (past Cockpit) — avoid maxing it before Alliance Recognition & Peace Shield.'
             if en else
             'Nota: %s ya va en %.1f%% (pasó Cabina) — no gastes insignias en maxearla antes de Reconocimiento y Escudo de Paz.')
            % (_tname(22), _pct(22))
        )

    if not recs:
        recs.append(
            'Open the game with watch active to capture your live research tree.'
            if en else
            'Abre el juego con el watch activo para capturar tu árbol de investigación en vivo.'
        )

    # Construir tabla completa de ramas ordenada
    rows = []
    for tid, info in sorted(norm.items(), key=lambda x: x[1]['order']):
        meta = SCIENCE_TABS.get(tid, dict(
            en='Branch #%d' % tid, es='Rama #%d' % tid,
            stage='late', badges=True, order=info['order'],
            note_es='', note_en=''))
        pro = info['pro']
        st = info['st']
        if pro >= 100.0:
            skey = 'done'
            slbl = '100% ✓'
        elif st != 1:
            skey = 'locked'
            slbl = 'Locked' if en else 'Bloqueada'
        elif tid in priority_ids:
            skey = 'priority'
            slbl = '★ Priority' if en else '★ Prioridad'
        elif tid in hold_ids:
            skey = 'hold'
            slbl = 'Hold' if en else 'Pausar'
        elif pro > 0:
            skey = 'active'
            slbl = 'In progress' if en else 'En progreso'
        else:
            skey = 'open'
            slbl = 'Available' if en else 'Disponible'

        stage_lbl = {
            'early': 'Inicial' if not en else 'Early',
            'mid': 'Medio' if not en else 'Mid',
            'late': 'Avanzado' if not en else 'Late',
        }.get(meta['stage'], meta['stage'])

        rows.append(dict(
            tab_id=tid,
            nombre=_tname(tid),
            pro=pro,
            stage=stage_lbl,
            badges=bool(meta['badges']),
            badges_lbl=(
                ('Badges (Wed)' if en else 'Insignias (Mié)')
                if meta['badges']
                else ('Resources only' if en else 'Solo recursos')
            ),
            status_key=skey,
            status_lbl=slbl,
            ulv=info['ulv'],
            note=meta['note_en'] if en else meta['note_es'],
            order=info['order'],
        ))

    return dict(
        hq=int(hq_level or 0),
        is_badge_day=is_badge_day,
        headline=headline,
        recommendations=recs,
        rows=rows,
    )



