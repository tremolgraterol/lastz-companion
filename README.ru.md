<p align="center">
  <img src="img/banner.jpeg" width="900" alt="lastz-companion">
</p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.fr.md">Français</a> · <a href="README.id.md">Indonesia</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.pt.md">Português</a> · <b>Русский</b> · <a href="README.tr.md">Türkçe</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

**Ваш помощник для Last Z: Survival Shooter** — бот ежедневных рутин, инструменты управления альянсом, приватный советник по технологиям, изолированный модуль разведки серверов (Intel) и локальный LLM-чатбот. Всё работает через живую инъекцию Lua в процесс игры: без кликов, без макросов, без OCR.

<sub>Фанатский проект, не связанный с разработчиками. *Last Z: Survival Shooter* — торговая марка издателя; игровые ассеты не используются.</sub>

🌐 **Сайт документации с переключением языков**:
[tremolgraterol.github.io/lastz-companion](https://tremolgraterol.github.io/lastz-companion/)

> Автоматизация онлайн-игры может нарушать Условия использования (ToS).
> Используйте на свой страх и риск — цель проекта: **сократить однотипные ежедневные клики и помочь офицерам альянса (R4/R5) управлять сообществом**.

[![Release](https://img.shields.io/github/v/release/tremolgraterol/lastz-companion?color=blue)](https://github.com/tremolgraterol/lastz-companion/releases/latest) [![Downloads](https://img.shields.io/github/downloads/tremolgraterol/lastz-companion/total?color=brightgreen)](https://github.com/tremolgraterol/lastz-companion/releases/latest)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)
[![PayPal](https://img.shields.io/badge/PayPal-Support-00457C?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/jagmediaserv)
[![Binance Pay](https://img.shields.io/badge/Binance_Pay-ID%20229027053-F0B90B?style=for-the-badge&logo=binance&logoColor=black)](https://app.binance.com/uni-qr/FNRs2Xz9)

---

## Возможности

| | |
|---|---|
| **`daily`** | Полная ежедневная рутина: взносы в технологии, помощь союзникам, почта (18 групп), задания, активность, подарки, VIP, боевой пропуск, PVE, сбор ресурсов и топлива, события радара |
| **`watch`** | Демон 24/7: каждые 45с новые запросы помощи · завершённые радары · почта · подарки · **лечение в госпитале партиями (~2ч)** · **закрытие окон наград** · **официальные новости и промокоды** · **оповещения об атаке** (уведомление Windows + звуковая тревога). Очереди реагируют по событиям (<1с) + резервный проход каждые 60с |
| **`dashboard`** | Настольная панель (`lastz-companion.exe`, с кнопкой `📌` поверх окон и **выбором сезонной темы `🎨 ❄ S2 Everfrost` / `Classic`**): **Status** (KPI в альянсе `#место/N`, полоса **Дуэли VS сегодня** + Топ-5, кликабельное **Здоровье альянса** + лента событий), **Activity** (онлайн Сегодня/Неделя/Всего), **Reports** (кликабельные KPI-фильтры вкл. **Бывших участников**, `Score 0–100`, `ΔМощь`, `ΔУбийства`, `Вклад`, `VS`, **Карточка игрока** по двойному клику и **Экспорт CSV**), **Tech** (приватный советник по всем 21 веткам с **5 кликабельными KPI-карточками** и полосами прогресса — никогда не отправляется в чат), **Intel** (изолированная разведка + проверка заявок), **Logs**, **About** и графические **Settings** |
| **`🛰 Intel`** | **100% изолированный модуль разведки** на официальном [API Last Z Radar v1](https://api.lastzradar.com/) (без Frida, без связи с чатом, отдельный кэш SQLite `intel_cache.db`, работает даже при закрытой игре): **Уровни угрозы S2 (`S / A / B / C` + `★ Ваш сервер`)**, 30-дневный холодный кэш и **`⚡ Competitive`** (экономия ~82% квоты), досье альянсов (распределение HQ, типы войск, 4 отряда, координаты улья Hive, живая карта) и **Проверка заявок по 3 источникам (`🧾 Applies`, 100% только чтение)** включая **`⚡ Cache only (0 req)`** |
| **`chatbot`** | Читает чат альянса + комнату офицеров R4/R5; отвечает на игровые вопросы через локальную LLM (`LM Studio`, `game_knowledge.md`, мультиязычно даже без `?`). Автоматические **ежедневные напоминания VS** + отчёты прямо в чат (`!duel`, `!vs`, `!report`, `!top`, `!nooutput`, `!loss`, `!inactive`, `!player <имя>`, `!cmds`) |
| **`rank`** | Все 4 вкладки рейтинга альянса (мощь, убийства, дневной/недельный вклад) + список участников — **точные данные сервера без OCR**, автосохранение каждые ~30 мин в SQLite (`ranking/lastz.db`) с **еженедельным автобэкапом** (`ranking/backups/`) |
| **`do`** | **Естественный язык → Lua в игре.** LLM читает документированное API (`bot/game_api.md`), генерирует код и выполняет его |

<p align="center">
  <img src="img/info.jpeg" width="760" alt="Обзор lastz-companion">
</p>

### Настольная панель (темы `❄ S2 Everfrost` и `Classic`)

<p align="center">
  <img src="img/dashboard-status.png" width="840" alt="Панель lastz-companion — Status">
</p>

| Reports (KPI-фильтры · Score · Дельты · VS) | Советник Tech (21 ветка · KPI и шкалы) |
| :---: | :---: |
| ![Reports](img/dashboard-reports.png) | ![Tech](img/dashboard-tech.png) |
| **Intel (Тиры S2 · Разведка · Заявки)** | **Activity (Онлайн · Часы в игре)** |
| ![Intel](img/dashboard-intel.png) | ![Activity](img/dashboard-activity.png) |

<sub>Все скриншоты используют обезличенные демо-данные. Переключайтесь между <b>❄ S2 Everfrost</b> и <b>Classic</b> прямо в шапке окна — новые сезонные темы добавляются в папку <code>img/themes/</code> без пересборки.</sub>

## Быстрый старт

### 1. Установщик Windows (рекомендуется — Python не нужен)
1. Скачайте [`lastz-companion-setup.exe`](https://github.com/tremolgraterol/lastz-companion/releases/latest) (или портативный `lastz-companion.zip`) из последнего Release.
2. Установите и запустите **lastz-companion** при открытой игре (`Survival.exe`). Файлы `config.json` и `ranking/lastz.db` сохраняются при обновлениях.
3. Выберите язык (**`🌐 EN / ES / Auto`**) и тему (**`🎨 S2 Everfrost / Classic`**) в верхней панели. В **Settings** настраиваются чатбот, LLM, `heal_speedup`, `donate_gold_cap` (по умолчанию **`0`** алмазов/день для F2P), приватный ключ **Last Z Radar** (хранится только в `config.local.json`), а также **Резервное копирование и восстановление SQLite**.

> **Антивирус/SmartScreen**: официальные релизы **подписаны Authenticode через SignPath**, но инъекция Frida может вызывать эвристическое предупреждение при первом запуске. Весь код открыт и доступен для проверки. Подробности в [FAQ Wiki](https://github.com/tremolgraterol/lastz-companion/wiki/FAQ).

### 2. Из исходников (для разработчиков)
Дважды кликните [`install.bat`](install.bat) — автоматически установит Python (при необходимости через `winget`) и `frida`:

```bash
pip install frida
cd bot
python -u lastz_agent.py daily        # полная рутина
python -u lastz_agent.py watch        # автономный демон 24/7
python -u dashboard.py                # визуальная панель
```

## Методика Score (0–100) и модуль Intel

- **Честный Score (`0–100`):** `Score = (Результат × 0.85) + (Эффективная активность × 0.15)` — перцентили без ферм (VS неделя 25, Вклад неделя 22, `ΔУбийства` 15, `ΔМощь` 10, Вклад день 8, VS 4 нед. 5) с **защитой в войну**; AFK-онлайн без результата даёт `0` баллов.
- **Last Z Radar Intel (`🛰 Intel`):** получите бесплатный API-ключ на `https://api.lastzradar.com/` (`1 000 зап./день` бесплатно) и вставьте в **🛰 Intel → 🔑 Key**. **`⚡ Competitive`** экономит ~82% квоты; **`🧾 Applies`** проверяет кандидатов только для чтения по Игре + Radar + `lastz.db`.

## Полная документация и Wiki

- [Wiki (руководства и FAQ)](https://github.com/tremolgraterol/lastz-companion/wiki/Home.ru)
- Полный технический справочник: [README.md](README.md) (EN) · [README.es.md](README.es.md) (ES) · [Architecture](docs/ARCHITECTURE.md) · [Intel](docs/INTEL.md) · [Chatbot & Score](docs/CHATBOT_AND_SCORING.md) · [CLI](docs/CLI_AND_AUTOMATION.md) · [`bot/game_api.md`](bot/game_api.md)

## Автор и лицензия

Открытый проект сообщества. Лицензия: **GPL-3.0**.
