import "frida-il2cpp-bridge";

// Arquitectura final:
//   IN : el listener UpdateBeat (main thread) lee %TEMP%\lastz_bot_cmd_v8.lua
//        via File.Exists/ReadAllText/Delete (metodos compilados — WriteAllText no).
//   OUT: el codigo ejecutado llama CS.UnityEngine.Debug.Log('LZB|' .. ret)
//        -> Interceptor en Debug.Log -> send() a python.
// Frida solo se usa para el attach inicial y el hook de salida.

let luaEnv: Il2Cpp.Object | null = null;

const INSTALL_LUA = `
if _G.__botInstalled_v10 then return 'already' end
_G.__botInstalled_v10 = true
local TMP = CS.System.Environment.GetEnvironmentVariable('TEMP')
if not TMP or TMP == '' then TMP = os.getenv('TEMP') end
local CMD = TMP .. '\\\\lastz_bot_cmd_v10.lua'
local ok, err = pcall(function()
  local File = CS.System.IO.File
  local tick = 0
  local fn = function()
    tick = tick + 1
    if tick % 30 ~= 0 then return end  -- chequea cada ~0.5s, no por frame
    local ok2, e2 = pcall(function()
      if not File.Exists(CMD) then return end
      local code = File.ReadAllText(CMD)
      pcall(function() File.Delete(CMD) end)
      local f = (loadstring or load)(code)
      local ok3, ret
      if f == nil then ok3, ret = false, 'load' else ok3, ret = pcall(f) end
      print('LZB|' .. (ok3 and 'OK ' or 'ERR ') .. tostring(ret))
    end)
    if not ok2 then _G.__botErr = tostring(e2) end
  end
  UpdateBeat:AddListener(UpdateBeat:CreateListener(fn))
end)
return ok and 'installed' or ('ERR ' .. tostring(err))
`;

function initEnv() {
    const ge = Il2Cpp.domain.assembly("Assembly-CSharp").image.class("GameEntry");
    const lua = ge.method<Il2Cpp.Object>("get_Lua").invoke();
    if (lua.isNull()) throw new Error("GameEntry.Lua es null");
    luaEnv = lua.method<Il2Cpp.Object>("get_Env").invoke();
    if (luaEnv.isNull()) throw new Error("Lua.Env es null");
}

function execLua(code: string): string {
    if (!luaEnv) throw new Error("LuaEnv no inicializado");
    const res = luaEnv.method<Il2Cpp.Array<Il2Cpp.Object>>("DoString")
        .overload("System.String", "System.String", "XLua.LuaTable")
        .invoke(Il2Cpp.string(code), Il2Cpp.string("lastz"), NULL);
    if (!res || res.length < 1) return "null";
    return res.get(0).toString();
}

function hookLogOutput() {
    const cls = Il2Cpp.domain.assembly("UnityEngine.CoreModule").image.class("UnityEngine.Debug");
    // Leer Il2CppString en memoria nativa — SIN llamada managed ToString():
    // llamar managed code dentro del interceptor en cada log del juego
    // crasheaba UnityPlayer.dll (0xc0000005) bajo carga/GC.
    const strKlass = Il2Cpp.string("x").handle.readPointer();
    let n = 0;
    for (const m of cls.methods) {
        if (m.name === "Log" || m.name === "LogFormat") {
            Interceptor.attach(m.virtualAddress, {
                onEnter(args) {
                    try {
                        const p = args[0];
                        if (p.isNull()) return;
                        // klass check: args[0] puede ser UnityEngine.Object, no string
                        if (!p.readPointer().equals(strKlass)) return;
                        // Il2CppString = header(klass+monitor=16B) + length(4B) + utf16 chars
                        const len = p.add(16).readS32();
                        if (len <= 0 || len > 8192) return;
                        const s = p.add(20).readUtf16String(len);
                        if (!s) return;
                        if (s.indexOf("LZB|") >= 0) {
                            send({ type: "result", value: s.slice(s.indexOf("LZB|") + 4) });
                        } else {
                            n++;
                            if (n <= 5) send({ type: "dbg", value: `Log#${n}: ${s.slice(0, 80)}` });
                        }
                    } catch (e) {
                        // silencio total: nada puede lanzar dentro del hook
                    }
                }
            });
        }
    }
}

Il2Cpp.perform(() => {
    try {
        initEnv();
        hookLogOutput();
        send({ type: "ready" });
        // Una sola entrega garantizada por attach: instalar el listener.
        Il2Cpp.mainThread.schedule(() => {
            try {
                send({ type: "install", value: execLua(INSTALL_LUA) });
            } catch (e) {
                send({ type: "install", value: `ERR ${e}` });
            }
        });
    } catch (e) {
        send({ type: "init_error", error: `${e}` });
    }
});

recv("cmd", (msg: { code: string }) => {
    const code = msg.code === "__install" ? INSTALL_LUA : msg.code;
    Il2Cpp.perform(() => {
        Il2Cpp.mainThread.schedule(() => {
            try {
                send({ type: "result", value: execLua(code) });
            } catch (e) {
                send({ type: "result", value: `ERR ${e}` });
            }
        });
    });
});
