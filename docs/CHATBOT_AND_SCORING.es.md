<p align="right"><a href="../README.es.md">← Volver al README</a> · <a href="CHATBOT_AND_SCORING.md">English</a> · <b>Español</b></p>

# Chatbot con IA Local y Metodología de Score (0–100)

---

## 1. Chatbot con IA Local (`bot/chatbot.py`)

- **Base de conocimiento editable:** [`bot/game_knowledge.md`](../bot/game_knowledge.md) concentra todo lo que el bot sabe del juego (HQ, investigación, héroes, Alliance Duel día a día, arena, Furylord, SvS, radar, bounty, F2P, Temporada 2 Everfrost y enlaces de StressWar Planner). **Editas el archivo sin tocar código** — se recarga en cada consulta al LLM.
- **RAG por secciones y gate de dominio:** `_kb_select()` extrae solo las secciones más relevantes dentro del presupuesto de prompt, y `_kb_has_topic()` filtra charla social o temas fuera del juego antes de invocar al modelo.
- **Multilingüe sin `?`:** detecta preguntas en español, inglés, francés, portugués, alemán, holandés, chino, serbio, húngaro y más — incluso sin signo de interrogación (ej. *"alguien sabe..."*, *"anyone know..."*, *"quelqu'un sait..."*).
- **Anclaje estricto y contexto:** solo responde con base en `game_knowledge.md` + los últimos 12 mensajes de la sala. Temas ajenos al juego, política u horarios sin evidencia → silencio (`NO_RESPONDER`). Respuestas `≤ 350` chars, tono de jugador, cooldown de 120s por sala en `--auto`.
- **LLM local gratis (sin API keys):** usa `lms chat` vía **LM Studio** (`qwen/qwen3.5-9b`, opcional — las respuestas rápidas de KB y los comandos `!` funcionan incluso sin LM Studio instalado).
- **Recordatorios diarios del VS:** en `--auto`, publica hasta **3 recordatorios sin duplicados al día** (`00:00`, `08:00`, `16:00` hora del juego) en el Tablón de Anuncios y el chat de alianza usando texto fijo verificado (`VS_TIPS` en `bot/alliance_data.py`, sin LLM).
- **Modos:** `suggest` (propone respuestas en logs/panel), `--auto` (responde solo), `--nochat` (daemon sin chats).

### Reportes Bajo Demanda por Chat (`!` + Preguntas Naturales)

Pide reportes compactos en vivo directo en el chat de alianza o R4/R5 — sin capturas ni LLM. Los comandos explícitos con `!` funcionan incluso desde tu propia cuenta (sin bucles), y otros miembros también pueden preguntar en lenguaje natural (ej. *"¿cómo va el duelo hoy?"*):

| Comando (ES / EN) | Alcance | Qué devuelve |
|---|---|---|
| `!duelo [N]` / `!duel [N]` / `!vs hoy [N]` / `!vs today [N]` | Alianza / R4-R5 | Marcador del Duelo VS de hoy (equipo vs. rival) + Top del día |
| `!vs [N]` | Alianza / R4-R5 | Ranking semanal de VS |
| `!reporte` / `!report` | Solo R4/R5 | Resumen ejecutivo de salud de la alianza |
| `!top [N]` | Solo R4/R5 | Top jugadores por Score ponderado 0–100 |
| `!sinaporte` / `!nooutput` | Solo R4/R5 | Conectados con aporte mínimo o nulo |
| `!bajas` / `!loss` | Solo R4/R5 | Pérdidas de poder (guerra/kills vs. caída sin combate) |
| `!inactivos` / `!inactive` | Solo R4/R5 | `≥ 3d` sin conectar (o `≥ 2d` con `0h` y `< 10%` prod) |
| `!jugador <nombre>` / `!player <nombre>` | Solo R4/R5 | Ficha individual con métricas (si salió, muestra destino en vivo `→ [TAG]`) |
| `!metodo` / `!formula` / `!method` | Solo R4/R5 | Fórmula exacta del Score 0–100 |
| `!comandos` / `!cmds` | Solo R4/R5 | Lista rápida de comandos |

---

## 2. Metodología del Score (`0–100`, `bot/reports.py`)

> Especificación completa variable por variable: **[Wiki — Ranking y baremo](https://github.com/tremolgraterol/lastz-companion/wiki/Ranking-y-baremo)** ([English](https://github.com/tremolgraterol/lastz-companion/wiki/Scoring-and-Reports))

- **Principio base:** evaluar solo por Poder bruto (CP) o por horas conectado (*AFK*) genera injusticias. El modelo responde con datos objetivos: *«te conectas, ¿pero qué produjiste?»*.
- **Objetivos:** equidad entre F2P y ballenas mediante percentiles (excluyendo granjas de la curva), transparencia total para R4/R5 y miembros, premiar la producción real sobre el tiempo ocioso y proteger a combatientes y recién llegados.
- **Herramienta de apoyo:** opera sobre datos vivos por `uid` en `ranking/lastz.db`. Es estrictamente un **diagnóstico de apoyo para oficiales R4/R5** — nunca expulsa automáticamente.

### Fórmula

```text
Score (0–100) = (Producción × 0.85) + (Actividad efectiva × 0.15)
```

- **Producción (`85%`):** Percentiles entre cuentas principales (valores `≤ 0` reciben `0`):
  - VS semanal: **`25`**
  - Contribución semanal: **`22`**
  - Combate `ΔKills`: **`15`**
  - Progreso `ΔPoder`: **`10`**
  - Contribución diaria: **`8`**
  - VS 4 semanas: **`5`**
  - **Protección de guerra:** bajar poder combatiendo (`ΔKills`), haciendo VS o contribuyendo cuenta como neutral (`50%`) — nunca penaliza. En días pacíficos sin kills, ese peso se redistribuye automáticamente.
- **Actividad efectiva (`15%`):** `Presencia base × (Producción / 100)` — conectarse AFK con `0` producción suma **`0` pts**.

### Prioridad de Estados Automáticos

`Granja` → `Nuevo` (sin corte base aún) → `Inactivo` (`≥3d` off, o `≥2d` con `0h` y `<10%` prod) → `Sin aporte` (conectado, `<25%` prod y bajo VS/contrib) → `Élite` (`≥75`) → `Eficiente` (`≥55` y `≤3h`) → `Activo` (`≥50`) → `Medio` (`<50`).

---

## 3. Rastreo de Ex-miembros y Ficha del Jugador

- **Historial preservado:** quienes salen o se transfieren siguen en SQLite (`db.former_members`) sin contaminar las curvas activas. Se consultan desde la tarjeta KPI **`Ex-miembros`**, el buscador o `!jugador <nombre>`.
- **Ubicación actual en vivo:** para ex-miembros con `uid` numérico real, el `watch` consulta suavemente `get.new.user.info` (máximo **1** UID por ciclo ~45s, caché de 12h en `former_locations`, o bajo demanda con `exloc [N]`) para mostrar su alianza actual `[TAG]`, servidor, HQ, poder, *renames* o estado `Sin alianza` / `Baneado`.
- **Ficha interactiva:** haz doble clic o pulsa `Enter` sobre cualquier jugador activo o ex-miembro en **Informes** o **Actividad** para abrir 6 tarjetas KPI, banner de destino actual, historial diario y de Duelo VS, y botones de **Copiar nombre / ficha / historial** (más menú clic derecho y `Ctrl+C` ideal para nombres CJK/Unicode).
