<p align="right"><a href="../README.es.md">← Volver al README</a> · <a href="CLI_AND_AUTOMATION.md">English</a> · <b>Español</b></p>

# Comandos CLI y Rutinas de Automatización

Todos los comandos CLI se ejecutan desde `bot/` con `Survival.exe` abierto:

```bash
python -u lastz_agent.py daily             # rutina diaria completa (9 pasos)
python -u lastz_agent.py watch [--auto|--nochat] [seg]
python -u lastz_agent.py status            # donaciones / correos / pendientes
python -u lastz_agent.py donate | helpall | mail | radar | gift | heal
python -u lastz_agent.py rank              # exporta las 4 pestañas de ranking
python -u lastz_agent.py exloc [N]         # consulta alianza/ubicación actual de ex-miembros
python -u lastz_agent.py tech              # asesor privado de tecnología (lee tus 21 ramas)
python -u lastz_agent.py presencia         # informe del observador de conexiones
python -u lastz_agent.py chat [r4r5] [n]   # leer chat de alianza o R4/R5
python -u lastz_agent.py say [r4r5] <txt>  # escribir en el chat
python -u lastz_agent.py news [--msg]      # feed oficial de noticias y gift codes
python -u lastz_agent.py do "<tarea>"      # el LLM genera + ejecuta Lua
python -u lastz_agent.py exec "<lua>"      # Lua arbitrario (usuarios avanzados)
python -u lastz_agent.py send <MsgDefines> # mensaje de red arbitrario
```

---

## `do` — Lenguaje Natural a Lua

```bash
python -u lastz_agent.py do "lista los 5 miembros de mayor poder"
python -u lastz_agent.py do "reclama todo lo que este pendiente del radar"
python -u lastz_agent.py do "quienes de la alianza estan online"
python -u lastz_agent.py do "cuanta ayuda queda por dar hoy"
```

El LLM local carga la superficie interna verificada ([`bot/game_api.md`](../bot/game_api.md): managers `DataCenter`, `MsgDefines`, enums, patrones), genera código Lua y lo ejecuta dentro del juego.

---

## `heal` — Curación Automática del Hospital por Eventos

Mantiene el hospital trabajando 24/7 por lotes naturales (~2h por cola) sin abrir la UI. Lo disparan **hooks de eventos** sobre los push handlers de colas (reacción `< 1s`) con barrido de respaldo cada 60s:

```text
cola termina? → queue.finish        (cobra las tropas curadas)
heal == 0?    → hospital.cure {arr} (siguiente lote: 100/32/42 ≈ cola de 2h)
cola nueva    → SendCallHelp        (pide ayuda de alianza para acelerarla)
```

- `arr` es un **mapa `armyId → cantidad`**, no un array (capturado en vivo desde `SFSNetwork.SendMessage`).
- Los aceleradores de curación (`heal_speedup`), aceleradores en días VS (`vs_day_speedups`: mié ciencia / vie crecimiento) y tope de donación con diamantes (`donate_gold_cap`, **`0` por defecto** para cuentas F2P) se configuran en **Configuración**.
- Detalle completo del protocolo en [`bot/game_api.md`](../bot/game_api.md) §6.

---

## `rank` — Métricas Exactas del Servidor sin OCR

```bash
python -u lastz_agent.py rank           # ~5s, juego en cualquier pantalla
python -u ../ranking/informe_domingo.py # baremo + correo.txt + informe.png
```

Exporta `poder`, `matanzas`, `diario`, `semanal` y `miembros_todos` directo desde el estado del servidor (los nombres CJK y con símbolos salen exactos). Durante el `watch` 24/7, los rankings se guardan automáticamente cada ~30 min en `ranking/lastz.db`.

---

## `presencia` — Observador de Conexiones

El `watch` registra eventos de conexión/desconexión en `ranking/lastz.db` (y CSV). El informe genera histogramas por hora, matrices día×franja, solapamiento contigo online y minutos/sesiones por miembro — ideal para coordinar rallies entre zonas horarias.

---

## `tech` — Asesor Privado de Tecnología (21 Ramas)

Lee tus 21 ramas reales de investigación (`LUA_SCIENCE_DUMP`) en privado — **nunca se envía al chat**. Muestra una franja clicable de 5 KPIs (`Progreso global`, `Completadas`, `Prioridad`, `En curso / Espera`, `Bloqueadas`), recomendación diaria de medallas VS, barras de progreso inline y acceso a StressWar Planner en la pestaña **`🔬 Tech`**.
