"""consolidado.py — reporte unificado de la alianza (pipeline de FUSION).

Cruza:
  - miembros_todos.csv        (roster actual: nivel, poder, ultima_conexion)
  - historial/<d>/<tab>.csv   (poder/matanzas/diario/semanal — antes vs ahora)
  - presencia_log.csv         (conecto/desconecto -> sesiones, minutos, ultimo online)

Salida: consolidado_<hoy>.csv en ranking/ + resumen por consola.
Uso:  python consolidado.py [fecha_antes] [fecha_despues]
      (default: las dos carpetas mas recientes de historial/)

Columnas de decision (port de las formulas del Google Sheet de fusion):
  baremo       score T: delta_semanal + contrib_dia + actividad + kills + nivel/poder
  tipo_cuenta  U: Principal | Granja (farm/f4rm/termina en F)
  sccore_s2    score V: misma idea con otros umbrales (decision 0nix/OMG)
  filtro_s2    W: Separar-Granja | Queda-Nuevo | VRTF-Inactivo | Evaluar
  destino_s2   X: entre los Evaluar, los ~25 mejores por sccore -> 0nix, resto -> OMG
"""
import csv, os, sys, glob, re
import datetime as dt
import collections

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

_HERE = os.path.dirname(os.path.abspath(__file__))
HIST = os.path.join(_HERE, 'historial')
ROSTER = os.path.join(_HERE, 'miembros_todos.csv')
PRESENCIA = os.path.join(_HERE, 'presencia_log.csv')


def _read(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def _tabla(fecha, tab):
    """historial/<fecha>/<tab>.csv -> {nombre: valor}."""
    return {r['nombre']: int(r['valor'] or 0)
            for r in _read(os.path.join(HIST, fecha, tab + '.csv'))}


def _presencia():
    """presencia_log -> {uid: {nombre, sesiones, min_online, ultimo_ts}}.

    El watch olvida su estado al reiniciar -> cada arranque loguea un
    'conecto' por cada miembro ya online. Se fusionan: conecto tras
    conecto (sin desconecto) = misma sesion continuada, no una nueva.
    Sesiones aun abiertas al final del log suman hasta el ultimo ts
    observado (el tiempo mientras el watch esta caido es inobservable).
    """
    rows = _read(PRESENCIA)
    por_uid = collections.defaultdict(list)
    for r in rows:
        por_uid[r['uid']].append(r)
    log_end = max((e['ts'] for e in rows), default='')
    out = {}
    for uid, evs in por_uid.items():
        evs.sort(key=lambda e: e['ts'])
        nombre = evs[-1]['nombre']
        sesiones = 0
        minutos = 0.0
        abierto = None
        for e in evs:
            try:
                t = dt.datetime.fromisoformat(e['ts'])
            except Exception:
                continue
            if e['evento'] == 'conecto':
                if abierto is None:         # sesion real nueva
                    sesiones += 1
                    abierto = t
                # conecto con sesion abierta = reinicio del watch -> fusionar
            elif e['evento'] == 'desconecto' and abierto:
                minutos += (t - abierto).total_seconds() / 60
                abierto = None
        if abierto:                          # sesion abierta (online o watch caido)
            try:
                minutos += (dt.datetime.fromisoformat(log_end)
                            - abierto).total_seconds() / 60
            except Exception:
                pass
        out[uid] = dict(nombre=nombre, sesiones=sesiones,
                        min_online=round(minutos),
                        ultimo_presencia=evs[-1]['ts'])
    # indice por nombre (uid no esta en el roster)
    return {v['nombre']: v for v in out.values()}


# ---------- helpers de las formulas del sheet ----------

def _tier(v, cuts):
    """Puntaje por tramos: cuts=[(umbral,pts),...] descendente; 0 si no llega."""
    for um, pts in cuts:
        if v >= um:
            return pts
    return 0


def _horas_offline(o):
    """'En linea'/'Hace Xh'/'Nd' -> ('online'|'h'|dias, horas|dias)."""
    s = (o or '').strip()
    low = s.lower()
    if 'linea' in low or 'línea' in low or 'min' in low or 'en l' in low:
        return ('online', 0)
    m = re.search(r'(\d+)\s*h', low)
    if m:
        return ('h', int(m.group(1)))
    m = re.search(r'(\d+)\s*d', low)
    if m:
        return ('d', int(m.group(1)))
    if low == '1d' or low == 'ayer':
        return ('d', 1)
    return ('d', 99)


def _act_baremo(o):
    """Col T actividad: online=20, <=6h=20, <=12h=15, resto h=10, 1d=4, otro=0."""
    t, v = _horas_offline(o)
    if t == 'online':
        return 20
    if t == 'h':
        return 20 if v <= 6 else 15 if v <= 12 else 10
    if t == 'd':
        return 4 if v == 1 else 0
    return 0


def _act_s2(o):
    """Col V actividad: online=20, <=6h=20, <=12h=14, resto h=8, 1d=3, otro=0."""
    t, v = _horas_offline(o)
    if t == 'online':
        return 20
    if t == 'h':
        return 20 if v <= 6 else 14 if v <= 12 else 8
    if t == 'd':
        return 3 if v == 1 else 0
    return 0


def _es_granja(nombre):
    """Col U: contiene farm/f4rm, o termina en f/F precedido de no-letra."""
    nk = (nombre or '').replace(' ', ' ').strip()
    kn = nk.lower()
    if 'farm' in kn or 'f4rm' in kn:
        return True
    if len(kn) >= 2 and kn[-1] == 'f':
        prev = kn[-2]
        if not prev.isalpha():
            return True
    return False


def _baremo(r):
    """Col T — score baremo (sheet)."""
    return (_tier(r['delta_semanal'], [(20000, 35), (12000, 25), (5000, 15), (1000, 5)])
            + _tier(r['contrib_d_ahora'], [(10000, 20), (5000, 14), (1000, 7)])
            + _act_baremo(r['ultima_conexion'])
            + (15 if (r['delta_kills'] >= 1000 or r['kills_ahora'] >= 250000)
               else 8 if (r['delta_kills'] > 0 or r['delta_poder'] >= 1000000) else 0)
            + (10 if (r['poder_ahora'] >= 95000000 or r['nivel'] >= 27)
               else 6 if (r['poder_ahora'] >= 75000000 or r['nivel'] >= 26)
               else 3 if (r['poder_ahora'] >= 55000000 or r['nivel'] >= 25) else 0))


def _sccore_s2(r):
    """Col V — score para decision 0nix/OMG."""
    return (_tier(r['delta_semanal'], [(20000, 30), (14000, 23), (8000, 15), (2000, 7)])
            + _tier(r['contrib_d_ahora'], [(10000, 15), (6000, 10), (2000, 5)])
            + _act_s2(r['ultima_conexion'])
            + (15 if (r['delta_kills'] >= 1000 or r['kills_ahora'] >= 250000)
               else 9 if (r['delta_kills'] >= 100 or r['kills_ahora'] >= 100000 or r['delta_poder'] >= 2000000)
               else 4 if (r['delta_kills'] > 0 or r['delta_poder'] >= 500000) else 0)
            + (10 if r['nivel'] >= 27 else 7 if r['nivel'] == 26 else 4 if r['nivel'] == 25 else 0)
            + (10 if r['poder_ahora'] >= 100000000 else 7 if r['poder_ahora'] >= 80000000
               else 4 if r['poder_ahora'] >= 60000000 else 0))


def _filtro_s2(r):
    """Col W — filtro previo a Evaluar."""
    if r['tipo_cuenta'] == 'Granja':
        return 'Separar - Granja'
    if r['estado'] == 'nuevo':
        return 'Queda - Nuevo (protegido)'
    t, v = _horas_offline(r['ultima_conexion'])
    inactivo = (t == 'd' and v >= 3) or (
        r['delta_semanal'] == 0 and r['contrib_d_ahora'] == 0 and (
            (t == 'd' and v >= 2) or (r['contrib_s_ahora'] < 10000 and r['poder_ahora'] < 70000000)))
    return 'VRTF - Inactivo' if inactivo else 'Evaluar'


def main():
    dias = sorted(os.listdir(HIST))
    antes = sys.argv[1] if len(sys.argv) > 1 else dias[-2]
    despues = sys.argv[2] if len(sys.argv) > 2 else dias[-1]

    roster = _read(ROSTER)
    tabs = {}
    for tab in ('poder', 'matanzas', 'diario', 'semanal'):
        tabs[(tab, 'a')] = _tabla(antes, tab)
        tabs[(tab, 'd')] = _tabla(despues, tab)
    pres = _presencia()

    act = {n for t in ('poder', 'matanzas', 'semanal')
           for n in tabs[(t, 'd')]}
    ant = {n for t in ('poder', 'matanzas', 'semanal')
           for n in tabs[(t, 'a')]}
    nuevos = act - ant
    salidos = ant - act

    filas = []
    for m in roster:
        n = m['nombre']
        pa = tabs[('poder', 'a')].get(n, 0)
        pd = tabs[('poder', 'd')].get(n, int(m['poder_M'] or 0))
        ka = tabs[('matanzas', 'a')].get(n, 0)
        kd = tabs[('matanzas', 'd')].get(n, 0)
        da = tabs[('diario', 'a')].get(n, 0)
        dd = tabs[('diario', 'd')].get(n, 0)
        sa = tabs[('semanal', 'a')].get(n, 0)
        sd = tabs[('semanal', 'd')].get(n, 0)
        p = pres.get(n, {})
        filas.append(dict(
            nombre=n, nivel=m['nivel'],
            poder_antes=pa, poder_ahora=pd, delta_poder=pd - pa,
            kills_antes=ka, kills_ahora=kd, delta_kills=kd - ka,
            contrib_d_antes=da, contrib_d_ahora=dd, delta_diaria=dd - da,
            contrib_s_antes=sa, contrib_s_ahora=sd, delta_semanal=sd - sa,
            ultima_conexion=m['ultima_conexion'],
            sesiones=p.get('sesiones', 0),
            min_online=p.get('min_online', 0),
            ultimo_presencia=p.get('ultimo_presencia', ''),
            estado=('nuevo' if n in nuevos else
                    'fuera_ranking' if n not in act else 'miembro'),
        ))
    # casts para las formulas (nivel/poder llegan como str del roster)
    for r in filas:
        try:
            r['nivel'] = int(float(r['nivel'] or 0))
        except Exception:
            r['nivel'] = 0
        for f in ('poder_ahora', 'delta_poder', 'kills_ahora', 'delta_kills',
                  'contrib_d_ahora', 'delta_semanal', 'contrib_s_ahora'):
            try:
                r[f] = int(r[f] or 0)
            except Exception:
                r[f] = 0
    # columnas de decision (fusion) — port de las formulas del sheet
    for r in filas:
        r['tipo_cuenta'] = 'Granja' if _es_granja(r['nombre']) else 'Principal'
        r['baremo'] = _baremo(r)
        r['sccore_s2'] = _sccore_s2(r)
        r['filtro_s2'] = _filtro_s2(r)
    # destino: entre los Evaluar, top 25 por sccore -> 0nix, resto -> OMG
    evaluables = [r for r in filas if r['filtro_s2'] == 'Evaluar']
    evaluables.sort(key=lambda r: (-r['sccore_s2'], -r['poder_ahora']))
    for i, r in enumerate(evaluables):
        r['destino_s2'] = '0nix - Medio activo' if i < 25 else 'Queda - 0mG (Activo S2)'
    for r in filas:
        r.setdefault('destino_s2', r['filtro_s2'])
    filas.sort(key=lambda r: -r['poder_ahora'])

    hoy = dt.date.today().isoformat()
    out = os.path.join(_HERE, 'consolidado_%s.csv' % hoy)
    cols = ['nombre', 'nivel', 'poder_antes', 'poder_ahora', 'delta_poder',
            'kills_antes', 'kills_ahora', 'delta_kills',
            'contrib_d_antes', 'contrib_d_ahora', 'delta_diaria',
            'contrib_s_antes', 'contrib_s_ahora', 'delta_semanal',
            'ultima_conexion', 'sesiones', 'min_online', 'ultimo_presencia',
            'estado', 'baremo', 'tipo_cuenta', 'sccore_s2', 'filtro_s2', 'destino_s2']
    with open(out, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(filas)

    print('consolidado: %s (%d filas)' % (out, len(filas)))
    print('comparando %s -> %s' % (antes, despues))
    print('nuevos: %s' % (', '.join(sorted(nuevos)) or '-'))
    print('salidos del ranking: %s' % (', '.join(sorted(salidos)) or '-'))
    top = sorted(filas, key=lambda r: -r['delta_poder'])[:5]
    print('top +poder:')
    for r in top:
        print('  %-20s %+d' % (r['nombre'], r['delta_poder']))
    off = [r['nombre'] for r in filas if r['sesiones'] == 0]
    print('sin presencia registrada (%d): %s'
          % (len(off), ', '.join(off[:12]) + (' ...' if len(off) > 12 else '')))


if __name__ == '__main__':
    main()
