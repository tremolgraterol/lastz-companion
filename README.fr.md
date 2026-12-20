<p align="center"><img src="img/banner.jpeg" alt="lastz-companion" width="900"></p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <b>Français</b> · <a href="README.id.md">Indonesia</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

> **Projet de fan — sans affiliation avec Florere Game.** Last Z® est une
> marque déposée de ses propriétaires. Ce repo n'utilise aucun asset du jeu.

**Bot pour Last Z: Survival Shooter** — tourne sur PC avec le client du
jeu (Windows). Automatise la routine quotidienne, répond aux questions
dans le chat d'alliance et publie les news officielles — 24h/24.

🌐 [English](README.md) · [Español](README.es.md) ·
[Português](README.pt.md) · [Tiếng Việt](README.vi.md) ·
[Türkçe](README.tr.md) · [Bahasa Indonesia](README.id.md) ·
[Deutsch](README.de.md) · **Français** · [Русский](README.ru.md) ·
[한국어](README.ko.md) · [](README.ja.md) · [](README.zh-CN.md)

## Fonctionnalités

| Commande | Description |
|----------|-------------|
| **`daily`** | Routine complète : dons tech, aide alliance, courrier, quêtes, VIP, passe de combat, radar, collecte ressources + carburant |
| **`watch`** | Daemon autonome — tourne tant que le jeu est ouvert : aide les membres, collecte les récompenses, soigne l'hôpital, ferme les popups |
| **Chatbot** | Répond aux questions du jeu dans le chat d'alliance (`auto` répond seul / `suggest` propose / `off`) |
| **News** | Publie annonces officielles + gift codes sur le panneau d'alliance ~toutes les 8 min |
| **Briefing VS** | Rappel quotidien du VS Duel sur le panneau |
| **`status`/`donate`/`helpall`/`mail`/`radar`/`heal`/`gift`** | Commandes unitaires |
| **`say`/`chat`** | Lire et envoyer des messages au chat d'alliance |

## Installation (1 clic)

**Prérequis** : Windows 10/11 + le client du jeu (Survival.exe) ouvert.

1. Télécharge le ZIP : bouton vert **Code → Download ZIP** sur cette page, puis extrais
2. **Double-clic** sur `install.bat` — installe Python tout seul s'il
   manque (via `winget`, sans intervention), installe les dépendances et
   propose le démarrage avec Windows
3. Terminé — jeu ouvert, teste :

```bash
cd bot
python -u lastz_agent.py daily    # routine complète
python -u lastz_agent.py watch    # daemon autonome
python -u auto_bot.py             # ou : surveille le jeu et lance watch
```

## Fonctionnement 24/7

```
Windows démarre → auto_bot.py cherche Survival.exe toutes les 10s
  jeu ouvert → watch démarre (claims 45s + chat 15s + files + hôpital)
  jeu fermé  → watch arrêté, surveillance continue
log : %TEMP%\lastz_auto_bot.log
```

Si le bot ne tourne pas : double-clic sur `bot\auto_bot.bat`.

## Documentation complète

Détails techniques (API interne du jeu, commandes avancées, pipeline de
classement) : [README.md](README.md) (anglais) ·
[README.es.md](README.es.md) (espagnol).

## Auteur

<p align="left"><img src="img/perfil.png" alt="Tr3w0L" width="160"></p>

**Tr3w0L** — R4 de l'alliance OMEGA, zone #789. Par la communauté, pour
la communauté.
