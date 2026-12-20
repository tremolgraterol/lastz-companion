"""auto_bot: arranca el watch del bot cuando detecta Survival.exe y lo para
cuando el juego se cierra. Dejar corriendo en una ventana (o en inicio de Windows).

Uso: python -u auto_bot.py
"""
import subprocess, sys, time, os, json

GAME = 'Survival.exe'
INTERVAL = 10          # segundos entre chequeos de proceso
WATCH_INTERVAL = '45'  # segundos entre ciclos del bot
HERE = os.path.dirname(os.path.abspath(__file__))
LOCK = os.path.join(os.environ['TEMP'], 'lastz_auto_bot.lock')

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def _pid_alive(pid):
    out = subprocess.run(['tasklist', '/FI', 'PID eq %d' % pid, '/NH'],
                         capture_output=True, text=True).stdout
    return str(pid) in out


def single_instance():
    """Una sola instancia: si ya hay otro auto_bot vivo, este sale."""
    if os.path.exists(LOCK):
        try:
            pid = int(open(LOCK).read().strip())
            if pid != os.getpid() and _pid_alive(pid):
                print('[auto] ya hay otra instancia (pid %d) — salgo' % pid,
                      flush=True)
                sys.exit(0)
        except Exception:
            pass
    open(LOCK, 'w').write(str(os.getpid()))


def _chat_mode():
    """Lee bot/config.json: chat_mode -> 'auto' | 'suggest' | 'off'."""
    try:
        cfg = json.load(open(os.path.join(HERE, 'config.json'), encoding='utf-8'))
        return cfg.get('chat_mode', 'suggest')
    except Exception:
        return 'suggest'


def game_running():
    out = subprocess.run(
        ['tasklist', '/FI', 'IMAGENAME eq ' + GAME, '/NH'],
        capture_output=True, text=True).stdout
    return GAME.lower() in out.lower()


def main():
    single_instance()
    print('[auto] vigilando proceso %s — arrancare el bot cuando lo vea' % GAME, flush=True)
    # monitor de red: corre siempre (diagnostica caidas aunque el juego este cerrado)
    netmon = subprocess.Popen(
        [sys.executable, '-u', os.path.join(HERE, 'net_monitor.py')],
        cwd=HERE,
        stdout=open(os.path.join(os.environ['TEMP'], 'lastz_netmon.log'), 'a',
                  encoding='utf-8'),
        stderr=subprocess.STDOUT)
    print('[auto] net_monitor activo (log: %%TEMP%%\\lastz_netmon.log)', flush=True)
    proc = None
    try:
        while True:
            if game_running():
                if proc is None or proc.poll() is not None:
                    print('[auto] %s detectado -> arrancando watch' % GAME, flush=True)
                    flag = {'auto': '--auto', 'off': '--nochat'}.get(
                        _chat_mode(), '')
                    proc = subprocess.Popen(
                        [sys.executable, '-u',
                         os.path.join(HERE, 'lastz_agent.py'), 'watch', WATCH_INTERVAL]
                        + ([flag] if flag else []),
                        cwd=HERE,
                        stdout=open(os.path.join(
                            os.environ['TEMP'], 'lastz_watch.log'), 'a',
                            encoding='utf-8'),
                        stderr=subprocess.STDOUT)
            else:
                if proc is not None and proc.poll() is None:
                    print('[auto] %s cerrado -> parando watch' % GAME, flush=True)
                    proc.terminate()
                    try:
                        proc.wait(5)
                    except Exception:
                        proc.kill()
                    proc = None
            if netmon.poll() is not None:
                print('[auto] net_monitor caido -> relanzando', flush=True)
                netmon = subprocess.Popen(
                    [sys.executable, '-u', os.path.join(HERE, 'net_monitor.py')],
                    cwd=HERE,
                    stdout=open(os.path.join(os.environ['TEMP'],
                                'lastz_netmon.log'), 'a', encoding='utf-8'),
                    stderr=subprocess.STDOUT)
            time.sleep(INTERVAL)
    except KeyboardInterrupt:
        if proc and proc.poll() is None:
            proc.terminate()
        netmon.terminate()
        print('\n[auto] detenido', flush=True)
    finally:
        try:
            os.remove(LOCK)
        except OSError:
            pass


LOG = os.path.join(os.environ['TEMP'], 'lastz_auto_bot.log')


def _log(msg):
    """Diagnostico a archivo — pythonw no muestra nada cuando falla."""
    try:
        with open(LOG, 'a', encoding='utf-8') as f:
            f.write('%s %s\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), msg))
    except Exception:
        pass


class _Tee:
    def __init__(self, s):
        self.s = s
    def write(self, d):
        try:
            self.s.write(d)
        except Exception:
            pass  # pythonw sin consola: stdout muerto, el log ya basta
        _log(d.rstrip())
        return len(d)
    def flush(self):
        try:
            self.s.flush()
        except Exception:
            pass


if __name__ == '__main__':
    sys.stdout = sys.stderr = _Tee(sys.stdout)
    try:
        main()
    except Exception:
        import traceback
        _log(traceback.format_exc())
        raise
