# Last Z — 内部 Lua API

クライアントの Lua 表面のための自動化用リファレンスです。
**ここにある全てのドキュメントは実際のゲームで確認済み** — 各メッセージとフィールドは、観測された成功した呼び出しやキャプチャされた実際のトラフィックから取得されています。

> **ステータスの慣約:** ✅ リアルタイム検証済み · ⚠️ 部分的/既知の罠 · ❌ 動作しない

## コンテンツ

- [1. 輸送とサンドボックス](#1-輸送とサンドボックス)
- [2. サーバーへのメッセージ送信](#2-サーバーへのメッセージ送信)
- [3. アライアンス](#3-アライアンス)
- [4. メール V4](#4-メール-v4)
- [5. レーダー](#5-レーダー)
- [6. 病院](#6-病院)
- [7. チャット](#7-チャット)
- [8. メンバーとランキング](#8-メンバーとランキング)
- [9. 日次クラーム](#9-日次クラーム)
- [10. UIManager](#10-uimanager)
- [11. パターンとテクニック](#11-パターンとテクニック)

---

## 1. 輸送とサンドボックス

注入されたコードは、**メインスレッド **(UpdateBeat)として **Lua 5.3 チャンク**として実行されます。サンドボックスのルール：

| ルール | 詳細 |
|-------|---------|
| リターン | チャンクは`return <string>`で終了する必要があります — この値がオーケストレーターに返されます |
| エラー | サービス/CS/managers に呼び出す際は、常に `pcall` で囲む必要があります |
| `load` | ✅ 存在します |
| `loadstring` | ❌ 存在しません |
| `CS.System.IO.File.WriteAllText` | ❌クラッシュします（AOT ビルドでストリップ処理済み）— Lua からファイルを書くことはできません |

**有用なグローバル変数**: `DataCenter`, `SFSNetwork`, `MsgDefines`, `ChatInterface`,
`ChatManager2`, `UIManager`, `UIWindowNames`, `EventManager`, `SFSArray`,
`SFSObject`, `MailInternalGroup`, `DetectEventState`, `DetectEventTypeSpecial`,
`NewQueueType`。

---

## 2. サーバーへのメッセージ送信

```lua
local ok, err = pcall(SFSNetwork.SendMessage, MsgDefines.<NOMBRE>, <params...>)
```

- `params` は、各メッセージクラスの `OnCreate` に従って**位置指定引数**です。
- メッセージが内部的に `SFSArray` を作成する場合は、手書きで作成した `SFSArray` ではなく、**Lua テーブル**を渡してください。
- または、`MsgDefines` のエントリが存在する場合と同等の、メッセージ名の**生文字列**（`'hospital.cure'`, `'queue.finish'` など）も受け付けます。
- `pcall` はメッセージが送信された場合`true` を返しますが — サーバーがそれを処理したことを**保証するわけではありません**（拒否はサイレントです）。常に効果を確認するために、対応するマネージャーを読み取る必要があります。
## 3. アライアンス

### 3.1 `AllianceScienceDataManager` — テクノロジーの寄付

**ステータス**

| フィールド | 意味 |
|------------|------|
| `useNum` | 今日の残りの寄付回数 |
| `maxNum` | 日課上限 (=20) |
| `recommendId` | R4/R5 で ★ マークされたテクノロジーの ID — `alScienceList[id].star==1` を指す |
| `refreshTimeBlock` | 1080000 ms (~18 分) — 各リロードの再充填間隔 |
| `timePoint` | 次の再充填ティックのタイムスタンプ |
| `alScienceList` | `id → {scienceId, curLevel, state, star, currentPro, needPro, resNum, research_consume}`; `state=1` は研究中、`star=1` は推奨技術 |

ID: `2xx` = 戦闘タブ · `1xx`/`3xx` = その他のタブ。
`2060100` = **修理キット**（戦闘 — 2026 年 12 月推奨）。

**アクション** ✅ `SFSNetwork.SendMessage(MsgDefines.AlScienceDonate, sci.recommendId)`

**経済効果** — リアルタイムで計測:

| アクション | `accPoint` (ショップ通貨) | `alliancePoint` (アライアンスプール) |
|-----------|:---:|:---:|
| テクノロジー寄付 | 変化なし | 増加 (+268k が観測された) |
| 味方への支援 | 変化なし | — |
| プレゼントの受け取り | **増加** — 既知の唯一の出所 | — |

### 3.2 `AllianceHelpDataManager` — ヘルプ

**ステータス**

| フィールド | 意味 |
|------------|------|
| `otherHelpInfoList` | `uuid → {helpId(GUID str), name, nowCount, maxCount, helpType, stats}` — あなたが支援できるもの |
| `myHelpInfoList` | あなたの申請 — 自己支援不可 |
| `helpNum` | 今日の残りのヘルプ回数 |
| `todayHelpPoint` | 今日ヘルプポイント (上限 1000) |

**アクション**

| メッセージ | ステータス | 備考 |
|-----------|--------|------|
| `AllianceRenderHelp` + `helpId` | ✅ | ボタンの実際のフロー — `otherHelpInfoList` を空にする |
| `getmetatable(m).__index.OnHelpAll(m)` | ✅ | 「全員支援」ボタンの実際のハンドラー |
| `AlHelpAll` | ❌ | プレミアム自動ヘルプ — 月間カードがないと効果なし |

### 3.3 `AllianceGiftDataManager` — プレゼント

| フィールド | 意味 |
|------------|------|
| `giftNum` | 未開封のプレゼント数 |
| `giftInfoList`, `curLevel`, `curExp` | 詳細と進捗状況 |

✅ `AllianceReceiveAllGift` — すべてを開く (`giftNum → 0`)。 **`accPoint` の出所。**

### 3.4 `AllianceShopDataManager` — ショップ通貨

| フィールド | 意味 |
|------------|------|
| `accPoint` | アライアンスショップ通貨の所持残高 (例: 8 時間シールド = 810) |
| `alliancePoint` | アライアンスポイントプール |
| `allianceBagList` | 販売中のアイテム (`id`, `price`) |

---
## 4. メール V4

⚠️ `MailDataManager.mailList` は**レガシー**です — 空になっています。使用しないでください。

メールは**グループ**（`_G.MailInternalGroup`）に格納されています：

| gid | グループ名 | gid | グループ名 |
|-----|------------|-----|------------|
| 1 | system | 10 | battle |
| 2 | report | 11 | blackKnight |
| 3 | gather | 12 | expedDuel |
| 4 | alliance | 13/14 | trucks |
| 5 | favor | 15 | Activity |
| 6 | scout | 16 | Season |
| 7/8 | resSupport | 17 | Recharge |
| 9 | monsterReward | 18 | DestroyBuild |

**構造** — `DataCenter.MailFacade._groupManager:GetGroup(gid)` →
`g.mails`/`g.mailDict` (`uid → mail`)；`mail.rewardStatus == 0` は未受け取り。
`g.unreadCount` = 未読数（重いスキャン処理前の軽量ゲート）。

**ボタンの全受取実装** ✅ （確認済み：18 グループ、736 メール、未受け取り 0）：

```lua
local rm = DataCenter.MailFacade._rewardManager
local rmt = getmetatable(rm).__index
pcall(rmt.SetAllReward, rm, true)
for gid = 1, 18 do pcall(rmt.ReadAndRewardGroup, rm, gid) end
```

- バッチ手動処理：`MailFacade._commandSender.SendRewardBatch(cs, {uid,...})`
- リスト更新：`MailGetMutiV4, 0, 50, '0'`
## 5. ラダー (Radar)

### `RadarCenterDataManager`

**状態** — `events` (`uuid → event`):

| フィールド | 意味 |
|------------|------|
| `uuid` | 64 ビット整数 - そのまま渡すこと。決して再パースしないこと |
| `eventId`, `pointId`, `relatedUuid` | ID |
| `state` | 次の enum を参照のこと |
| `startTime`, `endTime` | イベントの時間窓 |
| `rewardList` | 報酬 |
| `completeByHelper` | 味方によって完了されたもの |

`_G.DetectEventState`: `0`=進行中 · `1`=FINISHED（回収可能） ·
`2`=REWARDED · `3`=EXPIRED · `4`=HIDDEN.

**アクション**

| メッセージ | 状態 | 備考 |
|------------|--------|------|
| `BatchDetectEventRewardReceive` + `{uuid,...}` | ✅ | UUID の Lua テーブル — メッセージは SFSArray を生成する |
| `DetectEventRewardReceive` + `uuid` | ✅ | 個々の回収 |
| `AutoFinishDetectEvent` | ❌ | 効果なし（月間カード） |
| `DetectInfoGetMessage` | ✅ | イベントの更新 |
| `detect.event.help.start`/`end` + `uuid` | ✅ | 味方の支援（type=19）、両方とも連続して送信する |

`DetectEventTemplateManager.detectEventTemplateDic[eventId]` → `.type`:
`19`=味方の支援 · `21`=ワールドイベント（行進） · `22`=NPC（行進
target=47）。

### 5.1 ラダーからのワールドイベント行進 — `world.march.formation.new` (sniffer)

完全なワイヤーキャプチャ（ラダーフロー → イベント → 「移動」→「攻撃」→
編成 → 「行進」）:

```
world.march.formation.new <formationUuid> <target> <targetUid>
    '<srcPoint>;<dstPoint>' 0 -1 true <formationParam:SFSObject>
    789 -1 false -1 false 0
```

| 引数 | 値 | 備考 |
|-----|-------|------|
| 1 `formationUuid` | int64 | 行進する編成 |
| 2 `target` | `2`=リソース / `47`=NPC | `47`=ATTACK_NPC_CITY (type=22) |
| 3 `targetUid` | `0` / `e.relatedUuid` | ラダーイベントの relatedUuid |
| 4 `path` | `'342327;318316'` | `world_main_pos`; `イベント.pointId` |
| 8 `autoBackHome` | `true` | 単独で帰還 |
| 9 `formationParam` | `SFSObject` | 次のスキーマを参照のこと |
| 10 `targetServer` | `789` | ワールドのサーバー |

`formationParam` (dataHolder) — `SFSObject.New()` で構築される:

```lua
fp:PutSFSArray('formations', <3 つの dataHolders の SFSArray>)
fp:PutSFSArray('heroInfos',   <編成する編成の SFSArray>)
fp:PutLong('uuid',  formationUuid)
fp:PutLong('power', FormationUtil.GetFormationPowerByUuid(uuid))
```

各編成 dataHolder（`user.save.formation.temp.hero` と同じ形式）は：
`{heroInfos=<{heroUuid=long,index=int} の SFSArray>, uuid=<long>, power=<long>}` —
**heroInfos はヒーローです** (`{heroUuid, index}`)、兵士ではありません。兵士は送信されず、サーバーは既に保存された編成の構成を把握しています。

データ：`ArmyFormationDataManager:GetOneArmyInfoByIndex(1..3)` →
`ArmyFormationInfo{uuid,index,heroes={heroUuid=index},soldiers={id=n},
state(0=free),ownerUid,overlordUuid,maxNum}`。自陣営の都市:
`LuaEntry.Player.world_main_pos` (int、例：342327)。

ヘルパー（装填済み）: `_G.__march_send(fid, dstPoint, target, targetUid)` —
実在の「戦闘」イベントについての確認が待っています。

---
## 6. 病院

**`SFSNetwork.SendMessage` スニッファー**で発見された形式（[§11](#11-patrones-y-técnicas) を参照）— サーバーが実際の形式をキャプチャする前に、~15 つのブラインド形式を沈黙して無視していた。

### 6.1 ステータス — `DataCenter.HospitalManager`

| フィールド/メソッド | 意味 |
|--------------------|------|
| `IsHaveInjuredSolider()` | 病院に負傷者がいるか |
| `GetHospitalCount()` / `GetHospitalMaxCount()` | 占拠数 / 容量 |
| `allHospital` | `armyId → {dead=治療待ち，heal=治療中}` |
| `CheckSendFinish()` | 徴収サイクルが待機状態か？ |
| `helpNum` | 現在のカンパニー未対応の支援数 |

### 6.2 キュー — `QueueDataManager:GetQueueByType(NewQueueType.Hospital)` (type=3)

| フィールド | 意味 |
|-----------|------|
| `uuid` | **メッセージで使用されるもの** |
| `funcUuid` | ⚠️ 別の uuid — メッセージには使用しないこと |
| `isHelped` | 0/1 — このキューに対して同盟からの支援リクエストが行われたか |
| `IsEnd()` | キュー終了、徴収待機 |
| `startTime`, `endTime` | 持続時間（カンパニー 100/32/42 には天然で~2h） |
| `state`, `qid`, `type` | キューのメタデータ |

### 6.3 実際のフロー（UI の「治す」ボタンを押した時にキャプチャされたもの）

| # | メッセージ | パラメータ | 効果 |
|---|-----------|-----------|------|
| 1 | `hospital.cure` | `{arr={[armyId]=healNum,...}, gold=0}` | キューにカンパニーを追加 — `arr` は**id→num のマップ**であり、オブジェクト配列ではない |
| 2 | `al.call.help` | `q.uuid, 1, q.type, q.itemId` | キューに対する同盟からの支援リクエストを行う |
| 3 | `queue.ccd.m.new` | `{isGold=0, qUUID=q.uuid, itemIDs='200241;6'}` | アイテムでキューを加速 — ✅ ボットで使用されている |
| 4 | `queue.finish` | `{uuid=q.uuid}` | 終了したキューを徴収する |

**支援リクエストのための最良の経路**（「握手」ボタン）✅ —
`AllianceHelpDataManager.SendCallHelp(m, uuid, helpType, itemId)` via
`getmetatable(m).__index`: 内部で `AllianceHelpType` をディスパッチする（`Building=0, Queue=1, FIX_BUILDING=2, None=-1`）。キューの場合、`q.uuid, 1, q.type…` を使用し、病院にのみ貼り付いていた生々しい `al.call.help` コマンドを修正する。`GetAllQueue()` を反復させ、`state==2` および `isHelped==0`（かつ `funcUuid ~= 0` — 空のスロットは除外）をフィルタする。

⚠️ 生々しい `al.call.help`: `PutLong uuid, PutInt type(=1 Queue), PutInt qType, PutUtfString itemId` — `itemId` はキューのフィールド（歩兵では `'107107;140;0'`）であり、定数 `'1;0'` ではない。

⚠️ **主要な落とし穴**: `uuid` ≠ `funcUuid`。メッセージ 2-4 は `uuid` を使用する。`funcUuid` を送信すると沈黙して失敗する。

### 6.4 キューのプッシュ — イベントによる反応

キューのプッシュは `SFSNetwork.HandleMessage` → `MsgDefines.<Nombre>.HandleMessage` → マネージャーのメソッド経由で届く：

| プッシュ | `QueueDataManager` のハンドラー | 意味 |
|---------|-------------------------------|------|
| `push.queue.update` | `QueueFinishHandle` | キューが**終了**した → 徴収待機 |
| `push.queue.add` | `UpdateQueueData` | 新しいキューが作成された（`isHelped=0` で表示される） |
| `push.queue.del` | `DeleteQueueByUuid` | キューが削除された（徴収後） |
`watch` はフック（`LUA_HOOK_QUEUES`, `_G.__qhook_v1`）をインストールし、これを `QueueFinishHandle` および `UpdateQueueData` でラップします。元の関数を実呼出した後、`__queue_onchange` を実行します。これは各キューの `IsEnd`（`queue.finish`）を読み込み、ホスピタルバッチをキューに追加し、`isHelped==0` のキューで支援を要求（`SendCallHelp`）します。完全なチェーンでは「取得→治療→支援要請」までが1秒未満で完了し、ポーリングは不要です。

⚠️ **重複防止は必須** (`_G.__fin_sent`/`__help_sent` を UUID で管理)：キューは `IsEnd` および `isHelped==0` であるままにされ、サーバーが処理するまで続きます。重複防止を行わないと、各プッシュでメッセージが再送信されてしまいます。フックでカバーされていないケースでは、ログイン前ですでに終了したキューは `get.*` レスポンス経由で到着しますが、プッシュ経由ではありません。これらはバックアップスキャン（`LUA_WATCH_QUEUES`、60 秒おき）が処理します。

### 6.5 コマンド

```bash
python -u lastz_agent.py heal
```

ロジック (`LUA_HEAL`)：`IsEnd` の場合キューを取得し、`heal==0` の軍隊ごとに `{107207=100, 107107=32, 107007=42}` のバッチで `arr` を構築し、`hospital.cure` を送信します。その後、キューを再読み込みし、`al.call.help` を送信します。`watch` ではプッシュフック（§6.4）がサイクルを発火させ、60 秒スキャンはバックアップとして機能します。`isHelped` がない場合でも新しいバッチがない場合も、キューがあれば要求します。

### 6.6 キュー高速化 — `queue.ccd.m.new` ✅ (sniffer)

UI は `{isGold=0, qUUID=<uuid>, itemIDs='<id>;<n>'}` を送信し、1 つの送信で id;n のペアを処理します。ボットは治療にこれを適用（`_G.__su_apply`, `LUA_SU_FN`）します。インベントリは `ItemData.ItemInfos`（フィールド `count`）、アイテムごとの時間は `ItemTemplateManager:GetItemTemplate(id).para1`（`'5;m'`, `'8;h'`, `'1;d'`）、そして **カテゴリは `type2`** です。

| type2 | ファミリー | 表記名 |
|-------|---------|----------------|
| 1 | 200200-207 | 1m→5d |
| 3 | 200230-235 | 1m→8h |
| 4 | 200240-246 | 1m→8h — **治療**（ライブで検証済み）|
| 6 | 200220-227 | 1m→5d |
| 7 | 200210-217 | 1m→5d |

⚠️ **サーバーは type2 に適用できない場合、サイレントで却下します**（確認済み：type2=3 をホスピタルキューに送信しても OK だが効果なし、アイテムは保持される）。各キュータイプに対して sniffer でキャプチャされた type2 のみを使用してください。

グリーディアルゴリズム：大きい→小さい順に処理し、`floor(rest/sec)` を計算します。残りが 90 秒未満の場合は使用しないが、小さなアイテムで終了させる場合を除く。
**重複防止 `_G.__su_sent` は `uuid→endTime` で管理（UUID のみではない）**：サーバーは各アイテム後に `endTime` を減少させるため、スキャンはステータスが進行する際にのみ再適用します。「true」をマークすると、1 回目のパス後にキューが永久にブロックされてしまいます（バグ 20-dic: 残り約 2 時間のキューが再び高速化されなかった）。送信 **前** にマークすることで、プッシュが来るまでの間に二重使用を防ぎます。ゲート：config.json の `heal_speedup`（デフォルト true）。確認済み：1 回のパスで 15 アイテム消費し、`endTime` が -44min 減少。

⚠️ **ItemInfos はスロット内部キーでインデックスされ、itemId ではなく** — `ItemInfos[200240]` はアイテムが存在しても nil を返します。イテレータして `info.itemId` および `info.count` を読み取ってください。キュー：実際の辞書は `QueueDataManager.queueDic` で（`queueList` は存在せず、スキャンは `GetAllQueue()` を使用）。
**ソースファイル** — `lua_all/slg/HospitalManager.luac`, `net/HospitalCureMessage.luac`（`OnCreate` で `param` を `pairs` 反復処理し、→ `PutUtfString armyId` + `PutInt healNum` + `gold`/`hospitalType`/`itemIDs`）、`ui_other_5/UIHospitalView.luac`（`DOHospitalCure`, 「治す」ボタン）、`ui_other_5/UIHospitalCtrl.luac`。

---

## 7. チャット

### `ChatInterface` / `ChatManager2`

**読み取り** ✅ `ChatInterface.getRoomData(rid).msgs` → `seqId`, `senderName`, `msg`, `serverTime`。

**ルームID**

| サラ | アクセス方法 |
|------|--------|
| アライアンス | `ChatInterface.getAllianceRoomId()` |
| 大将・副将 R4/R5 | `ChatManager2.Instance.Room.r4r5RoomId` |
| その他 | `countryRoomId`, `strongKingdomRoomId`, `crossServerRoomId`, `svsRoomId`, `seasonRoomId`, `momentRoomId`, `dragonRoomId`（`ChatManager2.Instance.Room` 内） |

**送信** ✅（確認済み — `true` を返す）：

```lua
local mgr = ChatInterface.getRoomMgr(rid)
local m = mgr:CreateChatMessage({})
m.msg = 'テキスト'  m.roomId = rid  m.media = ''
ChatManager2.Instance.Ctrl:OnChatSendMsg(m)
```

⚠️ チャットには `EventManager:Broadcast` を使用しないでください — メッセンジャーは UI が登録されている場合にのみ存在します。

---

## 8. メンバーとランキング

### `AllianceMemberDataManager`

`allianceMembers`（`uid → member`）：

| フィールド | 意味 |
|-------|-------------|
| `name`, `rank` (1–5) | アイデンティティ |
| `power`, `mainCityLv`, `armyKill` | メトリクス |
| `online`, `offLineTime` | オンラインステータス |
| `uid`, `curServerId`, `joinTime` | 識別子 |

その他：`r4orR5List`（count）、`alliancePositionDic`。

**貢献度ランキング** ✅ — `DailyAllianceDonaterRank` / `WeekAllianceDonaterRank` → `donaterRankList` に格納されます。
# 9. Daily Claims（日次請求）

全員 ✅ は `SFSNetwork.SendMessage(MsgDefines.X)` パラメータなしで送信します：

| メッセージ | 請求項目 |
|------------|----------|
| `DailyQuestGetAllReward` | 日次クエスト |
| `TaskRewardGetDayAct` | アクティビティポイント |
| `VipGetEveryDayReward` | VIP 日次ギフト |
| `ReceiveBattlePassAllReward` | バトルパス |
| `PveTaskRewardGetAll` | PvE タスク報酬 |

**関連状態：**

- `VIPManager.vipinfo` → `everyDayReward`（1=利用可能）、`vipLv`
- `DailyTaskManager` → `dailyQuestTasks`, `DailyQuestGetAllTaskReward`
- `TaskManager` → `GetCanReceivedMainList()`, `GetCanReceivedList`（state=1）
- `BuildManager:UseNewResBatchCollect()` → bool — 集積バブルを回収 ✅
- `ItemManager`, `ArenaManager`, `HeroBountyDataManager`（`StartHeroBountyTask`）, `MonthCardNewManager`

### 9.0 集計報酬 — `gather.collect.reward` ✅ (sniffer)

終了した集計マージンは、請求可能な報酬を累積します。
UI は `gather.collect.reward <array-lua of uuids>`（全ての未処理項目を含む単一の送信 — 33 の UUID でキャッチされた例）を送信します。

ソース：`CollectRewardDataManager.collectRewardList`（`uuid → obj`）。
請求：リストの UUID を取り出して、配列付きで送信する。

```lua
local gu = {}
for u in pairs(DataCenter.CollectRewardDataManager.collectRewardList or {}) do
  gu[#gu+1] = u
end
if #gu > 0 then
  SFSNetwork.SendMessage('gather.collect.reward', gu)
end
```

Watch は 45s に 1 回請求し（`gather` を発行）、同様にキャッチされたもの：
`add.like <playerUid> <tipo>`（プロフィールのいいね — 自動化せず、日次の明らかなゲートなし）。

### 9.1 ヒーロー効果スキル燃料/スキル — `HeroEffectSkillManager` ✅

建物上のバブルをタップした際に sniffer でキャッチ：
`use.hero.effect.skill <effectId> <num>`（例：`30301 100.0` = 燃料）。

| `dataDict[effectId]` のフィールド | 意味 |
|----------------------------------|------|
| `heroId`, `skillId` | オーナーヒーローとそのスキル |
| `num` | 請求可能な数 — **num>0 = 未請求あり** |
| `rest` (`GetRestNum`) | 残り使用回数 |
| `time` | 最終使用タイムスタンプ |
| `costNum` | 常に `INT_MAX`（実際のコストなし） |

```lua
local m = DataCenter.HeroEffectSkillManager
for id, d in pairs(m.dataDict) do
  if m:CanUse(id) and (tonumber(d.num) or 0) > 0 then
    pcall(function() m:Use(id) end)   -- インベントリを確認し、送信のみを実行
  end
end
```

⚠️ `num=0` で `CanUse=true` の場合 = バッフは既にアクティブ — `m:Use` は送信するが、サーバー側で無視される（rest が減らない）。`num>0` でフィルタするか、Watch からはティックごとに空送信をスパムさせる。

### 9.2 タスク — 「全請求」ボタン ✅ (sniffer)

実際のボタンを押すと **`DailyQuestGetAllReward`**
(`receive.daily.task.and.stage.reward`) が送信され、日次クエストとステージ報酬の両方を単一の送信で処理し、パラメータなしです。サーバーからは `push.task.complete`, `push.achievement.update` と報酬が返されます。

ローカルゲート（安易に実行しない）：
`DailyTaskManager.dailyQuestTasks` → `state==1` = 請求可能,
`0`=進行中, `2`=回収済み。
⚠️ **罠**: `TaskManager.ReceiveOneTask(id)`（`GetCanReceivedMainList`/`GetCanReceivedList` を介して）は、**サーバー上で受け取り処理を完了させない** — サーバーのリストから ID をクライアントのリストへ移動するだけである（送信されるのはキャッシュされた参照であり、これを追跡できない）。確認済み：このように「受け取られた」とみなされたタスクは、サーバー側では引き続き待機状態になっていた。`DailyQuestGetAllReward` を使用すること。
`TaskRewardGetDayAct` (`task.reward.get.day.act`) = アクティビティポイントのマイルストーン — 同じパネルで別々に送信する。

---

## 10. UIManager

- `UIManager.Instance`（`GetInstance` の代わりに）。`getmetatable(um).__index` を介してメソッド：`GetWindow(name)` → win|nil、`DestroyWindow(name)`、`GetWindowConfig`。
- `_G.UIWindowNames` — 名前→名前の enum。
- **開いている**ウィンドウ = `um.windows` ディクショナリ（名前 → {Name, PrefabPath, State}）。「その他ウィンドウスタック」`um.windowsConfig` はセッションに登録されたもの；`otherWindowStack`/`windowStack` は内部スタック。
- クエスト受取後の「取得済み報酬」モーダルは **`UICommonRewardPopUp`**（Lua 側に 97 の参照がある — これを開くビューが多数ある）。確認された他の名前：`UIPresentGetRewardView`, `UIGiftPackageRewardGet`, `UIRewardBox`, `*RewardGet`, `*ResultPanel`, `*PopUp`, `*Success*`。
- 閉じる — パターンに基づいて汎用的に（固定リストでは不十分）：
  ```lua
  local keep = {UIAlarm=1, UINoticeTips=1, MainUI_SU=1, -- + base UI
    UIMultiLanguageFloatingBall=1, TouchScreenEffect=1,
    UIWorldBlackTile=1, UIMainMiniMap=1, UIWorldPoint=1,
    UICommonMessageBar=1, UIChatNew=1}
  for name,w in pairs(um.windows) do
    local s = tostring(name)
    if not keep[s] and (s:match('Reward') or s:match('PopUp')
       or s:match('Result') or s:match('Award') or s:match('Gain')
       or s:match('Success') or s:match('Get')) then
      pcall(mt.DestroyWindow, um, s)
    end
  end
  ```
- ⚠️ **タイミング**: モーダルは、あなたの `SendMessage` に対するサーバーからの非同期**応答**で開かれる — 同期の送信処理内でディスミッスを発行すると、ポップアップが存在する前に実行されるため（常に 0 を閉じてしまった）。別の手順として閉じる（約 2s 後 または 次のティックに）。
- ⚠️ 病院/修理: `UI_SUBuildRepair`, `UIHospitalView`, `UIHospitalMainView` は、ウィンドウが開かれている場合でも `otherWindows` に nil を返す — リスト登録された実名が同定できない。ビュー自体は `UIHospitalView` (`DOHospitalCure`) + `UIHospitalCtrl` で存在する。ウィンドウオブジェクトの位置を特定するには、パネルを開いた状態で `UIManager.Instance.otherWindows` を列挙すること。

---
## 11. パターンと技術

### メソッドへのアクセス

```lua
getmetatable(m).__index.NombreMetodo   -- クラス上のメソッド
m:Metodo()                             -- インスタンス上に存在する場合のメソッド
```

### 一般的なルール

- **int64**: UUID は正確な Lua 整数 (`math.type=='integer'`) です — 直接渡してください。再パースやフォーマットは絶対に避けてください。
- セーフなイテレーション: `for k,v in pairs(t or {})`。
- 存在チェック: `local ok,e = pcall(m.Metodo, m, args)` で実行し、エラーが発生した場合は `e` を報告してください。
- `SendMessage` の戻り値（増加する seq-id）は サーバーからの確認ではありません — マネージャーを読み取って実際のエフェクトを必ず確認してください。

### メッセージスニッファ (`_G.__sniff_log`)

メッセージがエラーなしで送信されましたが、サーバー側で無視された場合、UI 内の `SendMessage` をラップして実際に送出されたメッセージをキャプチャします。

```lua
_G.__sniff_log = {}
_G.__sniff_pat = 'march|formation|detect'   -- ダンプ対象のフィルタパターン
local orig = SFSNetwork.SendMessage
_G.__sniff_orig = orig
local function deep(x, d)                    -- 再帰的なダンプ関数
  if d<=0 or type(x)~='table' then return tostring(x):sub(1,22) end
  if x.ToLuaTable then                       -- SFSObject/SFSArray → テーブルへ変換
    local ok,t = pcall(function() return x:ToLuaTable() end)
    if ok then x = t end
  end
  local s = ''
  for k,v in pairs(x) do
    s = s..' '..tostring(k)..'='
    if type(v)=='table' then s = s..'{'..deep(v,d-1)..'}'
    else s = s..tostring(v):sub(1,22) end
  end
  return s
end
SFSNetwork.SendMessage = function(md, ...)   -- ¡DOT call! md は文字列名
  local a = {...}
  pcall(function()
    local line = '1:'..tostring(md)
    for i,v in ipairs(a) do
      line = line..' '..(i+1)..':'..tostring(v):sub(1,160)
    end
    local L = _G.__sniff_log
    L[#L+1] = line
    if #L > 60 then table.remove(L,1) end
    if tostring(md):match(_G.__sniff_pat or '') then   -- 詳細ダンプ
      local out = tostring(md)..' |'
      for i,v in ipairs(a) do out = out..i..':{'..deep(v,8)..'} ' end
      _G.__march_dump4 = (_G.__march_dump4 or '')..'\n'..out
    end
  end)
  return orig(md, ...)
end
```

1. `exec` でインストール（ログアウトしても `_G` に保持されます）。
2. UI で手動でアクションを実行します。
3. 通常のログを読むには: `exec "return table.concat(_G.__sniff_log,' | ')"` を使用し、詳細なダンプを確認するには: `exec "return _G.__march_dump4"` を使用します。
4. フィルタパターンをホットリロードで変更できます:
   `exec "_G.__sniff_pat='queue|alliance'"` （または `'.'` で全てを監視）。
**学習された落とし穴（20-12）：**
- `SendMessage` は **DOT-call** です：シグネチャは `function(md, ...)` で、`md` はメッセージ名の文字列です。**NO `function(self, md, ...)`** とするものではありません（`self` がメソッド自体の名前となり、`md` の位置がずれてしまい → `md==...` などのチェックが決して一致しなくなります）。
- `pcall(function() ... end)` 内部の `{...}` は **コンパイルエラー** です（沈黙する）（`...` はネストされた関数を超えては行けないため）→ `load()` が失敗し、リスナーは反応しません。代わりに、pcall の前に `local a={...}` とキャプチャしてください。
- `MsgDefines.X` は **文字列** です（`'world.march.formation.new'` など）、オブジェクトではありません — 複数の名前は存在していません（例：`MsgDefines.GetDetectInfo`=nil ですが、送信 `'get.detect.info'` は機能します）。
- `SFSObject`/`SFSArray` は `.New()`、`PutLong`/`PutInt`/`PutUtfString`/`PutSFSArray`/`PutSFSObject`、`AddSFSObject` および検査用の `ToLuaTable()` を持つクラスです（`PutLuaArray` はネストされたテーブルを変換しないため、これを破棄します。手動で `New()`+`AddSFSObject` を使って構築してください）。
- `SendMessage` 上の各ラッパーは前のラッパーをアップバリューとしてキャプチャしています — `debug.getupvalue(func, n)` を使うことで埋め込まれた `orig` を抽出し、リセットなしで（ラッパー → orig の）きれいな文字列を再構築できます。

一方の `print` は、ゲームにエージェントがアタッチされている間だけ db 経由で到達します — そのため、内容が `_G` のバッファにあります。これはゲームを再起動することでクリアされます。この方法で、~15 のフォーマット失敗の後、`hospital.cure` をキャプチャできました。

### 入力スニッファ (`_G.__sniff_in`)

前述のものと対称的ですが、**入力ディスパッチャ** に対して適用されます — サーバーがプッシュするメッセージ名をキャプチャし（イベントに対応するプッシュを発見するために）：

```lua
_G.__sniff_in = {buf={}, n=0}
local orig = SFSNetwork.HandleMessage
SFSNetwork.HandleMessage = function(...)
  local e = _G.__sniff_in
  e.n = e.n + 1
  e.buf[e.n] = tostring(select(1, ...))   -- arg1 = メッセージ名
  if e.n > 300 then e.n = 0 end           -- 円形バッファ
  return orig(...)
end
-- 読み取り：exec "return table.concat(_G.__sniff_in.buf,' ')"
```

実際に観測されたトラフィック：`push.al.help.new`, `push.al.help.update.batch`, `push.queue.*`, `push.building.info`, `user.res.syn.new.batch`, `push.item.add`, `push.achievement.update`, `push.all.notice`…

### プッシュハンドラ内のフック（イベントによる反応）

ポーリングなしでサーバーのイベントに反応するために、`*Message.HandleMessage` が呼び出すマネージャーのメソッドをラップし（.luac のデコンパイルされたコード内の文字列として表示される名前で）、元の実行を呼び出し、その後で動作します：

```lua
local qdt = getmetatable(DataCenter.QueueDataManager).__index
local ofin = qdt.QueueFinishHandle
qdt.QueueFinishHandle = function(self, ...)
  local r = ofin(self, ...)        -- ゲームがまずデータを更新する
  pcall(_G.__queue_onchange)       -- 私たちのロジック、常に pcall
  return r
end
```
ルール：(1) ハウクはクラステーブル内に存在するため、すべてのインスタンスに影響を与え、デタッチの間も**`_G` に保持される**（ゲームを再起動するとクリーンアップされる；フラグ `_G.__hook_vN` を使用して再インストール）；(2) 常に `pcall` を使用 — リアルなゲームハンドラーが破損しないよう内部のエラーに対応する必要がある；(3) **UUID による重複排除** — マネージャの状態はサーバーからの応答を受けるまで、送信されたメッセージの影響を反映していないため、重複排除を行わない場合各プッシュが再送信されてしまう；(4) ログイン時の `get.*` 応答はこれらのハンドラーを経由しないため - 既存の状態にはバックアップスキャンが必要。