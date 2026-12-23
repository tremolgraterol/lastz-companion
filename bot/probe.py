"""Diagnostico: prueba cada paso del bridge por separado."""
import sys, frida

JS = r"""
Il2Cpp.perform(function() {
    try {
        send('il2cpp ok, assemblies: ' + Il2Cpp.domain.assemblies.length);
    } catch(e) { send('domain err: ' + e); }
    try {
        var asm = Il2Cpp.domain.assembly('Assembly-CSharp');
        send('assembly Assembly-CSharp ok');
    } catch(e) { send('assembly err: ' + e); }
    try {
        var ge = Il2Cpp.domain.assembly('Assembly-CSharp').image.class('GameEntry');
        send('class GameEntry ok, methods=' + ge.methods.length);
        send('get_Lua exists: ' + !!ge.tryMethod('get_Lua'));
    } catch(e) { send('class err: ' + e); }
    try {
        var ge = Il2Cpp.domain.assembly('Assembly-CSharp').image.class('GameEntry');
        var lua = ge.tryMethod('get_Lua').invoke();
        send('get_Lua -> ' + lua + ' null=' + lua.isNull());
        var env = lua.method('get_Env').invoke();
        send('get_Env -> ' + env + ' null=' + env.isNull());
        send('Env class=' + env.class.name);
        var m = env.tryMethod('DoString');
        send('DoString: ' + m);
    } catch(e) { send('call err: ' + e + ' stack=' + e.stack); }
    try {
        var ge = Il2Cpp.domain.assembly('Assembly-CSharp').image.class('GameEntry');
        var env = ge.tryMethod('get_Lua').invoke().method('get_Env').invoke();
        var m = env.method('DoString');
        var r = m.invoke(Il2Cpp.string('return 1'), Il2Cpp.string('t'), NULL);
        send('DoString -> ' + r);
    } catch(e) { send('dostring err: ' + e + ' stack=' + (e.stack||'')); }
});
"""

import os
_AGENT_JS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'agent', 'agent.js')
src = open(_AGENT_JS, encoding='utf-8').read()
# usar solo la infraestructura del bundle — reemplazar el main perform? No: compilar probe aparte
dev = frida.get_local_device()
sess = None
for p in dev.enumerate_processes():
    if p.name == 'Survival.exe':
        sess = dev.attach(p.pid); break
if not sess:
    sys.exit('juego no abierto')
s = sess.create_script(open(_AGENT_JS, encoding='utf-8').read())
s.on('message', lambda m, d: print(m))
s.load()
import time; time.sleep(3)
