<p align="right"><a href="../README.es.md">← Volver al README</a> · <a href="ARCHITECTURE.md">English</a> · <b>Español</b></p>

# Arquitectura de Software — lastz-companion

`lastz-companion` usa una **arquitectura modular en Python con grafo de dependencias acíclico** — los módulos de dominio (`reports.py`, `alliance_data.py`, `chatbot.py`, `db.py`, `intel_radar.py`, `themes.py`) se prueban y reutilizan offline sin `frida`, y el módulo **`🛰 Intel`** está **100% aislado** del proceso del juego.

---

## Diagrama de Arquitectura del Sistema

```mermaid
flowchart TD

subgraph group_ui["Interfaz Desktop y Configuración"]
  node_app["Lanzador Single-EXE<br/>bot/app.py"]
  node_dashboard["Panel Desktop<br/>bot/dashboard.py"]
  node_themes["Temas de Temporada<br/>bot/themes.py"]
  node_config_gui["Configuración UI<br/>bot/config_gui.py"]
  node_config["Config y Secretos Locales<br/>bot/config.py"]
end

subgraph group_automation["Núcleo de Automatización (Frida / Lua)"]
  node_autobot["Vigilante de Proceso<br/>bot/auto_bot.py"]
  node_agent_py["CLI y Watch 24/7<br/>bot/lastz_agent.py"]
  node_lua["Scripts Lua In-Game<br/>bot/lua_scripts.py"]
  node_transport["Transporte Frida<br/>bot/transport.py"]
  node_frida_js["Agente Frida IL2CPP<br/>bot/agent/agent.js"]
end

subgraph group_analytics["Analítica, SQLite e IA Local"]
  node_reports["Score 0-100 y Asesor Tech<br/>bot/reports.py"]
  node_ally_data["VS Tips y Presencia<br/>bot/alliance_data.py"]
  node_db["SQLite Local + Backups<br/>bot/db.py (lastz.db)"]
  node_chatbot["Chatbot RAG y KB<br/>bot/chatbot.py"]
end

subgraph group_intel["Módulo Intel Aislado (Cero Frida)"]
  node_intel_tab["Pestaña Intel y Solicitudes<br/>bot/intel_tab.py"]
  node_intel_api["Cliente Last Z Radar y Caché<br/>bot/intel_radar.py (intel_cache.db)"]
end

node_player(("Jugador / R4-R5"))
node_game{{"Last Z (Survival.exe)"}}
node_llm{{"LLM Local (LM Studio)"}}
node_radar_api{{"Last Z Radar API v1"}}

node_player -->|"inicia"| node_app
node_app -->|"abre GUI"| node_dashboard
node_app -->|"lanza vigilante"| node_autobot
node_autobot -->|"vigila juego"| node_agent_py
node_dashboard -->|"aplica paleta"| node_themes
node_dashboard -->|"abre"| node_config_gui
node_dashboard -->|"lee datos vivos"| node_reports
node_dashboard -->|"aloja pestaña aislada"| node_intel_tab

node_agent_py -->|"ejecuta rutinas"| node_lua
node_agent_py -->|"inyecta vía"| node_transport
node_transport -->|"hook Lua y Debug.Log"| node_frida_js
node_frida_js <-->|"estado del juego"| node_game
node_agent_py -->|"guarda snapshots"| node_db
node_agent_py -->|"atiende chats"| node_chatbot

node_reports -->|"consulta"| node_db
node_reports -->|"usa"| node_ally_data
node_chatbot -->|"lee KB y config"| node_config
node_chatbot -->|"inferencia local"| node_llm

node_intel_tab -->|"consulta / exporta"| node_intel_api
node_intel_api <-->|"HTTPS BYOK"| node_radar_api
node_intel_api -.->|"cruce ex-miembros (solo lectura)"| node_db

click node_app "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/app.py"
click node_dashboard "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/dashboard.py"
click node_themes "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/themes.py"
click node_config_gui "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/config_gui.py"
click node_config "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/config.py"
click node_autobot "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/auto_bot.py"
click node_agent_py "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/lastz_agent.py"
click node_lua "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/lua_scripts.py"
click node_transport "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/transport.py"
click node_frida_js "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/agent/agent.js"
click node_reports "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/reports.py"
click node_ally_data "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/alliance_data.py"
click node_db "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/db.py"
click node_chatbot "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/chatbot.py"
click node_intel_tab "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/intel_tab.py"
click node_intel_api "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/intel_radar.py"

classDef toneBlue fill:#dbeafe,stroke:#2563eb,stroke-width:1.5px,color:#172554
classDef toneMint fill:#dcfce7,stroke:#16a34a,stroke-width:1.5px,color:#14532d
classDef toneAmber fill:#fef3c7,stroke:#d97706,stroke-width:1.5px,color:#78350f
classDef toneTeal fill:#ccfbf1,stroke:#0f766e,stroke-width:1.5px,color:#134e4a
classDef toneIndigo fill:#e0e7ff,stroke:#4f46e5,stroke-width:1.5px,color:#312e81
class node_app,node_dashboard,node_themes,node_config_gui,node_config toneMint
class node_autobot,node_agent_py,node_lua,node_transport,node_frida_js toneBlue
class node_reports,node_ally_data,node_db,node_chatbot toneAmber
class node_intel_tab,node_intel_api toneTeal
class node_player,node_game,node_llm,node_radar_api toneIndigo
```

---

## Modelo de Ejecución en 5 Capas (24/7)

```text
┌─────────────────────────────────────────────────────────────┐
│ 1. ARRANQUE CON WINDOWS  (sesión de usuario, NO servicio)   │
│    Run key LastZAutoBot → pythonw -u bot\auto_bot.py        │
│    shell:startup\lastz_auto_bot.bat → wscript auto_bot.vbs  │
│    Ambas vías disparan al iniciar sesión; el lockfile       │
│    (%TEMP%\lastz_auto_bot.lock) garantiza instancia única.  │
├─────────────────────────────────────────────────────────────┤
│ 2. VIGILANTE  (auto_bot.py — siempre corriendo)             │
│    Cada 10s busca Survival.exe:                             │
│      juego abre  → lanza el watch con tu chat_mode          │
│      juego cierra → mata el watch, sigue vigilando          │
│    log: %TEMP%\lastz_auto_bot.log                           │
├─────────────────────────────────────────────────────────────┤
│ 3. WORKER  (lastz_agent.py watch 45 --auto)                 │
│    claims 45s · chats 15s · colas por eventos · hospital    │
│    · cierra popups · noticias ~8min · snapshots SQLite      │
├─────────────────────────────────────────────────────────────┤
│ 4. PANEL VISUAL  (dashboard.py — single-EXE o python)       │
│    Estado · Actividad · Informes · Tech · Intel · Logs      │
│    temas S2 Everfrost/Clásico + KPIs en vivo                │
├─────────────────────────────────────────────────────────────┤
│ 5. ACTUALIZACIÓN (git pull --ff-only / instalador firmado)  │
│    conserva config.json, config.local.json y lastz.db       │
└─────────────────────────────────────────────────────────────┘
```

> **¿Por qué arranque en sesión de usuario y no un servicio ni tarea programada?**
> Los servicios y `schtasks` corren en *sesión 0* — sin escritorio, con otro `%TEMP%` y sin acceso a `Survival.exe` sin permisos de administrador. El Run key de `HKCU` + `shell:startup` (desacoplado vía `wscript auto_bot.vbs`) corren dentro de **tu sesión** sin pedir Admin.
>
> **Qué persiste:** únicamente el proceso vigilante (`pythonw` / `lastz-companion.exe`). Los hooks Lua viven solo en memoria de `Survival.exe` y desaparecen al cerrar el juego — cada vez que abres el juego se reinstalan limpios.

---

## Transporte Interno Frida / Lua

```text
Python (bot/transport.py + lastz_agent.py)
   │  escribe %TEMP%\lastz_bot_cmd_v10.lua  (comando + nonce)
   ▼
Listener Lua en UpdateBeat  (hilo principal Unity, cada ~0.5s)
   │  File.Exists / ReadAllText / Delete → load() → ejecuta
   ▼
print('LZB|' .. nonce .. '|' .. result) → Debug.Log → hook Frida → Python
```

- **Frida + `frida-il2cpp-bridge`** (`bot/agent/index.ts` → `agent.js`) se usa solo para instalar el listener en `UpdateBeat` (`GameEntry.Lua.Env.DoString`) y capturar la salida de `UnityEngine.Debug.Log`.
- **Resiliencia a relogins:** cuando el juego reinicia su máquina virtual Lua, `transport.py` detecta el timeout y hace reattach + reinstalación automática.
- **Aislamiento por nonce:** cada comando lleva un nonce único; respuestas tardías de otros procesos se descartan.
- **Tope seguro de 8192 bytes:** `agent/index.ts` descarta payloads `> 8192` bytes en `Debug.Log` para mantener el hook rápido y estable — lectores grandes como `chat_new()` limitan el lote (25 mensajes / 5500 chars) bajo ese techo.
- **Restricciones Unity AOT:** `Il2Cpp.mainThread.schedule` entrega solo el primer callback por attach; `File.WriteAllText` está stripped (no usarlo); `loadstring` no existe (usar `load`).

Referencia completa de la API interna verificada (`DataCenter`, `SFSNetwork`/`MsgDefines`, enums, flujos reales de UI y trampas conocidas): **[`bot/game_api.md`](../bot/game_api.md)**.

---

## Estructura del Repositorio

```text
bot/
  app.py            lanzador single-EXE (dashboard + vigilante + --watch/--config)
  lastz_agent.py    entrypoint CLI + orquestador del watch 24/7
  config.py         rutas, carga de config.json + config.local.json, safe_print
  lua_scripts.py    scripts Lua in-game (hooks, claims, hospital, radar, chat, rank)
  transport.py      Frida attach/reattach, listener UpdateBeat y transporte exec()
  chatbot.py        RAG por secciones, gate de dominio, LLM multilingüe y filtros
  alliance_data.py  VS_TIPS, análisis de presencia y exportación de rank/VS/actividad
  reports.py        seguimiento general, Score 0–100, asesor Tech y disparadores R4/R5
  db.py             SQLite local (ranking/lastz.db, modo WAL solo lectura y backups)
  dashboard.py      panel visual Tkinter (7 pestañas + Ficha interactiva de jugador)
  themes.py         cargador modular de temas de temporada (img/themes/<temporada>/)
  intel_radar.py    cliente aislado Last Z Radar API v1, caché SQLite y pre-screening
  intel_tab.py      pestaña aislada Intel (Tiers S2, dossiers, escuadrones, Hive, solicitudes)
  config_gui.py     ventana gráfica de Configuración (LLM, chatbot, Intel key, temas, backups)
  i18n.py           traducciones de la interfaz (auto / en / es)
  kofi.py           webhook Ko-fi y avisos de apoyo
  auto_bot.*        vigilante de proceso y auto-arranque en sesión de usuario
  agent/            código fuente del agente Frida (index.ts) + bundle compilado (agent.js)
  game_api.md       API interna verificada (referencia para contribuidores y comando `do`)
  game_knowledge.md base de conocimiento del juego para el chatbot (editable en caliente)
  config.json       configuración base (secretos privados van en config.local.json)
docs/               documentación modular (arquitectura, Intel, chatbot/score y CLI)
img/themes/         paquetes modulares de temas (s2_everfrost, classic, futuras S3/S4)
ranking/            bases SQLite locales (lastz.db, intel_cache.db), backups/ y exportes
tests/              pruebas unitarias y smoke tests Tk (corren offline sin frida)
```

---

## Temas de Temporada y Respaldos Automáticos

- **Temas modulares (`bot/themes.py`, `img/themes/`):**
  - Cambia en 1 clic entre **`❄ S2 Everfrost`** (azul polar nocturno, acentos cian, cabecera aurora 1920px, franja de fortaleza helada y botones azul ártico) y **`Clásico`** (One Dark) desde **`🎨`** arriba o en **Configuración**.
  - Añadir Temporada 3, Temporada 4 o un tema personalizado de alianza solo requiere colocar una carpeta en `img/themes/<id>/` con `theme.json` y opcionalmente `banner.png` / `hero.png`, sin recompilar.
- **Respaldo automático semanal y restauración (`ranking/backups/`):**
  - Al iniciar cada nueva semana ISO (o cada 7 días), el `watch` guarda una copia automática de `ranking/lastz.db` en `ranking/backups/` con rotación segura.
  - Los botones manuales **Respaldar ahora** y **Restaurar respaldo** viven protegidos dentro de **Configuración** (nunca en la barra principal) para evitar restauraciones accidentales.
  - El panel lee SQLite mediante `db.connect_ro()` (`WAL` + `query_only=ON`) para evitar bloqueos mientras el `watch` escribe cortes.

---

## Contribuir y Pruebas

```bash
python -u -m unittest tests/test_core.py -v   # corre offline sin frida
```

1. Explora managers verificados con `exec` y documenta los flujos nuevos en [`bot/game_api.md`](../bot/game_api.md).
2. Expón rutinas estables en `bot/lua_scripts.py` + `lastz_agent.py`.
3. Mantén `bot/intel_radar.py` y `bot/intel_tab.py` 100% desacoplados de Frida y del chat.

Pendientes conocidos: arena (5 victorias), bounty, idle rewards.
