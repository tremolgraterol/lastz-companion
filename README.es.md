<p align="center">
  <img src="img/banner.jpeg" width="900" alt="lastz-companion">
</p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <b>Español</b> · <a href="README.de.md">Deutsch</a> · <a href="README.fr.md">Français</a> · <a href="README.id.md">Indonesia</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

**Tu copiloto para Last Z: Survival Shooter** — bot de rutinas, suite de
gestión de alianza, asesor privado de tecnología, módulo aislado de Intel de
servidores y chatbot con LLM local. Todo mediante instrumentación Lua en vivo
dentro del proceso del juego: sin clics, sin macros, sin OCR.

<sub>Proyecto de fans, sin afiliación. *Last Z: Survival Shooter* es marca
de su publisher; aquí no se usa ningún asset del juego.</sub>

🌐 **Sitio de documentación con selector de idioma**:
[tremolgraterol.github.io/lastz-companion](https://tremolgraterol.github.io/lastz-companion/) ·
💬 **[Comunidad y Soporte (Discussions)](https://github.com/tremolgraterol/lastz-companion/discussions)**

> Automatizar un juego online puede violar sus Términos de Servicio.
> Úsalo bajo tu responsabilidad — este proyecto busca **reducir los clics
> diarios repetitivos y ayudar a los oficiales (R4/R5) a gestionar su alianza**.

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![Frida](https://img.shields.io/badge/Frida-instrumentaci%C3%B3n-E95420)
![LLM](https://img.shields.io/badge/LLM-local%20(LM%20Studio)-6B4FBB)
![Licencia](https://img.shields.io/badge/Licencia-GPLv3-blue)
[![Release](https://img.shields.io/github/v/release/tremolgraterol/lastz-companion?color=blue)](https://github.com/tremolgraterol/lastz-companion/releases/latest)
[![Descargas](https://img.shields.io/github/downloads/tremolgraterol/lastz-companion/total?color=brightgreen&label=descargas)](https://github.com/tremolgraterol/lastz-companion/releases/latest)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)
[![PayPal](https://img.shields.io/badge/PayPal-Apoyar-00457C?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/jagmediaserv)
[![Binance Pay](https://img.shields.io/badge/Binance_Pay-ID%20229027053-F0B90B?style=for-the-badge&logo=binance&logoColor=black)](https://app.binance.com/uni-qr/FNRs2Xz9)

---

## Qué hace

| Módulo | Resumen |
|---|---|
| **`daily` y `watch`** | Rutina autónoma 24/7: donaciones tech (`donate_gold_cap=0` seguro para F2P), ayuda a aliados, correo (18 grupos), quests, regalos, VIP, pase, PVE, recursos, radares, **curación de hospital por lotes basada en eventos**, cierre de modales, noticias oficiales con gift codes y alertas de ataque en Windows |
| **`dashboard`** | App de escritorio nativa (`lastz-companion.exe`) con **temas de temporada `🎨` (`❄ S2 Everfrost` / `Clásico`)**: **Estado** (KPIs `#pos/N`, barra en vivo del **Duelo VS** + Top 5, Salud de la alianza clicable), **Actividad** (presencia en vivo y horas), **Informes** (KPIs clicables incl. **Ex-miembros**, `Score 0–100`, deltas, **Ficha interactiva del jugador**, semanas ISO y Exportar CSV), **Tech** (asesor privado de 21 ramas con **5 KPIs clicables** y barras de progreso), **Intel**, **Logs**, **Acerca de** y **Configuración** (respaldos automáticos semanales de SQLite y restauración) |
| **`🛰 Intel`** | **Módulo de scouting 100% aislado** (cero Frida, cero vínculo con el chat, caché propia `intel_cache.db`, funciona con el juego cerrado) sobre la **API oficial Last Z Radar v1**: **Tiers S2 (`S/A/B/C` + `★ Tu Srv`)**, ~82% ahorro de cuota (caché fría `30d` + `⚡ Competitivas` + lote de tags), Dossiers completos (bandas HQ, 4 escuadrones, tropas, Hive, HTML/CSV) y **Pre-screening de Solicitudes (`🧾 Solicitudes`, solo lectura)** |
| **`chatbot`** | IA local multilingüe (`LM Studio`) + KB editable (`game_knowledge.md`), recordatorios diarios del VS y reportes en vivo por chat (`!duelo`, `!vs`, `!reporte`, `!top`, `!sinaporte`, `!bajas`, `!inactivos`, `!jugador`, `!comandos`) |
| **`rank` y `do`** | Rankings exactos del servidor (sin OCR, nombres CJK perfectos) guardados cada ~30 min en SQLite, más **lenguaje natural → Lua** (`do`) apoyado en [`bot/game_api.md`](bot/game_api.md) |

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

---

## Uso rápido

### 1. Instalador Windows (recomendado — cero requisitos previos)
Descarga [`lastz-companion-setup.exe`](https://github.com/tremolgraterol/lastz-companion/releases/latest) (o el ZIP portable `lastz-companion.zip`) desde el último Release. Empaqueta Python, Frida, SQLite y el agente — **no necesitas instalar Python, Node ni Git**. Instala por usuario (sin Admin), conserva `config.json` y `ranking/lastz.db` al actualizar, e incluye **`🌐 EN / ES / Auto`** y **`🎨 S2 Everfrost / Clásico`** directo en la barra superior.

> **Notas para un PC limpio:**
> - **LM Studio es opcional:** toda la automatización, alertas, informes, Intel y respuestas rápidas del KB funcionan sin instalar nada extra.
> - **Mismo nivel de permisos:** abre `Survival.exe` y `lastz-companion.exe` con el mismo nivel de usuario.
> - **Antivirus/SmartScreen:** los binarios oficiales están **firmados con Authenticode y escaneados vía SignPath**, aunque la instrumentación Frida puede mostrar un aviso heurístico la primera vez. Todo el código es abierto y auditable — detalles en el [FAQ de la Wiki](https://github.com/tremolgraterol/lastz-companion/wiki/FAQ).

### 2. Desde código fuente (desarrolladores)
Doble clic en [`install.bat`](install.bat) (auto-instala Python vía `winget` si falta + `frida`), o manualmente:

```bash
pip install frida
cd bot
python -u lastz_agent.py daily        # rutina diaria completa
python -u lastz_agent.py watch        # daemon autónomo 24/7
python -u dashboard.py                # panel visual de escritorio
```

---

## Documentación

La documentación técnica está organizada por tema en **`docs/`** (también navegable desde el [sitio de documentación](https://tremolgraterol.github.io/lastz-companion/#/README.es.md) y la [Wiki](https://github.com/tremolgraterol/lastz-companion/wiki)):

| Guía | Qué contiene |
|---|---|
| **[Arquitectura e Internals](docs/ARCHITECTURE.es.md)** | **Diagrama Mermaid interactivo**, modelo de ejecución en 5 capas 24/7, transporte Frida/Lua, estructura del repositorio, temas de temporada y respaldos SQLite |
| **[Intel y Solicitudes](docs/INTEL.es.md)** | Módulo aislado `🛰 Intel`, configuración gratuita de Last Z Radar API v1, Tiers S2 (`S/A/B/C`), ahorro ~82% cuota, Dossiers y Pre-screening en 3 fuentes |
| **[Chatbot y Score (0–100)](docs/CHATBOT_AND_SCORING.es.md)** | Chatbot RAG con LLM local, todos los comandos `!duelo` / `!reporte` / `!vs`, fórmula exacta del Score `0–100`, protección de guerra y ex-miembros |
| **[CLI y Automatización](docs/CLI_AND_AUTOMATION.es.md)** | Referencia CLI completa (`daily`, `watch`, `do`, `heal`, `rank`, `presencia`, `exloc`, `tech`), ejemplos de `do` y hospital por eventos |
| **[API Interna del Juego](bot/game_api.md)** | Managers `DataCenter`, esquemas `SFSNetwork`/`MsgDefines`, enums y trampas verificadas |
| **[Changelog](CHANGELOG.md)** | Historial completo de versiones |

---

## Apoya el proyecto y Temas personalizados

**lastz-companion** es y seguirá siendo **100% gratis y de código abierto (GPL-3.0)**.
Si a ti y a tu equipo R4/R5 les ahorra horas cada semana, puedes apoyar el
desarrollo continuo por **[Ko-fi](https://ko-fi.com/tr3w0l)**, **[PayPal](https://paypal.me/jagmediaserv)**
o **[Binance Pay](https://app.binance.com/uni-qr/FNRs2Xz9)** (ID: `229027053`, 0% comisión):

- **Metas:** mantenimiento de CI e instaladores firmados para Windows, nuevos packs visuales de temporada (Temporada 3 / Temporada 4), más idiomas en la UI y mejoras de analítica para R4/R5.
- **Extras para Supporters (opcionales, sin paywalls):** prioridad en peticiones de funciones y versiones beta anticipadas, **temas personalizados para tu alianza** (`img/themes/` con los colores y banner de tu alianza) y soporte 1-a-1 de configuración para oficiales R4/R5.

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)
[![PayPal](https://img.shields.io/badge/PayPal-Apoyar-00457C?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/jagmediaserv)
[![Binance Pay](https://img.shields.io/badge/Binance_Pay-ID%20229027053-F0B90B?style=for-the-badge&logo=binance&logoColor=black)](https://app.binance.com/uni-qr/FNRs2Xz9)

<details>
<summary>📱 Escanear QR de Binance Pay (ID: <code>229027053</code>)</summary>
<p align="center">
  <a href="https://app.binance.com/uni-qr/FNRs2Xz9"><img src="img/binance-pay-qr.jpeg?v=2" width="220" alt="QR Binance Pay — ID 229027053"></a>
</p>
</details>

## Enlaces del juego

- **Sitio oficial:** https://last-z.com/#/es/home
- **Instalador PC:** https://bucket.last-z.com/LastZ_Setup_70.exe
- **Guías y calculadoras:** https://lastz.gg · https://lastzguides.com · **StressWar Planner:** https://lastz.stresswar.com · **Last Z Radar API:** https://api.lastzradar.com

## Autor y Licencia

Proyecto comunitario de código abierto — **Licencia GPL-3.0**. Úsalo, adáptalo, compártelo.
