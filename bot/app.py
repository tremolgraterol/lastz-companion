"""app.py — UN solo ejecutable: lastz-companion.exe

Modos (por argv):
  (sin args)      GUI: dashboard + watchdog integrados en un proceso
  --worker ...    lastz_agent con esos args (lo lanza el watchdog:
                  '--worker watch 45 --auto')
  --config        ventana de configuracion (config_gui)
  --agent ...     lastz_agent <args> (status, rank, presencia...)

El watchdog corre en un thread del proceso GUI: detecta Survival.exe,
lanza el worker (este mismo exe con --worker, stdout -> lastz_watch.log)
y lo mata al cerrar el juego. Sin consolas: todo graficos.

Build: ver build_exe.bat (PyInstaller --noconsole --onefile app.py)
"""
import sys, os, time, threading, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
FROZEN = getattr(sys, 'frozen', False)
BASE_DIR = os.path.dirname(sys.executable) if FROZEN else HERE
WATCH_LOG = os.path.join(os.environ['TEMP'], 'lastz_watch.log')
WORKER_LOCK = os.path.join(os.environ['TEMP'], 'lastz_worker.lock')
GAME = 'Survival.exe'
NO_WIN = ({'creationflags': subprocess.CREATE_NO_WINDOW}
          if hasattr(subprocess, 'CREATE_NO_WINDOW') else {})

# --noconsole: stdout/stderr pueden venir None — los modulos hacen
# reconfigure() al importar; darles un devnull valido.
if sys.stdout is None:
    sys.stdout = sys.stderr = open(os.devnull, 'w', encoding='utf-8',
                                   errors='replace')

# AppUserModelID propio ANTES de crear ventanas Tk: evita que Windows
# muestre la pluma generica de Tkinter en la barra de tareas.
try:
    import ctypes as _ct
    _ct.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
        'tr3w0l.lastz.companion')
except Exception:
    pass


def _dispatch():
    """Modos internos: devuelve True si consumio los args."""
    args = sys.argv[1:]
    if not args:
        return False
    mode, rest = args[0], args[1:]
    if mode == '--worker' or mode == '--agent':
        if mode == '--worker':
            # lockfile: el watchdog no duplica workers (exe o python)
            try:
                open(WORKER_LOCK, 'w').write(str(os.getpid()))
            except OSError:
                pass
            try:
                sys.argv = ['lastz_agent'] + rest
                import lastz_agent
                lastz_agent.main()
            finally:
                try:
                    os.remove(WORKER_LOCK)
                except OSError:
                    pass
            return True
        sys.argv = ['lastz_agent'] + rest
        import lastz_agent
        lastz_agent.main()
        return True
    if mode == '--config':
        import config_gui
        c = config_gui.App()
        # abrir al frente del dashboard y soltar topmost para no tapar otras apps
        c.attributes('-topmost', True)
        c.lift()
        c.focus_force()
        c.after(300, lambda: c.attributes('-topmost', False))
        c.mainloop()
        return True
    return False


def _alive(pid):
    out = subprocess.run(['tasklist', '/FI', 'PID eq %d' % pid, '/NH'],
                         capture_output=True, text=True,
                         timeout=5, **NO_WIN).stdout
    return str(pid) in out


def _game_running():
    out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq ' + GAME, '/NH'],
                         capture_output=True, text=True,
                         timeout=5, **NO_WIN).stdout
    return GAME.lower() in out.lower()


def _chat_mode():
    try:
        import json
        cfg = {}
        for fn in ('config.json', 'config.local.json'):
            p = os.path.join(BASE_DIR, fn)
            if os.path.exists(p):
                with open(p, encoding='utf-8') as f:
                    cfg.update(json.load(f))
        return cfg.get('chat_mode', 'suggest')
    except Exception:
        return 'suggest'


def _worker_alive():
    """Worker vivo = lockfile con PID activo (escrito por --worker)."""
    try:
        pid = int(open(WORKER_LOCK).read().strip())
        return pid != os.getpid() and _alive(pid)
    except Exception:
        return False


def _kill_tree(pid):
    """Mata el proceso y su arbol (worker incluido)."""
    try:
        subprocess.run(['taskkill', '/F', '/T', '/PID', str(pid)],
                       capture_output=True, timeout=10, **NO_WIN)
    except Exception:
        try:
            subprocess.run(['taskkill', '/F', '/PID', str(pid)],
                           capture_output=True, timeout=5, **NO_WIN)
        except Exception:
            pass


def _single_instance():
    """Una sola app: si hay otra viva se mata y esta toma el control
    (nunca conviven dos watchers peleando por el mismo archivo de
    comandos del juego)."""
    lock = os.path.join(os.environ['TEMP'], 'lastz_companion.lock')
    try:
        # worker primero: si muere la GUI queda huerfano pero con lock
        try:
            wpid = int(open(WORKER_LOCK).read().strip())
            if wpid != os.getpid() and _alive(wpid):
                _kill_tree(wpid)
        except Exception:
            pass
        if os.path.exists(lock):
            pid = int(open(lock).read().strip())
            if pid != os.getpid() and _alive(pid):
                # SIN /T: en "reiniciar app" esta instancia es hija de la
                # anterior y /T se suicidaria; el worker ya murio arriba.
                try:
                    subprocess.run(['taskkill', '/F', '/PID', str(pid)],
                                   capture_output=True, timeout=10,
                                   **NO_WIN)
                except Exception:
                    pass
                time.sleep(1)
        open(lock, 'w').write(str(os.getpid()))
    except Exception:
        pass
    return True


def _watchdog(state, stop):
    """Thread: vigilante del juego -> spawn/kill del worker (--worker)."""
    import auto_bot  # _log -> %TEMP%\\lastz_auto_bot.log
    proc = None
    state['proc'] = None
    misses = 0  # lecturas "juego cerrado" seguidas — debounce anti-parpadeo
    while not stop.is_set():
        try:
            if _game_running():
                misses = 0
                # no duplicar: lockfile del worker o proceso propio vivo
                if (proc is None or proc.poll() is not None) \
                        and not _worker_alive():
                    auto_bot._log('[app] %s detectado -> worker' % GAME)
                    flag = {'auto': '--auto', 'off': '--nochat'}.get(
                        _chat_mode(), '')
                    cmd = [sys.executable, '--worker', 'watch', '45']
                    if flag:
                        cmd.append(flag)
                    proc = subprocess.Popen(
                        cmd, cwd=BASE_DIR,
                        stdout=open(WATCH_LOG, 'a', encoding='utf-8'),
                        stderr=subprocess.STDOUT,
                        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
                        if hasattr(subprocess, 'CREATE_NEW_PROCESS_GROUP')
                        else 0)
                    state['proc'] = proc
            else:
                misses += 1
                # 3 fallos seguidos (~30s) antes de declarar cierre real —
                # un tasklist lento bajo carga no debe tumbar el worker
                if misses >= 3 \
                        and proc is not None and proc.poll() is None:
                    auto_bot._log('[app] %s cerrado -> worker off' % GAME)
                    proc.terminate()
                    try:
                        proc.wait(5)
                    except Exception:
                        proc.kill()
                    proc = None
                    state['proc'] = None
                    # huerfano de una GUI anterior: matarlo tambien
                    try:
                        wpid = int(open(WORKER_LOCK).read().strip())
                        if wpid != os.getpid() and _alive(wpid):
                            _kill_tree(wpid)
                    except Exception:
                        pass
        except Exception as e:
            auto_bot._log('[app] watchdog: %s' % e)
        stop.wait(10)
    p = state.get('proc')
    if p and p.poll() is None:
        p.terminate()


def _gui():
    if not _single_instance():
        return
    import dashboard
    state = {'proc': None}
    stop = threading.Event()
    threading.Thread(target=_watchdog, args=(state, stop),
                     daemon=True).start()

    dash = dashboard.App()

    def _restart_bot():
        """Mata el worker — el watchdog lo relanza fresco en ~10s."""
        p = state.get('proc')
        if p and p.poll() is None:
            p.terminate()

    def _restart_app():
        """Cierra todo y relanza el exe (watchdog mata al worker)."""
        p = state.get('proc')
        if p and p.poll() is None:
            try:
                p.terminate()
            except Exception:
                pass
        try:
            subprocess.Popen([sys.executable])
        except Exception:
            pass
        stop.set()
        dash.destroy()

    dash.restart_hook = _restart_bot
    dash.restart_app_hook = _restart_app
    try:
        dash.mainloop()
    finally:
        stop.set()


if __name__ == '__main__':
    if not _dispatch():
        _gui()
