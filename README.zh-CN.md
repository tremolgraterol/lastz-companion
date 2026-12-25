<p align="center">
  <img src="img/banner.jpeg" width="900" alt="lastz-companion">
</p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.fr.md">Français</a> · <a href="README.id.md">Indonesia</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.vi.md">Tiếng Việt</a> · <b>简体中文</b></p>

# lastz-companion

**《Last Z: Survival Shooter》智能副驾驶** — 日常自动化机器人、联盟管理工具与本地 LLM 聊天助手。全程通过游戏进程内实时 Lua 注入驱动：无需模拟点击、无需宏、无需 OCR。

<sub>玩家开源项目，与官方无关联。*Last Z: Survival Shooter* 为发行商商标，本仓库不包含任何游戏素材。</sub>

🌐 **支持多语言切换的文档站**：
[tremolgraterol.github.io/lastz-companion](https://tremolgraterol.github.io/lastz-companion/)

> 自动化在线游戏可能违反其服务条款（ToS）。
> 请自行承担风险 — 本项目旨在**减少重复的日常点击，并帮助联盟管理层高效维护社区**。

[![Release](https://img.shields.io/github/v/release/tremolgraterol/lastz-companion?color=blue)](https://github.com/tremolgraterol/lastz-companion/releases/latest) [![Downloads](https://img.shields.io/github/downloads/tremolgraterol/lastz-companion/total?color=brightgreen)](https://github.com/tremolgraterol/lastz-companion/releases/latest)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)

---

## 核心功能

| | |
|---|---|
| **`daily`** | 一键日常：联盟科技捐献、盟友帮助、邮件领取（18分组）、每日任务、活跃度、联盟礼物、VIP、战令、PVE、基地资源与燃料收取、雷达事件 |
| **`watch`** | 7×24 后台守护：每 45 秒处理新帮助 · 已完成雷达 · 邮件 · 礼物 · **医院分批治疗** · **自动关闭奖励弹窗** · **官方新闻与兑换码** · **来袭攻击警报**（Windows 通知 + 警报音）。队列事件驱动（<1秒）+ 60秒兜底扫描 |
| **`dashboard`** | 桌面可视化面板（`lastz-companion.exe`）：**Status**（游戏、watch、联盟、玩家、在线人数、今日VS）、**Activity**（实时在线）、**Reports**（战力、击杀、周/日贡献、总部等级、职位与 VS，支持 **ISO 周选择器**、搜索、过滤小号与从 `lastz.db` **一键导出 CSV**）、**Logs** 以及顶部 **快捷语言切换 `🌐 EN / ES / Auto`** |
| **`chatbot`** | 监控联盟聊天与 R4/R5 管理群；基于本地 LLM（`LM Studio` + `game_knowledge.md`）回答游戏问题，并自动发布每日 **VS 简报** |
| **`rank`** | 导出联盟四大榜单（战力、击杀、日/周贡献）与成员名单 — **直接读取服务器精确数据，无需 OCR**，每约 30 分钟自动存入 SQLite（`lastz.db`） |
| **`do`** | **自然语言 → 游戏内 Lua 执行。** LLM 读取已验证的内部 API 文档（`bot/game_api.md`），自动生成代码并执行 |
| **`presencia`** | 在线活跃观察器：记录成员上下线时间 → 生成联盟时区分布与活跃分析 |

<p align="center">
  <img src="img/info.jpeg" width="760" alt="lastz-companion 功能总览">
</p>

<p align="center">
  <img src="img/dashboard-status.png" width="760" alt="lastz-companion 控制面板">
</p>

## 快速开始

### 1. Windows 安装包（推荐 — 无需安装 Python）
1. 前往最新 Release 下载 [`lastz-companion-setup.exe`](https://github.com/tremolgraterol/lastz-companion/releases/latest)（或便携版 `lastz-companion.zip`）。
2. 安装后保持游戏（`Survival.exe`）开启，直接启动 **lastz-companion**。
3. 在窗口顶部使用 **`🌐 EN / ES / Auto`** 一键切换界面语言，或点击底部 **Settings** 配置聊天模式、LLM、`heal_speedup` 与 `donate_gold_cap`（零氪安全默认 **`0`** 钻石/天）。

> **杀毒软件 / SmartScreen 提示**：Frida 进程注入可能触发启发式误报。本项目全部开源可审计，详情见 [Wiki 常见问题](https://github.com/tremolgraterol/lastz-companion/wiki/FAQ)。

### 2. 从源码运行（开发者）
双击 [`install.bat`](install.bat) 自动检测安装 Python（通过 `winget`）与 `frida`：

```bash
pip install frida
cd bot
python -u lastz_agent.py daily        # 完整日常
python -u lastz_agent.py watch        # 自动守护进程
python -u dashboard.py                # 可视化面板
```

## 完整文档与 Wiki

- [Wiki（中文首页与 FAQ）](https://github.com/tremolgraterol/lastz-companion/wiki/Home.zh-CN)
- 技术参考：[README.md](README.md) (EN) · [README.es.md](README.es.md) (ES) · [`bot/game_api.md`](bot/game_api.md)

## 作者与许可

开源社区项目。开源协议：**MIT**。
