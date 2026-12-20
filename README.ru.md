<p align="center"><img src="img/banner.jpeg" alt="lastz-companion" width="900"></p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.fr.md">Français</a> · <a href="README.id.md">Indonesia</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.pt.md">Português</a> · <b>Русский</b> · <a href="README.tr.md">Türkçe</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

> **Фанатский проект — не аффилирован с Florere Game.** Last Z® —
> зарегистрированная марка владельцев. Репозиторий не использует ресурсы игры.

**Бот для Last Z: Survival Shooter** — работает на ПК рядом с клиентом
игры (Windows). Автоматизирует ежедневную рутину, отвечает на вопросы в
чате альянса и публикует официальные новости — 24/7.

🌐 [English](README.md) · [Español](README.es.md) ·
[Português](README.pt.md) · [Tiếng Việt](README.vi.md) ·
[Türkçe](README.tr.md) · [Bahasa Indonesia](README.id.md) ·
[Deutsch](README.de.md) · [Français](README.fr.md) · **Русский** ·
[한국어](README.ko.md) · [](README.ja.md) · [](README.zh-CN.md)

## Возможности

| Команда | Описание |
|---------|----------|
| **`daily`** | Полная рутина: донаты в тех, помощь альянсу, почта, задания, VIP, боевой пропуск, радар, сбор ресурсов + топлива |
| **`watch`** | Автономный демон — работает пока игра открыта: помогает участникам, собирает награды, лечит госпиталь, закрывает попапы |
| **Чатбот** | Отвечает на вопросы по игре в чате альянса (`auto` отвечает сам / `suggest` предлагает / `off`) |
| **Новости** | Публикует официальные анонсы и гифт-коды на доске альянса ~каждые 8 мин |
| **VS-брифинг** | Ежедневное напоминание о VS Duel на доске |
| **`status`/`donate`/`helpall`/`mail`/`radar`/`heal`/`gift`** | Отдельные команды |
| **`say`/`chat`** | Читать и отправлять сообщения в чат альянса |

## Установка (1 клик)

**Требуется**: Windows 10/11 + открытый клиент игры (Survival.exe).

1. Скачай ZIP: зелёная кнопка **Code → Download ZIP** на этой странице, распакуй
2. **Двойной клик** по `install.bat` — Python установится сам если его
   нет (через `winget`, без действий), зависимости поставятся, спросит про
   автозапуск с Windows
3. Готово — с открытой игрой проверь:

```bash
cd bot
python -u lastz_agent.py daily    # полная рутина
python -u lastz_agent.py watch    # автономный демон
python -u auto_bot.py             # или: следит за игрой и запускает watch
```

## Работа 24/7

```
Windows стартует → auto_bot.py ищет Survival.exe каждые 10с
  игра открыта → watch запускается (сборы 45с + чат 15с + очереди + госпиталь)
  игра закрыта → watch остановлен, слежение продолжается
лог: %TEMP%\lastz_auto_bot.log
```

Если бот не работает: двойной клик по `bot\auto_bot.bat`.

## Полная документация

Технические детали (внутренний API игры, продвинутые команды, пайплайн
рейтинга): [README.md](README.md) (англ.) · [README.es.md](README.es.md)
(исп.).

## Автор

<p align="left"><img src="img/perfil.png" alt="Tr3w0L" width="160"></p>

**Tr3w0L** — R4 альянса OMEGA, зона #789. От сообщества — сообществу.
