<p align="center">
  <img src="img/banner.jpeg" width="900" alt="lastz-companion">
</p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.fr.md">Français</a> · <a href="README.id.md">Indonesia</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.vi.md">Tiếng Việt</a> · <b>简体中文</b></p>

# lastz-companion

**Last Z: Survival Shooter 全能副驾驶** — 日常自动化机器人、联盟管理工具、私密科技顾问、完全隔离的跨服情报（Intel）模块与本地 LLM 聊天机器人。全部通过游戏进程内实时 Lua 注入驱动：无需模拟点击、无需宏、无需 OCR。

<sub>非官方粉丝项目。*Last Z: Survival Shooter* 为其发行商商标；本仓库不包含任何游戏素材。</sub>

🌐 **带语言切换的在线文档站**:
[tremolgraterol.github.io/lastz-companion](https://tremolgraterol.github.io/lastz-companion/)

> 自动化操作在线游戏可能违反服务条款（ToS）。
> 请自行承担风险 — 本项目旨在 **减少重复的日常点击，并帮助联盟官员（R4/R5）高效管理社区**。

[![Release](https://img.shields.io/github/v/release/tremolgraterol/lastz-companion?color=blue)](https://github.com/tremolgraterol/lastz-companion/releases/latest) [![Downloads](https://img.shields.io/github/downloads/tremolgraterol/lastz-companion/total?color=brightgreen)](https://github.com/tremolgraterol/lastz-companion/releases/latest)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)
[![PayPal](https://img.shields.io/badge/PayPal-Support-00457C?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/jagmediaserv)
[![Binance Pay](https://img.shields.io/badge/Binance_Pay-ID%20229027053-F0B90B?style=for-the-badge&logo=binance&logoColor=black)](https://app.binance.com/uni-qr/FNRs2Xz9)

---

## 核心功能

| | |
|---|---|
| **`daily`** | 一键完成全套日常：联盟科技捐献、盟友帮助、邮件领取（18个分组）、每日任务、活跃度、联盟礼物、VIP、战令、PVE、基地资源与燃料收取、雷达事件 |
| **`watch`** | 24/7 常驻守护：每 45 秒自动处理新帮助 · 完成的雷达 · 邮件 · 礼物 · **医院分批治疗（约2小时队列）** · **自动关闭奖励弹窗** · **官方公告与兑换码** · **来袭攻击警报**（Windows 通知 + 警报音）。队列事件驱动（<1秒）+ 60 秒兜底巡检 |
| **`dashboard`** | 桌面控制面板（`lastz-companion.exe`，支持 `📌` 置顶与 **`🎨` 赛季主题切换 `❄ S2 Everfrost` / `Classic`**）：**Status**（联盟 KPI `#排名/N`、实时 **今日 VS 对决**进度条 + 前 5、可点击 **联盟健康度** + 实时日志）、**Activity**（实时在线与今日/本周/总时长）、**Reports**（含 **已离盟成员** 的可点击 KPI 筛选、`Score 0–100`、`Δ战力`、`Δ击杀`、`贡献`、`VS`、双击打开 **玩家详情卡** 与 **导出 CSV**）、**Tech**（读取 21 条真实科技线的 **5 张可点击 KPI 卡片** + 进度条私密顾问 — 绝不发到聊天）、**Intel**（独立侦察 + 入盟申请审查）、**Logs**、**About** 与图形化 **Settings** |
| **`🛰 Intel`** | 基于官方 [Last Z Radar API v1](https://api.lastzradar.com/) 的 **100% 独立情报模块**（无 Frida 注入、无聊天联动、独立 SQLite 缓存 `intel_cache.db`，游戏关闭也可使用）：**S2 威胁等级（`S / A / B / C` + `★ 本服标记`）**、30 天冷缓存与 **`⚡ Competitive`**（节省约 82% 每日配额）、联盟档案（HQ 分布、兵种/阶位、4 队编组、Hive 坐标、实时地图）以及 **三源交叉入盟预审（`🧾 Applies`，100% 只读）** 与 **`⚡ Cache only (0 req)`** 零配额模式 |
| **`chatbot`** | 监听联盟频道 + R4/R5 官员频道；使用本地 LLM（`LM Studio` + `game_knowledge.md`，无 `?` 亦可多语言识别）回答游戏问题。自动发布 **每日 VS 策略提醒** + 聊天实时报表指令（`!duel`, `!vs`, `!report`, `!top`, `!nooutput`, `!loss`, `!inactive`, `!player <名字>`, `!cmds`） |
| **`rank`** | 完整获取联盟 4 大排行榜（战力、击杀、日/周贡献）+ 成员名册 — **服务端精确数据，无需 OCR**，每约 30 分钟写入 SQLite（`ranking/lastz.db`）并支持 **每周自动备份**（`ranking/backups/`） |
| **`do`** | **自然语言 → 游戏内 Lua 执行。** LLM 读取已验证的内部 API 文档（`bot/game_api.md`），自动生成代码并执行 |

<p align="center">
  <img src="img/info.jpeg" width="760" alt="lastz-companion 概览">
</p>

### 桌面控制面板（`❄ S2 Everfrost` 与 `Classic` 主题）

<p align="center">
  <img src="img/dashboard-status.png" width="840" alt="lastz-companion 控制面板 — Status">
</p>

| Reports（KPI 筛选 · Score · 增减 · VS） | Tech 顾问（21 条科技 · KPI · 进度条） |
| :---: | :---: |
| ![Reports](img/dashboard-reports.png) | ![Tech](img/dashboard-tech.png) |
| **Intel（S2 威胁分级 · 跨服侦察 · 入盟预审）** | **Activity（实时在线 · 在线时长）** |
| ![Intel](img/dashboard-intel.png) | ![Activity](img/dashboard-activity.png) |

<sub>所有截图均使用匿名演示数据。可在顶部栏一键切换 <b>❄ S2 Everfrost</b> 与 <b>Classic</b> 主题；后续新赛季只需在 <code>img/themes/</code> 中放入主题包即可，无需重新编译。</sub>

## 快速开始

### 1. Windows 安装包（推荐 — 无需安装 Python）
1. 从最新 Release 下载 [`lastz-companion-setup.exe`](https://github.com/tremolgraterol/lastz-companion/releases/latest)（或便携版 `lastz-companion.zip`）。
2. 在游戏（`Survival.exe`）运行时安装并启动 **lastz-companion**。升级时会自动保留 `config.json` 与 `ranking/lastz.db`。
3. 在顶部栏切换界面语言（**`🌐 EN / ES / Auto`**）与主题（**`🎨 S2 Everfrost / Classic`**）；在 **Settings** 中可配置聊天机器人、LLM、`heal_speedup`、`donate_gold_cap`（零氪默认 **`0`** 钻/天）、私有 **Last Z Radar API Key**（仅存于本地 `config.local.json`）及 **SQLite 数据库备份与恢复**。

> **杀毒软件 / SmartScreen 提示**：官方发布包已通过 **SignPath Authenticode 代码签名**，但因 Frida 进程注入特性，首次运行仍可能触发启发式提醒。全部源码开源可审计，详情见 [Wiki FAQ](https://github.com/tremolgraterol/lastz-companion/wiki/FAQ)。

### 2. 从源码运行（开发者）
双击 [`install.bat`](install.bat) — 自动安装 Python（若缺失则通过 `winget` 安装）与 `frida`：

```bash
pip install frida
cd bot
python -u lastz_agent.py daily        # 全套日常任务
python -u lastz_agent.py watch        # 24/7 无人值守守护
python -u dashboard.py                # 启动桌面控制面板
```

## 评分模型（Score 0–100）与 Intel 简介

- **公平评分（`0–100`）：** `Score = (产出 × 0.85) + (有效活跃 × 0.15)` — 剔除小号/农场后的百分位评分（周 VS 25、周贡献 22、`Δ击杀` 15、`Δ战力` 10、日贡献 8、4 周 VS 5）并具备 **战损保护**；挂机在线但零产出记 `0` 分。
- **Last Z Radar Intel（`🛰 Intel`）：** 在 `https://api.lastzradar.com/` 免费生成 API Key（免费版 `1,000 次/天`）并填入 **🛰 Intel → 🔑 Key**。**`⚡ Competitive`** 可节省约 82% 配额；**`🧾 Applies`** 以只读方式交叉核验游戏 + Radar + `lastz.db` 历史记录。

## 完整文档与 Wiki

- [Wiki（中文首页与 FAQ）](https://github.com/tremolgraterol/lastz-companion/wiki/Home.zh-CN)
- 完整技术参考：[README.md](README.md) (EN) · [README.es.md](README.es.md) (ES) · [Architecture](docs/ARCHITECTURE.md) · [Intel](docs/INTEL.md) · [Chatbot & Score](docs/CHATBOT_AND_SCORING.md) · [CLI](docs/CLI_AND_AUTOMATION.md) · [`bot/game_api.md`](bot/game_api.md)

## 作者与许可

开源社区项目。许可证：**GPL-3.0**。
