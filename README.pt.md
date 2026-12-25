<p align="center">
  <img src="img/banner.jpeg" width="900" alt="lastz-companion">
</p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.fr.md">Français</a> · <a href="README.id.md">Indonesia</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <b>Português</b> · <a href="README.ru.md">Русский</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

**Seu copiloto para Last Z: Survival Shooter** — bot de rotinas, ferramentas de gestão de aliança e chatbot com LLM local. Tudo via injeção Lua ao vivo no processo do jogo: sem cliques, sem macros, sem OCR.

<sub>Projeto de fãs, sem afiliação. *Last Z: Survival Shooter* é marca registrada de sua publicadora; nenhum asset do jogo é usado aqui.</sub>

🌐 **Site de documentação com seletor de idioma**:
[tremolgraterol.github.io/lastz-companion](https://tremolgraterol.github.io/lastz-companion/)

> Automatizar um jogo online pode violar seus Termos de Serviço (ToS).
> Use por sua conta e risco — este projeto busca **reduzir cliques diários repetitivos e ajudar oficiais a gerenciar sua aliança**.

[![Release](https://img.shields.io/github/v/release/tremolgraterol/lastz-companion?color=blue)](https://github.com/tremolgraterol/lastz-companion/releases/latest) [![Downloads](https://img.shields.io/github/downloads/tremolgraterol/lastz-companion/total?color=brightgreen)](https://github.com/tremolgraterol/lastz-companion/releases/latest)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)

---

## O que ele faz

| | |
|---|---|
| **`daily`** | Rotina diária completa: doações de tech, ajuda a aliados, correio (18 grupos), missões, atividade, presentes, VIP, passe de batalha, PVE, coleta de recursos & combustível, eventos de radar |
| **`watch`** | Daemon 24/7: a cada 45s novas ajudas · radares concluídos · correio · presentes · **cura hospitalar em lotes** · **fecha popups de recompensa** · **notícias oficiais e gift codes** · **alertas de ataque** (notificação Windows + som). Filas orientadas a eventos (<1s) + varredura de segurança 60s |
| **`dashboard`** | Painel desktop (`lastz-companion.exe`): **Status** (jogo, watch, aliança, jogador, online, VS hoje), **Activity** (presença ao vivo), **Reports** (Poder, Abates, Contribuição semanal/diária, HQ, Cargo e VS com **seletor de semana ISO**, busca, filtro de farms e **Exportar CSV** direto do `lastz.db`), **Logs** e **seletor rápido de idioma `🌐 EN / ES / Auto`** |
| **`chatbot`** | Monitora o chat da aliança + sala R4/R5; responde dúvidas do jogo com LLM local (`LM Studio`, `game_knowledge.md`). **Briefing diário do VS** automático |
| **`rank`** | As 4 tabelas de ranking da aliança (poder, abates, contribuição diária/semanal) + lista de membros — **dados exatos do servidor sem OCR**, salvos automaticamente a cada ~30 min no SQLite (`lastz.db`) |
| **`do`** | **Linguagem natural → Lua no jogo.** O LLM lê a API documentada (`bot/game_api.md`), gera o código e executa |
| **`presencia`** | Observador de presença: quem entra e quando → mapa de fusos horários e atividade da aliança |

<p align="center">
  <img src="img/info.jpeg" width="760" alt="Resumo lastz-companion">
</p>

<p align="center">
  <img src="img/dashboard-status.png" width="760" alt="Painel lastz-companion">
</p>

## Início rápido

### 1. Instalador Windows (recomendado — não precisa de Python)
1. Baixe [`lastz-companion-setup.exe`](https://github.com/tremolgraterol/lastz-companion/releases/latest) (ou o ZIP portátil `lastz-companion.zip`) na última Release.
2. Instale e abra o **lastz-companion** com o jogo (`Survival.exe`) aberto.
3. Troque o idioma em 1 clique no topo via **`🌐 EN / ES / Auto`**, ou clique em **Settings** abaixo (modo chatbot, LLM, `heal_speedup`, `donate_gold_cap` em **`0`** diamantes/dia por padrão para contas F2P).

> **Antivírus/SmartScreen**: a injeção de processo (Frida) pode acionar alertas heurísticos. Todo o código é open source e auditável. Detalhes no [FAQ da Wiki](https://github.com/tremolgraterol/lastz-companion/wiki/FAQ).

### 2. A partir do código-fonte (desenvolvedores)
Duplo clique em [`install.bat`](install.bat) — instala Python (via `winget` se faltar) e `frida`:

```bash
pip install frida
cd bot
python -u lastz_agent.py daily        # rotina completa
python -u lastz_agent.py watch        # daemon autônomo
python -u dashboard.py                # painel visual
```

## Documentação completa & Wiki

- [Wiki (guias & FAQ)](https://github.com/tremolgraterol/lastz-companion/wiki/Home.pt)
- Referência técnica: [README.md](README.md) (EN) · [README.es.md](README.es.md) (ES) · [`bot/game_api.md`](bot/game_api.md)

## Autor & Licença

Projeto comunitário de código aberto. Licença: **MIT**.
