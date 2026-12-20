"""consolidado.py — reporte unificado de la alianza.

Cruza:
  - miembros_todos.csv        (roster actual: nivel, poder, ultima_conexion)
  - historial/<d>/<tab>.csv   (poder/matanzas/diario/semanal — antes vs ahora)
  - presencia_log.csv         (conecto/desconecto -> sesiones, minutos, ultimo online)

Salida: consolidado_<hoy>.csv en ranking/ + resumen por consola.
Uso:  python consolidado.py [fecha_antes] [fecha_despues]
      (default: las dos carpetas mas recientes de historial/)
"""
import csv, os, sys, glob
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
    filas.sort(key=lambda r: -r['poder_ahora'])

    hoy = dt.date.today().isoformat()
    out = os.path.join(_HERE, 'consolidado_%s.csv' % hoy)
    with open(out, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0].keys()))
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
