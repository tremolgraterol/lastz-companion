"""vrtx.py — tabla de evaluacion semanal estilo VRTX.

A diferencia del baremo (que mide deltas de crecimiento), esta tabla mide
ESFUERZO SEMANAL ABSOLUTO por jugador, como el modelo de -VORTEX-:

  kills_sem   matanzas ganadas en la semana (delta del consolidado)
  contrib_sem contribucion semanal (tab semanal, absoluta)
  contrib_dia contribucion diaria (tab diario)
  vs_sem      score VS de la semana (snapshots ranking/vs/<sem>/)
  horas_sem   minutos online en la semana ISO (presencia_log.csv)
  nivel/poder del roster

Score = percentil por parametro (mejor=100, peor=1) ponderado:
  contrib_sem 30 | vs_sem 30 | kills_sem 20 | horas_sem 10 | nivel 10

Salida: vrtx_<fecha>.csv + tabla por consola.
Uso: python -u vrtx.py [fecha]   (default: hoy -> semana ISO actual)
"""
import csv, os, sys, glob, re, datetime as dt
import collections

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
HIST = os.path.join(HERE, 'historial')
ROSTER = os.path.join(HERE, 'miembros_todos.csv')
PRESENCIA = os.path.join(HERE, 'presencia_log.csv')
VSDIR = os.path.join(HERE, 'vs')
ALIASES = {}
af = os.path.join(HERE, 'alias.csv')
if os.path.exists(af):
    for row in csv.reader(open(af, encoding='utf-8-sig')):
        if len(row) >= 2:
            ALIASES[row[0]] = row[1]

PESOS = {'contrib_sem': 30, 'vs_sem': 30, 'kills_sem': 20,
         'horas_sem': 10, 'nivel': 10}


def k(n):
    return ALIASES.get(n, n).lower().replace(' ', '').replace('-', '').replace('/', '').replace('√', '')


def _read(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def _tabla(fecha, tab):
    return {r['nombre']: int(r['valor'] or 0)
            for r in _read(os.path.join(HIST, fecha, tab + '.csv'))}


def _consolidado_latest():
    """Ultimo consolidado_*.csv -> {nombre: delta_kills}."""
    fs = sorted(glob.glob(os.path.join(HERE, 'consolidado_*.csv')))
    if not fs:
        return {}
    return {r['nombre']: int(float(r.get('delta_kills') or 0))
            for r in _read(fs[-1])}


def _vs_sem(iso_year, iso_week):
    """Score VS de la semana ISO por jugador (alianza mia)."""
    vdir = os.path.join(VSDIR, f'{iso_year}-W{iso_week:02d}')
    tot = collections.defaultdict(int)
    for f in glob.glob(os.path.join(vdir, '*.csv')):
        if os.path.basename(f) == 'resumen.json':
            continue
        for r in _read(f):
            if (r.get('alianza') or '').strip().lower() == 'mia':
                tot[k(r['nombre'])] += int(re.sub(r'\D', '', r.get('score') or '0') or 0)
    return tot


def _horas_sem(iso_year, iso_week):
    """Minutos online por jugador dentro de la semana ISO."""
    ini = dt.datetime.fromisocalendar(iso_year, iso_week, 1)
    fin = ini + dt.timedelta(days=7)
    por = collections.defaultdict(list)
    for e in _read(PRESENCIA):
        try:
            t = dt.datetime.fromisoformat(e['ts'])
        except Exception:
            continue
        por[e['uid']].append((t, e['nombre'], e['evento']))
    out = {}
    for uid, evs in por.items():
        evs.sort(key=lambda x: x[0])
        nombre = evs[-1][1]
        minutos = 0.0
        abierto = None
        for t, _, ev in evs:
            if t < ini or t >= fin:
                continue
            if ev == 'conecto':
                if abierto is None:
                    abierto = t
            elif ev == 'desconecto' and abierto:
                minutos += max(0, (t - abierto).total_seconds() / 60)
                abierto = None
        if abierto:  # sesion abierta al final de la semana -> hasta el fin de semana
            minutos += max(0, (min(fin, dt.datetime.now()) - abierto).total_seconds() / 60)
        out[nombre] = round(minutos)
    return out


def _pctile(vals):
    """{k:v} -> {k:percentil 0..1} (mejor=1)."""
    items = sorted(vals.items(), key=lambda kv: -kv[1])
    n = len(items)
    return {kk: (n - i) / n for i, (kk, _) in enumerate(items)} if n else {}


def main():
    fecha = sys.argv[1] if len(sys.argv) > 1 else dt.date.today().isoformat()
    d = dt.date.fromisoformat(fecha)
    iso = d.isocalendar()
    # la semana del informe = ISO week de la fecha (domingo -> semana que cierra)
    iy, iw = iso[0], iso[1]

    # datos semanales: usar el consolidado mas reciente para kills delta
    dkills = _consolidado_latest()
    # contribuciones: ultima carpeta historial disponible
    hdirs = sorted(os.listdir(HIST)) if os.path.isdir(HIST) else []
    hdir = hdirs[-1] if hdirs else ''
    sem = _tabla(hdir, 'semanal')
    dia = _tabla(hdir, 'diario')
    vs = _vs_sem(iy, iw)
    hrs = _horas_sem(iy, iw)

    roster = _read(ROSTER)
    rows = []
    for m in roster:
        n = m['nombre']
        kk = k(n)
        try:
            nivel = int(float(m.get('nivel') or 0))
        except Exception:
            nivel = 0
        try:
            poder = int(float(m.get('poder_M') or 0)) * 1_000_000
        except Exception:
            poder = 0
        rows.append(dict(
            nombre=n, nivel=nivel, poder=poder,
            kills_sem=dkills.get(n, 0),
            contrib_sem=sem.get(n, 0),
            contrib_dia=dia.get(n, 0),
            vs_sem=vs.get(kk, 0),
            horas_sem=hrs.get(n, 0),
        ))

    # percentiles por parametro
    pcts = {p: _pctile({r['nombre']: r[p] for r in rows}) for p in
            ('contrib_sem', 'vs_sem', 'kills_sem', 'horas_sem', 'nivel')}

    out = []
    for r in rows:
        sc = sum(PESOS[p] * pcts[p].get(r['nombre'], 0) for p in PESOS)
        out.append({**r, 'score': round(sc, 1)})
    out.sort(key=lambda r: -r['score'])

    hoy = fecha
    fp = os.path.join(HERE, 'vrtx_%s.csv' % hoy)
    cols = ['nombre', 'nivel', 'poder', 'kills_sem', 'contrib_sem', 'contrib_dia',
            'vs_sem', 'horas_sem', 'score']
    with open(fp, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in out:
            w.writerow({c: r[c] for c in cols})

    print(f'=== VRTX-style {hoy} (semana {iy}-W{iw:02d}, datos de {hdir}) ===\n')
    print(f"{'#':>3} {'nombre':<22} {'score':>5} {'kills':>7} {'contrib_s':>9} {'vs':>9} {'hrs':>5} {'nv':>3}")
    for i, r in enumerate(out[:30], 1):
        print(f"{i:>3} {r['nombre'][:21]:<22} {r['score']:>5} {r['kills_sem']:>7} "
              f"{r['contrib_sem']:>9} {r['vs_sem']:>9} {r['horas_sem']/60:>4.1f}h {r['nivel']:>3}")
    ceros = [r['nombre'] for r in out if r['contrib_sem'] == 0 and r['vs_sem'] == 0 and r['kills_sem'] == 0]
    print(f'\nSin esfuerzo semanal ({len(ceros)}): {", ".join(ceros[:15])}')
    print(f'\nvrtx_{hoy}.csv')


if __name__ == '__main__':
    main()
