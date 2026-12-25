<p align="center">
  <img src="img/banner.jpeg" width="900" alt="lastz-companion">
</p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.fr.md">Français</a> · <a href="README.id.md">Indonesia</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.pt.md">Português</a> · <b>Русский</b> · <a href="README.tr.md">Türkçe</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

**Ваш помощник для Last Z: Survival Shooter** — бот для ежедневной рутины, инструменты управления альянсом и чат-бот на локальной LLM. Всё работает через живую Lua-инъекцию в процесс игры: без кликов, макросов и OCR.

<sub>Фанатский проект, не аффилирован с издателем. *Last Z: Survival Shooter* является товарным знаком правообладателя; ассеты игры не используются.</sub>

🌐 **Сайт документации с выбором языка**:
[tremolgraterol.github.io/lastz-companion](https://tremolgraterol.github.io/lastz-companion/)

> Автоматизация онлайн-игры может нарушать Условия использования (ToS).
> Используйте на свой риск — цель проекта — **сократить однотипные ежедневные клики и помочь офицерам управлять альянсом**.

[![Release](https://img.shields.io/github/v/release/tremolgraterol/lastz-companion?color=blue)](https://github.com/tremolgraterol/lastz-companion/releases/latest) [![Downloads](https://img.shields.io/github/downloads/tremolgraterol/lastz-companion/total?color=brightgreen)](https://github.com/tremolgraterol/lastz-companion/releases/latest)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)

---

## Возможности

| | |
|---|---|
| **`daily`** | Полная ежедневная рутина: донаты в тех, помощь союзникам, почта (18 групп), задания, активность, подарки, VIP, боевой пропуск, PVE, сбор ресурсов и топлива, события радара |
| **`watch`** | Демон 24/7: каждые 45с помощь альянсу · завершённые радары · почта · подарки · **лечение в госпитале партиями** · **закрытие окон наград** · **официальные новости и гифт-коды** · **оповещения об атаке** (уведомление Windows + звук). Очереди по событиям (<1с) + резервный проход 60с |
| **`dashboard`** | Панель (`lastz-companion.exe`): **Status** (игра, watch, альянс, игрок, онлайн, VS сегодня), **Activity** (онлайн-присутствие), **Reports** (Сила, Убийства, Недельный/Дневной вклад, Штаб, Ранг и VS с **выбором ISO-недели**, поиском, фильтром ферм и **экспортом CSV** из `lastz.db`), **Logs** и **быстрый переключатель языка `🌐 EN / ES / Auto`** |
| **`chatbot`** | Читает чат альянса + комнату офицеров R4/R5; отвечает на вопросы по игре через локальную LLM (`LM Studio`, `game_knowledge.md`). Автоматический **ежедневный VS-брифинг** |
| **`rank`** | Все 4 рейтинга альянса (сила, убийства, дневной/недельный вклад) + состав — **точные данные сервера без OCR**, автосохранение каждые ~30 мин в SQLite (`lastz.db`) |
| **`do`** | **Естественный язык → Lua в игре.** LLM читает документированное API (`bot/game_api.md`), генерирует код и выполняет его |
| **`presencia`** | Наблюдатель присутствия: кто и когда онлайн → карта часовых поясов и активности альянса |

<p align="center">
  <img src="img/info.jpeg" width="760" alt="Обзор lastz-companion">
</p>

<p align="center">
  <img src="img/dashboard-status.png" width="760" alt="Панель lastz-companion">
</p>

## Быстрый старт

### 1. Установщик Windows (рекомендуется — Python не нужен)
1. Скачайте [`lastz-companion-setup.exe`](https://github.com/tremolgraterol/lastz-companion/releases/latest) (или портативный `lastz-companion.zip`) из последнего релиза.
2. Установите и запустите **lastz-companion** при открытой игре (`Survival.exe`).
3. Переключите язык в 1 клик сверху (**`🌐 EN / ES / Auto`**) или откройте **Settings** внизу (режим чат-бота, LLM, `heal_speedup`, `donate_gold_cap` по умолчанию **`0`** алмазов/день для безопасности F2P).

> **Антивирус/SmartScreen**: инъекция в процесс (Frida) может вызывать эвристические предупреждения. Весь код открыт и доступен для аудита. Подробности в [Wiki FAQ](https://github.com/tremolgraterol/lastz-companion/wiki/FAQ).

### 2. Из исходников (для разработчиков)
Двойной клик по [`install.bat`](install.bat) — автоматически ставит Python (через `winget`, если нет) и `frida`:

```bash
pip install frida
cd bot
python -u lastz_agent.py daily        # полная рутина
python -u lastz_agent.py watch        # автономный демон
python -u dashboard.py                # визуальная панель
```

## Полная документация и Wiki

- [Wiki (руководства и FAQ)](https://github.com/tremolgraterol/lastz-companion/wiki/Home.ru)
- Техническая документация: [README.md](README.md) (EN) · [README.es.md](README.es.md) (ES) · [`bot/game_api.md`](bot/game_api.md)

## Автор и лицензия

Открытый проект сообщества. Лицензия: **MIT**.
