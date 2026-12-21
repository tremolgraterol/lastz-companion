"""auto_bot: arranca el watch del bot cuando detecta Survival.exe y lo para
cuando el juego se cierra. Dejar corriendo en una ventana (o en inicio de Windows).

Uso: python -u auto_bot.py
"""
import subprocess, sys, time, os, json

# tasklist/ping son apps de consola: bajo pythonw (sin consola) cada
# subprocess.run abre una ventana nueva que parpadea cada chequeo.
_NO_WIN = ({'creationflags': subprocess.CREATE_NO_WINDOW}
           if hasattr(subprocess, 'CREATE_NO_WINDOW') else {})

GAME = 'Survival.exe'
INTERVAL = 10          # segundos entre chequeos de proceso
WATCH_INTERVAL = '45'  # segundos entre ciclos del bot
HERE = os.path.dirname(os.path.abspath(__file__))
FROZEN = getattr(sys, 'frozen', False)
# En exe: todo vive junto al ejecutable (lastz_agent.exe hermano).
BASE_DIR = os.path.dirname(sys.executable) if FROZEN else HERE
REPO = BASE_DIR if FROZEN else os.path.dirname(HERE)
LOCK = os.path.join(os.environ['TEMP'], 'lastz_auto_bot.lock')
DASH_LOCK = os.path.join(os.environ['TEMP'], 'lastz_dashboard.lock')
PULL_EVERY = 300       # git pull cada 5 min — repo auto-actualiza
_last_pull = 0.0

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def _pid_alive(pid):
    out = subprocess.run(['tasklist', '/FI', 'PID eq %d' % pid, '/NH'],
                         capture_output=True, text=True, **_NO_WIN).stdout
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


def _git(*args):
    return subprocess.run(['git', '-C', REPO] + list(args),
                          capture_output=True, text=True,
                          timeout=60, **_NO_WIN)


def _dashboard_pid():
    """PID del dashboard si esta corriendo (lockfile), si no None."""
    try:
        pid = int(open(DASH_LOCK).read().strip())
        out = subprocess.run(['tasklist', '/FI', 'PID eq %d' % pid, '/NH'],
                             capture_output=True, text=True,
                             **_NO_WIN).stdout
        return pid if str(pid) in out else None
    except Exception:
        return None


def _repo_update(proc):
    """git pull --ff-only cada ~5min. Si HEAD cambio -> repo con mejoras
    nuevas: reinicia el watch (se relanza solo con codigo nuevo) y el
    dashboard (taskkill + relanzar si estaba abierto)."""
    global _last_pull
    if FROZEN or time.time() - _last_pull < PULL_EVERY:
        return  # el exe no es un repo git — las mejoras llegan por zip nuevo
    _last_pull = time.time()
    try:
        h0 = _git('rev-parse', 'HEAD').stdout.strip()
        if not h0:
            return  # no es repo git / sin git
        r = _git('pull', '--ff-only')
        h1 = _git('rev-parse', 'HEAD').stdout.strip()
        if h0 == h1:
            return
        print('[auto] repo actualizado %s..%s -> reiniciando' % (h0[:7], h1[:7]),
              flush=True)
        if proc is not None and proc.poll() is None:
            proc.terminate()   # el loop lo relanza con el codigo nuevo
        dpid = _dashboard_pid()
        if dpid:
            subprocess.run(['taskkill', '/F', '/PID', str(dpid)],
                           capture_output=True, **_NO_WIN)
            try:
                os.remove(DASH_LOCK)
            except OSError:
                pass
            dcmd = ([os.path.join(BASE_DIR, 'dashboard.exe')] if FROZEN
                    else [sys.executable, os.path.join(HERE, 'dashboard.py')])
            subprocess.Popen(dcmd, cwd=BASE_DIR)
            print('[auto] dashboard reiniciado con la version nueva', flush=True)
    except Exception as e:
        print('[auto] repo check: %s' % e, flush=True)


def game_running():
    try:
        out = subprocess.run(
            ['tasklist', '/FI', 'IMAGENAME eq ' + GAME, '/NH'],
            capture_output=True, text=True, timeout=10,
            **_NO_WIN).stdout
        return GAME.lower() in out.lower()
    except Exception:
        return True  # error de tasklist != juego cerrado: no tumbar el watch


def main():
    single_instance()
    print('[auto] vigilando proceso %s — arrancare el bot cuando lo vea' % GAME, flush=True)
    proc = None
    misses = 0  # debounce: 3 "cerrado" seguidos antes de parar el watch
    try:
        while True:
            _repo_update(proc)
            if game_running():
                misses = 0
                if proc is None or proc.poll() is not None:
                    print('[auto] %s detectado -> arrancando watch' % GAME, flush=True)
                    flag = {'auto': '--auto', 'off': '--nochat'}.get(
                        _chat_mode(), '')
                    if FROZEN:
                        cmd = [os.path.join(BASE_DIR, 'lastz_agent.exe'),
                               'watch', WATCH_INTERVAL]
                    else:
                        cmd = [sys.executable, '-u',
                               os.path.join(HERE, 'lastz_agent.py'),
                               'watch', WATCH_INTERVAL]
                    if flag:
                        cmd.append(flag)
                    proc = subprocess.Popen(
                        cmd, cwd=BASE_DIR,
                        stdout=open(os.path.join(
                            os.environ['TEMP'], 'lastz_watch.log'), 'a',
                            encoding='utf-8'),
                        stderr=subprocess.STDOUT)
            else:
                misses += 1
                if misses >= 3 \
                        and proc is not None and proc.poll() is None:
                    print('[auto] %s cerrado -> parando watch' % GAME, flush=True)
                    proc.terminate()
                    try:
                        proc.wait(5)
                    except Exception:
                        proc.kill()
                    proc = None
            time.sleep(INTERVAL)
    except KeyboardInterrupt:
        if proc and proc.poll() is None:
            proc.terminate()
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
