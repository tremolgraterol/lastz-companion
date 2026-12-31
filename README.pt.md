<p align="center">
  <img src="img/banner.jpeg" width="900" alt="lastz-companion">
</p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.fr.md">Français</a> · <a href="README.id.md">Indonesia</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <b>Português</b> · <a href="README.ru.md">Русский</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

**Seu copiloto para Last Z: Survival Shooter** — bot de rotinas, gestão de aliança, consultor privado de tecnologia, módulo isolado de Intel de servidores e chatbot com LLM local. Tudo via injeção Lua ao vivo no processo do jogo: sem cliques, sem macros, sem OCR.

<sub>Projeto de fãs, sem afiliação. *Last Z: Survival Shooter* é marca registrada de sua publicadora; nenhum asset do jogo é utilizado aqui.</sub>

🌐 **Site de documentação com seletor de idioma**:
[tremolgraterol.github.io/lastz-companion](https://tremolgraterol.github.io/lastz-companion/)

> Automatizar um jogo online pode violar seus Termos de Serviço (ToS).
> Use por sua conta e risco — este projeto busca **reduzir cliques diários repetitivos e ajudar oficiais (R4/R5) a gerenciar sua aliança**.

[![Release](https://img.shields.io/github/v/release/tremolgraterol/lastz-companion?color=blue)](https://github.com/tremolgraterol/lastz-companion/releases/latest) [![Downloads](https://img.shields.io/github/downloads/tremolgraterol/lastz-companion/total?color=brightgreen)](https://github.com/tremolgraterol/lastz-companion/releases/latest)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)
[![PayPal](https://img.shields.io/badge/PayPal-Support-00457C?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/jagmediaserv)
[![Binance Pay](https://img.shields.io/badge/Binance_Pay-ID%20229027053-F0B90B?style=for-the-badge&logo=binance&logoColor=black)](https://app.binance.com/uni-qr/FNRs2Xz9)

---

## Funcionalidades

| | |
|---|---|
| **`daily`** | Rotina diária completa: doações tech, ajuda aos aliados, correio (18 grupos), missões, atividade, presentes, VIP, passe de batalha, PVE, coleta de recursos & combustível, eventos de radar |
| **`watch`** | Daemon 24/7: a cada 45s novas ajudas · radares concluídos · correio · presentes · **cura no hospital em lotes (~2h)** · **fecha popups de recompensa** · **notícias oficiais e gift codes** · **alertas de ataque** (notificação Windows + som). Filas orientadas a eventos (<1s) + varredura de reserva a cada 60s |
| **`dashboard`** | Painel desktop (`lastz-companion.exe`, com pino `📌` e **seletor de temas sazonais `🎨 ❄ S2 Everfrost` / `Classic`**): **Status** (KPIs da aliança `#pos/N`, barra ao vivo do **Duelo VS de hoje** + Top 5, **Saúde da Aliança** clicável + eventos recentes), **Activity** (presença ao vivo Hoje/Semana/Total), **Reports** (filtros KPI clicáveis incl. **Ex-membros**, `Score 0–100`, `ΔPoder`, `ΔKills`, `Contrib.`, `VS`, **Ficha interativa do jogador** no duplo clique & **Exportar CSV**), **Tech** (consultor privado de suas 21 árvores com **5 cartões KPI clicáveis** e barras de progresso — nunca enviado ao chat), **Intel** (scouting isolado + triagem de candidatos), **Logs**, **About** e **Settings** gráficos |
| **`🛰 Intel`** | **Módulo de inteligência 100% isolado** via [API oficial Last Z Radar v1](https://api.lastzradar.com/) (zero Frida, zero vínculo com o chat, cache SQLite próprio `intel_cache.db`, funciona mesmo com o jogo fechado): **Tiers de Ameaça S2 (`S / A / B / C` + `★ Seu Servidor`)**, cache frio de 30 dias e botão **`⚡ Competitive`** (~82% de economia de cota), dossiês de alianças (distribuição HQ, tipo de tropas, 4 esquadrões, coords Hive, mapa ao vivo) e **Triagem de Candidatos em 3 fontes (`🧾 Applies`, 100% somente leitura)** com modo **`⚡ Cache only (0 req)`** |
| **`chatbot`** | Monitora chat da aliança + sala de oficiais R4/R5; responde dúvidas do jogo via LLM local (`LM Studio`, `game_knowledge.md`, multilíngue mesmo sem `?`). **Lembretes diários do VS** automáticos + relatórios no chat (`!duel`, `!vs`, `!report`, `!top`, `!nooutput`, `!loss`, `!inactive`, `!player <nome>`, `!cmds`) |
| **`rank`** | Todas as 4 abas do ranking da aliança (poder, abates, contribuição diária/semanal) + lista de membros — **dados exatos do servidor sem OCR**, salvos a cada ~30 min em SQLite (`ranking/lastz.db`) com **backup semanal automático** (`ranking/backups/`) |
| **`do`** | **Linguagem natural → Lua no jogo.** O LLM consulta a API documentada (`bot/game_api.md`), gera o código e executa |

<p align="center">
  <img src="img/info.jpeg" width="760" alt="Visão geral lastz-companion">
</p>

### Painel Desktop (temas `❄ S2 Everfrost` e `Classic`)

<p align="center">
  <img src="img/dashboard-status.png" width="840" alt="Painel lastz-companion — Status">
</p>

| Reports (Filtros KPI · Score · Deltas · VS) | Consultor Tech (21 ramos · KPIs) |
| :---: | :---: |
| ![Reports](img/dashboard-reports.png) | ![Tech](img/dashboard-tech.png) |
| **Intel (Tiers S2 · Scouting · Candidatos)** | **Activity (Presença ao vivo · Horas)** |
| ![Intel](img/dashboard-intel.png) | ![Activity](img/dashboard-activity.png) |

<sub>Todas as capturas usam dados de demonstração anonimizados. Alterne entre <b>❄ S2 Everfrost</b> e <b>Classic</b> no cabeçalho — adicione novas pastas em <code>img/themes/</code> para temporadas futuras sem recompilar.</sub>

## Início Rápido

### 1. Instalador Windows (recomendado — sem Python)
1. Baixe [`lastz-companion-setup.exe`](https://github.com/tremolgraterol/lastz-companion/releases/latest) (ou o ZIP portátil `lastz-companion.zip`) na última Release.
2. Instale e abra o **lastz-companion** com o jogo (`Survival.exe`) em execução. Seus arquivos `config.json` e `ranking/lastz.db` são preservados em atualizações.
3. Escolha o idioma (**`🌐 EN / ES / Auto`**) e o tema (**`🎨 S2 Everfrost / Classic`**) no topo. Em **Settings**, ajuste chatbot, LLM, `heal_speedup`, `donate_gold_cap` (padrão **`0`** diamantes/dia para F2P), sua chave **Last Z Radar** (salva apenas em `config.local.json`) e **Backup / Restauração SQLite**.

> **Antivírus/SmartScreen**: os binários oficiais são **assinados com Authenticode via SignPath**, mas a injeção Frida pode gerar um alerta heurístico na primeira execução. Todo o código é aberto e auditável. Detalhes no [FAQ da Wiki](https://github.com/tremolgraterol/lastz-companion/wiki/FAQ).

### 2. A partir do código-fonte (desenvolvedores)
Clique duas vezes em [`install.bat`](install.bat) — instala Python (se necessário via `winget`) e `frida`:

```bash
pip install frida
cd bot
python -u lastz_agent.py daily        # rotina completa
python -u lastz_agent.py watch        # daemon autônomo 24/7
python -u dashboard.py                # painel visual
```

## Metodologia Score (0–100) & Resumo do Intel

- **Score Justo (`0–100`):** `Score = (Produção × 0.85) + (Atividade Efetiva × 0.15)` — percentis excluindo farms (VS semanal 25, Contrib. semanal 22, `ΔKills` 15, `ΔPoder` 10, Contrib. diária 8, VS 4 sem. 5) com **proteção de guerra**; ficar AFK online sem produção rende `0` pts.
- **Last Z Radar Intel (`🛰 Intel`):** crie uma API key gratuita em `https://api.lastzradar.com/` (`1.000 req/dia` grátis) e cole em **🛰 Intel → 🔑 Key**. **`⚡ Competitive`** economiza ~82% da cota; **`🧾 Applies`** cruza candidatos em modo somente leitura (Jogo + Radar + `lastz.db`).

## Documentação Completa & Wiki

- [Wiki (guias & FAQ)](https://github.com/tremolgraterol/lastz-companion/wiki/Home.pt)
- Referência técnica completa: [README.md](README.md) (EN) · [README.es.md](README.es.md) (ES) · [Architecture](docs/ARCHITECTURE.md) · [Intel](docs/INTEL.md) · [Chatbot & Score](docs/CHATBOT_AND_SCORING.md) · [CLI](docs/CLI_AND_AUTOMATION.md) · [`bot/game_api.md`](bot/game_api.md)

## Autor & Licença

Projeto comunitário open-source. Licença: **GPL-3.0**.
