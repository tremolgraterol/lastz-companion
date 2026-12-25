<p align="center">
  <img src="img/banner.jpeg" width="900" alt="lastz-companion">
</p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <b>Français</b> · <a href="README.id.md">Indonesia</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

**Votre copilote pour Last Z: Survival Shooter** — bot de routines, outils de gestion d'alliance et chatbot LLM local. Tout par injection Lua en direct dans le processus du jeu : sans clics, sans macros, sans OCR.

<sub>Projet de fans, non affilié. *Last Z: Survival Shooter* est une marque de son éditeur ; aucun asset du jeu n'est utilisé ici.</sub>

🌐 **Site de documentation avec sélecteur de langue** :
[tremolgraterol.github.io/lastz-companion](https://tremolgraterol.github.io/lastz-companion/)

> Automatiser un jeu en ligne peut enfreindre ses Conditions d'Utilisation (ToS).
> Utilisation à vos propres risques — ce projet vise à **réduire les clics quotidiens répétitifs et aider les officiers d'alliance à gérer leur communauté**.

[![Release](https://img.shields.io/github/v/release/tremolgraterol/lastz-companion?color=blue)](https://github.com/tremolgraterol/lastz-companion/releases/latest) [![Downloads](https://img.shields.io/github/downloads/tremolgraterol/lastz-companion/total?color=brightgreen)](https://github.com/tremolgraterol/lastz-companion/releases/latest)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)

---

## Fonctionnalités

| | |
|---|---|
| **`daily`** | Routine quotidienne complète : dons tech, aide aux alliés, courrier (18 groupes), quêtes, activité, cadeaux, VIP, passe de combat, PVE, ressources & carburant, événements radar |
| **`watch`** | Daemon 24/7 : toutes les 45s nouvelles aides · radars terminés · courrier · cadeaux · **soin hôpital par lots** · **ferme les popups de récompense** · **actualités officielles & codes cadeaux** · **alertes d'attaque** (notification Windows + son). Files pilotées par événements (<1s) + secours 60s |
| **`dashboard`** | Panneau de bureau (`lastz-companion.exe`) : **Status** (jeu, watch, alliance, joueur, en ligne, VS du jour), **Activity** (présence en direct), **Reports** (Puissance, Éliminations, Contribution hebdo/jour, QG, Rang & VS avec **sélecteur de semaine ISO**, recherche, filtre farms et **Export CSV** depuis `lastz.db`), **Logs** et **sélecteur de langue rapide `🌐 EN / ES / Auto`** |
| **`chatbot`** | Surveille le chat d'alliance + salon officiers R4/R5 ; répond aux questions du jeu via LLM local (`LM Studio`, `game_knowledge.md`). **Briefing VS quotidien** automatique |
| **`rank`** | Les 4 onglets de classement d'alliance (puissance, kills, contribution jour/semaine) + liste des membres — **données serveur exactes, sans OCR**, enregistrées automatiquement toutes les ~30 min dans SQLite (`lastz.db`) |
| **`do`** | **Langage naturel → Lua dans le jeu.** Le LLM consulte l'API documentée (`bot/game_api.md`), génère le code et l'exécute |
| **`presencia`** | Observateur de présence : qui se connecte et quand → carte des fuseaux horaires et activité de l'alliance |

<p align="center">
  <img src="img/info.jpeg" width="760" alt="Aperçu lastz-companion">
</p>

<p align="center">
  <img src="img/dashboard-status.png" width="760" alt="Tableau de bord lastz-companion">
</p>

## Démarrage rapide

### 1. Installateur Windows (recommandé — sans Python)
1. Téléchargez [`lastz-companion-setup.exe`](https://github.com/tremolgraterol/lastz-companion/releases/latest) (ou le ZIP portable `lastz-companion.zip`) depuis la dernière Release.
2. Installez et lancez **lastz-companion** avec le jeu (`Survival.exe`) ouvert.
3. Changez la langue en 1 clic via **`🌐 EN / ES / Auto`** en haut, ou ouvrez **Settings** en bas (mode chatbot, LLM, `heal_speedup`, `donate_gold_cap` fixé à **`0`** diamant/jour par défaut pour les joueurs F2P).

> **Antivirus/SmartScreen** : l'injection dans le processus (Frida) peut déclencher une alerte heuristique. Tout le code est open source et auditable. Détails dans la [FAQ du Wiki](https://github.com/tremolgraterol/lastz-companion/wiki/FAQ).

### 2. Depuis les sources (développeurs)
Double-cliquez sur [`install.bat`](install.bat) — installe Python (si besoin via `winget`) et `frida` :

```bash
pip install frida
cd bot
python -u lastz_agent.py daily        # routine complète
python -u lastz_agent.py watch        # daemon autonome
python -u dashboard.py                # panneau visuel
```

## Documentation complète & Wiki

- [Wiki (guides & FAQ)](https://github.com/tremolgraterol/lastz-companion/wiki/Home.fr)
- Référence technique : [README.md](README.md) (EN) · [README.es.md](README.es.md) (ES) · [`bot/game_api.md`](bot/game_api.md)

## Auteur & Licence

Projet communautaire open-source. Licence : **MIT**.
