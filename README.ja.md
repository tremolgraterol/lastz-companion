<p align="center">
  <img src="img/banner.jpeg" width="900" alt="lastz-companion">
</p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.fr.md">Français</a> · <a href="README.id.md">Indonesia</a> · <b>日本語</b> · <a href="README.ko.md">한국어</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

**Last Z: Survival Shooter 向けの多機能コパイロット** — 日課自動化ボット、同盟管理ツール、非公開の研究アドバイザー、完全分離型のサーバー偵察（Intel）、ローカル LLM チャットボットを搭載。すべてゲームプロセス内へのライブ Lua インジェクションで動作し、クリック・マクロ・OCR は一切不要です。

<sub>非公式ファンプロジェクトです。*Last Z: Survival Shooter* は各権利者の商標であり、ゲームアセットは含まれていません。</sub>

🌐 **言語切替付きドキュメントサイト**:
[tremolgraterol.github.io/lastz-companion](https://tremolgraterol.github.io/lastz-companion/)

> オンラインゲームの自動化は利用規約（ToS）に違反する可能性があります。
> ご自身の責任でご利用ください — 本プロジェクトは **毎日の単純クリックを減らし、同盟幹部（R4/R5）の運営を支援すること** を目的としています。

[![Release](https://img.shields.io/github/v/release/tremolgraterol/lastz-companion?color=blue)](https://github.com/tremolgraterol/lastz-companion/releases/latest) [![Downloads](https://img.shields.io/github/downloads/tremolgraterol/lastz-companion/total?color=brightgreen)](https://github.com/tremolgraterol/lastz-companion/releases/latest)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)
[![PayPal](https://img.shields.io/badge/PayPal-Support-00457C?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/jagmediaserv)
[![Binance Pay](https://img.shields.io/badge/Binance_Pay-ID%20229027053-F0B90B?style=for-the-badge&logo=binance&logoColor=black)](https://app.binance.com/uni-qr/FNRs2Xz9)

---

## 主な機能

| | |
|---|---|
| **`daily`** | 日課を一括実行：同盟技術寄付、ヘルプ支援、メール（18グループ）、デイリー任務、活躍度、同盟ギフト、VIP、バトルパス、PVE、資源・燃料回収、レーダーイベント |
| **`watch`** | 24時間常駐デーモン：45秒ごとに新規ヘルプ・完了レーダー・メール・ギフト・**病院バッチ治療（約2時間枠）**・**報酬ポップアップ自動閉じ**・**公式ニュース＆ギフトコード取得**・**着弾攻撃アラート**（Windows通知＋警報音）。キューはイベント駆動（1秒未満）＋60秒補完 |
| **`dashboard`** | デスクトップ画面（`lastz-companion.exe`、`📌` 最前面固定＆**`🎨` シーズンテーマ切替 `❄ S2 Everfrost` / `Classic`**）：**Status**（同盟内 KPI `#順位/N`、本日の**VS デュエル**バー＋Top 5、クリック可能な**同盟健全度**＋ライブログ）、**Activity**（オンライン状況と本日/週間/累計時間）、**Reports**（**元メンバー**含むクリック可能 KPI フィルター、`Score 0–100`、`Δ戦力`、`Δ撃破`、`貢献`、`VS`、ダブルクリックで**プレイヤー詳細カード**＆**CSV出力**）、**Tech**（21研究ツリー対応の**5枚KPIフィルター**＆進捗バー付き非公開アドバイザー — チャット送信なし）、**Intel**（分離偵察＋加入申請チェック）、**Logs**、**About**、**Settings** |
| **`🛰 Intel`** | 公式 [Last Z Radar API v1](https://api.lastzradar.com/) 専用・**100% 分離型の偵察モジュール**（Frida 不使用、チャット連携なし、独立 SQLite キャッシュ `intel_cache.db`、ゲーム未起動でも動作）：**S2 脅威ティア（`S / A / B / C` ＋ `★ 自サーバー`）**、30日間コールドキャッシュ＆**`⚡ Competitive`**（クォータ約82%節約）、同盟ドシエ（HQ分布・兵種/Tier・4部隊・Hive座標・ライブマップ）＆ **3情報源クロス加入申請スクリーニング（`🧾 Applies`・完全読み取り専用）**＋**`⚡ Cache only (0 req)`** |
| **`chatbot`** | 同盟チャット＋R4/R5 幹部チャットを監視し、ローカル LLM（`LM Studio` + `game_knowledge.md`、`?` なしでも多言語対応）で質問に回答。**毎日の VS 戦略リマインダー**自動投稿＋チャットコマンド（`!duel`, `!vs`, `!report`, `!top`, `!nooutput`, `!loss`, `!inactive`, `!player <名前>`, `!cmds`） |
| **`rank`** | 同盟ランキング全4タブ（戦力・撃破・日/週貢献）＋メンバー一覧を **OCR なしでサーバー実値そのまま** 取得し、約30分ごとに SQLite（`ranking/lastz.db`）へ保存（**毎週自動バックアップ** `ranking/backups/` 付き） |
| **`do`** | **自然言語 → ゲーム内 Lua 実行。** LLM が検証済み API（`bot/game_api.md`）を参照してコードを生成・実行 |

<p align="center">
  <img src="img/info.jpeg" width="760" alt="lastz-companion 概要">
</p>

### デスクトップパネル（`❄ S2 Everfrost` ＆ `Classic` テーマ）

<p align="center">
  <img src="img/dashboard-status.png" width="840" alt="lastz-companion ダッシュボード — Status">
</p>

| Reports（KPI フィルター・Score・差分・VS） | Tech アドバイザー（21研究・KPI・進捗バー） |
| :---: | :---: |
| ![Reports](img/dashboard-reports.png) | ![Tech](img/dashboard-tech.png) |
| **Intel（S2 脅威ティア・競合偵察・申請審査）** | **Activity（ライブ接続状況・プレイ時間）** |
| ![Intel](img/dashboard-intel.png) | ![Activity](img/dashboard-activity.png) |

<sub>すべてのスクリーンショットは匿名化されたデモデータを使用しています。ヘッダーの <b>🎨</b> から <b>❄ S2 Everfrost</b> と <b>Classic</b> をワンクリック切替でき、将来のシーズンも <code>img/themes/</code> にフォルダを追加するだけで対応可能です。</sub>

## クイックスタート

### 1. Windows インストーラー（推奨・Python 不要）
1. 最新 Release から [`lastz-companion-setup.exe`](https://github.com/tremolgraterol/lastz-companion/releases/latest)（またはポータブル版 `lastz-companion.zip`）をダウンロードします。
2. ゲーム（`Survival.exe`）を起動した状態で **lastz-companion** を実行します。更新時も `config.json` と `ranking/lastz.db` は保持されます。
3. 上部バーで言語（**`🌐 EN / ES / Auto`**）とテーマ（**`🎨 S2 Everfrost / Classic`**）を選択し、**Settings** でチャットボット、LLM、`heal_speedup`、`donate_gold_cap`（無課金向けに初期値 **`0`** ダイヤ/日）、**Last Z Radar API Key**（ローカルの `config.local.json` のみに保存）、**SQLite バックアップ/復元**を設定できます。

> **ウイルス対策 / SmartScreen について**: 公式バイナリは **SignPath による Authenticode 署名済み** ですが、Frida インジェクションの特性上、初回起動時に警告が出る場合があります。全ソースコードは公開・監査可能です。詳細は [Wiki FAQ](https://github.com/tremolgraterol/lastz-companion/wiki/FAQ) をご覧ください。

### 2. ソースコードから実行（開発者向け）
[`install.bat`](install.bat) をダブルクリックすると、必要に応じて Python（`winget` 経由）と `frida` を自動インストールします：

```bash
pip install frida
cd bot
python -u lastz_agent.py daily        # 日課一括実行
python -u lastz_agent.py watch        # 24時間常駐デーモン
python -u dashboard.py                # デスクトップパネル起動
```

## Score 算出ロジック（0–100）＆ Intel 概要

- **公平な Score（`0–100`）：** `Score = (成果 × 0.85) + (有効活動 × 0.15)` — ファーム垢を除いたパーセンタイル評価（週間VS 25、週間貢献 22、`Δ撃破` 15、`Δ戦力` 10、日次貢献 8、4週VS 5）＋**戦闘保護**（戦闘による戦力減少を不当減点しません）。成果ゼロの放置接続は `0` 点です。
- **Last Z Radar Intel（`🛰 Intel`）：** `https://api.lastzradar.com/` で無料 API キー（`1,000 req/日` 無料）を取得し **🛰 Intel → 🔑 Key** に登録します。**`⚡ Competitive`** でクォータを約82%節約し、**`🧾 Applies`** で申請者を読み取り専用（ゲーム＋Radar＋`lastz.db`）で事前確認できます。

## 詳細ドキュメント＆Wiki

- [Wiki（日本語トップ＆FAQ）](https://github.com/tremolgraterol/lastz-companion/wiki/Home.ja)
- 詳細技術リファレンス：[README.md](README.md) (EN) · [README.es.md](README.es.md) (ES) · [Architecture](docs/ARCHITECTURE.md) · [Intel](docs/INTEL.md) · [Chatbot & Score](docs/CHATBOT_AND_SCORING.md) · [CLI](docs/CLI_AND_AUTOMATION.md) · [`bot/game_api.md`](bot/game_api.md)

## 作者＆ライセンス

オープンソース・コミュニティプロジェクト。ライセンス：**GPL-3.0**。
