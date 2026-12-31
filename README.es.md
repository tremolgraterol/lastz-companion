<p align="center">
  <img src="img/banner.jpeg" width="900" alt="lastz-companion">
</p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <b>Español</b> · <a href="README.de.md">Deutsch</a> · <a href="README.fr.md">Français</a> · <a href="README.id.md">Indonesia</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

**Tu copiloto para Last Z: Survival Shooter** — bot de rutinas, gestión de
alianza y chatbot con LLM local. Todo por inyección Lua en vivo dentro del
proceso del juego: sin clics, sin macros, sin OCR.

<sub>Proyecto de fans, sin afiliación. *Last Z: Survival Shooter* es marca
de su publisher; aquí no se usa ningún asset del juego.</sub>

> Automatizar un juego online puede violar sus Términos de Servicio.
> Úsalo bajo tu responsabilidad — este proyecto busca **reducir los clics
> diarios repetitivos y ayudar a los oficiales a gestionar su alianza**.

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![Frida](https://img.shields.io/badge/Frida-instrumentaci%C3%B3n-E95420)
![LLM](https://img.shields.io/badge/LLM-local%20(LM%20Studio)-6B4FBB)
![Licencia](https://img.shields.io/badge/Licencia-MIT-green)
[![Release](https://img.shields.io/github/v/release/tremolgraterol/lastz-companion?color=blue)](https://github.com/tremolgraterol/lastz-companion/releases/latest)
[![Descargas](https://img.shields.io/github/downloads/tremolgraterol/lastz-companion/total?color=brightgreen&label=descargas)](https://github.com/tremolgraterol/lastz-companion/releases/latest)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)
[![PayPal](https://img.shields.io/badge/PayPal-Apoyar-00457C?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/jagmediaserv)
[![Binance Pay](https://img.shields.io/badge/Binance_Pay-ID%20229027053-F0B90B?style=for-the-badge&logo=binance&logoColor=black)](https://app.binance.com/uni-qr/FNRs2Xz9)




---

## Qué hace

| | |
|---|---|
| **`daily`** | Rutina diaria completa: donaciones tech, ayuda a aliados, correo (18 grupos), quests, actividad, regalos, VIP, pase, PVE, recolección de recursos, radares |
| **`watch`** | Daemon 24/7: cada 45s ayudas nuevas · radares terminados · correo · regalos · **cura heridos del hospital por lotes (~2h)** · **cierra modales de recompensa** (patrón genérico sobre ventanas abiertas — `UICommonRewardPopUp` & cía) · **noticias oficiales** (publica en el chat lo nuevo: gift codes incl.). Colas reaccionan **por eventos** (hooks en push handlers, <1s); barrido de respaldo a 60s |
| **`auto_bot`** | Detecta `Survival.exe` → arranca/para el daemon solo. Auto-arranque con Windows vía Run key + `.bat` en `shell:startup` (→ `wscript` + `auto_bot.vbs`) — persistencia en **sesión de usuario**, deliberadamente sin servicio ni tarea programada |
| **`chatbot`** | Lee chat de alianza + grupo de oficiales R4/R5; responde preguntas del juego con LLM local alimentado por una base de conocimiento destilada (`game_knowledge.md`). **Briefing diario del VS** publicado solo en el chat de alianza. Los oficiales (R4/R5) pueden pedir reportes en vivo desde el chat con `!reporte`, `!top`, `!vs`, `!sinaporte`, `!bajas`, `!inactivos`, `!jugador <nombre>` y `!comandos` |
| **`do`** | **Lenguaje natural → Lua en el juego.** El LLM lee la API interna documentada (`game_api.md`), genera el código y lo ejecuta |
| **`rank`** | Las 4 tablas del ranking de alianza (poder, matanzas, contrib. diaria/semanal) + roster — **datos exactos del servidor, sin capturas ni OCR**. También se capturan automáticamente cada ~30 min en SQLite (`lastz.db`) para la pestaña **Informes** |
| **`dashboard`** | Panel de escritorio (`lastz-companion.exe`, ventana normal con pin opcional `📌` y selector **`🎨` de tema de temporada**): **Estado** (franja de temporada, tarjetas KPI compactas con `#pos / N`, barra en vivo del **Duelo VS de hoy** + Top 5, mosaico clicable de **Salud de la alianza** + eventos recientes), **Actividad** (presencia en vivo con búsqueda, filtros, orden, horas Hoy/Semana/Total y Ficha de jugador), **Informes** (seguimiento general unificado con columna **`Alianza`** siempre visible, barra KPI clicable tematizada incl. **`Ex-miembros`**, `Score 0–100`, `Horas`, `Poder (+Δ)`, `Matanzas (+Δ)`, `Contrib.`, `VS sem`, `Off`, **Ficha detallada del jugador** al hacer doble clic/`Enter` con historial diario/VS y copia en 1 clic / clic derecho / `Ctrl+C`, búsqueda por nombre o tag de alianza, **selector de semana ISO** y **Exportar CSV**), **Tech** (asesor privado de tus 21 ramas con **5 tarjetas KPI clicables**, barra de progreso global, tarjeta de recomendación diaria y barras visuales de progreso — nunca al chat), **Intel** (scouting de servidores/alianzas con **Tiers S2 `S/A/B/C`** y **Pre-screening de Solicitudes** 100% aislado usando la API oficial de Last Z Radar v1), **Logs**, **Acerca de** y **Configuración** gráfica (idioma `auto / es / en`, temas de temporada, respaldos automáticos de SQLite y restauración) |
| **`presencia`** | Observador de conexiones: quién se conecta y cuándo → mapa de zonas horarias de tu alianza, solapamiento contigo, actividad por día |

<p align="center">
  <img src="img/info.jpeg" width="760" alt="Resumen visual de lastz-companion">
</p>

### Panel de Escritorio (temas `❄ S2 Everfrost` y `Clásico`)

<p align="center">
  <img src="img/dashboard-status.png" width="840" alt="Panel visual de lastz-companion — Estado">
</p>

| Informes (KPIs clicables · Score · Deltas · VS) | Asesor Tech (21 ramas · KPIs y barras) |
| :---: | :---: |
| ![Informes](img/dashboard-reports.png) | ![Tech](img/dashboard-tech.png) |
| **Intel (Tiers S2 · Servidores · Solicitudes)** | **Actividad (Presencia en vivo · Horas)** |
| ![Intel](img/dashboard-intel.png) | ![Actividad](img/dashboard-activity.png) |

<sub>Todas las capturas usan datos de demostración anonimizados. Cambia entre los temas <b>❄ S2 Everfrost</b> y <b>Clásico</b> desde la barra superior — agrega carpetas en <code>img/themes/</code> para futuras temporadas.</sub>

## Uso rápido

**Instalador Windows (recomendado — cero requisitos previos)**: descarga
[`lastz-companion-setup.exe`](https://github.com/tremolgraterol/lastz-companion/releases/latest)
(o el ZIP portable `lastz-companion.zip`) desde el último Release. Ya
empaqueta Python, Frida, SQLite y el agente del juego — **no necesitas
instalar Python, Node ni Git**. Instala por usuario (sin pedir
Administrador), incluye opción de **arranque con Windows**, cierra
instancias previas automáticamente al actualizar y conserva intactos tu
`config.json` y `ranking/lastz.db`. Usa **`🌐 EN / ES / Auto`** arriba o
**Configuración / Settings** abajo para ajustar idioma, chatbot y opciones.

> **Notas para un PC limpio / Sandbox**:
> - **LM Studio es opcional**: toda la automatización, alertas, informes y
>   respuestas rápidas del KB funcionan sin instalar nada extra; solo
>   necesitas LM Studio si quieres chat libre con IA local (`qwen/qwen3.5-9b`).
> - **Mismo nivel de permisos**: abre `Survival.exe` y `lastz-companion.exe`
>   con el mismo nivel de usuario (si el juego corre como Administrador,
>   Frida no podrá adjuntarse desde un proceso sin elevar).
> - **Antivirus / SmartScreen**: los binarios de los Releases oficiales
>   (`lastz-companion.exe` y `lastz-companion-setup.exe`) están **firmados
>   con Authenticode y escaneados contra malware vía SignPath**, aunque una
>   versión recién publicada o la heurística de Frida pueden mostrar un aviso
>   la primera vez. Haz clic en *Más información → Ejecutar de todas formas*
>   (y agrega la carpeta a exclusiones de Defender si lo bloquea). Todo el
>   código es abierto y auditable — detalles en el
>   [FAQ de la wiki](https://github.com/tremolgraterol/lastz-companion/wiki/FAQ).

**Desde código fuente (desarrolladores / un click)**: doble click en [`install.bat`](install.bat) — instala
Python automáticamente si no lo tienes (vía `winget`, sin tocar nada),
instala `frida`, ofrece auto-arranque con Windows y prueba la conexión
en vivo. No necesitas saber nada técnico: si algo falla, el instalador
te dice exactamente qué hacer.

```bash
# o manualmente:
pip install frida
# el juego debe estar ABIERTO

cd bot
python -u lastz_agent.py daily        # rutina completa (9 pasos)
python -u lastz_agent.py watch        # daemon autónomo
python -u auto_bot.py                 # o: arranca el watch al detectar el juego
```

## Puesta en marcha 24/7 (cómo funciona el sistema)

El sistema tiene **3 capas** — entiende qué hace cada una y no tendrás que
tocarlo nunca más:

```
┌─────────────────────────────────────────────────────────────┐
│ 1. ARRANQUE CON WINDOWS  (sesión de usuario, NO servicio)   │
│    Run key LastZAutoBot → pythonw -u bot\auto_bot.py        │
│    shell:startup\lastz_auto_bot.bat → wscript auto_bot.vbs  │
│    Ambas vías disparan en cada inicio de sesión; el         │
│    lockfile (%TEMP%\lastz_auto_bot.lock) deja solo una.     │
├─────────────────────────────────────────────────────────────┤
│ 2. VIGILANTE  (auto_bot.py — siempre corriendo)             │
│    cada 10s busca Survival.exe:                             │
│      juego abre  → lanza el watch con tu chat_mode          │
│      juego cierra → mata el watch, sigue vigilando          │
│    log: %TEMP%\lastz_auto_bot.log                           │
├─────────────────────────────────────────────────────────────┤
│ 3. WORKER  (lastz_agent.py watch 45 --auto)                 │
│    claims 45s · chats 15s · colas por eventos · hospital    │
│    · cierra popups · noticias oficiales ~8min               │
├─────────────────────────────────────────────────────────────┤
│ 4. PANEL VISUAL  (dashboard.py — doble click)                 │
│    pestañas: Estado · Actividad · Informes · Tech · Intel · │
│    Logs · Acerca de — temas S2 Everfrost/Clásico + KPIs     │
├─────────────────────────────────────────────────────────────┤
│ 5. AUTO-UPDATE  (auto_bot hace git pull --ff-only cada 5min) │
│    si el repo sube mejoras: reinicia watch y dashboard solo   │
└─────────────────────────────────────────────────────────────┘
```

**Instalar**: `install.bat` (doble click) — auto-instala Python si falta,
instala `frida`, y pregunta si quieres el auto-arranque (crea las dos vías).

**Configurar**: `bot\config_gui.bat` (doble click) — modo del chatbot
(`auto` responde solo / `suggest` te propone / `off` sin chats), LLM
on/off, briefing VS diario, cooldown. `auto_bot` relee `chat_mode`
cada vez que lanza el watch.

**Verificar que corre**: `python -u lastz_agent.py status` con el juego
abierto. O mira `%TEMP%\lastz_auto_bot.log` — debe decir
`Survival.exe detectado -> arrancando watch`.

**Verlo con tus ojos**: abre **lastz-companion** (o doble click en
`bot\dashboard.bat`) — ventana con pestañas **Estado** (salud del
juego/watch, alianza, jugador, online, VS del día), **Actividad**
(presencia en vivo + análisis semanal), **Informes** (Poder, Matanzas,
Contribución semanal/diaria, HQ, Rango y VS por jugador, con **selector
de semana ISO** y botón **Exportar CSV** desde `ranking/lastz.db`) y
**Logs** (feed en vivo: claims, chat, alertas de ataque).

**Si no arranca solo** (encendiste el PC y no hay bot): doble click en
`bot\auto_bot.bat` — corre bajo tu sesión y sobrevive a todo.

> ℹ️ **Por qué no un servicio ni tarea programada** (es deliberado): los
> servicios y `schtasks` corren en la *sesión 0* — sin escritorio, con un
> `%TEMP%` distinto y sin acceso a la ventana del juego, así que no podrían
> inyectarse a `Survival.exe`. Además `schtasks` pide admin. El Run key de
> HKCU + la carpeta Startup corren dentro de **tu** sesión, sin admin y sin
> ventana. La carpeta Startup usa `.bat → wscript auto_bot.vbs` porque ese
> destacamento es el único que sobrevive al cierre de la consola que lo lanzó.
> El arranque queda registrado en `%TEMP%\lastz_autostart.log`.
>
> ℹ️ Lo que persiste es solo el **proceso vigilante** (pythonw). El hook
> dentro del juego (el listener Lua + sniffers) **no persiste**: vive en
> memoria de `Survival.exe` y muere al cerrarlo — cada vez que el juego
> abre, el watch lo reinstala limpio en la sesión nueva.

**Actualizar el código**: solo reinicia el watch — mata su proceso y
`auto_bot` lo relanza solo con el código nuevo en ~10s
(`game_knowledge.md` ni eso: se recarga en cada consulta al LLM).

## Comandos

```bash
python -u lastz_agent.py daily             # rutina diaria completa
python -u lastz_agent.py watch [--auto|--nochat] [seg]
python -u lastz_agent.py status            # donaciones / correos / pendientes
python -u lastz_agent.py donate | helpall | mail | radar | gift | heal
python -u lastz_agent.py rank              # exporta las 4 tablas a ranking/historial/
python -u lastz_agent.py exloc [N]         # consulta alianza/ubicación actual de ex-miembros (por UID)
python -u lastz_agent.py tech              # asesor privado de tecnologia (lee tus 21 ramas)
python -u lastz_agent.py presencia         # informe del observador de conexiones
python -u lastz_agent.py chat [r4r5] [n]   # leer chat
python -u lastz_agent.py say [r4r5] <txt>  # escribir en chat
python -u lastz_agent.py news [--msg]      # feed oficial de noticias
python -u lastz_agent.py do "<tarea>"      # LLM genera + ejecuta Lua
python -u lastz_agent.py exec "<lua>"      # Lua arbitrario (power users)
python -u lastz_agent.py send <MsgDefines> # mensaje de red arbitrario
```

### `do` — ejemplos

```bash
do "lista los 5 miembros de mayor poder"
do "reclama todo lo que este pendiente del radar"
do "quienes de la alianza estan online"
do "cuanta ayuda queda por dar hoy"
```

El LLM conoce la superficie interna verificada del juego (`game_api.md`:
managers, `MsgDefines`, enums, patrones). Cada feature nueva que se documenta
ahí se vuelve alcanzable en lenguaje natural.

### `presencia` — observador de conectados

El `watch` registra cada conexión/desconexión en `ranking/presencia_log.csv`.
El informe muestra: histograma por hora, matriz día×franja, quién coincide
contigo online, y minutos/sesiones por miembro. Ideal para planificar rallies
y saber en qué zonas horarias vive tu alianza.

### `rank` — métricas sin OCR

```bash
python -u lastz_agent.py rank          # ~5s, juego en cualquier pantalla
python -u ../ranking/informe_domingo.py # baremo + correo.txt + informe.png
```

Genera `poder/matanzas/diario/semanal.csv` + `miembros_todos.csv` con valores
exactos (los nombres CJK que el OCR fallaba salen perfectos).

### `heal` — curación automática del hospital

Mantiene el hospital trabajando 24/7 por lotes, sin tocar la UI. El ciclo
lo disparan **hooks de eventos** en los handlers de push del juego
(reacción <1s cuando la cola termina o aparece una nueva), con un barrido
de respaldo cada 60s:

```
cola termina? → queue.finish        (cobra las tropas curadas)
heal == 0?    → hospital.cure {arr} (siguiente lote: 100/32/42 ≈ cola de 2h)
cola nueva    → SendCallHelp        (pide ayuda de alianza para acelerarla)
```

El schema real de `hospital.cure` se capturó con un sniffer de
`SFSNetwork.SendMessage` durante un click manual en la UI — `arr` es un
**mapa armyId → cantidad**, no un array de objetos (la trampa que bloqueó
~15 intentos a ciegas). Los lotes corren con ayuda de alianza; tanto los
aceleradores de curación opcionales (`heal_speedup`), como los de días VS
(`vs_day_speedups`: mié ciencia / vie crecimiento) y el tope de donación
con diamantes (`donate_gold_cap`, **`0` por defecto** para cuentas F2P) se
ajustan en **Configuración / Settings**. Detalle y trampas en
[`bot/game_api.md`](bot/game_api.md) §6.

## Cómo funciona por dentro

```
Python (bot/transport.py + lastz_agent.py)
   │  escribe %TEMP%\lastz_bot_cmd_v10.lua  (comando + nonce)
   ▼
Listener Lua en UpdateBeat  (main thread, cada ~0.5s)
   │  File.Exists/ReadAllText/Delete → load() → ejecuta
   ▼
print('LZB|'..nonce..'|'..result) → Debug.Log → hook Frida → Python
```

- **Frida + frida-il2cpp-bridge** se usa solo para instalar el listener
  (`Lua.Env.DoString`) y capturar la salida (`UnityEngine.Debug.Log`).
- El juego resetea su env de Lua en relogins → reattach + reinstall automático.
- Cada comando lleva un **nonce**: resultados tardíos de otros procesos se descartan.
- La salida por `Debug.Log` tiene un tope de **8192 bytes** en `agent/index.ts`
  (para mantener el hook nativo rápido y seguro) — lecturas grandes como
  `chat_new()` limitan el lote (25 mensajes / 5500 chars) por debajo de ese tope.
- `mainThread.schedule` entrega un solo callback por attach; `File.WriteAllText`
  está stripped; `loadstring` no existe (usar `load`).

**Documentación de la API interna**: [`bot/game_api.md`](bot/game_api.md) —
managers de `DataCenter`, mensajes `SFSNetwork`/`MsgDefines` verificados,
enums (estados de radar, grupos de correo V4), flujos reales de los botones
de la UI y trampas conocidas. Es el mismo documento que el LLM carga para
`do`, y la referencia para contribuir.

## Estructura

Arquitectura modular en Python con grafo de dependencias acíclico (los módulos
de dominio se pueden probar y reutilizar offline sin `frida`, y el módulo
**`🛰 Intel`** está 100% aislado del proceso del juego):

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

```
bot/
  app.py            lanzador single-EXE (dashboard + vigilante + --watch/--config)
  lastz_agent.py    entrypoint CLI + orquestador del watch 24/7
  config.py         rutas, carga de config.json + config.local.json, safe_print
  lua_scripts.py    scripts Lua in-game (hooks, claims, hospital, radar, chat, rank)
  transport.py      Frida attach/reattach, listener UpdateBeat y transporte exec()
  chatbot.py        RAG por secciones, gate de dominio, LLM multilingüe y filtros
  alliance_data.py  VS_TIPS, análisis de presencia y exportación de rank/VS/actividad
  reports.py        seguimiento general, baremo y disparadores de reportes R4/R5
  db.py             almacenamiento SQLite (ranking/lastz.db): presencia, VS, rankings, Ko-fi
  dashboard.py      panel visual Tkinter (Estado · Actividad · Informes · Tech · Intel · Logs · Acerca de)
  themes.py         cargador modular de temas de temporada (img/themes/<temporada>/theme.json + banner/hero)
  intel_radar.py    cliente aislado de Last Z Radar API v1, caché SQLite y pre-screening de solicitudes
  intel_tab.py      pestaña aislada Intel (Tiers S2, dossiers de servidores/alianzas, tropas, Hive/mapa, solicitudes)
  config_gui.py     interfaz gráfica de configuración (chatbot, LLM, Intel key, temas, respaldo y restauración SQLite)
  i18n.py           traducciones de la interfaz (auto / en / es)
  kofi.py           webhook Ko-fi y avisos de apoyo
  auto_bot.*        vigilante de proceso / auto-arranque con Windows
  agent/            agente Frida (index.ts + agent.js compilado)
  game_api.md       API interna verificada (skill del LLM + docs)
  game_knowledge.md conocimiento del juego para el chatbot (editable)
  config.json       config: LLM, modelo, modo de chat, briefing VS, cooldown
img/themes/         paquetes modulares de temas visuales (s2_everfrost, classic, futuras S3/S4)
ranking/            baremo semanal de cargos, informes, BD SQLite, backups/ e historial CSV
tests/              pruebas unitarias automatizadas (corren sin frida)
tools/              utilidades sueltas
```

## Temas de Temporada y Respaldos Automáticos

- **Temas modulares por temporada (`bot/themes.py`, `img/themes/`):**
  - Cambia en 1 clic entre **`❄ S2 Everfrost`** (azul polar nocturno, acentos cian, cabecera aurora 1920px, franja de fortaleza helada y botones azul ártico) y **`Clásico`** (One Dark) desde el selector **`🎨`** en la barra superior o en **Configuración**.
  - Para futuras temporadas (S3, S4 o eventos) basta con añadir una carpeta en `img/themes/<temporada>/` con `theme.json` y opcionalmente `banner.png` / `hero.png`, sin recompilar.
- **Respaldo automático semanal y restauración (`ranking/backups/`):**
  - Al iniciar cada nueva semana ISO (o cada 7 días), el `watch` crea automáticamente una copia de seguridad de `ranking/lastz.db` en `ranking/backups/` con rotación segura.
  - Los botones manuales **Respaldar ahora** y **Restaurar respaldo** viven protegidos dentro de **Configuración** (nunca expuestos en la pantalla principal para evitar restauraciones accidentales).

## Intel y Pre-screening de Solicitudes (Last Z Radar API)

La pestaña **`🛰 Intel`** es un **módulo 100% aislado** (`bot/intel_radar.py` +
`bot/intel_tab.py`) conectado únicamente a la API oficial pública de
[Last Z Radar (`api.lastzradar.com/v1`)](https://api.lastzradar.com/) —
**cero inyección Frida, cero vínculo con el chatbot/chat, funciona incluso con
el juego cerrado** y guarda su propia caché SQLite (`ranking/intel_cache.db`,
separada de `lastz.db`).

- **Configuración (gratis):** inicia sesión con una cuenta gratuita de Patreon en
  `https://api.lastzradar.com/` para generar tu API key (`1,000 req/día` gratis;
  `2,000 req/día` + mapas completos de estado/temporada en PRO) y pégala en
  **🛰 Intel → 🔑 Key** (o en **Configuración → Intel**). Se guarda **solo en
  `config.local.json` privado** (nunca en `config.json` ni en Git).
- **Uso eficiente de cuota (~82% de ahorro):**
  - **Caché fría de 30 días:** las alianzas pequeñas/muertas (`<500M` y `<15`
    miembros) se congelan 30 días tras el primer barrido para no gastar cuota
    en alianzas inactivas.
  - **Botón `⚡ Competitivas`:** refresca únicamente las alianzas competitivas
    (`≥1B` o `≥25` miembros) de los servidores ya conocidos (~15–25 req/servidor
    en vez de ~130).
  - **Búsqueda por lote de tags:** escribe varios tags separados por coma en el
    campo Alianza (`TAG1, TAG2, TAG3`) para consultar solo a los rivales clave
    (**1 req por alianza**).
- **Dossier de Alianza y Ficha de Comandante:**
  - Distribución completa de HQ en 4 bandas (`30+ · 27-29 · 24-26 · ≤23`),
    ranking oficial del servidor (`Rk`), antigüedad real en Radar, orden por
    cualquier columna (`▲/▼`), filtros en vivo (jugador, rango, HQ), tipo/tier de
    tropas y facción de héroes (hasta 4 escuadrones), **coordenadas del Hive (`X:Y`)**,
    copia de coordenadas para el juego y accesos directos a Mapa en vivo / SvS /
    Estados / Comparar, además de exportación **HTML y CSV**.
- **Pre-screening de Solicitudes en 3 fuentes (`🧾 Solicitudes`):**
  - Captura pasiva en **modo 100% solo-lectura** de las solicitudes pendientes
    (`al.applylist` → `ranking/pending_applies.json`; **nunca acepta ni rechaza**).
  - Cruza cada solicitante (pendiente o ingresado manualmente) contra **Juego +
    Last Z Radar API + historial local `lastz.db`** (por UID, nombre actual y
    todos sus `previous_names` para detectar ex-miembros, renames recientes,
    caídas de poder, ratio combate vs. granja y tropas del Escuadrón #1).
  - Incluye modo **`⚡ Solo caché (0 req)`** que busca en todos los rosters de
    alianzas cacheadas + `lastz.db` incluso con cuota `0`, semáforo orientativo
    (`🟢 Sólido / 🟡 Revisar / 🔴 Alerta`) y **`📋 Copiar informe R4/R5`**.

## Chatbot

- **Conocimiento**: [`bot/game_knowledge.md`](bot/game_knowledge.md) — todo lo
  que el bot sabe del juego (HQ, investigación, héroes, Alliance Duel día a
  día, arena, Furylord, SVS, radar, bounty, F2P, más enlaces de **StressWar
  Planner** y duraciones base de *Alliance Recognition*), destilado de guías
  de la comunidad. **Editas el archivo, no el código** — lo recarga en cada
  consulta al LLM, sin reiniciar nada.
- **RAG por secciones y gate de dominio**: `_kb_select()` envía al modelo local
  solo las secciones relevantes de `game_knowledge.md`, y `_kb_has_topic()`
  filtra charla social o fuera de tema antes de consultar el LLM.
- **Multilingüe sin `?`**: detecta preguntas en español, inglés, francés,
  portugués, alemán y más — incluso cuando los jugadores omiten el signo de
  interrogación (ej. *"quelqu'un sait..."*, *"anyone know..."*, *"alguien sabe..."*).
- **Neutral por diseño**: el LLM solo puede responder con ese documento.
  Temas fuera del juego, política, lo que no esté cubierto → silencio
  (`NO_RESPONDER`).
- **Consciente del contexto**: los últimos 12 mensajes por sala alimentan al
  modelo — responde coherente con la conversación y no repite lo que otro
  aliado ya contestó.
- **Recordatorios diarios del VS**: en modo `--auto`, publica hasta **3
  recordatorios al día** (`00:00`, `08:00`, `16:00` hora del juego, sin
  duplicados) en el Tablón de Anuncios y el chat de alianza indicando qué
  puntúa hoy el Duel — texto fijo (`VS_TIPS` en `bot/alliance_data.py`), sin LLM.
- **Reportes bajo demanda por chat (`!` explícitos + preguntas naturales)**:
  pide reportes compactos directo en el chat de alianza o R4/R5 — sin subir
  imágenes y sin LLM. Tu propia cuenta puede invocarlos con `!` sin riesgo de
  bucle, y otros miembros también pueden preguntar en lenguaje natural (ej.
  *"So, if I want today's duel rankings?"*, *"¿cómo va el duelo hoy?"*):
  - `!duelo [N]` / `!duel [N]` / `!vs hoy [N]` / `!vs today [N]` — **ranking del
    duelo de hoy** (marcador equipo vs rival + top del día; público en modo auto)
  - `!vs [N]` — ranking semanal de VS
  - `!reporte` / `!report` — resumen ejecutivo (solo R4/R5)
  - `!top [N]` — top de jugadores por Score ponderado (solo R4/R5)
  - `!sinaporte` / `!nooutput` — conectados con aporte mínimo o nulo (solo R4/R5)
  - `!bajas` / `!loss` — pérdidas de poder, guerra/kills vs abandono (solo R4/R5)
  - `!inactivos` / `!inactive` — ≥3 días sin conectar (o ≥2d con 0h y <10% prod; solo R4/R5)
  - `!jugador <nombre>` / `!player <nombre>` — ficha individual con métricas (si salió de la alianza, muestra su último snapshot + destino actual `→ [TAG]`; solo R4/R5)
  - `!metodo` / `!formula` / `!method` — fórmula exacta del Score 0–100 (solo R4/R5)
  - `!comandos` / `!cmds` — lista rápida de comandos (solo R4/R5)
- Solo responde **preguntas** (o comandos `!` de oficiales), cooldown de 120s
  por sala en auto, respuestas ≤350 chars, tono de jugador, nunca se delata.
- Modos: `suggest` (te propone la respuesta), `--auto` (responde solo),
  `--nochat` (daemon sin chats). `auto_bot` lee `chat_mode` de `config.json` /
  `config.local.json` en cada arranque.
- LLM local vía `lms chat` (LM Studio, `qwen/qwen3.5-9b`) — **sin tokens, sin
  API keys, sin costo**; una base de reglas (KB) cubre los patrones comunes
  sin usar el modelo.
- **Interfaz de configuración**: `bot/config_gui.bat` (o **Configuración** en
  el panel) edita `config.json` — activar/desactivar el LLM, modelo, ruta de
  lms.exe, modo de chat, briefing VS, cooldown, salas — con botón para descargar
  el modelo y probar el LLM.

## Metodología del Score (0–100)

> Especificación completa con justificación variable por variable: **[Wiki — Ranking y baremo](https://github.com/tremolgraterol/lastz-companion/wiki/Ranking-y-baremo)** ([English](https://github.com/tremolgraterol/lastz-companion/wiki/Scoring-and-Reports))

- **Preámbulo:** Evaluar una alianza solo por Poder bruto (CP) o por horas conectado (*AFK*) produce decisiones injustas. Este modelo responde con datos objetivos a: *«te conectas, ¿pero qué hiciste?»*.
- **Objetivos:** Equidad entre cuentas F2P/medianas y ballenas mediante percentiles (excluyendo granjas de la curva), transparencia total para R4/R5 y miembros, premiar el aporte real sobre la presencia vacía y proteger a combatientes y recién llegados.
- **Alcances y límites:** Opera sobre datos reales en vivo por `uid` (VS, contribución, `ΔPoder`/`ΔKills` del periodo y presencia) en SQLite (`ranking/lastz.db`). Es estrictamente una **herramienta de diagnóstico y apoyo para R4/R5** — nunca expulsa automáticamente, porque liderazgo, diplomacia y avisos de ausencia requieren criterio humano.
- **Fórmula (`bot/reports.py`):**
  ```text
  Score (0–100) = (Producción × 0.85) + (Actividad efectiva × 0.15)
  ```
  - **Producción (85%):** Percentiles entre cuentas principales — VS semanal (**25**), Contribución semanal (**22**), Combate `ΔKills` (**15**), Progreso `ΔPoder` (**10**), Contribución diaria (**8**), VS 4 semanas (**5**). Valores `≤ 0` reciben `0`. **Protección de guerra:** bajar poder combatiendo o con aporte activo cuenta como neutral (`50%`), nunca penaliza; en días pacíficos sin kills, ese peso se redistribuye automáticamente.
  - **Actividad efectiva (15%):** `Presencia base × (Producción / 100)` — conectarse con 0 producción suma **0 pts**.
  - **Estados automáticos (orden de prioridad):** `Granja` → `Nuevo` (sin corte base aún) → `Inactivo` (`≥3d` off, o `≥2d` con 0h y `<10%` prod) → `Sin aporte` (conectado, `<25%` prod y bajo VS/contrib) → `Élite` (`≥75`) → `Eficiente` (`≥55` y `≤3h`) → `Activo` (`≥50`) → `Medio` (`<50`).
- **Rastreo de ex-miembros y Ficha del jugador (`v1.0.25–v1.0.28`):**
  - Quienes salen o se transfieren de la alianza se preservan en SQLite (`db.former_members`) sin contaminar las curvas activas; son consultables desde la píldora clickable **`Ex-miembros`**, el cuadro **`Buscar`** o `!jugador <nombre>`.
  - **Ubicación actual en vivo:** para ex-miembros con `uid` numérico real, el `watch` consulta suavemente `get.new.user.info` (máximo **1** UID desactualizado por ciclo ~45 s, caché de 12 h en `former_locations`, o bajo demanda con `exloc [N]`) para mostrar su alianza actual `[TAG]`, servidor, HQ, poder, cambios de nombre (*rename*) o estado `Sin alianza` / `Baneado`.
  - **Columna `Alianza` siempre visible y Ficha interactiva:** ordena o busca directamente por tag/nombre de alianza en **Informes**; haz doble clic o pulsa `Enter` sobre cualquier jugador activo o ex-miembro (en **Informes** o **Actividad**) para abrir la **Ficha del jugador** (6 KPIs, banner de destino actual, historial diario y de Duelo VS) con botones de **Copiar nombre / ficha / historial**, menú clic derecho y `Ctrl+C` (ideal para nombres Unicode/CJK).

## Contribuir

1. Explora el juego con `exec` (sondea managers, lee `luac` extraídos).
2. Verifica el flujo en vivo y documéntalo en `bot/game_api.md`.
3. Si es estable, expónlo como comando `LUA_*` + entrada al `daily`/`watch`.

Pendiente conocido: arena (5 victorias), bounty, idle rewards.

## Apoya el proyecto y Temas personalizados

**lastz-companion** es y seguirá siendo **100% gratis y de código abierto (MIT)**.
Si a ti y a tu equipo R4/R5 les ahorra horas cada semana, puedes apoyar el
desarrollo continuo por **[Ko-fi](https://ko-fi.com/tr3w0l)**, **[PayPal](https://paypal.me/jagmediaserv)**
o **Binance Pay** (ID: `229027053`, 0% comisión):

- **Metas:** mantenimiento de CI e instaladores firmados para Windows, nuevos
  packs visuales de temporada (Temporada 3 / Temporada 4), más idiomas en la UI
  y mejoras de analítica para R4/R5.
- **Extras para Supporters (opcionales, sin paywalls):** prioridad en peticiones
  de funciones y versiones beta anticipadas, **temas personalizados para tu
  alianza** (`img/themes/` con los colores y banner de tu alianza) y soporte
  1-a-1 de configuración para oficiales R4/R5 (LLM local, reportes semanales o
  scouting S2 en Intel).

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)
[![PayPal](https://img.shields.io/badge/PayPal-Apoyar-00457C?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/jagmediaserv)
[![Binance Pay](https://img.shields.io/badge/Binance_Pay-ID%20229027053-F0B90B?style=for-the-badge&logo=binance&logoColor=black)](https://app.binance.com/uni-qr/FNRs2Xz9)

<details>
<summary>📱 Escanear QR de Binance Pay (ID: <code>229027053</code>)</summary>
<p align="center">
  <a href="https://app.binance.com/uni-qr/FNRs2Xz9"><img src="img/binance-pay-qr.jpeg" width="240" alt="QR Binance Pay — ID 229027053"></a>
</p>
</details>

## Enlaces del juego

- **Sitio oficial**: https://last-z.com/#/es/home
- **Descarga del instalador (PC)**: https://bucket.last-z.com/LastZ_Setup_70.exe
- **Guías de referencia**: https://lastzguides.com
- **StressWar Planner (investigación, edificios, tanque y simulador)**: https://lastz.stresswar.com

## Autor

Proyecto comunitario de código abierto (**MIT**).
El bot nació para mantener la alianza activa y conectada.

## Licencia

MIT — úsalo, adáptalo, compártelo.
