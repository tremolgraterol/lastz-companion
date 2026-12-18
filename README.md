# lastz-companion

Herramientas de compañero para **Last Z: Survival Shooter** (Survival.exe):
bot de rutinas, gestión de alianza y chatbot con LLM local — todo por inyección
Lua en vivo. Sin clics, sin OCR para las acciones: llama a las funciones internas
del juego (`SFSNetwork.SendMessage`, managers de `DataCenter`, `UIManager`)
con la sesión real del jugador.

Pensado para jugadores de alianza: mantiene la rutina diaria al día, ayuda a todos los
aliados al instante y responde preguntas frecuentes en el chat con un LLM local.

> Aviso: automatizar un juego online puede violar sus Términos de Servicio.
> Úsalo bajo tu responsabilidad; el objetivo de este proyecto es mantener a la
> comunidad activa, no obtener ventaja competitiva.

## Qué hace

| Función | Detalle |
|---------|---------|
| Rutina diaria (`daily`) | donaciones tech, ayuda a aliados, correo, quests, actividad, regalos, VIP, pase, PVE, recolección de recursos, radares |
| Daemon (`watch`) | cada 45s: ayudas nuevas, radares terminados, correo, regalos — solo actúa si hay trabajo |
| Chatbot | lee chat de alianza + grupo R4/R5 cada 15s; responde preguntas (base de reglas + LLM local vía LM Studio) |
| Auto-arranque (`auto_bot`) | detecta el proceso del juego → arranca/para el daemon solo |
| Ranking semanal (`ranking/`) | pipeline OCR: captura pestañas, calcula baremo de cargos R3/R4, genera informe |

## Arquitectura

```
Python (lastz_agent.py)
   │  escribe %TEMP%\lastz_bot_cmd_v9.lua
   ▼
Listener Lua en UpdateBeat (main thread, cada 30 frames)
   │  File.Exists/ReadAllText/Delete → load() → ejecuta
   ▼
print('LZB|'..result) → Debug.Log → hook Frida → send('result') → Python
```

- **Frida + frida-il2cpp-bridge** se usa solo para: (1) llamar `Lua.Env.DoString`
  una vez e instalar el listener, (2) interceptar `UnityEngine.Debug.Log` para la salida.
- `mainThread.schedule` solo entrega **un** callback por attach — se usa para el install;
  si el env de Lua se resetea (relogin), el agente hace reattach+reinstall automático.
- `File.WriteAllText` está stripped (crash); `loadstring` no existe (usar `load`).

## Instalación

```bash
pip install frida frida-il2cpp-bridge-tools   # o el requirements de tu setup
# compilar el agente (una vez):
cd bot && npx frida-compile agent/index.ts -o agent/agent.js
```

El juego debe estar **abierto** (Survival.exe).

## Uso

```bash
cd bot

python -u lastz_agent.py daily       # rutina completa diaria
python -u lastz_agent.py watch       # daemon: claims cada 45s + chats cada 15s
python -u lastz_agent.py watch --auto    # idem pero responde sola en los chats
python -u lastz_agent.py status      # donaciones / correos / recommend
python -u lastz_agent.py donate      # donar tech de alianza
python -u lastz_agent.py helpall     # ayudar a todos
python -u lastz_agent.py mail        # reclamar todo el correo (18 grupos)
python -u lastz_agent.py radar       # reclamar radares terminados
python -u lastz_agent.py gift        # regalos de alianza
python -u lastz_agent.py chat [r4r5] [n]   # leer chat
python -u lastz_agent.py say [r4r5] <txt>  # escribir en chat
python -u lastz_agent.py send <Msg>        # enviar MsgDefines.* arbitrario
python -u lastz_agent.py exec "<lua>"      # Lua arbitrario en el juego
python -u auto_bot.py                # vigila el proceso y arranca el watch solo
```

Auto-arranque con Windows: crea un **acceso directo** a `bot/auto_bot.vbs` en
`shell:startup` (no copies el archivo — se auto-localiza por su propia ruta).

## Estructura

```
bot/          el bot (agente Python + agente Frida vendored en agent/)
ranking/      pipeline OCR semanal (jueves.py, baremo de cargos, informes)
tools/        utilidades sueltas
captures/     snapshots de debug (ignorado en git)
```

## Chatbot (LLM)

- Responde solo a **preguntas** (`?`, "cómo/qué/how..."), no a conversación.
- Primero la base de reglas (`KB` en `lastz_agent.py`), si no → LLM local
  (`lms chat`, modelo `qwen/qwen3.5-9b`, sin reasoning). Silencio si inseguro.
- Respuestas ≤220 chars, tono de jugador, nunca se delata.

## Detalles internos (para contribuir)

Ver `AGENTS.md` — estados de radar, grupos de correo V4, flujo de ayuda real
(`AllianceRenderHelp` por helpId, no `AlHelpAll`), envío de chat por
`ChatManager2.Instance.Ctrl:OnChatSendMsg`, etc.

## Licencia

MIT — úsalo, adáptalo, compártelo.
