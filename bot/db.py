"""db.py — SQLite local para los datos vivos del bot.

Reemplaza al CSV como store primario de lectura (el dashboard consulta
 aqui). Los CSVs se siguen escribiendo como archivo/export para los
 scripts de ranking — nada se rompe.

  ranking/lastz.db
    presence_events(ts, uid, nombre, evento)
    vs_snapshots(ts, dia, tema, alianza, pos, nombre, score, src)
    meta(k, v)            — offsets de importacion
    imported_files(path, mtime, rows) — dedup de CSVs de VS

WAL mode: el watch escribe y el dashboard lee en paralelo sin locks.
"""
import os, csv, glob, sqlite3
import datetime as dt

SCHEMA = """
CREATE TABLE IF NOT EXISTS presence_events(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL, uid TEXT, nombre TEXT, evento TEXT);
CREATE INDEX IF NOT EXISTS ix_pres_ts ON presence_events(ts);
CREATE TABLE IF NOT EXISTS vs_snapshots(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL, dia TEXT, tema TEXT,
  alianza TEXT, pos INTEGER, nombre TEXT, score INTEGER,
  src TEXT);
CREATE INDEX IF NOT EXISTS ix_vs_dia ON vs_snapshots(dia, tema, ts);
CREATE TABLE IF NOT EXISTS imported_files(
  path TEXT PRIMARY KEY, mtime REAL, rows INTEGER);
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS kofi_events(
  message_id TEXT PRIMARY KEY, ts TEXT, type TEXT, amount TEXT,
  currency TEXT, from_name TEXT, message TEXT, url TEXT,
  tier_name TEXT, is_public INTEGER);
CREATE TABLE IF NOT EXISTS member_metrics(
  fecha TEXT NOT NULL,
  uid TEXT NOT NULL,
  nombre TEXT,
  rango INTEGER,
  nivel INTEGER,
  poder INTEGER,
  matanzas INTEGER,
  contrib_dia INTEGER,
  contrib_sem INTEGER,
  online INTEGER,
  offline_ms INTEGER,
  ts TEXT,
  PRIMARY KEY(fecha, uid));
CREATE INDEX IF NOT EXISTS ix_mm_fecha ON member_metrics(fecha);

CREATE TABLE IF NOT EXISTS former_locations (
    uid        TEXT PRIMARY KEY,
    nombre_now TEXT,
    al_abbr    TEXT,
    al_name    TEXT,
    rango      INTEGER,
    nivel      INTEGER,
    poder      INTEGER,
    matanzas   INTEGER,
    server_id  INTEGER,
    ban_type   INTEGER,
    ts         TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS vs_official (
    semana TEXT NOT NULL,
    kind   TEXT NOT NULL,
    uid    TEXT NOT NULL,
    nombre TEXT,
    pos    INTEGER,
    score  INTEGER,
    ts     TEXT,
    PRIMARY KEY(semana, kind, uid)
);
CREATE INDEX IF NOT EXISTS ix_vsoff_sem ON vs_official(semana, kind);
"""

# columnas agregadas despues — ALTER si la tabla ya existia sin ellas
_MIGRATE_COLS = {
    'kofi_events': [('tier_name', 'TEXT'), ('is_public', 'INTEGER')],
}


_INIT_DONE = set()


def _db_path(ranking_dir):
    return os.path.join(ranking_dir, 'lastz.db')


def connect(ranking_dir, run_migrate=False):
    """Abre (y crea/migra la primera vez en este proceso) la DB.
    Evita re-ejecutar WAL/DDL/_migrate en cada query para eliminar bloqueos
    SQLite entre el watch (escritor) y el dashboard (lector)."""
    os.makedirs(ranking_dir, exist_ok=True)
    dbp = os.path.abspath(_db_path(ranking_dir))
    con = sqlite3.connect(dbp, timeout=15)
    con.execute('PRAGMA busy_timeout=15000')
    need_init = (dbp not in _INIT_DONE) or (not os.path.exists(dbp))
    if need_init or run_migrate:
        con.execute('PRAGMA journal_mode=WAL')
        con.execute('PRAGMA synchronous=NORMAL')
        con.executescript(SCHEMA)
        for tbl, cols in _MIGRATE_COLS.items():
            have = {r[1] for r in con.execute('PRAGMA table_info(%s)' % tbl)}
            for col, typ in cols:
                if col not in have:
                    con.execute('ALTER TABLE %s ADD COLUMN %s %s'
                                % (tbl, col, typ))
        con.commit()
        _migrate(con, ranking_dir)
        _INIT_DONE.add(dbp)
    return con


def connect_ro(ranking_dir):
    """Conexion pura de solo lectura (WAL + query_only=ON + busy_timeout=15s).
    Nunca dispara escrituras ni _migrate() en refrescos del dashboard, evitando
    colisiones 'database is locked' mientras el watch guarda snapshots."""
    dbp = os.path.abspath(_db_path(ranking_dir))
    if dbp not in _INIT_DONE or not os.path.exists(dbp):
        c = connect(ranking_dir)
        c.close()
    con = sqlite3.connect(dbp, timeout=15)
    con.execute('PRAGMA busy_timeout=15000')
    con.execute('PRAGMA query_only=ON')
    return con


# ---------------- escritura (lado watch) ----------------

def log_presence(ranking_dir, ts, uid, nombre, evento):
    try:
        con = connect(ranking_dir)
        con.execute('INSERT INTO presence_events(ts,uid,nombre,evento)'
                    ' VALUES(?,?,?,?)', (ts, uid, nombre, evento))
        con.commit(); con.close()
    except Exception:
        pass  # la DB nunca debe tumbar el watch


def save_vs(ranking_dir, ts_iso, dia, tema, rows, force=False):
    """rows = [(alianza, pos, nombre, score)] — incluye totales.
    Reemplaza cualquier snapshot previo del mismo (dia, tema) para evitar
    duplicados entre live: y CSV importado.
    Proteccion monotonica: NUNCA sobreescribe un dia ya acumulado con un
    snapshot post-reset o parcial mucho menor (salvo force=True al sanar un
    arrastre envenenado o al sincronizar cierres oficiales del servidor)."""
    src = 'live:%s:%s' % (dia, tema)
    try:
        con = connect(ranking_dir)
        if not force:
            prev_mia, prev_n = con.execute(
                "SELECT COALESCE(SUM(CASE WHEN alianza='mia' THEN score ELSE 0 END), 0), COUNT(*)"
                " FROM vs_snapshots WHERE dia=? AND tema=?",
                (dia, tema)).fetchone()
            new_mia = sum(int(s or 0) for a, _, _, s in rows if a == 'mia')
            if prev_mia > 0 and (
                    new_mia < int(prev_mia * 0.85)
                    or (prev_n >= 20 and len(rows) < prev_n // 2)):
                con.close()
                return False
        con.execute('DELETE FROM vs_snapshots WHERE dia=? AND tema=?',
                    (dia, tema))
        con.executemany(
            'INSERT INTO vs_snapshots(ts,dia,tema,alianza,pos,nombre,score,src)'
            ' VALUES(?,?,?,?,?,?,?,?)',
            [(ts_iso, dia, tema, a, p, n, int(s), src)
             for a, p, n, s in rows])
        con.commit(); con.close()
        return True
    except Exception:
        return False


def save_vs_official(ranking_dir, ts_iso, semana, kind, rows):
    """Guarda ranking oficial del servidor (kind='week' o 'tournament'):
    rows = [(uid, nombre, pos, score)]."""
    if not rows or kind not in ('week', 'tournament'):
        return False
    try:
        con = connect(ranking_dir)
        con.execute('DELETE FROM vs_official WHERE semana=? AND kind=?',
                    (semana, kind))
        con.executemany(
            'INSERT OR REPLACE INTO vs_official(semana,kind,uid,nombre,pos,score,ts)'
            ' VALUES(?,?,?,?,?,?,?)',
            [(semana, kind, str(u or nm), nm, int(pos or 0), int(sc or 0), ts_iso)
             for u, nm, pos, sc in rows])
        con.commit(); con.close()
        return True
    except Exception:
        return False


def vs_official_scores(ranking_dir, semana, kind):
    """-> {nombre: score} del ranking oficial del servidor para (semana, kind),
    o None si aun no se ha sincronizado."""
    try:
        con = connect_ro(ranking_dir)
        rows = con.execute(
            'SELECT nombre, score FROM vs_official WHERE semana=? AND kind=?',
            (semana, kind)).fetchall()
        con.close()
    except Exception:
        return None
    if not rows:
        return None
    return {nm: int(sc or 0) for nm, sc in rows if nm}


def save_member_metrics(ranking_dir, ts_iso, fecha, rows):
    """Guarda snapshot diario de metricas de miembros:
    rows = [(uid, nombre, rango, nivel, poder, matanzas,
             contrib_dia, contrib_sem, online, offline_ms)].
    Preserva MAX(contrib_dia/contrib_sem) dentro de la misma fecha para evitar
    que un reinicio nocturno o lista vacia sobreescriba el acumulado del dia."""
    try:
        con = connect(ranking_dir)
        prev = {
            str(u): (int(cd or 0), int(cs or 0))
            for u, cd, cs in con.execute(
                'SELECT uid, contrib_dia, contrib_sem FROM member_metrics'
                ' WHERE fecha=?', (fecha,)).fetchall()
        }
        con.execute('DELETE FROM member_metrics WHERE fecha=?', (fecha,))
        merged = []
        for (uid, nombre, rango, nivel, poder, matanzas,
             cdia, csem, online, off_ms) in rows:
            u = str(uid)
            p_cd, p_cs = prev.get(u, (0, 0))
            merged.append((
                fecha, u, nombre, int(rango or 0), int(nivel or 0),
                int(poder or 0), int(matanzas or 0),
                max(int(cdia or 0), p_cd),
                max(int(csem or 0), p_cs),
                int(online or 0), int(off_ms or 0), ts_iso,
            ))
        con.executemany(
            'INSERT OR REPLACE INTO member_metrics'
            '(fecha,uid,nombre,rango,nivel,poder,matanzas,'
            ' contrib_dia,contrib_sem,online,offline_ms,ts)'
            ' VALUES(?,?,?,?,?,?,?,?,?,?,?,?)', merged)
        con.commit(); con.close()
    except Exception:
        pass


# ---------------- migracion CSV -> DB (una sola vez / por mtime) ----------------

def _meta(con, k):
    r = con.execute('SELECT v FROM meta WHERE k=?', (k,)).fetchone()
    return r[0] if r else None


def _set_meta(con, k, v):
    con.execute('INSERT OR REPLACE INTO meta(k,v) VALUES(?,?)', (k, v))


def _migrate(con, ranking_dir):
    _import_presence(con, ranking_dir)
    _import_vs(con, ranking_dir)
    _import_historial(con, ranking_dir)


def _import_presence(con, ranking_dir):
    """presencia_log.csv -> presence_events. Offset en meta: solo lee
    lo nuevo desde la ultima importacion (el watch escribe ambos)."""
    path = os.path.join(ranking_dir, 'presencia_log.csv')
    if not os.path.exists(path):
        return
    try:
        size = os.path.getsize(path)
        off = int(_meta(con, 'pres_csv_off') or 0)
        if off >= size:
            return
        with open(path, 'rb') as f:
            f.seek(off)
            chunk = f.read().decode('utf-8-sig', errors='replace')
            new_off = f.tell()
        rows = []
        for ln in chunk.splitlines():
            p = next(csv.reader([ln]), [])
            if len(p) >= 4 and p[0] != 'ts':
                exists = con.execute(
                    'SELECT 1 FROM presence_events'
                    ' WHERE ts=? AND uid=? AND evento=? LIMIT 1',
                    (p[0], p[1], p[3])).fetchone()
                if not exists:
                    rows.append((p[0], p[1], p[2], p[3]))
        if rows:
            con.executemany(
                'INSERT INTO presence_events(ts,uid,nombre,evento)'
                ' VALUES(?,?,?,?)', rows)
        _set_meta(con, 'pres_csv_off', str(new_off))
        con.commit()
    except Exception:
        pass


def _import_vs(con, ranking_dir):
    """vs/**/*.csv -> vs_snapshots. Re-importa un archivo solo si cambio
    su mtime (el watch lo reescribe cada ~30min con el ultimo ranking)."""
    for path in glob.glob(os.path.join(ranking_dir, 'vs', '*', '*.csv')):
        rel = os.path.relpath(path, ranking_dir).replace('\\', '/')
        try:
            mt = os.path.getmtime(path)
            row = con.execute(
                'SELECT mtime FROM imported_files WHERE path=?',
                (rel,)).fetchone()
            if row and row[0] >= mt:
                continue
            wdir_name = os.path.basename(os.path.dirname(path))
            fname = os.path.basename(path)[:-4]  # fecha_tema
            dia, _, tema = fname.partition('_')
            snap_ts = dt.datetime.fromtimestamp(mt).isoformat(
                timespec='seconds')
            con.execute('DELETE FROM vs_snapshots WHERE dia=? AND tema=?',
                        (dia, tema))
            n = 0
            with open(path, encoding='utf-8-sig') as _f:
                for r in csv.DictReader(_f):
                    al = (r.get('alianza') or '').strip()
                    if al not in ('mia', 'rival'):
                        continue  # saltar total_mia/total_rival
                    sc = ''.join(ch for ch in (r.get('score') or '')
                                 if ch.isdigit())
                    try:
                        pos = int(r.get('pos') or 0)
                    except ValueError:
                        pos = 0
                    con.execute(
                        'INSERT INTO vs_snapshots(ts,dia,tema,alianza,pos,'
                        'nombre,score,src) VALUES(?,?,?,?,?,?,?,?)',
                        (snap_ts, dia, tema, al, pos, r.get('nombre', '?'),
                         int(sc or 0), rel))
                    n += 1
            con.execute(
                'INSERT OR REPLACE INTO imported_files(path,mtime,rows)'
                ' VALUES(?,?,?)', (rel, mt, n))
            con.commit()
        except Exception:
            pass


def _import_historial(con, ranking_dir):
    """ranking/historial/<YYYY-MM-DD>/*.csv -> member_metrics (una vez por
    mtime de carpeta, solo si esa fecha no tiene datos live mas nuevos)."""
    hroot = os.path.join(ranking_dir, 'historial')
    if not os.path.isdir(hroot):
        return
    for hdir in sorted(glob.glob(os.path.join(hroot, '*'))):
        if not os.path.isdir(hdir):
            continue
        fecha = os.path.basename(hdir)
        try:
            dt.date.fromisoformat(fecha)
        except Exception:
            continue
        files = [os.path.join(hdir, fn) for fn in
                 ('poder.csv', 'matanzas.csv', 'diario.csv', 'semanal.csv')
                 if os.path.exists(os.path.join(hdir, fn))]
        if not files:
            continue
        mt = max(os.path.getmtime(p) for p in files)
        key = 'historial/' + fecha
        try:
            row = con.execute(
                'SELECT mtime FROM imported_files WHERE path=?',
                (key,)).fetchone()
            if row and row[0] >= mt:
                continue
            # no pisar un snapshot live del mismo dia que trae uid/rango/HQ
            has_live = con.execute(
                "SELECT 1 FROM member_metrics WHERE fecha=? AND uid NOT LIKE 'csv:%' LIMIT 1",
                (fecha,)).fetchone()
            if has_live:
                con.execute(
                    'INSERT OR REPLACE INTO imported_files(path,mtime,rows)'
                    ' VALUES(?,?,?)', (key, mt, 0))
                con.commit()
                continue

            def _read_tab(fname):
                p = os.path.join(hdir, fname)
                out = {}
                if not os.path.exists(p):
                    return out
                with open(p, encoding='utf-8-sig') as _f:
                    for r in csv.DictReader(_f):
                        nm = (r.get('nombre') or '').strip()
                        if not nm:
                            continue
                        v = ''.join(ch for ch in (r.get('valor') or '') if ch.isdigit())
                        out[nm] = int(v or 0)
                return out

            mp = _read_tab('poder.csv')
            mk = _read_tab('matanzas.csv')
            md = _read_tab('diario.csv')
            ms = _read_tab('semanal.csv')
            names = sorted(set(mp) | set(mk) | set(md) | set(ms))
            snap_ts = dt.datetime.fromtimestamp(mt).isoformat(timespec='seconds')
            con.execute("DELETE FROM member_metrics WHERE fecha=? AND uid LIKE 'csv:%'",
                        (fecha,))
            con.executemany(
                'INSERT OR REPLACE INTO member_metrics'
                '(fecha,uid,nombre,rango,nivel,poder,matanzas,'
                ' contrib_dia,contrib_sem,online,offline_ms,ts)'
                ' VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                [(fecha, 'csv:' + nm, nm, 0, 0, mp.get(nm, 0), mk.get(nm, 0),
                  md.get(nm, 0), ms.get(nm, 0), 0, 0, snap_ts)
                 for nm in names])
            con.execute(
                'INSERT OR REPLACE INTO imported_files(path,mtime,rows)'
                ' VALUES(?,?,?)', (key, mt, len(names)))
            con.commit()
        except Exception:
            pass


# ---------------- lectura (lado dashboard) ----------------

def presence_events(ranking_dir):
    """-> {uid: [(ts_dt, nombre, evento)]} ordenado, o None si no hay DB."""
    try:
        con = connect_ro(ranking_dir)
        rows = con.execute(
            'SELECT ts,uid,nombre,evento FROM presence_events'
            ' ORDER BY ts').fetchall()
        con.close()
    except Exception:
        return None
    por = {}
    for ts, uid, nombre, ev in rows:
        try:
            t = dt.datetime.fromisoformat(ts)
        except Exception:
            continue
        por.setdefault(uid, []).append((t, nombre or '?', ev or ''))
    return por


def vs_scores(ranking_dir, semana):
    """-> {nombre: score} para la semana 'YYYY-Www'.
    Prefiere el Ranking Semanal oficial del servidor (vs_official kind='week')
    cuando esta disponible; si no, suma el ultimo snapshot de cada (dia,tema)."""
    off = vs_official_scores(ranking_dir, semana, 'week')
    if off:
        return off
    try:
        con = connect_ro(ranking_dir)
        rows = con.execute(
            'SELECT dia,tema,ts,nombre,score FROM vs_snapshots'
            ' WHERE alianza=?', ('mia',)).fetchall()
        con.close()
    except Exception:
        return None
    # filtrar semana ISO del campo dia (fecha yyyy-mm-dd)
    ini = dt.date.fromisocalendar(int(semana[:4]), int(semana[6:]), 1)
    fin = ini + dt.timedelta(days=7)
    mejor = {}  # (dia,tema) -> (ts, {nombre:score})
    for dia, tema, ts, nombre, score in rows:
        try:
            d = dt.date.fromisoformat(dia)
        except Exception:
            continue
        if not (ini <= d < fin):
            continue
        k = (dia, tema)
        if k not in mejor or ts > mejor[k][0]:
            mejor[k] = (ts, {nombre: score})
        elif ts == mejor[k][0]:
            mejor[k][1][nombre] = score
    tot = {}
    for ts, m in mejor.values():
        for nm, sc in m.items():
            tot[nm] = tot.get(nm, 0) + sc
    return tot


def vs_week_duel_summary(ranking_dir, semana):
    """Resumen semanal del Duelo VS ('YYYY-Www') sumando el ultimo snapshot de
    cada dia con puntos > 0: mia_total, rival_total, days_won, days_lost,
    days_tied, y top por jugador de nuestra alianza."""
    try:
        ini = dt.date.fromisocalendar(int(semana[:4]), int(semana[6:]), 1)
        fin = ini + dt.timedelta(days=7)
        con = connect_ro(ranking_dir)
        rows = con.execute(
            'SELECT dia,tema,ts,alianza,nombre,score FROM vs_snapshots'
            ' WHERE dia>=? AND dia<?',
            (ini.isoformat(), fin.isoformat())).fetchall()
        con.close()
    except Exception:
        return None
    if not rows:
        return None
    mejor = {}  # (dia, tema) -> (ts, {mia_nm: sc}, {rival_nm: sc})
    for dia, tema, ts, al, nm, sc in rows:
        k = (dia, tema or '')
        val = int(sc or 0)
        if k not in mejor or ts > mejor[k][0]:
            mejor[k] = [ts, {}, {}]
        if ts == mejor[k][0]:
            if al == 'mia':
                mejor[k][1][nm or '?'] = max(val, mejor[k][1].get(nm or '?', 0))
            elif al == 'rival':
                mejor[k][2][nm or '?'] = max(val, mejor[k][2].get(nm or '?', 0))
    # Consolidar por fecha (en caso de varios temas el mismo dia)
    by_day = {}
    players = {}
    for (dia, _t), (_ts, m_map, r_map) in mejor.items():
        m_tot = sum(m_map.values())
        r_tot = sum(r_map.values())
        if m_tot <= 0 and r_tot <= 0:
            continue
        dm, dr = by_day.get(dia, (0, 0))
        by_day[dia] = (dm + m_tot, dr + r_tot)
        for nm, val in m_map.items():
            players[nm] = players.get(nm, 0) + val
    if not by_day:
        return None
    won = sum(1 for m, r in by_day.values() if m > r)
    lost = sum(1 for m, r in by_day.values() if m < r)
    tied = sum(1 for m, r in by_day.values() if m == r)
    ordered = sorted(players.items(), key=lambda kv: (-kv[1], kv[0].lower()))
    return dict(
        semana=semana,
        mia_total=sum(m for m, _ in by_day.values()),
        rival_total=sum(r for _, r in by_day.values()),
        days_won=won,
        days_lost=lost,
        days_tied=tied,
        n_days=len(by_day),
        top5=[(i, nm, sc) for i, (nm, sc) in enumerate(ordered[:5], 1) if sc > 0],
    )


def vs_today(ranking_dir, fecha=None):
    """-> dict(dia, tema, ts, mia=[(pos,nombre,score)], rival=[(pos,nombre,score)],
    mia_total, rival_total) del snapshot mas reciente para `fecha` (default: hoy,
    o el ultimo dia con datos de la semana ISO actual si hoy aun no tiene snapshot).
    Devuelve None si no hay datos en vs_snapshots."""
    try:
        con = connect_ro(ranking_dir)
    except Exception:
        return None
    try:
        if fecha:
            row = con.execute(
                'SELECT dia,tema,ts FROM vs_snapshots WHERE dia=?'
                ' ORDER BY ts DESC LIMIT 1', (fecha,)).fetchone()
        else:
            # Tomar siempre el dia mas reciente guardado: en UTC/hora juego el
            # nuevo dia VS puede arrancar antes de medianoche local del PC.
            row = con.execute(
                'SELECT dia,tema,ts FROM vs_snapshots'
                ' ORDER BY dia DESC, ts DESC LIMIT 1').fetchone()
        if not row:
            return None
        dia, tema, ts = row
        rows = con.execute(
            'SELECT alianza,pos,nombre,score FROM vs_snapshots'
            ' WHERE dia=? AND tema=? AND ts=?'
            ' ORDER BY score DESC, pos ASC',
            (dia, tema, ts)).fetchall()
    except Exception:
        return None
    finally:
        try:
            con.close()
        except Exception:
            pass
    mia, rival = [], []
    for al, pos, nm, sc in rows:
        item = (int(pos or 0), nm or '?', int(sc or 0))
        if al == 'mia':
            mia.append(item)
        elif al == 'rival':
            rival.append(item)
    return dict(
        dia=dia,
        tema=tema or '',
        ts=ts or '',
        mia=mia,
        rival=rival,
        mia_total=sum(x[2] for x in mia),
        rival_total=sum(x[2] for x in rival),
    )


def prev_iso_weeks(semana, count=4):
    """Devuelve lista de `count` semanas ISO 'YYYY-Www' terminando en `semana`
    (incluyendo cruces de ano W01 -> W52/W53)."""
    mon = dt.date.fromisocalendar(int(semana[:4]), int(semana[6:]), 1)
    out = []
    for k in range(count):
        d = mon - dt.timedelta(days=7 * k)
        iso = d.isocalendar()
        out.append('%04d-W%02d' % (iso[0], iso[1]))
    return out


def vs_scores_4weeks(ranking_dir, semana):
    """-> ({nombre: score_4sem}, semanas_con_datos).
    Prefiere el Ranking del Torneo oficial del servidor (vs_official
    kind='tournament') cuando existe para `semana`; si no, acumula las 4
    semanas ISO terminando en `semana` desde vs_snapshots."""
    off = vs_official_scores(ranking_dir, semana, 'tournament')
    if off:
        return off, 4
    wks = prev_iso_weeks(semana, 4)
    tot = {}
    n_wks = 0
    for w in wks:
        sc = vs_scores(ranking_dir, w)
        if sc:
            n_wks += 1
            for nm, v in sc.items():
                tot[nm] = tot.get(nm, 0) + int(v or 0)
    return tot, n_wks


def latest_member_metrics(ranking_dir):
    """-> (fecha, [dict(...)]) del ultimo snapshot de metricas en DB,
    o (None, []) si aun no hay registros."""
    try:
        con = connect_ro(ranking_dir)
        row = con.execute(
            'SELECT MAX(fecha) FROM member_metrics').fetchone()
        fecha = row[0] if row else None
        if not fecha:
            con.close()
            return None, []
        rows = con.execute(
            'SELECT uid,nombre,rango,nivel,poder,matanzas,'
            ' contrib_dia,contrib_sem,online,offline_ms,ts'
            ' FROM member_metrics WHERE fecha=?', (fecha,)).fetchall()
        con.close()
    except Exception:
        return None, []
    out = []
    for (uid, nombre, rango, nivel, poder, matanzas,
         cdia, csem, online, off_ms, ts) in rows:
        out.append(dict(
            uid=uid, nombre=nombre or '?', rango=int(rango or 0),
            nivel=int(nivel or 0), poder=int(poder or 0),
            matanzas=int(matanzas or 0), contrib_dia=int(cdia or 0),
            contrib_sem=int(csem or 0), online=bool(online),
            offline_ms=int(off_ms or 0), ts=ts or ''))
    return fecha, out


def available_weeks(ranking_dir):
    """Lista ordenada (mas reciente primero) de semanas ISO 'YYYY-Www'
    con datos en vs_snapshots o member_metrics (siempre incluye la actual)."""
    iso = dt.date.today().isocalendar()
    weeks = {'%04d-W%02d' % (iso[0], iso[1])}
    try:
        con = connect_ro(ranking_dir)
        for sql in ('SELECT DISTINCT dia FROM vs_snapshots',
                    'SELECT DISTINCT fecha FROM member_metrics'):
            for (dstr,) in con.execute(sql).fetchall():
                try:
                    w = dt.date.fromisoformat(dstr).isocalendar()
                    weeks.add('%04d-W%02d' % (w[0], w[1]))
                except Exception:
                    pass
        con.close()
    except Exception:
        pass
    return sorted(weeks, reverse=True)


def _rows_to_metrics(rows):
    out = []
    for (uid, nombre, rango, nivel, poder, matanzas,
         cdia, csem, online, off_ms, ts) in rows:
        out.append(dict(
            uid=uid, nombre=nombre or '?', rango=int(rango or 0),
            nivel=int(nivel or 0), poder=int(poder or 0),
            matanzas=int(matanzas or 0), contrib_dia=int(cdia or 0),
            contrib_sem=int(csem or 0), online=bool(online),
            offline_ms=int(off_ms or 0), ts=ts or ''))
    return out


def vs_scores_for_day(ranking_dir, fecha):
    """-> ({nombre: score}, tema, mia_total, rival_total) para una fecha exacta
    'YYYY-MM-DD' usando el snapshot mas reciente por (dia, tema)."""
    try:
        con = connect_ro(ranking_dir)
        rows = con.execute(
            'SELECT tema,ts,alianza,nombre,score FROM vs_snapshots'
            ' WHERE dia=?', (fecha,)).fetchall()
        con.close()
    except Exception:
        return {}, '', 0, 0
    if not rows:
        return {}, '', 0, 0
    mejor = {}  # tema -> [ts, {mia_nm: sc}, {rival_nm: sc}]
    for tema, ts, al, nombre, score in rows:
        t = tema or ''
        nm = nombre or '?'
        sc = int(score or 0)
        if t not in mejor or ts > mejor[t][0]:
            mejor[t] = [ts, {}, {}]
        if ts == mejor[t][0]:
            if al == 'mia':
                mejor[t][1][nm] = max(sc, mejor[t][1].get(nm, 0))
            elif al == 'rival':
                mejor[t][2][nm] = max(sc, mejor[t][2].get(nm, 0))
    tot = {}
    rival_tot = 0
    latest_tema = ''
    latest_ts = ''
    for t, (ts, m, r_map) in mejor.items():
        if ts >= latest_ts:
            latest_ts = ts
            latest_tema = t
        rival_tot += sum(r_map.values())
        for nm, sc in m.items():
            tot[nm] = tot.get(nm, 0) + sc
    return tot, latest_tema, sum(tot.values()), rival_tot


def available_days_for_week(ranking_dir, semana):
    """-> {fecha_iso: {'vs': bool, 'metrics': bool, 'presence': bool, 'tema': str}}
    para todos los dias dentro de la semana ISO 'YYYY-Www' que tengan algun dato."""
    try:
        ini = dt.date.fromisocalendar(int(semana[:4]), int(semana[6:]), 1)
        fin = ini + dt.timedelta(days=7)
    except Exception:
        return {}
    ini_s, fin_s = ini.isoformat(), fin.isoformat()
    info = {}
    try:
        con = connect_ro(ranking_dir)
        for dia, tema in con.execute(
            'SELECT dia, tema FROM vs_snapshots'
            ' WHERE dia>=? AND dia<? ORDER BY ts ASC',
            (ini_s, fin_s)).fetchall():
            d = info.setdefault(
                dia, dict(vs=False, metrics=False, presence=False, tema=''))
            d['vs'] = True
            if tema:
                d['tema'] = tema
        for (fecha,) in con.execute(
            'SELECT DISTINCT fecha FROM member_metrics'
            ' WHERE fecha>=? AND fecha<?',
            (ini_s, fin_s)).fetchall():
            d = info.setdefault(
                fecha, dict(vs=False, metrics=False, presence=False, tema=''))
            d['metrics'] = True
        for (pday,) in con.execute(
            'SELECT DISTINCT substr(ts,1,10) FROM presence_events'
            ' WHERE substr(ts,1,10)>=? AND substr(ts,1,10)<?',
            (ini_s, fin_s)).fetchall():
            d = info.setdefault(
                pday, dict(vs=False, metrics=False, presence=False, tema=''))
            d['presence'] = True
        con.close()
    except Exception:
        pass
    return info


def member_metrics_for_day(ranking_dir, fecha):
    """-> (fecha, [dict(...)]) del snapshot exacto de `fecha` ('YYYY-MM-DD'),
    o (None, []) si no existe snapshot de member_metrics para ese dia."""
    try:
        con = connect_ro(ranking_dir)
        rows = con.execute(
            'SELECT uid,nombre,rango,nivel,poder,matanzas,'
            ' contrib_dia,contrib_sem,online,offline_ms,ts'
            ' FROM member_metrics WHERE fecha=?', (fecha,)).fetchall()
        con.close()
    except Exception:
        return None, []
    if not rows:
        return None, []
    return fecha, _rows_to_metrics(rows)


def member_metrics_baseline_for_day(ranking_dir, fecha, lookback_days=7):
    """-> (fecha_base, [dict(...)]) del snapshot mas reciente estrictamente
    anterior a `fecha` (hasta `lookback_days` dias atras) para calcular
    deltas diarios (ayer vs hoy)."""
    try:
        d = dt.date.fromisoformat(fecha)
        lo = (d - dt.timedelta(days=lookback_days)).isoformat()
        con = connect_ro(ranking_dir)
        row = con.execute(
            'SELECT MAX(fecha) FROM member_metrics'
            ' WHERE fecha>=? AND fecha<?', (lo, fecha)).fetchone()
        fbase = row[0] if row else None
        if not fbase:
            con.close()
            return None, []
        rows = con.execute(
            'SELECT uid,nombre,rango,nivel,poder,matanzas,'
            ' contrib_dia,contrib_sem,online,offline_ms,ts'
            ' FROM member_metrics WHERE fecha=?', (fbase,)).fetchall()
        con.close()
    except Exception:
        return None, []
    return fbase, _rows_to_metrics(rows)


def member_metrics_for_week(ranking_dir, semana):
    """-> (fecha, [dict(...)]) del ultimo snapshot dentro de la semana ISO
    'YYYY-Www'. Si esa semana no tiene snapshot propio, devuelve (None, []).
    Conserva MAX(contrib_sem) de toda la semana por jugador para que un
    reinicio del domingo noche nunca borre la contribucion semanal acumulada."""
    try:
        ini = dt.date.fromisocalendar(int(semana[:4]), int(semana[6:]), 1)
        fin = ini + dt.timedelta(days=7)
        ini_s, fin_s = ini.isoformat(), fin.isoformat()
        con = connect_ro(ranking_dir)
        row = con.execute(
            'SELECT MAX(fecha) FROM member_metrics'
            ' WHERE fecha>=? AND fecha<?',
            (ini_s, fin_s)).fetchone()
        fecha = row[0] if row else None
        if not fecha:
            con.close()
            return None, []
        rows = con.execute(
            'SELECT uid,nombre,rango,nivel,poder,matanzas,'
            ' contrib_dia,contrib_sem,online,offline_ms,ts'
            ' FROM member_metrics WHERE fecha=?', (fecha,)).fetchall()
        max_by_uid = {}
        max_by_nm = {}
        for u, nm, cs in con.execute(
            'SELECT uid, nombre, MAX(contrib_sem) FROM member_metrics'
            ' WHERE fecha>=? AND fecha<? GROUP BY uid, nombre',
            (ini_s, fin_s)).fetchall():
            v = int(cs or 0)
            if v <= 0:
                continue
            us = str(u or '')
            if us and not us.startswith('csv:'):
                max_by_uid[us] = max(v, max_by_uid.get(us, 0))
            nk = (nm or '').strip().lower()
            if nk:
                max_by_nm[nk] = max(v, max_by_nm.get(nk, 0))
        con.close()
    except Exception:
        return None, []
    out = _rows_to_metrics(rows)
    for m in out:
        u = str(m.get('uid') or '')
        nk = (m.get('nombre') or '').strip().lower()
        best = max(
            m['contrib_sem'],
            max_by_uid.get(u, 0) if u and not u.startswith('csv:') else 0,
            max_by_nm.get(nk, 0),
        )
        m['contrib_sem'] = best
    return fecha, out


def member_metrics_baseline_for_week(ranking_dir, semana, fecha_fin=None):
    """-> (fecha_base, [dict(...)]) para calcular deltas (antes vs ahora)
    de la semana ISO 'YYYY-Www':
      1) Ultimo snapshot de la semana anterior (en los 14 dias previos al lunes),
         excepto si ese snapshot previo es 100% OCR legacy ('csv:') mientras
         la semana actual ya tiene UIDs reales (en ese caso usa el primer dia
         con UIDs reales de la propia semana para evitar falsos 'Nuevo').
      2) Si no hay previo, el snapshot mas antiguo dentro de la misma semana
         estrictamente anterior a `fecha_fin`.
    Devuelve (None, []) si solo existe un snapshot (o ninguno)."""
    try:
        ini = dt.date.fromisocalendar(int(semana[:4]), int(semana[6:]), 1)
        prev_min = ini - dt.timedelta(days=14)
        con = connect_ro(ranking_dir)
        row = con.execute(
            'SELECT MAX(fecha) FROM member_metrics'
            ' WHERE fecha>=? AND fecha<?',
            (prev_min.isoformat(), ini.isoformat())).fetchone()
        fecha = row[0] if row else None
        if fecha and fecha_fin:
            n_prev_real = con.execute(
                "SELECT COUNT(*) FROM member_metrics"
                " WHERE fecha=? AND uid NOT LIKE 'csv:%'",
                (fecha,)).fetchone()[0]
            n_fin_real = con.execute(
                "SELECT COUNT(*) FROM member_metrics"
                " WHERE fecha=? AND uid NOT LIKE 'csv:%'",
                (fecha_fin,)).fetchone()[0]
            if n_prev_real == 0 and n_fin_real > 0:
                alt = con.execute(
                    "SELECT MIN(fecha) FROM member_metrics"
                    " WHERE fecha>=? AND fecha<? AND uid NOT LIKE 'csv:%'",
                    (ini.isoformat(), fecha_fin)).fetchone()
                if alt and alt[0]:
                    fecha = alt[0]
        if not fecha and fecha_fin:
            row = con.execute(
                'SELECT MIN(fecha) FROM member_metrics'
                ' WHERE fecha>=? AND fecha<?',
                (ini.isoformat(), fecha_fin)).fetchone()
            fecha = row[0] if row else None
        if not fecha:
            con.close()
            return None, []
        rows = con.execute(
            'SELECT uid,nombre,rango,nivel,poder,matanzas,'
            ' contrib_dia,contrib_sem,online,offline_ms,ts'
            ' FROM member_metrics WHERE fecha=?', (fecha,)).fetchall()
        con.close()
    except Exception:
        return None, []
    return fecha, _rows_to_metrics(rows)


def former_members(ranking_dir):
    """Devuelve la lista de ex-miembros (jugadores que estuvieron en snapshots
    previos de member_metrics pero ya no aparecen en el corte mas reciente),
    conservando su ultimo registro real antes de salir."""
    try:
        con = connect_ro(ranking_dir)
    except Exception:
        return []
    try:
        row = con.execute('SELECT MAX(fecha) FROM member_metrics').fetchone()
        max_f = row[0] if row else None
        if not max_f:
            return []
        cur_rows = con.execute(
            'SELECT uid, nombre FROM member_metrics WHERE fecha=?',
            (max_f,)).fetchall()
        active_uids = {str(u) for u, _ in cur_rows
                       if u and not str(u).startswith('csv:')}
        active_names = {''.join((n or '').lower().split())
                        for _, n in cur_rows if n}
        old_rows = con.execute(
            'SELECT fecha, uid, nombre, rango, nivel, poder, matanzas,'
            ' contrib_dia, contrib_sem, online, offline_ms, ts'
            ' FROM member_metrics WHERE fecha < ?'
            ' ORDER BY fecha DESC, ts DESC', (max_f,)).fetchall()
    except Exception:
        return []
    finally:
        try:
            con.close()
        except Exception:
            pass

    best = {}
    for (fecha, uid, nombre, rango, nivel, poder, matanzas,
         cdia, csem, online, off_ms, ts) in old_rows:
        u = str(uid or '')
        nk = ''.join((nombre or '').lower().split())
        if not nk:
            continue
        if (u and not u.startswith('csv:') and u in active_uids) or (nk in active_names):
            continue
        key = u if (u and not u.startswith('csv:')) else ('name:' + nk)
        # si ya existe entrada real por uid con mismo nombre, no duplicar con csv:
        if key.startswith('name:') and any(
                ''.join((v['nombre'] or '').lower().split()) == nk
                for v in best.values()):
            continue
        if key not in best:
            best[key] = dict(
                fecha=fecha, uid=u, nombre=nombre or '?',
                rango=int(rango or 0), nivel=int(nivel or 0),
                poder=int(poder or 0), matanzas=int(matanzas or 0),
                contrib_dia=int(cdia or 0), contrib_sem=int(csem or 0),
                online=bool(online), offline_ms=int(off_ms or 0), ts=ts or '')
    out = list(best.values())
    out.sort(key=lambda r: (r['fecha'], r['poder']), reverse=True)
    return out


def member_timeline(ranking_dir, uid='', nombre=''):
    """Devuelve el historial completo guardado en SQLite para un jugador
    (activo o ex-miembro): dict(metrics=[...], vs=[...], last_pres='')."""
    nk = ''.join((nombre or '').lower().split())
    u = str(uid or '')
    real_uid = u if (u and not u.startswith('csv:')) else ''
    if not real_uid and not nk:
        return dict(metrics=[], vs=[], last_pres='')
    try:
        con = connect_ro(ranking_dir)
    except Exception:
        return dict(metrics=[], vs=[], last_pres='')
    try:
        # 1) member_metrics: por uid real o nombre exacto (case-insensitive)
        all_m = con.execute(
            'SELECT fecha, uid, nombre, rango, nivel, poder, matanzas,'
            ' contrib_dia, contrib_sem, online, offline_ms, ts'
            ' FROM member_metrics ORDER BY fecha DESC, ts DESC').fetchall()
        m_by_fecha = {}
        found_uid = real_uid
        for (fecha, muid, mnm, rango, nivel, poder, matanzas,
             cdia, csem, online, off_ms, ts) in all_m:
            mu = str(muid or '')
            mnk = ''.join((mnm or '').lower().split())
            match = ((found_uid and mu == found_uid)
                     or (nk and mnk == nk))
            if not match:
                continue
            if not found_uid and mu and not mu.startswith('csv:'):
                found_uid = mu
            if fecha not in m_by_fecha:
                m_by_fecha[fecha] = dict(
                    fecha=fecha, uid=mu, nombre=mnm or nombre,
                    rango=int(rango or 0), nivel=int(nivel or 0),
                    poder=int(poder or 0), matanzas=int(matanzas or 0),
                    contrib_dia=int(cdia or 0), contrib_sem=int(csem or 0),
                    online=bool(online), offline_ms=int(off_ms or 0),
                    ts=ts or '')
        metrics = sorted(m_by_fecha.values(),
                         key=lambda r: r['fecha'], reverse=True)

        # 2) vs_snapshots ('mia'): ultimo snapshot por (dia, tema)
        all_v = con.execute(
            'SELECT dia, tema, ts, pos, nombre, score FROM vs_snapshots'
            ' WHERE alianza=? ORDER BY dia DESC, ts DESC',
            ('mia',)).fetchall()
        v_by_dt = {}
        for dia, tema, ts, pos, vnm, sc in all_v:
            if nk and ''.join((vnm or '').lower().split()) != nk:
                continue
            k = (dia, tema)
            if k not in v_by_dt:
                v_by_dt[k] = dict(
                    dia=dia, tema=tema or '', pos=int(pos or 0),
                    score=int(sc or 0), ts=ts or '')
        vs_hist = sorted(v_by_dt.values(),
                         key=lambda r: r['dia'], reverse=True)

        # 3) ultimo evento en presence_events
        last_pres = ''
        if found_uid:
            pr = con.execute(
                'SELECT ts, evento FROM presence_events WHERE uid=?'
                ' ORDER BY ts DESC LIMIT 1', (found_uid,)).fetchone()
            if pr:
                last_pres = '%s (%s)' % (pr[0][:16].replace('T', ' '), pr[1])
        elif nombre:
            pr = con.execute(
                'SELECT ts, evento FROM presence_events WHERE lower(nombre)=lower(?)'
                ' ORDER BY ts DESC LIMIT 1', (nombre,)).fetchone()
            if pr:
                last_pres = '%s (%s)' % (pr[0][:16].replace('T', ' '), pr[1])
    except Exception:
        return dict(metrics=[], vs=[], last_pres='')
    finally:
        try:
            con.close()
        except Exception:
            pass
    return dict(uid=found_uid, metrics=metrics, vs=vs_hist, last_pres=last_pres)


def save_former_location(ranking_dir, uid, nombre_now='', al_abbr='',
                         al_name='', rango=0, nivel=0, poder=0,
                         matanzas=0, server_id=0, ban_type=0, ts=None):
    """Guarda/actualiza la ubicacion actual conocida de un ex-miembro por UID."""
    u = str(uid or '').strip()
    if not u or u.startswith('csv:'):
        return False
    ts_s = ts or dt.datetime.now().isoformat(timespec='seconds')
    try:
        con = connect(ranking_dir)
        con.execute(
            'INSERT OR REPLACE INTO former_locations('
            'uid,nombre_now,al_abbr,al_name,rango,nivel,poder,matanzas,'
            'server_id,ban_type,ts) VALUES(?,?,?,?,?,?,?,?,?,?,?)',
            (u, str(nombre_now or ''), str(al_abbr or ''), str(al_name or ''),
             int(rango or 0), int(nivel or 0), int(poder or 0),
             int(matanzas or 0), int(server_id or 0), int(ban_type or 0),
             ts_s))
        con.commit()
        con.close()
        return True
    except Exception:
        return False


def former_locations(ranking_dir):
    """-> {uid: dict(...)} con la ultima ubicacion conocida de ex-miembros."""
    try:
        con = connect_ro(ranking_dir)
        rows = con.execute(
            'SELECT uid,nombre_now,al_abbr,al_name,rango,nivel,poder,'
            ' matanzas,server_id,ban_type,ts FROM former_locations').fetchall()
        con.close()
    except Exception:
        return {}
    out = {}
    for (uid, nm, abbr, anm, rg, lv, pw, kl, srv, ban, ts) in rows:
        out[str(uid)] = dict(
            uid=str(uid), nombre_now=nm or '', al_abbr=abbr or '',
            al_name=anm or '', rango=int(rg or 0), nivel=int(lv or 0),
            poder=int(pw or 0), matanzas=int(kl or 0),
            server_id=int(srv or 0), ban_type=int(ban or 0), ts=ts or '')
    return out


def backup_weekly(ranking_dir, semana=None, min_interval_sec=21600, keep=16):
    """Crea/actualiza un respaldo atomico SQLite por semana ISO en
    `<ranking_dir>/backups/lastz_<YYYY-Www>.db` (seguro en WAL via .backup()).
    Respeta `min_interval_sec` para no escribir en cada tick; conserva las
    ultimas `keep` semanas."""
    src_path = _db_path(ranking_dir)
    if not os.path.exists(src_path):
        return None
    if not semana:
        iso = dt.datetime.now(dt.timezone.utc).date().isocalendar()
        semana = '%04d-W%02d' % (iso[0], iso[1])
    bdir = os.path.join(ranking_dir, 'backups')
    os.makedirs(bdir, exist_ok=True)
    dst_path = os.path.join(bdir, 'lastz_%s.db' % semana)
    if min_interval_sec > 0 and os.path.exists(dst_path):
        try:
            age = dt.datetime.now().timestamp() - os.path.getmtime(dst_path)
            if age < min_interval_sec:
                return None
        except Exception:
            pass
    tmp_path = dst_path + '.tmp'
    src = dst = None
    try:
        src = connect(ranking_dir)
        dst = sqlite3.connect(tmp_path)
        src.backup(dst)
        dst.close(); dst = None
        src.close(); src = None
        os.replace(tmp_path, dst_path)
    except Exception:
        for c in (dst, src):
            try:
                if c:
                    c.close()
            except Exception:
                pass
        try:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        except Exception:
            pass
        return None
    try:
        files = sorted(glob.glob(os.path.join(bdir, 'lastz_*-W*.db')),
                       reverse=True)
        for old in files[keep:]:
            try:
                os.remove(old)
            except Exception:
                pass
    except Exception:
        pass
    return dst_path


def list_backups(ranking_dir):
    """-> [(filename, abs_path, size_bytes, mtime_str)] de respaldos en
    `<ranking_dir>/backups/lastz_*.db`, ordenados mas reciente primero."""
    bdir = os.path.join(ranking_dir, 'backups')
    if not os.path.isdir(bdir):
        return []
    items = []
    for p in glob.glob(os.path.join(bdir, 'lastz_*.db')):
        try:
            st = os.stat(p)
            mt = dt.datetime.fromtimestamp(st.st_mtime).strftime('%Y-%m-%d %H:%M')
            items.append((st.st_mtime, os.path.basename(p), p, st.st_size, mt))
        except Exception:
            continue
    items.sort(key=lambda x: x[0], reverse=True)
    return [(fn, p, sz, mt) for _, fn, p, sz, mt in items]


def restore_backup(ranking_dir, backup_path):
    """Restaura `backup_path` sobre `<ranking_dir>/lastz.db` de forma atomica
    via SQLite `.backup()` (seguro incluso con WAL activo).
    Primero valida que el archivo sea una BD valida de lastz y guarda un
    respaldo de seguridad `lastz_pre_restore_<ts>.db`.
    Devuelve (True, safety_backup_path) o (False, error_msg)."""
    if not backup_path or not os.path.isfile(backup_path):
        return False, 'Backup file not found'
    # Validar que el backup es SQLite integro con tabla member_metrics
    chk = None
    try:
        chk = sqlite3.connect(backup_path)
        has_tbl = chk.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table'"
            " AND name='member_metrics'").fetchone()
        chk.close(); chk = None
        if not has_tbl:
            return False, 'Invalid backup: missing member_metrics table'
    except Exception as e:
        if chk:
            try:
                chk.close()
            except Exception:
                pass
        return False, 'Invalid SQLite backup: %s' % e

    # Guardar respaldo de seguridad previo antes de sobreescribir
    safety_path = None
    cur_path = _db_path(ranking_dir)
    if os.path.exists(cur_path):
        bdir = os.path.join(ranking_dir, 'backups')
        os.makedirs(bdir, exist_ok=True)
        tag = dt.datetime.now().strftime('%Y%m%d_%H%M%S')
        safety_path = os.path.join(bdir, 'lastz_pre_restore_%s.db' % tag)
        s_src = s_dst = None
        try:
            s_src = connect(ranking_dir)
            s_dst = sqlite3.connect(safety_path)
            s_src.backup(s_dst)
            s_dst.close(); s_dst = None
            s_src.close(); s_src = None
        except Exception:
            for c in (s_dst, s_src):
                if c:
                    try:
                        c.close()
                    except Exception:
                        pass
            safety_path = None

    # Restaurar atomicamente via SQLite .backup() sobre la BD destino
    src = dst = None
    try:
        src = sqlite3.connect(backup_path)
        dst = connect(ranking_dir)
        src.backup(dst)
        dst.close(); dst = None
        src.close(); src = None
        _INIT_DONE.discard(os.path.abspath(_db_path(ranking_dir)))
        return True, safety_path or ''
    except Exception as e:
        for c in (dst, src):
            if c:
                try:
                    c.close()
                except Exception:
                    pass
        return False, str(e)
