"""intel_radar.py — Modulo 100% aislado de inteligencia externa (Last Z Radar API).

Consulta exclusivamente la API oficial publica https://api.lastzradar.com/v1/
(sin Frida, sin tocar Survival.exe, sin conexion con el chatbot ni el chat del juego).
Guarda cache local en SQLite (ranking/intel_cache.db) separada de lastz.db para
no competir por locks ni gastar cuota diaria repetidamente.

API key: se lee SOLO desde config.local.json ('lastzradar_api_key') o variable
de entorno LASTZRADAR_API_KEY. Nunca se guarda en config.json ni se imprime.
"""
import collections
import csv
import datetime as dt
import gzip
import html as _html
import json
import os
import re
import sqlite3
import statistics
import time
import urllib.error
import urllib.parse
import urllib.request

API_BASE = 'https://api.lastzradar.com/v1'
SITE_BASE = 'https://lastzradar.com'
USER_AGENT = 'lastz-companion-intel/1.0 (+https://github.com/tremolgraterol/lastz-companion)'

CACHE_SCHEMA = """
CREATE TABLE IF NOT EXISTS server_index (
    server INTEGER PRIMARY KEY,
    alliance_ids_json TEXT NOT NULL DEFAULT '[]',
    alliance_count INTEGER NOT NULL DEFAULT 0,
    player_count INTEGER NOT NULL DEFAULT 0,
    fetched_at INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS alliances (
    alliance_id TEXT PRIMARY KEY,
    server INTEGER NOT NULL,
    tag TEXT NOT NULL DEFAULT '',
    name TEXT NOT NULL DEFAULT '',
    power INTEGER NOT NULL DEFAULT 0,
    member_count INTEGER NOT NULL DEFAULT 0,
    max_members INTEGER NOT NULL DEFAULT 0,
    leader TEXT NOT NULL DEFAULT '',
    gift_level INTEGER NOT NULL DEFAULT 0,
    language TEXT NOT NULL DEFAULT '',
    hq30_count INTEGER NOT NULL DEFAULT 0,
    hq28_plus INTEGER NOT NULL DEFAULT 0,
    total_kills INTEGER NOT NULL DEFAULT 0,
    top_power INTEGER NOT NULL DEFAULT 0,
    roster_complete INTEGER NOT NULL DEFAULT 0,
    fetched_at INTEGER NOT NULL DEFAULT 0,
    raw_json TEXT NOT NULL DEFAULT '{}',
    srv_rank INTEGER NOT NULL DEFAULT 0,
    radar_updated_at INTEGER NOT NULL DEFAULT 0,
    hq_max INTEGER NOT NULL DEFAULT 0,
    hq_avg REAL NOT NULL DEFAULT 0,
    hq_27_29 INTEGER NOT NULL DEFAULT 0,
    hq_24_26 INTEGER NOT NULL DEFAULT 0,
    hq_le_23 INTEGER NOT NULL DEFAULT 0,
    hive_x INTEGER,
    hive_y INTEGER
);
CREATE INDEX IF NOT EXISTS idx_alliances_srv_pwr
    ON alliances(server, power DESC);
CREATE TABLE IF NOT EXISTS players (
    uid TEXT PRIMARY KEY,
    server INTEGER NOT NULL DEFAULT 0,
    name TEXT NOT NULL DEFAULT '',
    alliance_id TEXT NOT NULL DEFAULT '',
    alliance_tag TEXT NOT NULL DEFAULT '',
    power INTEGER NOT NULL DEFAULT 0,
    max_power INTEGER NOT NULL DEFAULT 0,
    kills INTEGER NOT NULL DEFAULT 0,
    hq_level INTEGER NOT NULL DEFAULT 0,
    vip INTEGER NOT NULL DEFAULT 0,
    army_power INTEGER NOT NULL DEFAULT 0,
    hero_power INTEGER NOT NULL DEFAULT 0,
    vehicle_power INTEGER NOT NULL DEFAULT 0,
    science_power INTEGER NOT NULL DEFAULT 0,
    building_power INTEGER NOT NULL DEFAULT 0,
    troops_lost INTEGER NOT NULL DEFAULT 0,
    battles_won INTEGER NOT NULL DEFAULT 0,
    battles_lost INTEGER NOT NULL DEFAULT 0,
    visiting INTEGER NOT NULL DEFAULT 0,
    loc_server INTEGER NOT NULL DEFAULT 0,
    shield_active INTEGER NOT NULL DEFAULT 0,
    shield_ends_at INTEGER NOT NULL DEFAULT 0,
    squads_json TEXT NOT NULL DEFAULT '[]',
    prev_names_json TEXT NOT NULL DEFAULT '[]',
    fetched_at INTEGER NOT NULL DEFAULT 0,
    raw_json TEXT NOT NULL DEFAULT '{}',
    pos_x INTEGER,
    pos_y INTEGER,
    radar_updated_at INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_players_alliance
    ON players(alliance_id, power DESC);
CREATE TABLE IF NOT EXISTS meta (
    k TEXT PRIMARY KEY,
    v TEXT NOT NULL DEFAULT ''
);
"""

_ALLIANCE_EXTRA_COLS = (
    ('srv_rank', 'INTEGER NOT NULL DEFAULT 0'),
    ('radar_updated_at', 'INTEGER NOT NULL DEFAULT 0'),
    ('hq_max', 'INTEGER NOT NULL DEFAULT 0'),
    ('hq_avg', 'REAL NOT NULL DEFAULT 0'),
    ('hq_27_29', 'INTEGER NOT NULL DEFAULT 0'),
    ('hq_24_26', 'INTEGER NOT NULL DEFAULT 0'),
    ('hq_le_23', 'INTEGER NOT NULL DEFAULT 0'),
    ('hive_x', 'INTEGER'),
    ('hive_y', 'INTEGER'),
)

_PLAYER_EXTRA_COLS = (
    ('pos_x', 'INTEGER'),
    ('pos_y', 'INTEGER'),
    ('radar_updated_at', 'INTEGER NOT NULL DEFAULT 0'),
)

_FACTION_SHORT = {
    'Wings of Dawn': 'WoD',
    'Blood Rose': 'BR',
    'Guard of Order': 'GoO',
}


class RadarError(Exception):
    """Error controlado del cliente Last Z Radar."""

    def __init__(self, message, status_code=0, payload=None):
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload


def parse_server_range(spec, max_servers=30):
    """Convierte '100-110' o '101, 102, 105-107' -> lista ordenada de enteros.
    Limita a max_servers para evitar escaneos accidentales gigantes."""
    if not spec:
        return []
    out = set()
    for part in re.split(r'[,;\s]+', str(spec).strip()):
        if not part:
            continue
        m = re.match(r'^(\d{1,5})\s*-\s*(\d{1,5})$', part)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            if a > b:
                a, b = b, a
            if b - a > 100:
                b = a + 100
            for s in range(max(1, a), b + 1):
                out.add(s)
        elif re.match(r'^\d{1,5}$', part):
            v = int(part)
            if v >= 1:
                out.add(v)
    return sorted(out)[:max_servers]


def default_server_range_for(my_server):
    """Genera un rango vecino generico alrededor del servidor del usuario."""
    try:
        s = int(my_server)
    except (TypeError, ValueError):
        return ''
    if s <= 0:
        return ''
    lo = max(1, s - 4)
    hi = s + 6
    return '%d-%d' % (lo, hi)


def fmt_power(val):
    """Formatea poder compacto: 1.42B / 173.4M / 850K."""
    try:
        n = float(val or 0)
    except (TypeError, ValueError):
        return '0'
    if n >= 1e9:
        return '%.2fB' % (n / 1e9)
    if n >= 1e6:
        return '%.1fM' % (n / 1e6)
    if n >= 1e3:
        return '%.1fK' % (n / 1e3)
    return str(int(n))


def fmt_age(ts):
    """Formatea antiguedad humana de un timestamp unix."""
    try:
        ts = int(ts or 0)
    except (TypeError, ValueError):
        return '—'
    if ts <= 0:
        return '—'
    sec = max(0, int(time.time()) - ts)
    if sec < 60:
        return '%ds' % sec
    if sec < 3600:
        return '%dm' % (sec // 60)
    if sec < 86400:
        return '%.1fh' % (sec / 3600.0)
    return '%.1fd' % (sec / 86400.0)


def format_game_coords(x, y, server=None):
    """Formato de coordenadas legible/copiable para Last Z."""
    if x is None or y is None:
        return '—'
    try:
        xi, yi = int(x), int(y)
    except (TypeError, ValueError):
        return '—'
    if server:
        return 'S:%d X:%d Y:%d' % (int(server), xi, yi)
    return 'X:%d Y:%d' % (xi, yi)


def hq_distribution(members):
    """Distribucion completa de niveles HQ de una lista de miembros."""
    lvs = []
    exact = collections.Counter()
    b30 = b28p = b27_29 = b24_26 = b_le23 = 0
    for m in (members or []):
        if not isinstance(m, dict):
            continue
        hq = int(m.get('hq_level') or 0)
        if hq <= 0:
            continue
        lvs.append(hq)
        exact[hq] += 1
        if hq >= 30:
            b30 += 1
        elif hq >= 27:
            b27_29 += 1
        elif hq >= 24:
            b24_26 += 1
        else:
            b_le23 += 1
        if hq >= 28:
            b28p += 1
    hq_max = max(lvs) if lvs else 0
    hq_avg = round(sum(lvs) / float(len(lvs)), 1) if lvs else 0.0

    # Resumen nivel por nivel para Dossier
    parts = []
    if b30:
        parts.append('HQ30+: %d' % b30)
    for lv in (29, 28, 27, 26, 25, 24):
        if exact.get(lv):
            parts.append('HQ%d: %d' % (lv, exact[lv]))
    if b_le23:
        parts.append('≤23: %d' % b_le23)
    detail = ' | '.join(parts) if parts else '—'
    compact = '%d·%d·%d·%d' % (b30, b27_29, b24_26, b_le23)
    return {
        'max': hq_max,
        'avg': hq_avg,
        'b30': b30,
        'b28_plus': b28p,
        'b27_29': b27_29,
        'b24_26': b24_26,
        'b_le23': b_le23,
        'exact': dict(exact),
        'compact': compact,
        'detail': detail,
    }


def alliance_hive_coords(members):
    """Calcula la posicion mediana (Hive) de los miembros con coordenadas."""
    xs, ys = [], []
    for m in (members or []):
        if not isinstance(m, dict):
            continue
        x, y = m.get('x'), m.get('y')
        if x is not None and y is not None:
            try:
                xs.append(int(x))
                ys.append(int(y))
            except (TypeError, ValueError):
                pass
    if not xs:
        return None, None
    return int(round(statistics.median(xs))), int(round(statistics.median(ys)))


def extract_alliance_power_rank(raw):
    """Extrae el puesto oficial del servidor desde raw['ranks']."""
    if not isinstance(raw, dict):
        return 0
    for r in (raw.get('ranks') or []):
        if isinstance(r, dict) and r.get('board') == 'alliance_power':
            try:
                return int(r.get('pos') or 0)
            except (TypeError, ValueError):
                pass
    return 0


def summarize_player_squads(player):
    """Resume el escuadron principal: poder, tipo/tier de tropa y faccion."""
    squads = (player.get('squads') if isinstance(player, dict) else None) or []
    valid = [s for s in squads if isinstance(s, dict)]
    if not valid:
        return {
            'sq1_power': 0,
            'troop_label': '',
            'faction_label': '',
            'short_label': '',
            'squad_count': 0,
        }
    valid.sort(key=lambda s: int(s.get('power') or 0), reverse=True)
    s1 = valid[0]
    sq1_pwr = int(s1.get('power') or 0)

    # Tropas del escuadron principal (tier + nombre exacto)
    tts = [t for t in (s1.get('troop_types') or []) if isinstance(t, dict)]
    tts.sort(key=lambda t: (int(t.get('tier') or 0), int(t.get('count') or 0)), reverse=True)
    troop_lbl = ''
    if tts:
        t0 = tts[0]
        tier = t0.get('tier')
        nm = str(t0.get('name') or '').strip()
        troop_lbl = ('T%s %s' % (tier, nm)).strip() if tier else nm

    # Faccion dominante de los 5 heroes del escuadron #1
    fac_cnt = collections.Counter()
    for h in (s1.get('heroes') or []):
        if isinstance(h, dict) and h.get('faction'):
            fac_cnt[str(h['faction'])] += 1
    fac_lbl = ''
    fac_short = ''
    if fac_cnt:
        top_fac, cnt = fac_cnt.most_common(1)[0]
        fac_lbl = '%d× %s' % (cnt, top_fac)
        fac_short = '%d×%s' % (cnt, _FACTION_SHORT.get(top_fac, top_fac[:4]))

    parts = [x for x in (troop_lbl, fac_short) if x]
    return {
        'sq1_power': sq1_pwr,
        'troop_label': troop_lbl,
        'faction_label': fac_lbl,
        'short_label': ' · '.join(parts),
        'squad_count': len(valid),
    }


def _local_cfg_path(base_dir):
    return os.path.join(base_dir, 'config.local.json')


def load_local_intel_cfg(base_dir):
    """Lee ajustes privados de Intel desde config.local.json (o env)."""
    res = {'lastzradar_api_key': '', 'intel_servers': ''}
    p = _local_cfg_path(base_dir)
    if os.path.exists(p):
        try:
            with open(p, encoding='utf-8') as f:
                loc = json.load(f)
            if isinstance(loc, dict):
                res['lastzradar_api_key'] = str(loc.get('lastzradar_api_key') or '').strip()
                res['intel_servers'] = str(loc.get('intel_servers') or '').strip()
        except Exception:
            pass
    if not res['lastzradar_api_key']:
        env_k = os.environ.get('LASTZRADAR_API_KEY', '').strip()
        if env_k:
            res['lastzradar_api_key'] = env_k
    return res


def save_local_intel_cfg(base_dir, api_key=None, intel_servers=None):
    """Guarda API key y rango de servidores SOLO en config.local.json."""
    p = _local_cfg_path(base_dir)
    loc = {}
    if os.path.exists(p):
        try:
            with open(p, encoding='utf-8') as f:
                data = json.load(f)
            if isinstance(data, dict):
                loc = data
        except Exception:
            loc = {}
    if api_key is not None:
        loc['lastzradar_api_key'] = str(api_key).strip()
    if intel_servers is not None:
        loc['intel_servers'] = str(intel_servers).strip()
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(loc, f, indent=2, ensure_ascii=False)
    return p


class IntelCache:
    """Cache SQLite dedicada para datos de Last Z Radar (ranking/intel_cache.db)."""

    def __init__(self, rank_dir):
        self.rank_dir = rank_dir
        self.db_path = os.path.join(rank_dir, 'intel_cache.db')
        os.makedirs(rank_dir, exist_ok=True)
        with self._conn() as con:
            con.executescript(CACHE_SCHEMA)
            self._migrate(con)
            self._backfill_derived(con)

    def _conn(self):
        con = sqlite3.connect(self.db_path, timeout=15)
        con.row_factory = sqlite3.Row
        try:
            con.execute('PRAGMA journal_mode=WAL')
            con.execute('PRAGMA busy_timeout=10000')
        except Exception:
            pass
        return con

    @staticmethod
    def _migrate(con):
        for tbl, extras in (('alliances', _ALLIANCE_EXTRA_COLS),
                            ('players', _PLAYER_EXTRA_COLS)):
            cols = {r['name'] for r in con.execute('PRAGMA table_info(%s)' % tbl)}
            for col, decl in extras:
                if col not in cols:
                    con.execute('ALTER TABLE %s ADD COLUMN %s %s' % (tbl, col, decl))

    @staticmethod
    def _backfill_derived(con):
        """Rellena columnas nuevas (hq_avg, srv_rank, radar_updated_at, hive_x/y)
        para filas cacheadas en versiones anteriores sin gastar cuota API."""
        rows = con.execute(
            "SELECT alliance_id, raw_json FROM alliances "
            "WHERE (hq_avg = 0 OR radar_updated_at = 0) AND raw_json != '{}'"
        ).fetchall()
        for r in rows:
            try:
                raw = json.loads(r['raw_json'])
            except Exception:
                continue
            members = raw.get('members') or []
            hd = hq_distribution(members)
            hx, hy = alliance_hive_coords(members)
            rk = extract_alliance_power_rank(raw)
            rup = int(raw.get('updated_at') or 0)
            con.execute(
                """UPDATE alliances
                   SET srv_rank=?, radar_updated_at=?, hq_max=?, hq_avg=?,
                       hq30_count=?, hq28_plus=?, hq_27_29=?, hq_24_26=?,
                       hq_le_23=?, hive_x=?, hive_y=?
                   WHERE alliance_id=?""",
                (rk, rup, hd['max'], hd['avg'], hd['b30'], hd['b28_plus'],
                 hd['b27_29'], hd['b24_26'], hd['b_le23'], hx, hy, r['alliance_id']),
            )
        prows = con.execute(
            "SELECT uid, raw_json FROM players "
            "WHERE radar_updated_at = 0 AND raw_json != '{}'"
        ).fetchall()
        for r in prows:
            try:
                raw = json.loads(r['raw_json'])
            except Exception:
                continue
            loc = raw.get('location') if isinstance(raw.get('location'), dict) else {}
            px = raw.get('x') if raw.get('x') is not None else loc.get('x')
            py = raw.get('y') if raw.get('y') is not None else loc.get('y')
            rup = int(raw.get('updated_at') or 0)
            con.execute(
                'UPDATE players SET pos_x=?, pos_y=?, radar_updated_at=? WHERE uid=?',
                (px, py, rup, r['uid']),
            )

    def set_meta(self, k, v):
        val = json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v
        with self._conn() as con:
            con.execute(
                'INSERT OR REPLACE INTO meta(k, v) VALUES (?, ?)', (k, val))

    def get_meta(self, k, default=None):
        with self._conn() as con:
            row = con.execute('SELECT v FROM meta WHERE k=?', (k,)).fetchone()
        if not row:
            return default
        try:
            return json.loads(row['v'])
        except Exception:
            return row['v']

    def save_server_index(self, server, alliance_ids, player_count=0):
        now = int(time.time())
        with self._conn() as con:
            con.execute(
                """INSERT OR REPLACE INTO server_index
                   (server, alliance_ids_json, alliance_count, player_count, fetched_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (int(server), json.dumps(list(alliance_ids)),
                 len(alliance_ids), int(player_count or 0), now),
            )

    def get_server_index(self, server, max_age_sec=86400):
        with self._conn() as con:
            row = con.execute(
                'SELECT * FROM server_index WHERE server=?', (int(server),)
            ).fetchone()
        if not row:
            return None
        if max_age_sec > 0 and (int(time.time()) - int(row['fetched_at'])) > max_age_sec:
            return None
        return {
            'server': int(row['server']),
            'alliance_ids': json.loads(row['alliance_ids_json'] or '[]'),
            'alliance_count': int(row['alliance_count']),
            'player_count': int(row['player_count']),
            'fetched_at': int(row['fetched_at']),
        }

    def save_alliance(self, data):
        if not isinstance(data, dict) or not data.get('id'):
            return None
        now = int(time.time())
        aid = str(data['id'])
        srv = int(data.get('server') or 0)
        tag = str(data.get('tag') or '')
        name = str(data.get('name') or '')
        power = int(data.get('power') or 0)
        m_cnt = int(data.get('member_count') or 0)
        max_m = int(data.get('max_members') or 0)
        leader_obj = data.get('leader')
        if isinstance(leader_obj, dict):
            leader = str(leader_obj.get('name') or leader_obj.get('uid') or '')
        else:
            leader = str(leader_obj or '')
        gift = int(data.get('gift_level') or 0)
        lang_v = str(data.get('language') or '')
        members = data.get('members') or []
        hd = hq_distribution(members)
        hx, hy = alliance_hive_coords(members)
        srv_rk = extract_alliance_power_rank(data)
        rup = int(data.get('updated_at') or 0)
        tot_kills = 0
        top_pwr = 0
        for m in members:
            if not isinstance(m, dict):
                continue
            tot_kills += int(m.get('kills') or 0)
            mp = int(m.get('power') or 0)
            if mp > top_pwr:
                top_pwr = mp
            if not leader and int(m.get('rank') or 0) == 5:
                leader = str(m.get('name') or '')
        if not m_cnt and members:
            m_cnt = len(members)
        if not power and members:
            power = sum(int(m.get('power') or 0) for m in members if isinstance(m, dict))
        rc = 1 if data.get('roster_complete', True) else 0
        raw = json.dumps(data, ensure_ascii=False)
        with self._conn() as con:
            con.execute(
                """INSERT OR REPLACE INTO alliances
                   (alliance_id, server, tag, name, power, member_count, max_members,
                    leader, gift_level, language, hq30_count, hq28_plus, total_kills,
                    top_power, roster_complete, fetched_at, raw_json,
                    srv_rank, radar_updated_at, hq_max, hq_avg,
                    hq_27_29, hq_24_26, hq_le_23, hive_x, hive_y)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                           ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (aid, srv, tag, name, power, m_cnt, max_m, leader, gift, lang_v,
                 hd['b30'], hd['b28_plus'], tot_kills, top_pwr, rc, now, raw,
                 srv_rk, rup, hd['max'], hd['avg'],
                 hd['b27_29'], hd['b24_26'], hd['b_le23'], hx, hy),
            )
        return aid

    def get_alliance(self, alliance_id, max_age_sec=21600):
        with self._conn() as con:
            row = con.execute(
                'SELECT * FROM alliances WHERE alliance_id=?', (str(alliance_id),)
            ).fetchone()
        if not row:
            return None
        if max_age_sec > 0 and (int(time.time()) - int(row['fetched_at'])) > max_age_sec:
            return None
        return self._row_to_alliance(row, include_raw=True)

    def is_alliance_fresh(self, alliance_id, hot_ttl=86400, cold_ttl=2592000,
                          min_power=500_000_000, min_members=15):
        """TTL inteligente: alianzas pequenas/muertas (<500M y <15 miemb.)
        quedan congeladas 30 dias para no desperdiciar cuota diaria."""
        with self._conn() as con:
            row = con.execute(
                'SELECT power, member_count, fetched_at FROM alliances WHERE alliance_id=?',
                (str(alliance_id),),
            ).fetchone()
        if not row:
            return False
        age = int(time.time()) - int(row['fetched_at'] or 0)
        is_small = (int(row['power'] or 0) < int(min_power)
                    and int(row['member_count'] or 0) < int(min_members))
        ttl = cold_ttl if is_small else hot_ttl
        return ttl <= 0 or age <= ttl

    def find_cached_member(self, uid='', name='', server=None):
        """Busca un jugador a 0 CUOTA en players y en todos los rosters de alliances cacheadas."""
        u = str(uid or '').strip()
        nm_l = str(name or '').strip().lower()
        if not u and not nm_l:
            return None
        with self._conn() as con:
            # 1. Tabla players (enriquecidos con escuadrones)
            if u:
                r = con.execute('SELECT * FROM players WHERE uid=?', (u,)).fetchone()
                if r:
                    return self._row_to_player(r)
            if nm_l:
                if server:
                    r = con.execute(
                        'SELECT * FROM players WHERE server=? AND LOWER(name)=?',
                        (int(server), nm_l),
                    ).fetchone()
                else:
                    r = con.execute(
                        'SELECT * FROM players WHERE LOWER(name)=? ORDER BY power DESC LIMIT 1',
                        (nm_l,),
                    ).fetchone()
                if r:
                    return self._row_to_player(r)

            # 2. Barrido en rosters de todas las alianzas cacheadas (0 req API)
            sql = 'SELECT alliance_id, server, tag, name, fetched_at, raw_json FROM alliances'
            params = []
            if server:
                sql += ' WHERE server=?'
                params.append(int(server))
            sql += ' ORDER BY power DESC'
            rows = con.execute(sql, params).fetchall()

        for row in rows:
            raw_s = row['raw_json'] or ''
            if u and (u not in raw_s):
                continue
            if not u and nm_l and (nm_l not in raw_s.lower()):
                continue
            try:
                raw = json.loads(raw_s)
            except Exception:
                continue
            for m in (raw.get('members') or []):
                if not isinstance(m, dict):
                    continue
                mu = str(m.get('uid') or '')
                mn = str(m.get('name') or '')
                if (u and mu == u) or (nm_l and mn.lower() == nm_l):
                    return {
                        'uid': mu,
                        'server': int(row['server']),
                        'name': mn,
                        'alliance_id': str(row['alliance_id']),
                        'alliance_tag': str(row['tag'] or ''),
                        'power': int(m.get('power') or 0),
                        'max_power': int(m.get('power') or 0),
                        'kills': int(m.get('kills') or 0),
                        'hq_level': int(m.get('hq_level') or 0),
                        'vip': 0,
                        'army_power': 0, 'hero_power': 0, 'vehicle_power': 0,
                        'science_power': 0, 'building_power': 0,
                        'troops_lost': 0, 'battles_won': 0, 'battles_lost': 0,
                        'visiting': bool((m.get('location') or {}).get('visiting')),
                        'loc_server': int((m.get('location') or {}).get('server') or row['server']),
                        'shield_active': False, 'shield_ends_at': 0,
                        'pos_x': m.get('x'), 'pos_y': m.get('y'),
                        'squads': [], 'previous_names': [],
                        'squad_summary': summarize_player_squads({}),
                        'fetched_at': int(row['fetched_at'] or 0),
                        'from_alliance_cache': True,
                        'raw': {
                            'alliance': {
                                'id': str(row['alliance_id']),
                                'tag': str(row['tag'] or ''),
                                'name': str(row['name'] or ''),
                                'rank': int(m.get('rank') or 0),
                            },
                            'x': m.get('x'), 'y': m.get('y'),
                            'location': m.get('location') or {},
                        },
                    }
        return None

    def find_alliance_by_tag(self, server, tag, max_age_sec=21600):
        with self._conn() as con:
            row = con.execute(
                'SELECT * FROM alliances WHERE server=? AND LOWER(tag)=LOWER(?)',
                (int(server), str(tag).strip('[] ')),
            ).fetchone()
        if not row:
            return None
        if max_age_sec > 0 and (int(time.time()) - int(row['fetched_at'])) > max_age_sec:
            return None
        return self._row_to_alliance(row, include_raw=True)

    def list_alliances(self, servers=None, search='', limit=500,
                       min_power=0, min_members=0):
        sql = 'SELECT * FROM alliances WHERE 1=1'
        params = []
        if servers:
            ph = ','.join('?' for _ in servers)
            sql += ' AND server IN (%s)' % ph
            params.extend(int(s) for s in servers)
        if min_power > 0 or min_members > 0:
            sql += ' AND (power >= ? OR member_count >= ?)'
            params.extend([int(min_power or 10**18), int(min_members or 10**9)])
        if search:
            q = '%%%s%%' % search.strip().lower()
            sql += ' AND (LOWER(tag) LIKE ? OR LOWER(name) LIKE ? OR LOWER(leader) LIKE ?)'
            params.extend([q, q, q])
        sql += ' ORDER BY power DESC LIMIT ?'
        params.append(int(limit))
        with self._conn() as con:
            rows = con.execute(sql, params).fetchall()
        return [self._row_to_alliance(r, include_raw=False) for r in rows]

    def count_alliances(self, servers=None):
        sql = 'SELECT COUNT(*) FROM alliances'
        params = []
        if servers:
            ph = ','.join('?' for _ in servers)
            sql += ' WHERE server IN (%s)' % ph
            params.extend(int(s) for s in servers)
        with self._conn() as con:
            return int(con.execute(sql, params).fetchone()[0])

    def server_summaries(self, servers=None, include_indexed=True):
        """Resumen agregado por servidor (incluye servidores indexados con 0 alianzas)."""
        sql = """
            SELECT server,
                   COUNT(*) AS cached_alliances,
                   SUM(power) AS total_power,
                   MAX(power) AS top_alliance_power,
                   SUM(hq30_count) AS hq30_total,
                   SUM(hq28_plus) AS hq28_total,
                   SUM(hq_27_29) AS hq27_29_total,
                   SUM(total_kills) AS kills_total,
                   MAX(fetched_at) AS last_fetch
            FROM alliances
        """
        params = []
        if servers:
            ph = ','.join('?' for _ in servers)
            sql += ' WHERE server IN (%s)' % ph
            params.extend(int(s) for s in servers)
        sql += ' GROUP BY server ORDER BY server ASC'
        with self._conn() as con:
            rows = con.execute(sql, params).fetchall()
            idx_rows = con.execute('SELECT * FROM server_index').fetchall()
        ally_map = {int(r['server']): dict(r) for r in rows}
        idx_map = {int(r['server']): dict(r) for r in idx_rows}

        srv_set = set(ally_map.keys())
        if include_indexed:
            if servers:
                srv_set.update(int(s) for s in servers if int(s) in idx_map)
            else:
                srv_set.update(idx_map.keys())

        out = []
        for s in sorted(srv_set):
            r = ally_map.get(s, {})
            ix = idx_map.get(s, {})
            out.append({
                'server': s,
                'cached_alliances': int(r.get('cached_alliances') or 0),
                'known_alliances': int(ix.get('alliance_count') or 0),
                'known_players': int(ix.get('player_count') or 0),
                'total_power': int(r.get('total_power') or 0),
                'top_alliance_power': int(r.get('top_alliance_power') or 0),
                'hq30_total': int(r.get('hq30_total') or 0),
                'hq28_total': int(r.get('hq28_total') or 0),
                'hq27_29_total': int(r.get('hq27_29_total') or 0),
                'kills_total': int(r.get('kills_total') or 0),
                'last_fetch': int(r.get('last_fetch') or ix.get('fetched_at') or 0),
            })
        return out

    def save_player(self, data):
        if not isinstance(data, dict) or not data.get('uid'):
            return None
        now = int(time.time())
        uid = str(data['uid'])
        srv = int(data.get('server') or 0)
        ally = data.get('alliance') if isinstance(data.get('alliance'), dict) else {}
        pbs = data.get('power_by_source') if isinstance(data.get('power_by_source'), dict) else {}
        loc = data.get('location') if isinstance(data.get('location'), dict) else {}
        sh = data.get('shield') if isinstance(data.get('shield'), dict) else {}
        squads = data.get('squads') if isinstance(data.get('squads'), list) else []
        prev = data.get('previous_names') if isinstance(data.get('previous_names'), list) else []
        px = data.get('x') if data.get('x') is not None else loc.get('x')
        py = data.get('y') if data.get('y') is not None else loc.get('y')
        rup = int(data.get('updated_at') or 0)
        with self._conn() as con:
            con.execute(
                """INSERT OR REPLACE INTO players
                   (uid, server, name, alliance_id, alliance_tag, power, max_power,
                    kills, hq_level, vip, army_power, hero_power, vehicle_power,
                    science_power, building_power, troops_lost, battles_won, battles_lost,
                    visiting, loc_server, shield_active, shield_ends_at,
                    squads_json, prev_names_json, fetched_at, raw_json,
                    pos_x, pos_y, radar_updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    uid, srv, str(data.get('name') or ''),
                    str(ally.get('id') or ''), str(ally.get('tag') or ''),
                    int(data.get('power') or 0), int(data.get('max_power') or 0),
                    int(data.get('kills') or 0), int(data.get('hq_level') or 0),
                    int(data.get('vip') or 0),
                    int(pbs.get('army') or 0), int(pbs.get('heroes') or 0),
                    int(pbs.get('vehicle') or 0), int(pbs.get('science') or 0),
                    int(pbs.get('buildings') or 0),
                    int(data.get('troops_lost') or 0),
                    int(data.get('battles_won') or 0),
                    int(data.get('battles_lost') or 0),
                    1 if loc.get('visiting') else 0,
                    int(loc.get('server') or srv),
                    1 if sh.get('active') else 0,
                    int(sh.get('ends_at') or 0),
                    json.dumps(squads, ensure_ascii=False),
                    json.dumps(prev, ensure_ascii=False),
                    now, json.dumps(data, ensure_ascii=False),
                    px, py, rup,
                ),
            )
        return uid

    def get_player(self, uid, max_age_sec=21600):
        with self._conn() as con:
            row = con.execute('SELECT * FROM players WHERE uid=?', (str(uid),)).fetchone()
        if not row:
            return None
        if max_age_sec > 0 and (int(time.time()) - int(row['fetched_at'])) > max_age_sec:
            return None
        return self._row_to_player(row)

    def get_players_map(self, uids):
        if not uids:
            return {}
        ph = ','.join('?' for _ in uids)
        with self._conn() as con:
            rows = con.execute(
                'SELECT * FROM players WHERE uid IN (%s)' % ph,
                [str(u) for u in uids],
            ).fetchall()
        return {str(r['uid']): self._row_to_player(r) for r in rows}

    def clear_cache(self):
        with self._conn() as con:
            con.execute('DELETE FROM alliances')
            con.execute('DELETE FROM players')
            con.execute('DELETE FROM server_index')

    @staticmethod
    def _row_to_alliance(row, include_raw=False):
        b30 = int(row['hq30_count'] or 0)
        b27 = int(row['hq_27_29'] or 0)
        b24 = int(row['hq_24_26'] or 0)
        ble = int(row['hq_le_23'] or 0)
        d = {
            'id': row['alliance_id'],
            'server': int(row['server']),
            'srv_rank': int(row['srv_rank'] or 0),
            'tag': row['tag'],
            'name': row['name'],
            'power': int(row['power']),
            'member_count': int(row['member_count']),
            'max_members': int(row['max_members']),
            'leader': row['leader'],
            'gift_level': int(row['gift_level']),
            'language': row['language'],
            'hq30_count': b30,
            'hq28_plus': int(row['hq28_plus'] or 0),
            'hq_max': int(row['hq_max'] or 0),
            'hq_avg': float(row['hq_avg'] or 0.0),
            'hq_27_29': b27,
            'hq_24_26': b24,
            'hq_le_23': ble,
            'hq_compact': '%d·%d·%d·%d' % (b30, b27, b24, ble),
            'hive_x': row['hive_x'],
            'hive_y': row['hive_y'],
            'total_kills': int(row['total_kills']),
            'top_power': int(row['top_power']),
            'roster_complete': bool(row['roster_complete']),
            'fetched_at': int(row['fetched_at']),
            'radar_updated_at': int(row['radar_updated_at'] or 0),
        }
        if include_raw:
            try:
                raw = json.loads(row['raw_json'] or '{}')
                d['raw'] = raw
                d['members'] = raw.get('members') or []
                d['notice'] = raw.get('notice') or ''
                d['intro'] = raw.get('intro') or ''
                d['ranks'] = raw.get('ranks') or []
                d['hq_dist'] = hq_distribution(d['members'])
            except Exception:
                d['raw'] = {}
                d['members'] = []
                d['hq_dist'] = hq_distribution([])
        return d

    @staticmethod
    def _row_to_player(row):
        d = dict(row)
        try:
            d['squads'] = json.loads(row['squads_json'] or '[]')
        except Exception:
            d['squads'] = []
        try:
            d['previous_names'] = json.loads(row['prev_names_json'] or '[]')
        except Exception:
            d['previous_names'] = []
        try:
            d['raw'] = json.loads(row['raw_json'] or '{}')
        except Exception:
            d['raw'] = {}
        d['squad_summary'] = summarize_player_squads(d)
        return d


class RadarClient:
    """Cliente HTTP oficial para https://api.lastzradar.com/v1 + cache SQLite."""

    def __init__(self, api_key='', rank_dir=None, timeout=18):
        self.api_key = str(api_key or '').strip()
        self.timeout = timeout
        self.cache = IntelCache(rank_dir) if rank_dir else None
        self.last_quota = (self.cache.get_meta('quota') if self.cache else None) or {}

    def has_key(self):
        return bool(self.api_key)

    def _http_get(self, url, auth=True):
        headers = {
            'User-Agent': USER_AGENT,
            'Accept': 'application/json, text/xml, */*',
            'Accept-Encoding': 'gzip',
        }
        if auth:
            if not self.api_key:
                raise RadarError('API key no configurada (ponla en Configuración -> Intel).', 401)
            headers['Authorization'] = 'Bearer ' + self.api_key
        req = urllib.request.Request(url, headers=headers, method='GET')
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read()
                if (resp.headers.get('Content-Encoding') or '').lower() == 'gzip':
                    raw = gzip.decompress(raw)
                text = raw.decode('utf-8', 'replace')
                hdrs = {k.lower(): v for k, v in resp.headers.items()}
                return resp.status, text, hdrs
        except urllib.error.HTTPError as e:
            body = ''
            try:
                raw = e.read()
                if (e.headers.get('Content-Encoding') or '').lower() == 'gzip':
                    raw = gzip.decompress(raw)
                body = raw.decode('utf-8', 'replace')
            except Exception:
                pass
            payload = None
            msg = 'HTTP %d' % e.code
            try:
                payload = json.loads(body)
                if isinstance(payload, dict):
                    msg = payload.get('error') or payload.get('message') or msg
            except Exception:
                if body:
                    msg = '%s: %s' % (msg, body[:160])
            raise RadarError(msg, status_code=e.code, payload=payload)
        except urllib.error.URLError as e:
            raise RadarError('Error de red: %s' % getattr(e, 'reason', e), 0)

    def _api_json(self, path, auth=True):
        url = API_BASE + path
        _, text, hdrs = self._http_get(url, auth=auth)
        data = json.loads(text)
        q = None
        if isinstance(data, dict) and isinstance(data.get('quota'), dict):
            q = dict(data['quota'])
        elif 'x-ratelimit-limit' in hdrs:
            try:
                lim = int(hdrs.get('x-ratelimit-limit', 0))
                rem = int(hdrs.get('x-ratelimit-remaining', 0))
                q = {
                    'limit': lim,
                    'remaining': rem,
                    'used': max(0, lim - rem),
                    'pro': lim > 1000,
                    'resets': hdrs.get('x-ratelimit-reset', '00:00 UTC'),
                }
            except Exception:
                q = None
        if q:
            self.last_quota = q
            if self.cache:
                self.cache.set_meta('quota', q)
        return data

    def status(self):
        return self._api_json('/status', auth=False)

    def quota(self):
        data = self._api_json('/quota', auth=True)
        if isinstance(data, dict):
            q = data.get('quota') if isinstance(data.get('quota'), dict) else data
            self.last_quota = dict(q)
            if self.cache:
                self.cache.set_meta('quota', self.last_quota)
        return self.last_quota

    def discover_all_servers(self, max_age_sec=86400):
        """Lista TODOS los servidores indexados en lastzradar.com via sitemap.xml (0 cuota API)."""
        if self.cache and max_age_sec > 0:
            cached = self.cache.get_meta('all_servers')
            if isinstance(cached, dict) and (int(time.time()) - int(cached.get('ts', 0))) <= max_age_sec:
                return cached.get('servers') or []
        _, xml_txt, _ = self._http_get(SITE_BASE + '/sitemap.xml', auth=False)
        srvs = sorted({int(m) for m in re.findall(r'/sitemaps/alliances-(\d+)\.xml', xml_txt)})
        if self.cache and srvs:
            self.cache.set_meta('all_servers', {'ts': int(time.time()), 'servers': srvs})
        return srvs

    def discover_server_alliances(self, server, max_age_sec=86400):
        """Lee los sitemaps publicos de un servidor (0 costo de cuota API)
        para listar todos sus alliance_id y conteo de jugadores."""
        srv = int(server)
        if self.cache:
            cached = self.cache.get_server_index(srv, max_age_sec=max_age_sec)
            if cached:
                return cached
        _, axml, _ = self._http_get(
            '%s/sitemaps/alliances-%d.xml' % (SITE_BASE, srv), auth=False)
        aids = re.findall(r'id=([A-Za-z0-9_-]+)', axml)
        seen = set()
        uniq = []
        for a in aids:
            if a not in seen:
                seen.add(a)
                uniq.append(a)
        p_cnt = 0
        try:
            _, pxml, _ = self._http_get(
                '%s/sitemaps/players-%d.xml' % (SITE_BASE, srv), auth=False)
            p_cnt = len(re.findall(r'<loc>', pxml))
        except Exception:
            p_cnt = 0
        if self.cache:
            self.cache.save_server_index(srv, uniq, p_cnt)
        return {
            'server': srv,
            'alliance_ids': uniq,
            'alliance_count': len(uniq),
            'player_count': p_cnt,
            'fetched_at': int(time.time()),
        }

    def estimate_pending_requests(self, servers, max_age_sec=86400):
        """Calcula cuantas alianzas faltan por descargar en `servers` usando sitemaps (0 cuota)."""
        total = 0
        cached_cnt = 0
        for srv in [int(s) for s in servers]:
            info = self.discover_server_alliances(srv, max_age_sec=max_age_sec)
            ids = info.get('alliance_ids') or []
            total += len(ids)
            if self.cache and max_age_sec > 0:
                for aid in ids:
                    if self.cache.get_alliance(aid, max_age_sec=max_age_sec):
                        cached_cnt += 1
        return {'total': total, 'cached': cached_cnt, 'pending': max(0, total - cached_cnt)}

    def get_alliance_by_id(self, alliance_id, max_age_sec=21600):
        aid = str(alliance_id).strip()
        if self.cache and max_age_sec > 0:
            hit = self.cache.get_alliance(aid, max_age_sec=max_age_sec)
            if hit:
                return hit, True
        data = self._api_json('/alliances/' + urllib.parse.quote(aid, safe=''))
        if self.cache and isinstance(data, dict) and data.get('id'):
            self.cache.save_alliance(data)
            return self.cache.get_alliance(str(data['id']), max_age_sec=0), False
        return data, False

    def get_alliance(self, server, tag, max_age_sec=21600):
        srv = int(server)
        clean_tag = str(tag).strip().strip('[]')
        if self.cache and max_age_sec > 0:
            hit = self.cache.find_alliance_by_tag(srv, clean_tag, max_age_sec=max_age_sec)
            if hit:
                return hit, True
        path = '/alliances/%d/%s' % (srv, urllib.parse.quote(clean_tag, safe=''))
        data = self._api_json(path)
        if self.cache and isinstance(data, dict) and data.get('id'):
            self.cache.save_alliance(data)
            return self.cache.get_alliance(str(data['id']), max_age_sec=0), False
        return data, False

    def search_alliance_name(self, name):
        q = urllib.parse.quote(str(name).strip(), safe='')
        try:
            data = self._api_json('/alliances/name/' + q)
        except RadarError as e:
            if e.status_code == 409 and isinstance(e.payload, dict):
                return {'ambiguous': True, 'matches': e.payload.get('matches') or e.payload.get('alliances') or []}
            raise
        if self.cache and isinstance(data, dict) and data.get('id'):
            self.cache.save_alliance(data)
            return self.cache.get_alliance(str(data['id']), max_age_sec=0)
        return data

    def get_player(self, uid, max_age_sec=21600):
        u = str(uid).strip()
        if self.cache and max_age_sec > 0:
            hit = self.cache.get_player(u, max_age_sec=max_age_sec)
            if hit:
                return hit, True
        data = self._api_json('/players/' + urllib.parse.quote(u, safe=''))
        if self.cache and isinstance(data, dict) and data.get('uid'):
            self.cache.save_player(data)
            return self.cache.get_player(str(data['uid']), max_age_sec=0), False
        return data, False

    def get_player_by_name(self, name, server=None):
        q = urllib.parse.quote(str(name).strip(), safe='')
        path = ('/players/%d/%s' % (int(server), q)) if server else ('/players/name/' + q)
        try:
            data = self._api_json(path)
        except RadarError as e:
            if e.status_code == 409 and isinstance(e.payload, dict):
                return {'ambiguous': True, 'matches': e.payload.get('matches') or e.payload.get('players') or []}
            raise
        if self.cache and isinstance(data, dict) and data.get('uid'):
            self.cache.save_player(data)
            return self.cache.get_player(str(data['uid']), max_age_sec=0)
        return data

    def scan_servers(self, servers, max_age_sec=86400, cold_ttl_sec=2592000,
                     reserve_quota=25, delay_sec=0.10, progress_cb=None, stop_event=None):
        """Escanea alianzas de los servidores indicados usando sitemaps + TTL inteligente
        (alianzas muertas/pequenas quedan en cache fria 30 dias -> ahorra ~80% cuota)."""
        srvs = [int(s) for s in servers]
        q_info = self.quota()
        rem = int(q_info.get('remaining', 1000))
        all_tasks = []
        for idx, srv in enumerate(srvs, 1):
            if stop_event and stop_event.is_set():
                break
            if progress_cb:
                progress_cb(0, 1, 'Indexando servidor #%d (%d/%d)...' % (srv, idx, len(srvs)), self.last_quota)
            try:
                info = self.discover_server_alliances(srv, max_age_sec=max_age_sec)
                for aid in info.get('alliance_ids') or []:
                    all_tasks.append((srv, aid))
            except RadarError as e:
                if progress_cb:
                    progress_cb(0, 1, 'Srv #%d omitido: %s' % (srv, e), self.last_quota)

        total = len(all_tasks)
        fetched = 0
        cached_hits = 0
        errors = 0
        stopped_quota = False
        for i, (srv, aid) in enumerate(all_tasks, 1):
            if stop_event and stop_event.is_set():
                break
            if self.cache and max_age_sec > 0:
                if self.cache.is_alliance_fresh(aid, hot_ttl=max_age_sec, cold_ttl=cold_ttl_sec):
                    cached_hits += 1
                    if progress_cb and (i % 15 == 0 or i == total):
                        progress_cb(i, total, 'Srv #%d · cache (%d/%d)' % (srv, i, total), self.last_quota)
                    continue
            rem_now = int(self.last_quota.get('remaining', rem))
            if rem_now <= reserve_quota:
                stopped_quota = True
                if progress_cb:
                    progress_cb(i, total, 'Reserva de cuota alcanzada (%d rest.)' % rem_now, self.last_quota)
                break
            try:
                self.get_alliance_by_id(aid, max_age_sec=0)
                fetched += 1
            except RadarError as e:
                errors += 1
                if e.status_code in (401, 403, 429):
                    stopped_quota = (e.status_code == 429)
                    if progress_cb:
                        progress_cb(i, total, 'Detenido (%s)' % e, self.last_quota)
                    break
            if progress_cb and (fetched % 5 == 0 or i == total):
                progress_cb(
                    i, total,
                    'Srv #%d · %d/%d (nuevas:%d · cache:%d)' % (srv, i, total, fetched, cached_hits),
                    self.last_quota,
                )
            if delay_sec > 0:
                time.sleep(delay_sec)

        return {
            'total_discovered': total,
            'fetched': fetched,
            'cached_hits': cached_hits,
            'errors': errors,
            'stopped_quota': stopped_quota,
            'quota': self.last_quota,
        }

    def refresh_competitive(self, servers=None, min_power=1_000_000_000, min_members=25,
                            max_age_sec=21600, reserve_quota=25, delay_sec=0.10,
                            progress_cb=None, stop_event=None):
        """Refresca UNICAMENTE las alianzas competitivas ya conocidas (~15-25/srv),
        ahorrando ~82% de cuota diaria frente al barrido completo."""
        if not self.cache:
            return {'total': 0, 'fetched': 0, 'cached_hits': 0, 'errors': 0, 'stopped_quota': False, 'quota': self.last_quota}
        q_info = self.quota()
        rem = int(q_info.get('remaining', 1000))
        targets = self.cache.list_alliances(
            servers=servers, limit=1000, min_power=min_power, min_members=min_members)
        total = len(targets)
        fetched = cached_hits = errors = 0
        stopped_quota = False
        now = int(time.time())
        for i, a in enumerate(targets, 1):
            if stop_event and stop_event.is_set():
                break
            if max_age_sec > 0 and (now - int(a.get('fetched_at') or 0)) <= max_age_sec:
                cached_hits += 1
                continue
            rem_now = int(self.last_quota.get('remaining', rem))
            if rem_now <= reserve_quota:
                stopped_quota = True
                if progress_cb:
                    progress_cb(i, total, 'Reserva de cuota (%d rest.)' % rem_now, self.last_quota)
                break
            try:
                self.get_alliance_by_id(a['id'], max_age_sec=0)
                fetched += 1
            except RadarError as e:
                errors += 1
                if e.status_code in (401, 403, 429):
                    stopped_quota = (e.status_code == 429)
                    if progress_cb:
                        progress_cb(i, total, 'Detenido (%s)' % e, self.last_quota)
                    break
            if progress_cb and (fetched % 3 == 0 or i == total):
                progress_cb(
                    i, total,
                    '⚡ Competitivas #%d · %d/%d (act:%d · cache:%d)' % (
                        a['server'], i, total, fetched, cached_hits),
                    self.last_quota,
                )
            if delay_sec > 0:
                time.sleep(delay_sec)
        return {
            'total': total, 'fetched': fetched, 'cached_hits': cached_hits,
            'errors': errors, 'stopped_quota': stopped_quota, 'quota': self.last_quota,
        }

    def batch_lookup_tags(self, server, tags, max_age_sec=3600, progress_cb=None):
        """Consulta un lote de tags exactos de un servidor (ej. Top 5 = solo 5 req)."""
        srv = int(server)
        clean = [t.strip().strip('[]') for t in re.split(r'[,;\s]+', str(tags or '')) if t.strip()]
        found = []
        errors = []
        for i, tg in enumerate(clean, 1):
            if progress_cb:
                progress_cb(i, len(clean), 'Tag [%s] srv #%d (%d/%d)...' % (tg, srv, i, len(clean)), self.last_quota)
            try:
                ally, _c = self.get_alliance(srv, tg, max_age_sec=max_age_sec)
                if isinstance(ally, dict) and ally.get('id'):
                    found.append(ally)
            except RadarError as e:
                errors.append((tg, str(e)))
                if e.status_code in (401, 429):
                    break
            time.sleep(0.08)
        return {'found': found, 'errors': errors, 'quota': self.last_quota}

    def enrich_alliance_whales(self, alliance_id, top_n=5, max_age_sec=21600,
                               progress_cb=None, stop_event=None):
        """Descarga /v1/players/{uid} (escuadrones + tropas + desglose + escudo)
        para los Top N miembros mas fuertes de una alianza."""
        ally, _ = self.get_alliance_by_id(alliance_id, max_age_sec=max_age_sec)
        if not ally:
            return []
        members = sorted(
            [m for m in (ally.get('members') or []) if isinstance(m, dict) and m.get('uid')],
            key=lambda m: int(m.get('power') or 0),
            reverse=True,
        )[:int(top_n)]
        out = []
        for i, m in enumerate(members, 1):
            if stop_event and stop_event.is_set():
                break
            if progress_cb:
                progress_cb(i, len(members), 'Tropas/Escuadrones: %s (%d/%d)' % (m.get('name', '?'), i, len(members)), self.last_quota)
            try:
                p, _ = self.get_player(m['uid'], max_age_sec=max_age_sec)
                if p:
                    out.append(p)
            except RadarError:
                pass
            time.sleep(0.08)
        return out


# ---------------- URLs oficiales y Exportadores ----------------

def svs_web_url(server=None):
    if server:
        return '%s/svs?map=%d' % (SITE_BASE, int(server))
    return '%s/svs' % SITE_BASE


def states_web_url():
    return '%s/states' % SITE_BASE


def compare_web_url():
    return '%s/compare' % SITE_BASE


def state_web_url(server):
    return '%s/state?server=%d' % (SITE_BASE, int(server))


def map_web_url(server, x=None, y=None):
    base = '%s/map?server=%d' % (SITE_BASE, int(server))
    if x is not None and y is not None:
        try:
            return '%s&x=%d&y=%d' % (base, int(x), int(y))
        except (TypeError, ValueError):
            pass
    return base


def alliance_web_url(server, alliance_id):
    return '%s/alliances?server=%d&id=%s' % (
        SITE_BASE, int(server), urllib.parse.quote(str(alliance_id), safe=''))


def player_web_url(server, uid):
    return '%s/profile?server=%d&uid=%s' % (
        SITE_BASE, int(server), urllib.parse.quote(str(uid), safe=''))


def classify_alliance_threat(alliance):
    """Clasifica una alianza en S / A / B / C / small segun poder y HQ30+."""
    pwr = int(alliance.get('power') or 0)
    h30 = int(alliance.get('hq30_count') or 0)
    if pwr >= 13_000_000_000 or h30 >= 15:
        return 'S'
    if pwr >= 10_000_000_000 or h30 >= 5:
        return 'A'
    if pwr >= 5_000_000_000:
        return 'B'
    if pwr >= 1_000_000_000:
        return 'C'
    return 'small'


def compute_server_tiers(cache, servers=None):
    """Calcula el Tier S2 (S/A/B/C) de cada servidor basado en sus Top 5 alianzas:
    Top5 Power 35% + HQ30+ 30% + HQ27-29 20% + Top5 Kills 15%."""
    sums = cache.server_summaries(servers=servers, include_indexed=True)
    if not sums:
        return {}
    metrics = {}
    for s in sums:
        sv = int(s['server'])
        top5 = cache.list_alliances(servers=[sv], limit=5)
        t5_pwr = sum(int(a['power'] or 0) for a in top5)
        t5_h30 = sum(int(a['hq30_count'] or 0) for a in top5)
        t5_h27 = sum(int(a['hq_27_29'] or 0) for a in top5)
        t5_kil = sum(int(a['total_kills'] or 0) for a in top5)
        metrics[sv] = {
            'server': sv, 't5_pwr': t5_pwr, 't5_h30': t5_h30,
            't5_h27': t5_h27, 't5_kil': t5_kil,
            'cached': int(s['cached_alliances']),
        }
    active = [m for m in metrics.values() if m['cached'] > 0]
    mx_p = max((m['t5_pwr'] for m in active), default=1) or 1
    mx_30 = max((m['t5_h30'] for m in active), default=1) or 1
    mx_27 = max((m['t5_h27'] for m in active), default=1) or 1
    mx_k = max((m['t5_kil'] for m in active), default=1) or 1
    out = {}
    for sv, m in metrics.items():
        if m['cached'] <= 0:
            out[sv] = dict(m, s2_score=0.0, tier='?')
            continue
        sc = round(
            35.0 * m['t5_pwr'] / mx_p +
            30.0 * m['t5_h30'] / mx_30 +
            20.0 * m['t5_h27'] / mx_27 +
            15.0 * m['t5_kil'] / mx_k, 1,
        )
        tier = 'S' if sc >= 85 else ('A' if sc >= 70 else ('B' if sc >= 55 else 'C'))
        out[sv] = dict(m, s2_score=sc, tier=tier)
    return out


def export_alliances_csv(alliances, out_path):
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow([
            'Server', 'SrvRank', 'Tag', 'Alliance', 'Power', 'Members', 'MaxMembers',
            'HQ_Avg', 'HQ_Max', 'HQ30+', 'HQ27-29', 'HQ24-26', 'HQ<=23',
            'TopPlayerPower', 'TotalKills', 'Leader', 'HiveCoords',
            'RadarAge', 'MapURL', 'AllianceURL',
        ])
        for a in alliances:
            hx, hy = a.get('hive_x'), a.get('hive_y')
            w.writerow([
                a.get('server', ''), a.get('srv_rank') or '',
                a.get('tag', ''), a.get('name', ''),
                a.get('power', 0), a.get('member_count', 0), a.get('max_members', 0),
                a.get('hq_avg', 0), a.get('hq_max', 0),
                a.get('hq30_count', 0), a.get('hq_27_29', 0),
                a.get('hq_24_26', 0), a.get('hq_le_23', 0),
                a.get('top_power', 0), a.get('total_kills', 0),
                a.get('leader', ''), format_game_coords(hx, hy),
                fmt_age(a.get('radar_updated_at') or a.get('fetched_at')),
                map_web_url(a.get('server', 0), hx, hy),
                alliance_web_url(a.get('server', 0), a.get('id', '')),
            ])
    return out_path


def export_roster_csv(alliance, out_path, enriched_map=None):
    enriched_map = enriched_map or {}
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    srv = int(alliance.get('server') or 0)
    members = sorted(
        [m for m in (alliance.get('members') or []) if isinstance(m, dict)],
        key=lambda m: int(m.get('power') or 0),
        reverse=True,
    )
    with open(out_path, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow([
            '#', 'Name', 'Rank', 'HQ', 'Power', 'Kills', 'GameCoords', 'MapURL',
            'ArmyPower', 'HeroPower', 'VehiclePower', 'TopSquadPower',
            'TroopType', 'Squad1Faction', 'ShieldActive', 'Visiting', 'UID',
        ])
        for i, m in enumerate(members, 1):
            uid = str(m.get('uid') or '')
            ep = enriched_map.get(uid) or {}
            ss = ep.get('squad_summary') or summarize_player_squads(ep)
            mx, my = m.get('x'), m.get('y')
            coords = format_game_coords(mx, my, server=srv) if mx is not None else '—'
            murl = map_web_url(srv, mx, my) if mx is not None else ''
            w.writerow([
                i, m.get('name', ''), 'R%s' % m.get('rank', ''),
                m.get('hq_level', 0), m.get('power', 0), m.get('kills', 0),
                coords, murl,
                ep.get('army_power', ''), ep.get('hero_power', ''),
                ep.get('vehicle_power', ''), ss.get('sq1_power') or '',
                ss.get('troop_label', ''), ss.get('faction_label', ''),
                'YES' if ep.get('shield_active') else '',
                ep.get('loc_server') if ep.get('visiting') else '',
                uid,
            ])
    return out_path


def format_alliance_summary(alliance, enriched_map=None):
    """Texto corto listo para copiar/pegar en Discord o chat de oficiales."""
    enriched_map = enriched_map or {}
    members = sorted(
        [m for m in (alliance.get('members') or []) if isinstance(m, dict)],
        key=lambda m: int(m.get('power') or 0),
        reverse=True,
    )
    hd = alliance.get('hq_dist') or hq_distribution(members)
    hx, hy = alliance.get('hive_x'), alliance.get('hive_y')
    rk_s = (' · Rank #%d' % alliance['srv_rank']) if alliance.get('srv_rank') else ''
    hive_s = (' | Hive: %s' % format_game_coords(hx, hy)) if hx is not None else ''
    lines = [
        '[%s] %s — Server #%s%s' % (
            alliance.get('tag', '?'), alliance.get('name', '?'),
            alliance.get('server', '?'), rk_s),
        'Power: %s | Members: %d/%d | Leader: %s%s' % (
            fmt_power(alliance.get('power', 0)),
            int(alliance.get('member_count', len(members))),
            int(alliance.get('max_members', 0)),
            alliance.get('leader', '—'), hive_s),
        'HQ Breakdown (avg %.1f / max %d): %s' % (hd['avg'], hd['max'], hd['detail']),
        'Top 5 Whales:',
    ]
    for i, m in enumerate(members[:5], 1):
        uid = str(m.get('uid') or '')
        ep = enriched_map.get(uid) or {}
        ss = ep.get('squad_summary') or summarize_player_squads(ep)
        extra = []
        if ss.get('sq1_power'):
            extra.append('Sq1 %s' % fmt_power(ss['sq1_power']))
        if ss.get('short_label'):
            extra.append(ss['short_label'])
        if m.get('x') is not None:
            extra.append(format_game_coords(m.get('x'), m.get('y')))
        ext_s = (' · ' + ' · '.join(extra)) if extra else ''
        lines.append('  %d. %s (HQ%s · %s · Kills %s%s)' % (
            i, m.get('name', '?'), m.get('hq_level', '?'),
            fmt_power(m.get('power', 0)), fmt_power(m.get('kills', 0)), ext_s))
    lines.append('SvS Attendance: ' + svs_web_url(alliance.get('server')))
    return '\n'.join(lines)


def export_intel_html(alliances, server_sums, out_path, title='Last Z Intel Report'):
    """Genera un informe HTML autocontenido (tema oscuro) listo para compartir."""
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    esc = _html.escape
    now_str = dt.datetime.now().strftime('%Y-%m-%d %H:%M')

    srv_cards = []
    for s in server_sums:
        sv = int(s['server'])
        srv_cards.append(
            '<div class="card">'
            '<div class="ctitle">Server #{sv}</div>'
            '<div class="cval">{pwr}</div>'
            '<div class="csub">{al}/{ka} alliances · {kp} players</div>'
            '<div class="csub">HQ30+: <b>{h30}</b> · HQ27-29: <b>{h27}</b> · Top: {top}</div>'
            '<div class="clinks">'
            '<a href="{svs}" target="_blank">SvS Attendance ↗</a> · '
            '<a href="{st}" target="_blank">State ↗</a> · '
            '<a href="{mp}" target="_blank">Live Map ↗</a>'
            '</div></div>'.format(
                sv=sv,
                pwr=esc(fmt_power(s['total_power'])),
                al=s['cached_alliances'],
                ka=s['known_alliances'] or s['cached_alliances'],
                kp=s['known_players'],
                h30=s['hq30_total'],
                h27=s.get('hq27_29_total', 0),
                top=esc(fmt_power(s['top_alliance_power'])),
                svs=esc(svs_web_url(sv)),
                st=esc(state_web_url(sv)),
                mp=esc(map_web_url(sv)),
            )
        )

    rows_html = []
    for i, a in enumerate(alliances[:200], 1):
        srv = int(a.get('server', 0))
        url = alliance_web_url(srv, a.get('id', ''))
        hx, hy = a.get('hive_x'), a.get('hive_y')
        hive_cell = (
            '<a href="%s" target="_blank">%s</a>' % (
                esc(map_web_url(srv, hx, hy)), esc(format_game_coords(hx, hy)))
            if hx is not None else '—'
        )
        rk = ('#%d' % a['srv_rank']) if a.get('srv_rank') else '—'
        rows_html.append(
            '<tr>'
            '<td>{i}</td>'
            '<td>#{srv}</td>'
            '<td>{rk}</td>'
            '<td><a href="{url}" target="_blank"><b>[{tag}]</b> {name}</a></td>'
            '<td class="num">{pwr}</td>'
            '<td class="num">{mem}/{maxm}</td>'
            '<td class="num">{havg:.1f} / {hmax}</td>'
            '<td class="num">{hdist}</td>'
            '<td class="num">{top}</td>'
            '<td>{hive}</td>'
            '<td>{ldr}</td>'
            '<td class="num">{age}</td>'
            '</tr>'.format(
                i=i, srv=srv, rk=esc(rk), url=esc(url),
                tag=esc(str(a.get('tag', ''))),
                name=esc(str(a.get('name', ''))),
                pwr=esc(fmt_power(a.get('power', 0))),
                mem=int(a.get('member_count', 0)),
                maxm=int(a.get('max_members', 0)),
                havg=float(a.get('hq_avg') or 0.0),
                hmax=int(a.get('hq_max') or 0),
                hdist=esc(str(a.get('hq_compact', '—'))),
                top=esc(fmt_power(a.get('top_power', 0))),
                hive=hive_cell,
                ldr=esc(str(a.get('leader', ''))),
                age=esc(fmt_age(a.get('radar_updated_at') or a.get('fetched_at'))),
            )
        )

    doc = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>{title}</title>
<style>
body{{background:#1e222a;color:#abb2bf;font-family:Segoe UI,system-ui,sans-serif;margin:24px;}}
h1,h2{{color:#61afef;margin:0 0 8px 0;}}
.meta{{color:#7f848e;font-size:13px;margin-bottom:18px;}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:12px;margin-bottom:24px;}}
.card{{background:#282c34;border:1px solid #3e4451;border-radius:8px;padding:12px 14px;}}
.ctitle{{color:#e5c07b;font-weight:700;font-size:14px;}}
.cval{{color:#98c379;font-size:22px;font-weight:700;margin:4px 0;}}
.csub{{font-size:12px;color:#abb2bf;margin:2px 0;}}
.clinks{{margin-top:8px;font-size:12px;}}
a{{color:#61afef;text-decoration:none;}} a:hover{{text-decoration:underline;}}
table{{width:100%;border-collapse:collapse;background:#282c34;border:1px solid #3e4451;font-size:13px;}}
th,td{{padding:8px 10px;border-bottom:1px solid #323844;text-align:left;}}
th{{background:#21252b;color:#e5c07b;position:sticky;top:0;}}
td.num{{text-align:right;font-variant-numeric:tabular-nums;}}
tr:hover{{background:#2f3542;}}
.footer{{margin-top:20px;padding-top:12px;border-top:1px solid #323844;color:#7f848e;font-size:12px;text-align:center;}}
</style></head><body>
<h1>{title}</h1>
<div class="meta">Generated {now} via Last Z Radar Official API (v1) · {n_all} alliances across {n_srv} server(s) ·
<a href="{svs}" target="_blank">SvS Matchups ↗</a> ·
<a href="{states}" target="_blank">All States ↗</a> ·
<a href="{cmp}" target="_blank">Compare States ↗</a></div>
<h2>Server Overview</h2>
<div class="grid">{cards}</div>
<h2>Alliances (HQ Dist = 30+ · 27-29 · 24-26 · ≤23)</h2>
<table><thead><tr>
<th>#</th><th>Srv</th><th>Rk</th><th>Alliance</th><th>Power</th><th>Members</th>
<th>HQ Avg/Max</th><th>HQ Dist</th><th>Top Whale</th><th>Hive</th><th>Leader</th><th>Radar</th>
</tr></thead><tbody>{rows}</tbody></table>
<div class="footer">Generated with <a href="https://github.com/tremolgraterol/lastz-companion" target="_blank">lastz-companion</a> (open-source) · Powered by <a href="https://api.lastzradar.com/" target="_blank">Last Z Radar API v1</a> · <a href="https://ko-fi.com/tr3w0l" target="_blank">Support on Ko-fi ☕</a></div>
</body></html>""".format(
        title=esc(title),
        now=esc(now_str),
        n_all=len(alliances),
        n_srv=len(server_sums),
        svs=esc(svs_web_url()),
        states=esc(states_web_url()),
        cmp=esc(compare_web_url()),
        cards='\n'.join(srv_cards) or '<div class="card">No servers cached yet.</div>',
        rows='\n'.join(rows_html),
    )
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(doc)
    return out_path


# ---------------- Pre-screening de Solicitudes (Cruce 3 fuentes) ----------------

_FARM_NAME_RE = re.compile(r'(?:^|[\s_\-])(?:f4rm|farm)(?:$|[\s_\-\d])|[\s_\-]f\d*$', re.I)


def load_pending_applies(rank_dir):
    """Lee ranking/pending_applies.json escrito por el watch en modo solo-lectura."""
    fp = os.path.join(rank_dir, 'pending_applies.json')
    if not os.path.exists(fp):
        return {'ts': 0, 'count': 0, 'applicants': []}
    try:
        with open(fp, encoding='utf-8') as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {'ts': 0, 'count': 0, 'applicants': []}
        apps = data.get('applicants') if isinstance(data.get('applicants'), list) else []
        return {
            'ts': int(data.get('ts') or 0),
            'count': len(apps),
            'applicants': apps,
        }
    except Exception:
        return {'ts': 0, 'count': 0, 'applicants': []}


def lookup_local_history(rank_dir, uid='', names=None):
    """Consulta SOLO LECTURA sobre ranking/lastz.db para detectar si el solicitante
    es ex-miembro (por UID, nombre actual o cualquiera de sus previous_names)."""
    dbp = os.path.join(rank_dir, 'lastz.db')
    if not os.path.exists(dbp):
        return None
    clean_uid = str(uid or '').strip()
    cand_names = []
    seen_l = set()
    for n in (names or []):
        s = str(n or '').strip()
        if s and s.lower() not in seen_l:
            seen_l.add(s.lower())
            cand_names.append(s)
    if not clean_uid and not cand_names:
        return None

    try:
        con = sqlite3.connect(dbp, timeout=10)
        con.row_factory = sqlite3.Row
        con.execute('PRAGMA busy_timeout=10000')
        con.execute('PRAGMA query_only=ON')
    except Exception:
        return None

    try:
        latest_row = con.execute('SELECT MAX(fecha) AS mx FROM member_metrics').fetchone()
        latest_date = str(latest_row['mx'] or '') if latest_row else ''

        rows = []
        if clean_uid:
            rows = con.execute(
                'SELECT * FROM member_metrics WHERE uid=? ORDER BY fecha ASC',
                (clean_uid,),
            ).fetchall()
        if not rows and cand_names:
            ph = ','.join('?' for _ in cand_names)
            rows = con.execute(
                'SELECT * FROM member_metrics WHERE LOWER(nombre) IN (%s) ORDER BY fecha ASC' % ph,
                [n.lower() for n in cand_names],
            ).fetchall()

        matched_uid = str(rows[-1]['uid']) if rows else clean_uid
        all_names_seen = list({str(r['nombre']) for r in rows if r['nombre']})
        for n in cand_names:
            if n not in all_names_seen:
                all_names_seen.append(n)

        # Buscar historial VS en nuestra alianza ('mia') para esos nombres
        vs_days = 0
        vs_total = 0
        if all_names_seen:
            ph = ','.join('?' for _ in all_names_seen)
            vrows = con.execute(
                """SELECT dia, MAX(score) AS sc
                   FROM vs_snapshots
                   WHERE alianza='mia' AND LOWER(nombre) IN (%s)
                   GROUP BY dia""" % ph,
                [n.lower() for n in all_names_seen],
            ).fetchall()
            vs_days = len(vrows)
            vs_total = sum(int(v['sc'] or 0) for v in vrows)

        # Verificar tabla former_locations
        fl = None
        if matched_uid:
            fl_r = con.execute(
                'SELECT * FROM former_locations WHERE uid=?', (matched_uid,)
            ).fetchone()
            if fl_r:
                fl = dict(fl_r)

        if not rows and not vs_days and not fl:
            return None

        last = dict(rows[-1]) if rows else {}
        first = dict(rows[0]) if rows else {}
        last_date = str(last.get('fecha') or '')
        is_current = bool(last_date and latest_date and last_date == latest_date)
        is_ex = bool(rows) and not is_current
        max_contrib = max((int(r['contrib_sem'] or 0) for r in rows), default=0)

        return {
            'found': True,
            'is_current_member': is_current,
            'is_ex_member': is_ex,
            'uid': matched_uid,
            'last_name': str(last.get('nombre') or ''),
            'names_seen': sorted(set(str(r['nombre']) for r in rows if r['nombre'])),
            'first_date': str(first.get('fecha') or ''),
            'last_date': last_date,
            'days_tracked': len(rows),
            'last_rank': int(last.get('rango') or 0),
            'last_hq': int(last.get('nivel') or 0),
            'last_power': int(last.get('poder') or 0),
            'last_kills': int(last.get('matanzas') or 0),
            'max_contrib_sem': max_contrib,
            'vs_days': vs_days,
            'vs_total': vs_total,
            'vs_avg': int(vs_total / vs_days) if vs_days else 0,
            'former_loc': fl,
        }
    except Exception:
        return None
    finally:
        try:
            con.close()
        except Exception:
            pass


def evaluate_applicant(player=None, local_hist=None, game_info=None):
    """Combina Juego + Last Z Radar + Historial local y genera semaforo + alertas."""
    p = player if isinstance(player, dict) else {}
    g = game_info if isinstance(game_info, dict) else {}
    lh = local_hist if isinstance(local_hist, dict) else None
    raw = p.get('raw') if isinstance(p.get('raw'), dict) else {}

    uid = str(p.get('uid') or g.get('uid') or (lh or {}).get('uid') or '')
    name = str(g.get('name') or p.get('name') or (lh or {}).get('last_name') or '?')
    server = int(p.get('server') or g.get('server') or 0)
    hq = int(g.get('hq') or p.get('hq_level') or (lh or {}).get('last_hq') or 0)
    power = int(g.get('power') or p.get('power') or (lh or {}).get('last_power') or 0)
    radar_power = int(p.get('power') or 0)
    max_power = int(p.get('max_power') or max(power, radar_power))
    kills = int(max(int(g.get('kills') or 0), int(p.get('kills') or 0)))

    ally_obj = raw.get('alliance') if isinstance(raw.get('alliance'), dict) else {}
    prev_ally_tag = str(p.get('alliance_tag') or ally_obj.get('tag') or '')
    prev_ally_name = str(ally_obj.get('name') or '')
    prev_ally_rank = int(ally_obj.get('rank') or 0)
    prev_names = list(p.get('previous_names') or [])

    army_p = int(p.get('army_power') or 0)
    hero_p = int(p.get('hero_power') or 0)
    veh_p = int(p.get('vehicle_power') or 0)
    sci_p = int(p.get('science_power') or 0)
    bld_p = int(p.get('building_power') or 0)
    tot_src = army_p + hero_p + veh_p + sci_p + bld_p
    combat_pct = round(100.0 * (army_p + hero_p) / tot_src, 1) if tot_src > 0 else 0.0
    drop_pct = (
        round(100.0 * (max_power - min(power, radar_power or power)) / max_power, 1)
        if max_power > 0 and min(power, radar_power or power) < max_power else 0.0
    )

    ss = p.get('squad_summary') or summarize_player_squads(p)
    loc = raw.get('location') if isinstance(raw.get('location'), dict) else {}
    px = p.get('pos_x') if p.get('pos_x') is not None else (
        raw.get('x') if raw.get('x') is not None else loc.get('x'))
    py = p.get('pos_y') if p.get('pos_y') is not None else (
        raw.get('y') if raw.get('y') is not None else loc.get('y'))

    flags = []
    severity = 0  # 0=green, 1=yellow, 2=red

    # 1. Patron de granja en el nombre
    if _FARM_NAME_RE.search(name):
        flags.append(('red', 'Posible cuenta granja/farm por nombre'))
        severity = max(severity, 2)

    # 2. Historial local (Ex-miembro)
    if lh and lh.get('is_ex_member'):
        extra_nm = ''
        if lh.get('last_name') and lh['last_name'].lower() != name.lower():
            extra_nm = ' (antes "%s")' % lh['last_name']
        if lh.get('vs_total', 0) == 0 and lh.get('max_contrib_sem', 0) < 1000:
            flags.append((
                'red',
                'EX-MIEMBRO%s (salió %s) · SIN aporte previo (VS=0, contrib=%d)' % (
                    extra_nm, lh.get('last_date', '?'), lh.get('max_contrib_sem', 0)),
            ))
            severity = max(severity, 2)
        else:
            flags.append((
                'yellow',
                'EX-MIEMBRO%s (salió %s) · VS prom %s/día (%dd) · contrib máx %d' % (
                    extra_nm, lh.get('last_date', '?'),
                    fmt_power(lh.get('vs_avg', 0)), lh.get('vs_days', 0),
                    lh.get('max_contrib_sem', 0)),
            ))
            severity = max(severity, 1)
    elif lh and lh.get('is_current_member'):
        flags.append(('yellow', 'Ya figura como miembro actual en la base local'))
        severity = max(severity, 1)

    # 3. Cambios de nombre previos
    if prev_names:
        flags.append(('yellow', 'Nombres anteriores: ' + ', '.join(str(x) for x in prev_names[:6])))
        severity = max(severity, 1)

    # 4. Alianza previa/actual en Radar
    if prev_ally_tag or prev_ally_name:
        rk_s = (' (R%d)' % prev_ally_rank) if prev_ally_rank else ''
        flags.append(('yellow', 'Alianza previa/actual: [%s] %s%s' % (
            prev_ally_tag or '?', prev_ally_name, rk_s)))
        severity = max(severity, 1)

    # 5. Caida fuerte desde poder pico (posible quemado)
    if drop_pct >= 20.0:
        flags.append(('yellow', 'Cayó -%.0f%% desde su pico (%s -> %s · posible quemado)' % (
            drop_pct, fmt_power(max_power), fmt_power(min(power, radar_power or power)))))
        severity = max(severity, 1)

    # 6. Ratio combate vs edificios/farm
    if tot_src > 0 and hq >= 22 and combat_pct < 35.0:
        flags.append(('red', 'Ratio combate bajo (Ejército+Héroes %.0f%% — perfil tipo granja)' % combat_pct))
        severity = max(severity, 2)

    # 7. Matanzas muy bajas para su HQ
    if hq >= 26 and kills < 50_000 and (p or g.get('kills')):
        flags.append(('yellow', 'Matanzas bajas para HQ%d (%s)' % (hq, fmt_power(kills))))
        severity = max(severity, 1)

    if not flags and p:
        flags.append(('green', 'Sin alertas — perfil limpio y consistente'))
    elif not p:
        flags.append(('yellow', 'Sin ficha en Last Z Radar (solo datos locales/juego)'))
        severity = max(severity, 1)

    verdict = ('red' if severity >= 2 else 'yellow' if severity == 1 else 'green')
    return {
        'uid': uid,
        'name': name,
        'server': server,
        'hq': hq,
        'power': power,
        'radar_power': radar_power,
        'max_power': max_power,
        'drop_pct': drop_pct,
        'kills': kills,
        'combat_pct': combat_pct,
        'prev_ally_tag': prev_ally_tag,
        'prev_ally_name': prev_ally_name,
        'prev_ally_rank': prev_ally_rank,
        'previous_names': prev_names,
        'squad_summary': ss,
        'pos_x': px,
        'pos_y': py,
        'visiting': bool(p.get('visiting')),
        'loc_server': int(p.get('loc_server') or server),
        'shield_active': bool(p.get('shield_active')),
        'player': p or None,
        'local_hist': lh,
        'game_info': g or None,
        'verdict': verdict,
        'flags': flags,
    }


def screen_applicant(client, rank_dir, uid='', name='', server=None,
                     game_info=None, max_age_sec=3600, use_api=True):
    """Ejecuta el cruce completo (Juego + Cache local 0 req + Radar API 1 req + lastz.db).
    Si la cuota API es 0 o falla (429), cae automaticamente a las alianzas cacheadas."""
    plr = None
    radar_err = ''
    if use_api and client and client.has_key():
        try:
            if uid and str(uid).strip().isdigit():
                plr, _c = client.get_player(str(uid).strip(), max_age_sec=max_age_sec)
            elif name:
                res = client.get_player_by_name(str(name).strip(), server=server)
                if isinstance(res, dict) and res.get('ambiguous'):
                    return {'ambiguous': True, 'matches': res.get('matches') or []}
                plr = res if isinstance(res, dict) and res.get('uid') else None
        except RadarError as e:
            radar_err = str(e)

    # Fallback a 0 cuota: buscar en players y en todos los rosters de alianzas cacheadas
    if not plr and client and client.cache:
        eff_nm = name or (game_info.get('name') if isinstance(game_info, dict) else '')
        eff_uid_c = uid or (game_info.get('uid') if isinstance(game_info, dict) else '')
        plr = client.cache.find_cached_member(uid=eff_uid_c, name=eff_nm, server=server)
        if not plr and server:
            plr = client.cache.find_cached_member(uid=eff_uid_c, name=eff_nm, server=None)

    names = []
    if name:
        names.append(name)
    if isinstance(game_info, dict) and game_info.get('name'):
        names.append(game_info['name'])
    if isinstance(plr, dict):
        if plr.get('name'):
            names.append(plr['name'])
        names.extend(plr.get('previous_names') or [])

    eff_uid = str((plr or {}).get('uid') or uid or (game_info or {}).get('uid') or '')
    lh = lookup_local_history(rank_dir, uid=eff_uid, names=names)
    ev = evaluate_applicant(player=plr, local_hist=lh, game_info=game_info)
    if plr and plr.get('from_alliance_cache'):
        ev['from_alliance_cache'] = True
    if radar_err:
        ev['radar_error'] = radar_err
    return ev


def format_screening_report(res):
    """Resumen compacto listo para copiar y pegar en sala R4/R5 o Discord."""
    icon = {'green': '🟢', 'yellow': '🟡', 'red': '🔴'}.get(res.get('verdict'), '⚪')
    lbl = {'green': 'SOLIDO', 'yellow': 'REVISAR', 'red': 'ALERTA'}.get(res.get('verdict'), '?')
    ally_s = ('[%s] %s' % (res['prev_ally_tag'], res['prev_ally_name'])).strip() if (
        res.get('prev_ally_tag') or res.get('prev_ally_name')) else 'Sin alianza previa'
    ss = res.get('squad_summary') or {}
    sq_s = ('%s (%s)' % (fmt_power(ss['sq1_power']), ss['short_label'])) if ss.get('sq1_power') else '—'
    coords = format_game_coords(res.get('pos_x'), res.get('pos_y'))
    lines = [
        '%s Pre-screening: %s (HQ%s · Srv #%s) — %s' % (
            icon, res.get('name', '?'), res.get('hq', '?'), res.get('server', '?'), lbl),
        'Poder: %s (pico %s) | Kills: %s | Combate: %.0f%% | Coords: %s' % (
            fmt_power(res.get('power', 0)), fmt_power(res.get('max_power', 0)),
            fmt_power(res.get('kills', 0)), float(res.get('combat_pct', 0)), coords),
        'Alianza previa: %s | Esc. #1: %s' % (ally_s, sq_s),
    ]
    if res.get('previous_names'):
        lines.append('Nombres anteriores: ' + ', '.join(str(x) for x in res['previous_names'][:6]))
    lh = res.get('local_hist')
    if lh and lh.get('is_ex_member'):
        lines.append('Historial local: EX-MIEMBRO (salió %s · VS prom %s/día · contrib máx %d)' % (
            lh.get('last_date', '?'), fmt_power(lh.get('vs_avg', 0)), lh.get('max_contrib_sem', 0)))
    for _sev, msg in (res.get('flags') or []):
        lines.append('  • ' + msg)
    return '\n'.join(lines)

