"""Informe semanal de los domingos: baremo + deltas + correo para el grupo.

Uso:
  python -u informe_domingo.py                     # usa historial/<hoy>/
  python -u informe_domingo.py --fecha 2025-01-09

Espera en historial/<fecha>/ los CSVs de cada pestana:
  poder.csv, matanzas.csv, semanal.csv, diario.csv
(columnas: rank,nombre,valor -- salida de parse_ranking.py)

Produce:
  historial/<fecha>/baremo.csv          (score + sugerencia por miembro)
  historial/<fecha>/correo.txt          (texto listo para enviar en el juego)
  y compara con historial/<fecha_anterior>/baremo.csv para deltas y rachas.
"""
import csv, sys, os, re, glob, datetime
import bot

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
BASE = bot.BASE_DIR
FARMS = {'almar789', 'sophiasfarm', 'pintusaggi', 'ingloriousf4rm', 'blackfarm'}

def es_farm(nombre):
    """Cuenta farm: en la lista, termina en ' F'/'-F'/'_F', o contiene 'farm'/'f4rm'."""
    nk = nombre.lower().strip()
    kn = nk.replace(' ', '').replace('-', '').replace('_', '')
    if kn in FARMS or 'farm' in kn or 'f4rm' in kn:
        return True
    return bool(re.search(r'[\s\-_]f$', nk))

# ponderacion editable en ponderacion.csv (estos valores son el default)
# Formula acordada en sala R4/R5 (Inglorious F4rm): kills + VS semanal +
# contribucion semanal + nivel HQ (aprox. por poder), cada parametro por percentil.
# '4 semanas VS' se ira completando conforme se acumulan los snapshots en vs/.
P = {'peso_semanal': 25, 'peso_kills': 20, 'peso_actividad': 10, 'peso_diaria': 5,
     'peso_poder': 10, 'peso_vs': 30,
     'umbral_R4': 70, 'poder_min_R4_M': 80, 'umbral_R3': 45, 'horas_conexion': 48, 'semanas_gracia': 2}
pf = os.path.join(BASE, 'ponderacion.csv')
if os.path.exists(pf):
    for r in csv.DictReader(open(pf, encoding='utf-8-sig')):
        if r.get('parametro') in P:
            P[r['parametro']] = float(r['valor'])
UMBRAL_R4, UMBRAL_R3 = P['umbral_R4'], P['umbral_R3']
PODER_MIN_R4 = P['poder_min_R4_M'] * 1e6

ALIASES = {}
af = os.path.join(BASE, 'alias.csv')
for row in csv.reader(open(af, encoding='utf-8-sig')):
    if len(row) >= 2:
        ALIASES[row[0]] = row[1]

# excepciones: miembros exentos del baremo (recuperacion, permiso, etc.) hasta una fecha
EXCEPCIONES = {}
ef = os.path.join(BASE, 'excepciones.csv')
if os.path.exists(ef):
    hoy_s = datetime.date.today().isoformat()
    for r in csv.DictReader(open(ef, encoding='utf-8-sig')):
        if (r.get('hasta') or '9999') >= hoy_s:
            EXCEPCIONES[r['miembro'].lower()] = r.get('motivo', '')


def exento(nombre):
    nk = nombre.lower()
    return next((v for n, v in EXCEPCIONES.items() if nk.startswith(n) or n.startswith(nk)), None)


def k(n):
    return ALIASES.get(n, n).lower().replace(' ', '').replace('-', '').replace('/', '').replace('√', '')


def load_rank(path):
    """-> {key:(rank,valor_num)}"""
    out = {}
    if not os.path.exists(path):
        return out
    for r in csv.DictReader(open(path, encoding='utf-8-sig')):
        v = r.get('valor') or r.get('matanzas') or r.get('contribucion_semanal') or r.get('contribucion_diaria') or r.get('poder') or '0'
        out[k(r['nombre'])] = (int(r['rank']), int(re.sub(r'\D', '', v) or 0))
    return out


def load_vs_sem(fecha):
    """Score VS semanal por jugador (solo alianza mia) -> rankmap {key:(rank,score)}.

    Lee ranking/vs/<semana-ISO>/<fecha>_<tema>.csv (snapshots del watch) y suma
    el score de cada miembro a lo largo de la semana del informe.
    """
    try:
        iso = datetime.date.fromisoformat(fecha).isocalendar()
    except Exception:
        iso = datetime.date.today().isocalendar()
    return _load_vs_weeks([f'{iso[0]}-W{iso[1]:02d}'])


def load_vs_4sem(fecha):
    """Score VS acumulado de las ultimas 4 semanas ISO terminando en `fecha`."""
    try:
        d0 = datetime.date.fromisoformat(fecha)
    except Exception:
        d0 = datetime.date.today()
    wks = []
    for i in range(4):
        iso = (d0 - datetime.timedelta(days=7 * i)).isocalendar()
        wks.append(f'{iso[0]}-W{iso[1]:02d}')
    return _load_vs_weeks(wks)


def _load_vs_weeks(weeks):
    tot = {}
    for w in weeks:
        vdir = os.path.join(BASE, 'vs', w)
        for f in glob.glob(os.path.join(vdir, '*.csv')):
            if os.path.basename(f) == 'resumen.json':
                continue
            try:
                with open(f, encoding='utf-8-sig') as fh:
                    for r in csv.DictReader(fh):
                        if (r.get('alianza') or '').strip().lower() != 'mia':
                            continue
                        nk = k(r.get('nombre') or '')
                        if not nk:
                            continue
                        try:
                            tot[nk] = tot.get(nk, 0) + int(re.sub(r'\D', '', r.get('score') or '0') or 0)
                        except Exception:
                            pass
            except Exception:
                pass
    order = sorted(tot.items(), key=lambda kv: -kv[1])
    return {kk: (i, v) for i, (kk, v) in enumerate(order, 1)}


def dias(conn):
    m = re.search(r'(\d+)d', conn or '')
    return int(m.group(1)) if m else 0


def main():
    fecha = sys.argv[sys.argv.index('--fecha') + 1] if '--fecha' in sys.argv else datetime.date.today().isoformat()
    hdir = os.path.join(BASE, 'historial', fecha)
    poder = load_rank(os.path.join(hdir, 'poder.csv'))
    matanzas = load_rank(os.path.join(hdir, 'matanzas.csv'))
    semanal = load_rank(os.path.join(hdir, 'semanal.csv'))
    diario = load_rank(os.path.join(hdir, 'diario.csv'))
    vs_sem = load_vs_sem(fecha)
    vs_4sem = load_vs_4sem(fecha)

    roster = list(csv.DictReader(open(os.path.join(BASE, 'miembros_todos.csv'), encoding='utf-8-sig')))
    # semana anterior = carpeta historial mas reciente anterior a fecha
    prev_dirs = sorted(d for d in glob.glob(os.path.join(BASE, 'historial', '*')) if os.path.basename(d) < fecha)
    prev = {}
    prev_b = os.path.join(prev_dirs[-1], 'baremo.csv') if prev_dirs else None
    if prev_b and os.path.exists(prev_b):
        prev = {k(r['miembro']): float(r['score']) for r in csv.DictReader(open(prev_b, encoding='utf-8-sig'))}

    N = len(roster)

    def pct(rankmap, kk):
        return max(0.0, 1 - (rankmap[kk][0] - 1) / (N - 1)) if kk in rankmap else 0.0

    def pts100(rankmap, kk):
        # 100 (mejor) .. 1 (peor) por orden de ranking
        if kk not in rankmap or rankmap[kk][1] <= 0:
            return 1.0
        if N <= 1:
            return 100.0
        return round(max(1.0, 100.0 - (rankmap[kk][0] - 1) * 99.0 / (N - 1)), 1)

    WA = P['peso_actividad']
    out = []
    for r in roster:
        n = r['nombre']; kk = k(n); d = dias(r['ultima_conexion']); farm = es_farm(n)
        try:
            hq = int(float(r.get('nivel') or 0))
        except Exception:
            hq = 0
        pw = poder.get(kk, (0, 0))[1]
        cs = semanal.get(kk, (0, 0))[1]
        cd = diario.get(kk, (0, 0))[1]
        kl = matanzas.get(kk, (0, 0))[1]
        v4 = vs_4sem.get(kk, (0, 0))[1]
        # Formula esfuerzo vs resultado:
        # (kills + 4w_vs + weekly_vs + weekly_contrib) * HQ (cada param 1..100)
        sc_esf = round((pts100(matanzas, kk) + pts100(vs_4sem, kk)
                        + pts100(vs_sem, kk) + pts100(semanal, kk))
                       * (hq if hq > 0 else 1), 1)
        eleg = d * 24 < P['horas_conexion'] and cs > 0
        p_sem = round(P['peso_semanal'] * pct(semanal, kk), 1)
        p_kl = round(P['peso_kills'] * pct(matanzas, kk), 1)
        p_act = WA if d == 0 else int(WA * 2 / 3) if d == 1 else int(WA / 3) if d == 2 else 0
        p_dia = round(P['peso_diaria'] * pct(diario, kk), 1)
        p_pow = round(P['peso_poder'] * pct(poder, kk), 1)
        p_vs = round(P['peso_vs'] * pct(vs_sem, kk), 1)
        score = round(p_sem + p_kl + p_act + p_dia + p_pow + p_vs, 1)
        s_prev = prev.get(kk)
        exc = exento(n)
        sug = 'EXENTA' if exc else 'R4' if eleg and score >= UMBRAL_R4 and pw >= PODER_MIN_R4 and not farm else 'R3' if eleg and score >= UMBRAL_R3 else 'R1/R2'
        out.append(dict(miembro=n, score=score, sug=sug, poder=pw, sem=cs, hoy=cd, kills=kl, dias=d,
                        hq=hq, vs_4sem=v4, score_esfuerzo=sc_esf,
                        farm='si' if farm else '', eleg='si' if eleg else 'no', prev=s_prev, exc=exc or '',
                        rk_sem=semanal.get(kk, ('', 0))[0], rk_kills=matanzas.get(kk, ('', 0))[0],
                        rk_dia=diario.get(kk, ('', 0))[0], rk_pow=poder.get(kk, ('', 0))[0],
                        rk_vs=vs_sem.get(kk, ('', 0))[0],
                        pct_sem=round(pct(semanal, kk), 3), pct_kills=round(pct(matanzas, kk), 3),
                        pct_dia=round(pct(diario, kk), 3), pct_pow=round(pct(poder, kk), 3),
                        pct_vs=round(pct(vs_sem, kk), 3),
                        pts_sem=p_sem, pts_kills=p_kl, pts_act=p_act, pts_dia=p_dia, pts_pow=p_pow, pts_vs=p_vs))

    max_esf = max((r['score_esfuerzo'] for r in out), default=0.0)
    for r in out:
        r['score_esfuerzo_raw'] = r['score_esfuerzo']
        r['score_esfuerzo'] = round(r['score_esfuerzo'] * 100.0 / max_esf, 1) if max_esf > 0 else 0.0
    out.sort(key=lambda x: -x['score'])
    # racha: semanas consecutivas bajo el nivel (<45 o sin donar)
    streak_file = os.path.join(BASE, 'rachas.csv')
    streaks, last_counted = {}, ''
    if os.path.exists(streak_file):
        for r in csv.DictReader(open(streak_file, encoding='utf-8-sig')):
            streaks[r['miembro']] = int(r['semanas_bajo'])
            last_counted = r.get('fecha', '')
    new_streaks = {}
    for r in out:
        kk = r['miembro']
        bajo = not r['exc'] and ((r['score'] < UMBRAL_R3) or (r['sem'] == 0))
        prev_s = streaks.get(kk, 0)
        # solo incrementa una vez por fecha de informe
        new_streaks[kk] = prev_s + 1 if (bajo and last_counted != fecha) else (prev_s if bajo else 0)
    w = csv.writer(open(streak_file, 'w', newline='', encoding='utf-8-sig'))
    w.writerow(['miembro', 'semanas_bajo', 'fecha'])
    for m, s in new_streaks.items():
        w.writerow([m, s, fecha])

    # escribir baremo de esta semana
    w = csv.writer(open(os.path.join(hdir, 'baremo.csv'), 'w', newline='', encoding='utf-8-sig'))
    w.writerow(['miembro', 'score', 'score_esfuerzo', 'score_esfuerzo_raw', 'hq', 'sugerencia', 'poder', 'contrib_sem', 'contrib_hoy', 'matanzas', 'vs_4sem', 'dias_off',
                'rk_sem', 'pct_sem', 'pts_sem', 'rk_kills', 'pct_kills', 'pts_kills', 'pts_act',
                'rk_dia', 'pct_dia', 'pts_dia', 'rk_pow', 'pct_pow', 'pts_pow',
                'rk_vs', 'pct_vs', 'pts_vs',
                'farm', 'elegible', 'score_prev', 'delta', 'excepcion'])
    for r in out:
        delta = '' if r['prev'] is None else round(r['score'] - r['prev'], 1)
        w.writerow([r['miembro'], r['score'], r['score_esfuerzo'], r['score_esfuerzo_raw'], r['hq'], r['sug'], r['poder'], r['sem'], r['hoy'], r['kills'], r['vs_4sem'], r['dias'],
                    r['rk_sem'], r['pct_sem'], r['pts_sem'], r['rk_kills'], r['pct_kills'], r['pts_kills'], r['pts_act'],
                    r['rk_dia'], r['pct_dia'], r['pts_dia'], r['rk_pow'], r['pct_pow'], r['pts_pow'],
                    r['rk_vs'], r['pct_vs'], r['pts_vs'],
                    r['farm'], r['eleg'], '' if r['prev'] is None else r['prev'], delta, r['exc']])

    # ---- resumen en pantalla ----
    print(f'=== INFORME {fecha} ===\n')
    print('R4 sugeridos por baremo:')
    for r in out:
        if r['sug'] == 'R4':
            print(f"  {r['miembro']:<20} {r['score']:>5}  ({r['poder']/1e6:.1f}M)")
    exs = [r for r in out if r['exc']]
    if exs:
        print('\nEXENTOS del baremo:')
        for r in exs:
            print(f"  {r['miembro']:<20} score={r['score']}  ({r['exc']})")
    print('\nAlertas 2+ semanas bajo el nivel:')
    for r in out:
        s = new_streaks.get(r['miembro'], 0)
        if s >= 2:
            print(f"  {r['miembro']:<20} {s} semanas bajo 45 / sin donar  score={r['score']}")
    print('\nSubieron vs semana pasada:')
    for r in sorted([x for x in out if x['prev'] is not None], key=lambda x: -(x['score'] - x['prev']))[:5]:
        print(f"  {r['miembro']:<20} {r['prev']:>5} -> {r['score']}")
    print('\nBajaron:')
    for r in sorted([x for x in out if x['prev'] is not None], key=lambda x: (x['score'] - x['prev']))[:5]:
        print(f"  {r['miembro']:<20} {r['prev']:>5} -> {r['score']}")

    # ---- correo ----
    cero = [r['miembro'] for r in out if r['sem'] == 0 and not r['exc']]
    top5 = ', '.join([r['miembro'] for r in out if r['farm'] != 'si'][:5])
    correo = f"""ANALISIS OMEGA - {fecha}

TOP MERITO: {top5}

Recordatorio semanal:
- Los cargos R4/R3 se defienden con numeros, no son fijos
- R4: score >=70 y poder >=80M | R3: score >=45
- 2 semanas bajo el nivel = pierde el cargo
- Cero contribucion = expulsion cuando llegue reemplazo

Sin contribucion esta semana ({len(cero)}): {', '.join(cero)}

Quien aporta sube. Quien desaparece baja.
- Tr3w0L"""
    open(os.path.join(hdir, 'correo.txt'), 'w', encoding='utf-8').write(correo)
    print(f'\nbaremo.csv y correo.txt en {hdir}')


if __name__ == '__main__':
    main()
