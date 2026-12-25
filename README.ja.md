<p align="center">
  <img src="img/banner.jpeg" width="900" alt="lastz-companion">
</p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.fr.md">Français</a> · <a href="README.id.md">Indonesia</a> · <b>日本語</b> · <a href="README.ko.md">한국어</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

**Last Z: Survival Shooter 用のコパイロット** — 日課自動化ボット、同盟管理ツール、ローカル LLM チャットボット。ゲームプロセス内へのライブ Lua インジェクションで動作するため、クリック操作・マクロ・OCR は不要です。

<sub>ファンプロジェクト（非公式）。*Last Z: Survival Shooter* は各権利者の商標です。ゲームアセットは一切含まれていません。</sub>

🌐 **言語切替付きドキュメントサイト**:
[tremolgraterol.github.io/lastz-companion](https://tremolgraterol.github.io/lastz-companion/)

> オンラインゲームの自動化は利用規約（ToS）に違反する可能性があります。
> 自己責任でご利用ください。本プロジェクトは**毎日の単純作業を減らし、同盟幹部のコミュニティ運営を支援すること**を目的としています。

[![Release](https://img.shields.io/github/v/release/tremolgraterol/lastz-companion?color=blue)](https://github.com/tremolgraterol/lastz-companion/releases/latest) [![Downloads](https://img.shields.io/github/downloads/tremolgraterol/lastz-companion/total?color=brightgreen)](https://github.com/tremolgraterol/lastz-companion/releases/latest)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)

---

## 主な機能

| | |
|---|---|
| **`daily`** | 日課を一括実行：同盟技術寄付、ヘルプ、メール（18グループ）、デイリークエスト、活躍度、同盟ギフト、VIP、バトルパス、PVE、資源・燃料回収、レーダーイベント |
| **`watch`** | 24時間常駐デーモン：45秒ごとにヘルプ・完了レーダー・メール・ギフト・**病院の分割治療**・**報酬ポップアップ自動閉じ**・**公式ニュース＆ギフトコード通知**・**襲撃アラート**（Windows通知＋警告音）。キューはイベント駆動（1秒未満）＋60秒バックアップ |
| **`dashboard`** | デスクトップパネル（`lastz-companion.exe`）：**Status**（ゲーム・watch・同盟・プレイヤー・オンライン人数・本日のVS）、**Activity**（リアルタイム接続状況）、**Reports**（戦力・撃破数・週間/日間貢献・HQ・階級・VS を **ISO週セレクター**・検索・ファーム除外・**CSV出力**付きで `lastz.db` から表示）、**Logs**、および上部の **言語切替 `🌐 EN / ES / Auto`** |
| **`chatbot`** | 同盟チャット＋R4/R5幹部チャットを監視し、ローカル LLM（`LM Studio` + `game_knowledge.md`）でゲーム質問に回答。毎日の **VS ブリーフィング**を自動投稿 |
| **`rank`** | 同盟ランキング4種（戦力・撃破・日間/週間貢献）＋メンバー一覧を **OCRなしの正確なサーバーデータ**で取得し、約30分ごとに SQLite（`lastz.db`）へ自動保存 |
| **`do`** | **自然言語 → ゲーム内 Lua 実行。** LLM が内部APIドキュメント（`bot/game_api.md`）を参照してコードを生成・実行 |
| **`presencia`** | オンライン監視：誰がいつ接続しているかを記録し、同盟のタイムゾーン分布と活動時間帯を可視化 |

<p align="center">
  <img src="img/info.jpeg" width="760" alt="lastz-companion 概要">
</p>

<p align="center">
  <img src="img/dashboard-status.png" width="760" alt="lastz-companion ダッシュボード">
</p>

## クイックスタート

### 1. Windows インストーラー（推奨・Python 不要）
1. 最新リリースから [`lastz-companion-setup.exe`](https://github.com/tremolgraterol/lastz-companion/releases/latest)（またはポータブル版 `lastz-companion.zip`）をダウンロードします。
2. インストール後、ゲーム（`Survival.exe`）を起動した状態で **lastz-companion** を開きます。
3. 画面上部の **`🌐 EN / ES / Auto`** でUI言語を1クリック切替、下部の **Settings** でチャットボット・LLM・`heal_speedup`・`donate_gold_cap`（無課金向けに初期値 **`0`** ダイヤ/日）を設定できます。

> **ウイルス対策ソフト / SmartScreen について**: Frida によるプロセス接続はヒューリスティック検出で警告が出る場合があります。全ソースコードは公開・監査可能です。詳細は [Wiki FAQ](https://github.com/tremolgraterol/lastz-companion/wiki/FAQ) をご覧ください。

### 2. ソースから実行（開発者向け）
[`install.bat`](install.bat) をダブルクリックすると、Python（未導入なら `winget` で自動導入）と `frida` をセットアップします：

```bash
pip install frida
cd bot
python -u lastz_agent.py daily        # 日課を一括実行
python -u lastz_agent.py watch        # 常駐デーモン
python -u dashboard.py                # ダッシュボード起動
```

## 詳細ドキュメント・Wiki

- [Wiki（日本語トップ＆FAQ）](https://github.com/tremolgraterol/lastz-companion/wiki/Home.ja)
- 技術リファレンス: [README.md](README.md) (EN) · [README.es.md](README.es.md) (ES) · [`bot/game_api.md`](bot/game_api.md)

## 作者・ライセンス

オープンソースコミュニティプロジェクト。ライセンス：**MIT**。
