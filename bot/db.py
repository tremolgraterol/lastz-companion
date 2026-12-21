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
"""

# columnas agregadas despues — ALTER si la tabla ya existia sin ellas
_MIGRATE_COLS = {
    'kofi_events': [('tier_name', 'TEXT'), ('is_public', 'INTEGER')],
}


def _db_path(ranking_dir):
    return os.path.join(ranking_dir, 'lastz.db')


def connect(ranking_dir):
    """Abre (y crea/migra) la DB. Devuelve sqlite3.Connection."""
    os.makedirs(ranking_dir, exist_ok=True)
    con = sqlite3.connect(_db_path(ranking_dir), timeout=10)
    con.execute('PRAGMA journal_mode=WAL')
    con.executescript(SCHEMA)
    for tbl, cols in _MIGRATE_COLS.items():
        have = {r[1] for r in con.execute('PRAGMA table_info(%s)' % tbl)}
        for col, typ in cols:
            if col not in have:
                con.execute('ALTER TABLE %s ADD COLUMN %s %s'
                            % (tbl, col, typ))
    con.commit()
    _migrate(con, ranking_dir)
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


def save_vs(ranking_dir, ts_iso, dia, tema, rows):
    """rows = [(alianza, pos, nombre, score)] — incluye totales.
    src='live:<dia>:<tema>' replica el CSV por fecha: el ultimo snapshot
    del dia pisa al anterior, igual que el archivo."""
    src = 'live:%s:%s' % (dia, tema)
    try:
        con = connect(ranking_dir)
        con.execute('DELETE FROM vs_snapshots WHERE src=?', (src,))
        con.executemany(
            'INSERT INTO vs_snapshots(ts,dia,tema,alianza,pos,nombre,score,src)'
            ' VALUES(?,?,?,?,?,?,?,?)',
            [(ts_iso, dia, tema, a, p, n, int(s), src)
             for a, p, n, s in rows])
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
                rows.append((p[0], p[1], p[2], p[3]))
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
            con.execute('DELETE FROM vs_snapshots WHERE src=?', (rel,))
            n = 0
            for r in csv.DictReader(open(path, encoding='utf-8-sig')):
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


# ---------------- lectura (lado dashboard) ----------------

def presence_events(ranking_dir):
    """-> {uid: [(ts_dt, nombre, evento)]} ordenado, o None si no hay DB."""
    try:
        con = connect(ranking_dir)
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
    """-> {nombre: score} para la semana 'YYYY-Www': por cada
    (dia,tema) solo cuenta el snapshot mas reciente (como el CSV final)."""
    try:
        con = connect(ranking_dir)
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
        else:
            mejor[k][1][nombre] = score
    tot = {}
    for ts, m in mejor.values():
        for nm, sc in m.items():
            tot[nm] = tot.get(nm, 0) + sc
    return tot
