"""net_monitor: diagnostica caidas del juego — LAN vs internet vs servidor.

Cada 10s mide 3 cosas:
  gateway (192.168.30.x) -> si falla = problema de TU red local (wifi/router)
  1.1.1.1               -> si gw ok pero esto falla = tu ISP/internet caido
  game 47.251.174.192:8889 (TCP) -> si los otros van y esto falla = el
                           servidor del juego (no es tu red)

Log: ranking/net_log.csv   (ts, gw_ms, net_ms, game_ms, falla)
Uso: python -u net_monitor.py          # daemon (imprime solo transiciones)
     python -u net_monitor.py report   # resumen de caidas del log
"""
import os, sys, time, socket, subprocess, csv, datetime

# ping/powershell son apps de consola: bajo pythonw cada subprocess.run
# abre una ventana que parpadea. CREATE_NO_WINDOW lo evita.
_NO_WIN = ({'creationflags': subprocess.CREATE_NO_WINDOW}
           if hasattr(subprocess, 'CREATE_NO_WINDOW') else {})

_HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(_HERE, '..', 'ranking', 'net_log.csv')
INTERVAL = 10

GAME_HOST = '47.251.174.192'
GAME_PORT = 8889
NET_HOST = '1.1.1.1'


def _gateway():
    out = subprocess.run(
        ['powershell', '-NoProfile', '-Command',
         "(Get-NetRoute -DestinationPrefix '0.0.0.0/0' | "
         'Sort-Object RouteMetric | Select-Object -First 1).NextHop'],
        capture_output=True, text=True, **_NO_WIN).stdout.strip()
    return out if out and out != '0.0.0.0' else '192.168.30.1'


def ping_ms(host, timeout=1):
    """ms de ping o None si falla."""
    p = subprocess.run(['ping', '-n', '1', '-w', str(timeout * 1000), host],
                       capture_output=True, text=True, **_NO_WIN)
    if p.returncode != 0:
        return None
    for tok in p.stdout.replace('=', ' ').replace('<', ' ').split():
        if tok.endswith('ms') and tok[:-2].isdigit():
            return int(tok[:-2])
    import re
    m = re.search(r'(\d+)\s*ms', p.stdout)
    return int(m.group(1)) if m else (0 if 'TTL' in p.stdout or 'tiempo' in p.stdout else None)


def tcp_ms(host, port, timeout=3):
    """ms de conexion TCP o None si falla (mide latencia del handshake)."""
    t0 = time.time()
    try:
        s = socket.create_connection((host, port), timeout=timeout)
        s.close()
        return int((time.time() - t0) * 1000)
    except Exception:
        return None


def classify(gw, net, game):
    """Diagnostico del fallo o '' si todo ok."""
    if gw is None:
        return 'RED_LOCAL (router/wifi caido)'
    if net is None:
        return 'INTERNET (ISP caido — la LAN responde)'
    if game is None:
        return 'SERVIDOR_JUEGO (internet OK, el juego no)'
    return ''


def _log_row(ts, gw, net, game, falla):
    new = not os.path.exists(LOG)
    with open(LOG, 'a', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        if new:
            w.writerow(['ts', 'gw_ms', 'net_ms', 'game_ms', 'falla'])
        w.writerow([ts, gw if gw is not None else '-',
                    net if net is not None else '-',
                    game if game is not None else '-', falla])


def report():
    if not os.path.exists(LOG):
        print('sin datos — corre el monitor primero'); return
    rows = list(csv.DictReader(open(LOG, encoding='utf-8')))
    print('muestras=%d (%.1f h de datos)' % (len(rows), len(rows) * INTERVAL / 3600))
    caidas = [r for r in rows if r['falla']]
    print('caidas=%d' % len(caidas))
    # agrupar caidas consecutivas por causa
    grupos = []
    for r in caidas:
        if grupos and grupos[-1][0] == r['falla']:
            grupos[-1][2] = r['ts']
            grupos[-1][3] += 1
        else:
            grupos.append([r['falla'], r['ts'], r['ts'], 1])
    print('\n=== episodios de caida ===')
    for f, ini, fin, n in grupos:
        print('%-38s %s -> %s  (%d muestras ~%ds)' % (f, ini[5:16], fin[11:19], n, n * INTERVAL))
    # latencias medias
    ok = [r for r in rows if not r['falla'] and r['game_ms'].isdigit()]
    if ok:
        lat = sorted(int(r['game_ms']) for r in ok)
        print('\nlatencia juego: media=%dms  p50=%dms  p95=%dms' % (
            sum(lat) / len(lat), lat[len(lat) // 2], lat[int(len(lat) * .95)]))


def monitor():
    gw_addr = _gateway()
    print('[netmon] gateway=%s internet=%s juego=%s:%d (cada %ds)'
          % (gw_addr, NET_HOST, GAME_HOST, GAME_PORT, INTERVAL), flush=True)
    prev = ''
    while True:
        gw = ping_ms(gw_addr)
        net = ping_ms(NET_HOST) if gw is not None else None
        game = tcp_ms(GAME_HOST, GAME_PORT)
        falla = classify(gw, net, game)
        ts = datetime.datetime.now().isoformat(timespec='seconds')
        _log_row(ts, gw, net, game, falla)
        if falla != prev:
            if falla:
                print('[netmon] %s FALLO -> %s' % (ts[11:], falla), flush=True)
            else:
                print('[netmon] %s OK de nuevo (gw=%sms net=%sms juego=%sms)'
                      % (ts[11:], gw, net, game), flush=True)
            prev = falla
        time.sleep(INTERVAL)


if __name__ == '__main__':
    if 'report' in sys.argv:
        report()
    else:
        try:
            monitor()
        except KeyboardInterrupt:
            print('\n[netmon] detenido')
