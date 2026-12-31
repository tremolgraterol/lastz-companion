<p align="right"><a href="../README.es.md">← Volver al README</a> · <a href="INTEL.md">English</a> · <b>Español</b></p>

# Intel y Pre-screening de Solicitudes (`🛰 Intel`)

La pestaña **`🛰 Intel`** (`bot/intel_radar.py` + `bot/intel_tab.py`) es un **módulo de inteligencia 100% aislado** conectado exclusivamente a la API oficial pública de [Last Z Radar (`api.lastzradar.com/v1`)](https://api.lastzradar.com/).

- **Cero inyección Frida y cero vínculo con el chat/chatbot** — funciona incluso con el juego cerrado.
- **Caché SQLite separada** (`ranking/intel_cache.db`), completamente independiente de `ranking/lastz.db`.
- **Modelo BYOK (*Bring Your Own Key*):** cada usuario usa su propia API key guardada exclusivamente en `config.local.json` (ignorado por Git).

<p align="center">
  <img src="../img/dashboard-intel.png" width="840" alt="Pestaña Intel — Tiers S2, Alianzas y Solicitudes">
</p>

---

## 1. Configuración (Gratis)

1. Inicia sesión con una cuenta gratuita de Patreon en **[api.lastzradar.com](https://api.lastzradar.com/)** y genera tu API key:
   - **Plan Gratis:** `1,000 req/día` (reinicio `00:00 UTC`).
   - **Plan PRO:** `2,000 req/día` + actualización más rápida y mapas completos de estado/temporada.
2. Abre **lastz-companion → `🛰 Intel` → `🔑 Key`** (o **Configuración → Intel**) y pega tu clave (`lz_...`).
3. Pulsa **Probar cuota** → **Guardar**. Se almacena **únicamente** en `config.local.json` local (nunca en `config.json` ni en Git).

---

## 2. Indicadores de Amenaza S2 (`S / A / B / C` + `★ Tu Srv`)

- **Franja de servidores:** cada servidor escaneado muestra barra superior de color, badge **`[S / A / B / C]`** (ponderado por poder Top 5, `HQ30+`, `HQ27–29` y matanzas PvP), poder Top 5, conteo de `HQ30+` y **borde morado con `★`** para tu propio servidor.
  - Clic derecho en cualquier tarjeta de servidor para escanear solo ese servidor o abrir su Estado / SvS / Mapa en vivo.
- **Tabla principal de alianzas:** filas codificadas por color con leyenda integrada:
  - 🔴 **S:** `≥ 13B` de poder o `≥ 15` HQ30
  - 🟡 **A:** `≥ 10B` de poder o `≥ 5` HQ30
  - 🔵 **B:** `≥ 5B` de poder
  - 🟢 **C:** `≥ 1B` de poder
  - 🟣 **`★ Tu Srv`:** resalta alianzas de tu propio servidor
- **Dossier de Alianza (miembros):** filas codificadas por nivel de combate (🔴 Ballena `HQ30+/200M+`, 🟡 Fuerte `HQ27–29/120M+`, 🔵 Medio `HQ24–26`, ⚪ Bajo `≤HQ23`).

---

## 3. Ahorro de Cuota (~82% Menos Peticiones)

| Función | Cómo ahorra cuota |
|---|---|
| **Caché fría de 30 días** | Alianzas pequeñas/muertas (`< 500M` y `< 15` miembros) se congelan 30 días en `intel_cache.db` tras el primer barrido para no gastar cuota en cascarones inactivos. |
| **Botón `⚡ Competitivas`** | Refresca **solo** las alianzas competitivas (`≥ 1B` o `≥ 25` miembros) en tus servidores cacheados (~15–25 req/servidor en lugar de ~130). |
| **Búsqueda por lote de tags** | Escribe varios tags separados por coma en el campo Alianza (`TAG1, TAG2, TAG3`) para consultar solo rivales puntuales (**1 req por alianza**). |
| **Filtro `Solo competitivas (≥1B / ≥25m)`** | Oculta alianzas pequeñas localmente en la tabla sin gastar ninguna petición. |
| **Pre-screening `⚡ Solo caché (0 req)`** | Busca en todos los rosters de alianzas ya cacheadas + `lastz.db` con **0 peticiones API** (también se activa automáticamente si la cuota llega a `0`). |

---

## 4. Dossier de Alianza, Ficha de Comandante y Exportación

Haz doble clic en cualquier alianza para abrir su **Dossier completo**:
- **Distribución HQ en 4 bandas** (`30+ · 27-29 · 24-26 · ≤23`), `HQ Prom / Máx`, ranking oficial del servidor (`Rk`) y antigüedad real en Radar.
- **Ordenamiento por cualquier columna (`▲ / ▼`)** y filtros en vivo por jugador, rango (`R5–R1`) y HQ mínimo.
- **Escuadrones y tropas:** enriquece el Top 5 / Top 10 (o doble clic en cualquier miembro) para ver desglose de poder (`Ejército / Héroes / Vehículo / Tech / Edificios`), **Tipo y Tier de tropas**, **Facciones de héroes** (hasta 4 escuadrones), estado de escudo, si está de visita en otro servidor y `previous_names`.
- **Hive y coordenadas:** calcula la posición mediana del Hive (`X:Y`), clic derecho para copiar coordenadas listas para el juego (`S:104 X:320 Y:410`) o abrir enlaces directos a **Mapa en vivo / SvS / Estados / Comparar**.
- **Exportación HTML y CSV:** informes ejecutivos en 1 clic directo desde la caché local (`0` peticiones extra).

---

## 5. Pre-screening de Solicitudes en 3 Fuentes (`🧾 Solicitudes`)

- **100% Solo Lectura:** el `watch` guarda pasivamente las solicitudes pendientes (`al.applylist` → `ranking/pending_applies.json`). **Nunca acepta ni rechaza solicitudes automáticamente.**
- **Cruce de 3 fuentes:** al abrir **`🧾 Solicitudes`** (o ingresar manualmente cualquier nombre/UID) cruza:
  1. **Solicitud del juego** (HQ actual, poder, UID),
  2. **API Last Z Radar** (o caché local en modo `0 req`: alianza previa, `previous_names`, pico vs. poder actual, kills/bajas, tropas y facción del Escuadrón #1),
  3. **Historial local `ranking/lastz.db`** (busca por UID, nombre actual y todos sus `previous_names` para detectar ex-miembros que regresan, promedio VS previo y contribución máxima).
- **Semáforo automático (`🟢 Sólido / 🟡 Revisar / 🔴 Alerta`)** + botón **`📋 Copiar informe R4/R5`** listo para pegar en sala de oficiales.
