<p align="center">
  <img src="img/banner.jpeg" width="900" alt="lastz-companion">
</p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <b>Français</b> · <a href="README.id.md">Indonesia</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

**Votre copilote pour Last Z: Survival Shooter** — bot de routines, gestion d'alliance, conseiller recherche privé, module Intel de serveurs isolé et chatbot LLM local. Tout par injection Lua en direct dans le processus du jeu : sans clics, sans macros, sans OCR.

<sub>Projet de fans, non affilié. *Last Z: Survival Shooter* est une marque de son éditeur ; aucun asset du jeu n'est utilisé ici.</sub>

🌐 **Site de documentation avec sélecteur de langue** :
[tremolgraterol.github.io/lastz-companion](https://tremolgraterol.github.io/lastz-companion/)

> Automatiser un jeu en ligne peut enfreindre ses Conditions d'Utilisation (ToS).
> Utilisation à vos propres risques — ce projet vise à **réduire les clics quotidiens répétitifs et aider les officiers d'alliance (R4/R5) à gérer leur communauté**.

[![Release](https://img.shields.io/github/v/release/tremolgraterol/lastz-companion?color=blue)](https://github.com/tremolgraterol/lastz-companion/releases/latest) [![Downloads](https://img.shields.io/github/downloads/tremolgraterol/lastz-companion/total?color=brightgreen)](https://github.com/tremolgraterol/lastz-companion/releases/latest)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)
[![PayPal](https://img.shields.io/badge/PayPal-Support-00457C?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/jagmediaserv)
[![Binance Pay](https://img.shields.io/badge/Binance_Pay-ID%20229027053-F0B90B?style=for-the-badge&logo=binance&logoColor=black)](https://app.binance.com/uni-qr/FNRs2Xz9)

---

## Fonctionnalités

| | |
|---|---|
| **`daily`** | Routine quotidienne complète : dons tech, aide aux alliés, courrier (18 groupes), quêtes, activité, cadeaux, VIP, passe de combat, PVE, ressources & carburant, événements radar |
| **`watch`** | Daemon 24/7 : toutes les 45s nouvelles aides · radars terminés · courrier · cadeaux · **soin hôpital par lots (~2h)** · **ferme les popups de récompense** · **actualités officielles & codes cadeaux** · **alertes d'attaque** (notification Windows + alarme sonore). Files pilotées par événements (<1s) + secours 60s |
| **`dashboard`** | Panneau de bureau (`lastz-companion.exe`, avec épingle `📌` et **sélecteur de thème saisonnier `🎨 ❄ S2 Everfrost` / `Classic`**) : **Status** (KPI d'alliance `#rang/N`, barre de **Duel VS du jour** + Top 5, **Santé d'alliance** cliquable + événements en direct), **Activity** (présence en direct : Aujourd'hui/Semaine/Total), **Reports** (filtres KPI cliquables incl. **Anciens membres**, `Score 0–100`, `ΔPuissance`, `ΔKills`, `Contrib.`, `VS`, **Fiche joueur interactive** au double-clic & **Export CSV**), **Tech** (conseiller privé pour vos 21 branches avec **5 cartes KPI cliquables** & barres de progression — jamais envoyé au chat), **Intel** (scouting isolé + pré-filtrage candidatures), **Logs**, **About** & **Settings** graphiques |
| **`🛰 Intel`** | **Module de renseignement 100 % isolé** connecté à l'[API officielle Last Z Radar v1](https://api.lastzradar.com/) (zéro Frida, zéro lien avec le chat, cache SQLite séparé `intel_cache.db`, fonctionne même jeu fermé) : **Tiers de menace S2 (`S / A / B / C` + `★ Votre serveur`)**, cache froid 30 jours & **`⚡ Competitive`** (~82 % de quota économisé), dossiers d'alliances (répartition QG, types de troupes, 4 escouades, coords Hive, carte en direct) & **Pré-filtrage des candidatures sur 3 sources (`🧾 Applies`, 100 % lecture seule)** incluant **`⚡ Cache only (0 req)`** |
| **`chatbot`** | Surveille le chat d'alliance + salon officiers R4/R5 ; répond aux questions du jeu via LLM local (`LM Studio`, `game_knowledge.md`, multilingue même sans `?`). **Rappels VS quotidiens** automatiques + rapports en direct dans le chat (`!duel`, `!vs`, `!report`, `!top`, `!nooutput`, `!loss`, `!inactive`, `!player <nom>`, `!cmds`) |
| **`rank`** | Les 4 onglets de classement d'alliance (puissance, kills, contribution jour/semaine) + roster — **données serveur exactes sans OCR**, enregistrées toutes les ~30 min dans SQLite (`ranking/lastz.db`) avec **sauvegarde hebdomadaire automatique** (`ranking/backups/`) |
| **`do`** | **Langage naturel → Lua dans le jeu.** Le LLM consulte l'API documentée (`bot/game_api.md`), génère le code et l'exécute |

<p align="center">
  <img src="img/info.jpeg" width="760" alt="Aperçu lastz-companion">
</p>

### Tableau de bord (thèmes `❄ S2 Everfrost` & `Classic`)

<p align="center">
  <img src="img/dashboard-status.png" width="840" alt="Tableau de bord lastz-companion — Status">
</p>

| Reports (filtres KPI · Score · Deltas · VS) | Conseiller Tech (21 branches · KPI) |
| :---: | :---: |
| ![Reports](img/dashboard-reports.png) | ![Tech](img/dashboard-tech.png) |
| **Intel (Tiers S2 · Scouting · Candidatures)** | **Activity (Présence en direct · Heures)** |
| ![Intel](img/dashboard-intel.png) | ![Activity](img/dashboard-activity.png) |

<sub>Toutes les captures utilisent des données de démonstration anonymisées. Basculez entre <b>❄ S2 Everfrost</b> et <b>Classic</b> depuis l'en-tête — ajoutez de futurs packs saisonniers dans <code>img/themes/</code> sans recompiler.</sub>

## Démarrage rapide

### 1. Installateur Windows (recommandé — sans Python)
1. Téléchargez [`lastz-companion-setup.exe`](https://github.com/tremolgraterol/lastz-companion/releases/latest) (ou le ZIP portable `lastz-companion.zip`) depuis la dernière Release.
2. Installez et lancez **lastz-companion** avec le jeu (`Survival.exe`) ouvert. Vos fichiers `config.json` et `ranking/lastz.db` sont conservés lors des mises à jour.
3. Choisissez la langue (**`🌐 EN / ES / Auto`**) et le thème (**`🎨 S2 Everfrost / Classic`**) dans l'en-tête. Dans **Settings**, configurez le chatbot, le LLM, `heal_speedup`, `donate_gold_cap` (**`0`** diamant/jour par défaut pour les F2P), votre clé **Last Z Radar** (stockée uniquement dans `config.local.json`) et la **sauvegarde / restauration SQLite**.

> **Antivirus/SmartScreen** : les binaires officiels sont **signés Authenticode via SignPath**, mais l'injection Frida peut déclencher une alerte heuristique au premier lancement. Tout le code est open source et auditable. Détails dans la [FAQ du Wiki](https://github.com/tremolgraterol/lastz-companion/wiki/FAQ).

### 2. Depuis les sources (développeurs)
Double-cliquez sur [`install.bat`](install.bat) — installe Python (si besoin via `winget`) et `frida` :

```bash
pip install frida
cd bot
python -u lastz_agent.py daily        # routine complète
python -u lastz_agent.py watch        # daemon autonome 24/7
python -u dashboard.py                # panneau visuel
```

## Méthodologie Score (0–100) & Module Intel

- **Score équitable (`0–100`) :** `Score = (Production × 0.85) + (Activité effective × 0.15)` — percentiles hors comptes farms (VS hebdo 25, Contrib. hebdo 22, `ΔKills` 15, `ΔPuissance` 10, Contrib. jour 8, VS 4 sem. 5) avec **protection de guerre** ; être connecté AFK sans production donne `0` pt.
- **Last Z Radar Intel (`🛰 Intel`) :** générez une clé gratuite sur `https://api.lastzradar.com/` (`1 000 req/jour` gratuit) et collez-la dans **🛰 Intel → 🔑 Key**. **`⚡ Competitive`** économise ~82 % de quota ; **`🧾 Applies`** croise chaque candidat (lecture seule) avec Jeu + Radar + `lastz.db`.

## Documentation complète & Wiki

- [Wiki (guides & FAQ)](https://github.com/tremolgraterol/lastz-companion/wiki/Home.fr)
- Référence technique complète : [README.md](README.md) (EN) · [README.es.md](README.es.md) (ES) · [Architecture](docs/ARCHITECTURE.md) · [Intel](docs/INTEL.md) · [Chatbot & Score](docs/CHATBOT_AND_SCORING.md) · [CLI](docs/CLI_AND_AUTOMATION.md) · [`bot/game_api.md`](bot/game_api.md)

## Auteur & Licence

Projet communautaire open-source. Licence : **GPL-3.0**.
