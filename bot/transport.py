"""transport.py — Capa de transporte Frida <-> Lua IPC y notificaciones Windows.

Encapsula el attach/reattach a Survival.exe, envio de chunks Lua por archivo
(%TEMP%\\lastz_bot_cmd_v10.lua) con nonces anti-desfase, y alertas nativas
(toast de Windows + webhook opcional).
"""
import json
import subprocess
import threading
import time
import urllib.request

import frida

from config import AGENT_JS, CFG, CMD_FILE, GAME_PROC


class FridaTransport:
    def __init__(self):
        self.script = None
        self.session = None
        self.ready = threading.Event()
        self.reply = None
        self.reply_ev = threading.Event()
        self.installed = False
        self._nonce = 0
        self._pending = None
        self._last_reattach = 0.0
        self._suspect_cycles = 0
        self._srv_delta = 0.0        # segundos server-vs-epoch (de la sesion)
        self._srv_ts = 0.0           # ultima lectura del delta

    def attach(self):
        dev = frida.get_local_device()
        for p in dev.enumerate_processes():
            if p.name == GAME_PROC:
                self.session = dev.attach(p.pid)
                break
        if not self.session:
            raise SystemExit(f'No encuentro {GAME_PROC} — esta abierto el juego?')
        with open(AGENT_JS, encoding='utf-8') as f:
            src = f.read()
        self.script = self.session.create_script(src)
        self.script.on('message', self._on_msg)
        self.script.load()
        if not self.ready.wait(20):
            raise SystemExit('agent.js no respondio ready en 20s')
        print('[agente] conectado a', GAME_PROC, flush=True)

    def reattach(self):
        """El env de Lua se resetea en relogins y el listener muere. La unica
        via de reinstalar es un attach nuevo (1 entrega de schedule por attach)."""
        print('[agente] reattach — recuperando listener', flush=True)
        try:
            if self.script:
                self.script.unload()
        except Exception:
            pass
        try:
            if self.session:
                self.session.detach()
        except Exception:
            pass
        self.script = None
        self.session = None
        self.ready.clear()
        self.installed = False
        self.attach()
        self.ensure_installed()

    def _on_msg(self, msg, data):
        if msg.get('type') == 'send':
            p = msg.get('payload', {})
            if p.get('type') == 'ready':
                self.ready.set()
            elif p.get('type') == 'init_error':
                print('[agente] init_error:', p.get('error'), flush=True)
            elif p.get('type') == 'install':
                v = str(p.get('value', ''))
                self.installed = 'installed' in v or 'already' in v
                print('[agente] install:', v, flush=True)
            elif p.get('type') == 'result':
                v = p.get('value', '')
                # solo aceptar el resultado del comando pendiente (nonce);
                # resultados tardios de otros comandos se descartan
                if self._pending and (v.startswith('OK ' + self._pending + '|')
                                      or v.startswith('ERR ' + self._pending + '|')):
                    self.reply = v
                    self.reply_ev.set()
            elif p.get('type') == 'dbg':
                print('[dbg]', p.get('value'), flush=True)
        elif msg.get('type') == 'error':
            print('[agente] error JS:', msg.get('description'), flush=True)

    def ensure_installed(self, timeout=20):
        if self.installed:
            return True
        t0 = time.time()
        while time.time() - t0 < timeout:
            if self.installed:
                return True
            self.script.post({'type': 'cmd', 'code': '__install'})
            time.sleep(0.5)
        return False

    def exec(self, code, timeout=15, _retry=True):
        """Escribe el comando al archivo; el listener lo ejecuta en main thread
        y el resultado vuelve via Debug.Log -> hook -> send('result').
        Cada comando lleva nonce — resultados tardios de otros se ignoran."""
        self._nonce += 1
        nonce = 'N%d' % self._nonce
        wrapped = ('local function __c()\n%s\nend\n'
                   'local __ok,__r=pcall(__c)\n'
                   "return '%s|'..tostring(__ok)..'|'..tostring(__r)") % (code, nonce)
        self.reply = None
        self.reply_ev.clear()
        self._pending = nonce
        try:
            for _w in range(10):
                try:
                    with open(CMD_FILE, 'w', encoding='utf-8') as f:
                        f.write(wrapped)
                    break
                except PermissionError:
                    time.sleep(0.15)  # otro proceso (watch) escribiendo a la vez
            if not self.reply_ev.wait(timeout):
                if not _retry:
                    return 'ERR timeout'
                # 1er reintento SIN reattach: el timeout suele ser juego
                # ocupado (lag/carga), no listener muerto. Reescribir el cmd.
                self.reply = None
                self.reply_ev.clear()
                try:
                    with open(CMD_FILE, 'w', encoding='utf-8') as f:
                        f.write(wrapped)
                except PermissionError:
                    pass
                self._pending = nonce
                if self.reply_ev.wait(30):
                    return self._unwrap_reply()
                self._pending = None
                # sigue sin responder -> listener muerto de verdad.
                # Reattach con cooldown anti-tormenta (churn de Frida attach
                # desestabiliza el juego si se repite en rafaga).
                now = time.time()
                if now - self._last_reattach < 60:
                    return 'ERR timeout (reattach en cooldown)'
                self._last_reattach = now
                try:
                    self.reattach()
                except Exception as e:
                    return 'ERR reattach: %s' % e
                return self.exec(code, timeout=timeout, _retry=False)
        finally:
            self._pending = None
        return self._unwrap_reply()

    def _unwrap_reply(self):
        r = self.reply or ''
        if r.startswith('OK '):
            r = r[3:]
        elif r.startswith('ERR '):
            return r
        body = r.split('|', 2)
        if len(body) == 3:
            if body[1] == 'true':
                return body[2]
            return 'ERR ' + body[2]
        return r

    def _toast(self, title, text):
        """Toast nativo de Windows (ToastNotificationManager) + sonido."""
        safe = (text.replace('&', '&amp;').replace('<', '&lt;')
                .replace('>', '&gt;').replace('"', '&quot;')
                .replace("'", "''"))
        try:
            ps = (
                "[Windows.UI.Notifications.ToastNotificationManager,"
                "Windows.UI.Notifications,ContentType=WindowsRuntime]|Out-Null;"
                "[Windows.Data.Xml.Dom.XmlDocument,"
                "Windows.Data.Xml.Dom,ContentType=WindowsRuntime]|Out-Null;"
                "$x=New-Object Windows.Data.Xml.Dom.XmlDocument;"
                "$x.LoadXml('<toast><visual><binding template=\"ToastGeneric\">"
                "<text>%s</text><text>%s</text></binding></visual>"
                "<audio src=\"ms-winsoundevent:Notification.Looping.Alarm\"/>"
                "</toast>');"
                "$t=[Windows.UI.Notifications.ToastNotification]::new($x);"
                "[Windows.UI.Notifications.ToastNotificationManager]::"
                "CreateToastNotifier('{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}"
                "\\WindowsPowerShell\\v1.0\\powershell.exe').Show($t)"
                % (title.replace('&', '&amp;').replace('<', '&lt;')
                   .replace('>', '&gt;').replace('"', '&quot;')
                   .replace("'", "''"), safe))
            subprocess.Popen(
                ['powershell', '-NoProfile', '-WindowStyle', 'Hidden', '-c', ps],
                creationflags=subprocess.CREATE_NO_WINDOW
                if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0)
        except Exception as e:
            print('[watch] toast fallo: %s' % e, flush=True)

    def _alert_attack(self, inc):
        """Alerta visible de ataque entrante: toast NATIVO de Windows +
        alarma + webhook opcional (alert_webhook en config)."""
        detalles = '; '.join(inc.split(','))
        msg = 'ATAQUE ENTRANTE: %s' % detalles
        self._toast('LAST Z', msg)
        url = CFG.get('alert_webhook', '')
        if url:
            try:
                urllib.request.urlopen(urllib.request.Request(
                    url, data=json.dumps(
                        {'content': msg, 'text': msg}).encode(),
                    headers={'Content-Type': 'application/json'}),
                    timeout=8)
            except Exception as e:
                print('[watch] webhook fallo: %s' % e, flush=True)
