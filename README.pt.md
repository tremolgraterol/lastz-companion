<p align="center"><img src="img/banner.jpeg" alt="lastz-companion" width="900"></p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.fr.md">Français</a> · <a href="README.id.md">Indonesia</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <b>Português</b> · <a href="README.ru.md">Русский</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

> **Projeto de fãs — sem afiliação com a Florere Game.** Last Z® é marca
> registrada dos seus donos. Nenhum asset do jogo é usado neste repo.

**Bot para Last Z: Survival Shooter** que roda no PC junto ao cliente do
jogo (Windows). Automatiza a rotina diária, responde perguntas no chat da
aliança e publica notícias oficiais — 24/7.

🌐 [English](README.md) · [Español](README.es.md) · **Português** ·
[Tiếng Việt](README.vi.md) · [Türkçe](README.tr.md) ·
[Bahasa Indonesia](README.id.md) · [Deutsch](README.de.md) ·
[Français](README.fr.md) · [Русский](README.ru.md) ·
[한국어](README.ko.md) · [](README.ja.md) · [](README.zh-CN.md)

## O que ele faz

| Recurso | Descrição |
|---------|-----------|
| **`daily`** | Rotina completa: doações de tech, ajuda à aliança, correio, quests, VIP, passe, radar, coleta de recursos + combustível |
| **`watch`** | Daemon autônomo — roda sozinho enquanto o jogo está aberto: ajuda membros, coleta recompensas, cura hospital, fecha popups |
| **Chatbot** | Responde perguntas do jogo no chat da aliança (`auto` responde sozinho / `suggest` propõe / `off`) |
| **Notícias** | Publica novidades oficiais e gift codes no mural da aliança ~cada 8 min |
| **Briefing VS** | Lembretes diários do VS Duel no mural de anúncios |
| **`status`/`donate`/`helpall`/`mail`/`radar`/`heal`/`gift`** | Comandos individuais |
| **`say`/`chat`** | Ler e enviar mensagens no chat da aliança |

## Instalação (1 clique)

**Requisitos**: Windows 10/11 + o cliente do jogo (Survival.exe) aberto.

1. Baixe o ZIP: botão verde **Code → Download ZIP** nesta página, e extraia
2. **Duplo clique** em `install.bat` — ele instala o Python sozinho se
   faltar (via `winget`), instala as dependências e pergunta se quer
   iniciar com o Windows
3. Pronto — com o jogo aberto, teste:

```bash
cd bot
python -u lastz_agent.py daily    # rotina completa
python -u lastz_agent.py watch    # daemon autônomo
python -u auto_bot.py             # ou: vigia o jogo e lança o watch sozinho
```

## Como roda 24/7

```
Windows liga → auto_bot.py vigia Survival.exe a cada 10s
  jogo abre  → lança o watch (claims 45s + chat 15s + filas + hospital)
  jogo fecha → mata o watch, continua vigiando
log: %TEMP%\lastz_auto_bot.log
```

Se um dia o bot não estiver rodando: duplo clique em `bot\auto_bot.bat`.

## Documentação completa

Detalhes técnicos (API interna do jogo, comandos avançados, pipeline de
ranking): [README.md](README.md) (inglês) · [README.es.md](README.es.md)
(espanhol).

## Autor

<p align="left"><img src="img/perfil.png" alt="Tr3w0L" width="160"></p>

**Tr3w0L** — R4 da aliança OMEGA, zona #789. Projeto feito por e para a
comunidade.
