# Last Z — Lua 内部 API

Lua 客户端表面自动化参考。
**此处记录的所有内容均已在实际游戏中验证** —— 每一条消息和字段均源自观察到的成功调用或捕获的实际流量。

> **状态约定：** ✅ 已实时验证 · ⚠️ 部分/已知陷阱 · ❌ 无法工作

## 目录

- [1. 传输与沙箱](#1-传输与沙箱)
- [2. 向服务器发送消息](#2-向服务器发送消息)
- [3. 联盟](#3-联盟)
- [4. V4 邮件系统](#4-v4-邮件系统)
- [5. 雷达](#5-雷达)
- [6. 医院](#6-医院)
- [7. 聊天](#7-聊天)
- [8. 成员与排名](#8-成员与排名)
- [9. 每日地块](#9-每日地块)
- [10. UIManager](#10-uimanager)
- [11. 模式与技术](#11-模式与技术)

---

## 1. 传输与沙箱

注入的代码作为 **主线程上的 Lua 5.3 脚本块** (UpdateBeat) 运行。沙箱规则如下：

| 规则 | 详情 |
|-------|---------|
| 返回值 | 脚本块必须以 `return <string>` 结束 —— 值返回给编排器 |
| 错误处理 | 调用服务/CS/管理器时，**务必**使用 `pcall` 包裹 |
| `load` | ✅ 存在 |
| `loadstring` | ❌ 不存在 |
| `CS.System.IO.File.WriteAllText` | ❌ 崩溃（AOT 构建中被剥离）—— Lua 中无法写入文件 |

**有用全局变量：** `DataCenter`, `SFSNetwork`, `MsgDefines`, `ChatInterface`,
`ChatManager2`, `UIManager`, `UIWindowNames`, `EventManager`, `SFSArray`,
`SFSObject`, `MailInternalGroup`, `DetectEventState`, `DetectEventTypeSpecial`,
`NewQueueType`。

---

## 2. 向服务器发送消息

```lua
local ok, err = pcall(SFSNetwork.SendMessage, MsgDefines.<NOMBRE>, <params...>)
```

- `params` 是 **位置参数**，依据每个消息类的 `OnCreate` 定义。
- 如果消息在内部构建了 `SFSArray`，请传入 **Lua 表**，切勿手动构建 `SFSArray`。
- 也接受消息的 **原始字符串名称**（如 `'hospital.cure'`, `'queue.finish'`）—— 当存在时，等同于 `MsgDefines` 中的条目。
- `pcall` 在消息发出后返回 `true` —— **但这不能保证** 服务器已处理该请求（拒绝通常是静默的）。始终通过读取相应的管理器来验证效果。
## 3. 联盟

### 3.1 `AllianceScienceDataManager` — 科技捐赠

**状态**

| 字段 | 含义 |
|-------|-------------|
| `useNum` | 今日剩余捐赠次数 |
| `maxNum` | 每日上限 (=20) |
| `recommendId` | 由 R4/R5 标记为★的科技 ID — 指向 `alScienceList[id].star==1` |
| `refreshTimeBlock` | 1080000 ms (~18 分钟) — 每次加载的刷新间隔 |
| `timePoint` | 下次刷新 Tick 的时间戳 |
| `alScienceList` | `id → {scienceId, curLevel, state, star, currentPro, needPro, resNum, research_consume}`；`state=1` 表示正在研究，`star=1` 表示推荐 |

ID：`2xx` = 战斗标签 · `1xx`/`3xx` = 其他标签。
`2060100` = **维修套件**（战斗 — 推荐于 2026 年 12 月）。

**操作** ✅ `SFSNetwork.SendMessage(MsgDefines.AlScienceDonate, sci.recommendId)`

**经济效果** — 实时测量：

| 操作 | `accPoint` （联盟货币） | `alliancePoint` （联盟资金池） |
|--------|:---:|:---:|
| 捐赠科技 | 无变化 | 增加 (+268k 已观测到) |
| 援助盟友 | 无变化 | — |
| 打开礼物 | **增加** — 唯一已知来源 | — |

### 3.2 `AllianceHelpDataManager` — 援助请求

**状态**

| 字段 | 含义 |
|-------|-------------|
| `otherHelpInfoList` | `uuid → {helpId(GUID str), name, nowCount, maxCount, helpType, stats}` — 你可以援助的请求 |
| `myHelpInfoList` | 你的请求 — **不可自助** |
| `helpNum` | 今日剩余可发出的援助次数 |
| `todayHelpPoint` | 今日援助点数（上限 1000） |

**操作**

| 消息 | 状态 | 备注 |
|---------|--------|------|
| `AllianceRenderHelp` + `helpId` | ✅ | 真实按钮流程 — 清空 `otherHelpInfoList` |
| `getmetatable(m).__index.OnHelpAll(m)` | ✅ | “援助全员”按钮的真实 Handler |
| `AlHelpAll` | ❌ | 高级自助援助 — 若无月卡则无效 |

### 3.3 `AllianceGiftDataManager` — 礼物

| 字段 | 含义 |
|-------|-------------|
| `giftNum` | 待打开的礼物数量 |
| `giftInfoList`, `curLevel`, `curExp` | 详情及进度 |

✅ `AllianceReceiveAllGift` — 打开所有 (`giftNum → 0`)。**`accPoint` 的来源。**

### 3.4 `AllianceShopDataManager` — 联盟商店货币

| 字段 | 含义 |
|-------|-------------|
| `accPoint` | 个人联盟货币余额（例如：8 小时护盾 = 810） |
| `alliancePoint` | 联盟资金池 |
| `allianceBagList` | 在售物品 (`id`, `price`) |
## 4. V4 邮件系统

⚠️ `MailDataManager.mailList` 是**遗留**数据——已清空。请勿使用。

邮件数据存储于**群组**中 (`_G.MailInternalGroup`)：

| gid | 群组名称 | gid | 群组名称 |
|-----|---------|-----|----------|
| 1 | system | 10 | battle |
| 2 | report | 11 | blackKnight |
| 3 | gather | 12 | expedDuel |
| 4 | alliance | 13/14 | trucks |
| 5 | favor | 15 | Activity |
| 6 | scout | 16 | Season |
| 7/8 | resSupport | 17 | Recharge |
| 9 | monsterReward | 18 | DestroyBuild |

**数据结构**——`DataCenter.MailFacade._groupManager:GetGroup(gid)` →
`g.mails`/`g.mailDict` (`uid → mail`)；`mail.rewardStatus == 0` 表示未领取。
`g.unreadCount` = 未读数量（在进入耗时扫描之前的轻量级检查）。

**点击“全部领取”的真实逻辑** ✅（已验证：18 个群组，736 封邮件，0 封未领取）：

```lua
local rm = DataCenter.MailFacade._rewardManager
local rmt = getmetatable(rm).__index
pcall(rmt.SetAllReward, rm, true)
for gid = 1, 18 do pcall(rmt.ReadAndRewardGroup, rm, gid) end
```

- 手动批量操作：`MailFacade._commandSender.SendRewardBatch(cs, {uid,...})`
- 刷新列表：`MailGetMutiV4, 0, 50, '0'`
## 5. 雷达

### `RadarCenterDataManager`

**状态** — `events` (`uuid → event`)：

| 字段 | 含义 |
|-------|-------------|
| `uuid` | int64 精确值 — 直接传递，永远不要重新解析 |
| `eventId`, `pointId`, `relatedUuid` | 标识符 |
| `state` | 查看下方枚举 |
| `startTime`, `endTime` | 事件窗口 |
| `rewardList` | 奖励列表 |
| `completeByHelper` | 由盟友完成 |

`_G.DetectEventState`：`0`=进行中 · `1`=FINISHED (可领取) · `2`=REWARDED · `3`=EXPIRED · `4`=HIDDEN。

**操作**

| 消息 | 状态 | 备注 |
|---------|--------|------|
| `BatchDetectEventRewardReceive` + `{uuid,...}` | ✅ | Lua UUID 表 — 该消息构建 SFSArray |
| `DetectEventRewardReceive` + `uuid` | ✅ | 单独领取 |
| `AutoFinishDetectEvent` | ❌ | 无效果（月卡） |
| `DetectInfoGetMessage` | ✅ | 刷新事件信息 |
| `detect.event.help.start`/`end` + `uuid` | ✅ | 帮助盟友 (type=19)，需连续发送两条消息 |

`DetectEventTemplateManager.detectEventTemplateDic[eventId]` → `.type`：
`19`=帮助盟友 · `21`=世界事件（行军） · `22`=NPC（行军 target=47）。

### 5.1 雷达事件行军 — `world.march.formation.new` (嗅探器)

捕获的完整 Wire 流（雷达流 → 事件 → “前往” → “攻击” → 形成 → “行军”）：

```
world.march.formation.new <formationUuid> <target> <targetUid>
    '<srcPoint>;<dstPoint>' 0 -1 true <formationParam:SFSObject>
    101 -1 false -1 false 0
```

| Arg | 值 | 备注 |
|-----|-------|------|
| 1 `formationUuid` | int64 | 行军的编制 |
| 2 `target` | `2`=资源 / `47`=NPC | `47`=ATTACK_NPC_CITY (type=22) |
| 3 `targetUid` | `0` / `e.relatedUuid` | 雷达事件的 relatedUuid |
| 4 `path` | `'342327;318316'` | `world_main_pos`;`事件.pointId` |
| 8 `autoBackHome` | `true` | 自动返回家园 |
| 9 `formationParam` | `SFSObject` | 查看下方结构体 |
| 10 `targetServer` | `101` | 世界服务器 ID |

`formationParam` (dataHolder) — 使用 `SFSObject.New()` 构建：

```lua
fp:PutSFSArray('formations', <包含 3 个 dataHolders 的 SFSArray>)
fp:PutSFSArray('heroInfos',   <行军编制的 SFSArray>)
fp:PutLong('uuid',  formationUuid)
fp:PutLong('power', FormationUtil.GetFormationPowerByUuid(uuid))
```

每个编制 dataHolder（与 `user.save.formation.temp.hero` 格式相同）：`{heroInfos=<包含 {heroUuid=long,index=int} 的 SFSArray>, uuid=<long>, power=<long>}` — **heroInfos 是英雄** (`{heroUuid, index}`)，而非士兵。士兵无需发送 — 服务器已知晓已保存编制的组成情况。

数据：`ArmyFormationDataManager:GetOneArmyInfoByIndex(1..3)` →
`ArmyFormationInfo{uuid,index,heroes={heroUuid=index},soldiers={id=n}, state(0=空闲),ownerUid,overlordUuid,maxNum}`。自有城市位置：`LuaEntry.Player.world_main_pos` (int，例如 342327)。

加载的 Helper：`_G.__march_send(fid, dstPoint, target, targetUid)` — 有待针对实际“战斗”事件进行验证。
## 6. 医院

通过 **`SFSNetwork.SendMessage` sniffer** 发现的格式（见 [§11](#11-模式和技术)）——在捕获真实格式之前，服务器在盲测中静默忽略了约 15 种格式。

### 6.1 状态 — `DataCenter.HospitalManager`

| 字段/方法 | 含义 |
|-----------|--------|
| `IsHaveInjuredSolider()` | 医院内是否有受伤士兵 |
| `GetHospitalCount()` / `GetHospitalMaxCount()` | 当前占用数 / 最大容量 |
| `allHospital` | `armyId → {dead=等待治疗，heal=正在治疗}` |
| `CheckSendFinish()` | 是否有待结算的收费周期？ |
| `helpNum` | 当前批次中待处理的援助数量 |

### 6.2 队列 — `QueueDataManager:GetQueueByType(NewQueueType.Hospital)` (type=3)

| 字段 | 含义 |
|------|--------|
| `uuid` | **消息中使用的 ID** |
| `funcUuid` | ⚠️ 另一个不同的 UUID —— 请勿在消息中使用 |
| `isHelped` | 0/1 — 是否已为此队列请求联盟援助 |
| `IsEnd()` | 队列已结束，待结算 |
| `startTime`, `endTime` | 持续时间（对于 100/32/42 批次，自然时长约为 ~2 小时） |
| `state`, `qid`, `type` | 队列元数据 |

### 6.3 真实流程（通过点击 UI 中的“治疗”按钮捕获）

| # | 消息 | 参数 | 效果 |
|---|------|--------|--------|
| 1 | `hospital.cure` | `{arr={[armyId]=healNum,...}, gold=0}` | 将批次加入队列 — `arr` 是 **id→num** 的映射，而非对象数组 |
| 2 | `al.call.help` | `q.uuid, 1, q.type, q.itemId` | 请求联盟援助以处理该队列 |
| 3 | `queue.ccd.m.new` | `{isGold=0, qUUID=q.uuid, itemIDs='200241;6'}` | 使用物品加速队列 — ✅ 被机器人使用 |
| 4 | `queue.finish` | `{uuid=q.uuid}` | 结算已结束的队列 |

**请求援助的最佳途径**（“握手”按钮）✅ —  
`AllianceHelpDataManager.SendCallHelp(m, uuid, helpType, itemId)`，通过  
`getmetatable(m).__index` 内部分发至 `AllianceHelpType`  
(`Building=0`, `Queue=1`, `FIX_BUILDING=2`, `None=-1`) — 对于队列请使用  
`q.uuid, 1, q.type…`，以修正仅针对医院生效的原始 `al.call.help` 消息。  
请迭代 `GetAllQueue()`，筛选条件为 `state==2` 且 `isHelped==0`（并排除 `funcUuid ~= 0` 的空槽位）。

⚠️ 原始 `al.call.help` 消息结构：`PutLong uuid, PutInt type(=1 Queue), PutInt qType, PutUtfString itemId` —  
注意：`itemId` 是**队列字段**（部队中为 `'107107;140;0'`），而非固定值 `'1;0'`。

⚠️ **主要陷阱**：`uuid` ≠ `funcUuid`。消息 2-4 应使用 `uuid`。  
若发送 `funcUuid` 将静默失败。

### 6.4 队列推送 — 基于事件的反应

队列推送通过 `SFSNetwork.HandleMessage` → `MsgDefines.<Nombre>.HandleMessage` → manager 方法传递：

| 推送类型 | `QueueDataManager` 中的处理器 | 含义 |
|----------|-------------------------------|--------|
| `push.queue.update` | `QueueFinishHandle` | 队列**已结束** → 待结算 |
| `push.queue.add` | `UpdateQueueData` | 创建新队列（初始状态为 `isHelped=0`） |
| `push.queue.del` | `DeleteQueueByUuid` | 队列已删除（通常在结算后） |
`watch` 安装了 hooks（`LUA_HOOK_QUEUES`, `_G.__qhook_v1`），它们包装了 `QueueFinishHandle` 和 `UpdateQueueData`——在调用原始函数后，执行 `__queue_onchange`：收取所有队列的 `IsEnd` (`queue.finish`)，排队医院批次，并请求帮助于 `isHelped==0` 的队列 (`SendCallHelp`)。完整链条为：结束→收取→治愈→请求帮助，耗时<1s，无需轮询。

⚠️ **必须去重**（使用 `_G.__fin_sent`/`__help_sent` 配合 uuid）：队列遵循 `IsEnd`/`isHelped==0` 直到服务器处理完成——若无去重，每次推送都会重新发送消息。Hooks 未覆盖的情况：在登录**之前**已结束的队列会通过 `get.*` 响应到达，而非推送——这些由备份扫描覆盖（`LUA_WATCH_QUEUES`，每 60 秒一次）。

### 6.5 命令

```bash
python -u lastz_agent.py heal
```

逻辑 (`LUA_HEAL`)：若 `IsEnd` 为真则收取队列 → 使用 `{107207=100, 107107=32, 107007=42}` 按军队构建 `arr`，其中 `heal==0` 的批次 → 发送 `hospital.cure` → 重新读取队列并发送 `al.call.help`。在 `watch` 中，循环由推送 hooks（§6.4）触发；60 秒扫描作为备份。若队列运行不带 `isHelped`，即使没有新批次也会请求。

### 6.6 队列加速 — `queue.ccd.m.new` ✅ (嗅探器)

UI 发送 `{isGold=0, qUUID=<uuid>, itemIDs='<id>;<n>'}`——每次发送一个 id;n 对。Bot 在治愈中应用此逻辑（`_G.__su_apply`, `LUA_SU_FN`）：
- 物品数据位于 `ItemData.ItemInfos`（字段 `count`）
- 每项耗时位于 `ItemTemplateManager:GetItemTemplate(id).para1`（例如 `'5;m'`, `'8;h'`, `'1;d'`）
- **分类**位于 `type2`。

| type2 | 家族 | 名称范围 |
|-------|---------|----------------|
| 1 | 200200-207 | 1m→5d |
| 3 | 200230-235 | 1m→8h |
| 4 | 200240-246 | 1m→8h — **治愈**（已实时验证） |
| 6 | 200220-227 | 1m→5d |
| 7 | 200210-217 | 1m→5d |

⚠️ **服务器会静默拒绝不适用的 type2**（已测试：type2=3 用于医院队列 = 发送成功，无效果，物品完好）。仅使用嗅探器捕获的适用于每种队列类型的 type2。

贪心算法：大项→小项，`floor(rest/sec)`，剩余<90s 不消耗，除非最小项可关闭队列。
**去重 `_G.__su_sent` 依据 `uuid→endTime`（而非仅 uuid）**：服务器在每项后降低 `endTime`，因此扫描仅在状态进展时才重新应用——标记 `true` 会在第一次遍历后永久阻塞队列（bug 12/20：剩余约 2h 的队列再也不会加速）。在发送**之前**标记可避免双重消耗直到推送到达。开关：`heal_speedup` 位于 config.json（默认 true）。已验证：单次遍历消耗 15 项，`endTime` -44min。

⚠️ **ItemInfos 按内部槽位索引键控，而非 itemId**——即使物品存在，`ItemInfos[200240]` 也会返回 nil。应迭代并读取 `info.itemId` + `info.count`。队列：实际字典为 `QueueDataManager.queueDic`（不存在 `queueList`；扫描使用 `GetAllQueue()`）。
**数据源** —— `lua_all/slg/HospitalManager.luac`,
`net/HospitalCureMessage.luac`（`OnCreate` 遍历 `param` → `PutUtfString armyId` + `PutInt healNum` + `gold`/`hospitalType`/`itemIDs`）,
`ui_other_5/UIHospitalView.luac`（`DOHospitalCure`, 治疗按钮）,
`ui_other_5/UIHospitalCtrl.luac`。

---

## 7. 聊天室

### `ChatInterface` / `ChatManager2`

**读取** ✅ `ChatInterface.getRoomData(rid).msgs` → `seqId`, `senderName`,
`msg`, `serverTime`。

**房间 ID**

| 房间类型 | 获取方式 |
|------|--------|
| 联盟 | `ChatInterface.getAllianceRoomId()` |
| R4/R5 军官 | `ChatManager2.Instance.Room.r4r5RoomId` |
| 其他 | `ChatManager2.Instance.Room` 中的 `countryRoomId`, `strongKingdomRoomId`, `crossServerRoomId`, `svsRoomId`, `seasonRoomId`, `momentRoomId`, `dragonRoomId` |

**发送** ✅（已验证 — 返回 `true`）：

```lua
local mgr = ChatInterface.getRoomMgr(rid)
local m = mgr:CreateChatMessage({})
m.msg = 'texto'  m.roomId = rid  m.media = ''
ChatManager2.Instance.Ctrl:OnChatSendMsg(m)
```

⚠️ 不要使用 `EventManager:Broadcast` 发送聊天消息——信使仅在注册了 UI 后才会存在。

---

## 8. 成员与排名

### `AllianceMemberDataManager`

`allianceMembers`（`uid → member`）：

| 字段 | 含义 |
|-------|-------------|
| `name`, `rank` (1–5) | 身份 |
| `power`, `mainCityLv`, `armyKill` | 指标 |
| `online`, `offLineTime` | 在线状态 |
| `uid`, `curServerId`, `joinTime` | 标识符 |

其他：`r4orR5List`（数量）, `alliancePositionDic`。

**贡献排名** ✅ —— `DailyAllianceDonaterRank` / `WeekAllianceDonaterRank` → 落入 `donaterRankList`。
## 9. 每日领取项

所有 ✅ 方均通过 `SFSNetwork.SendMessage(MsgDefines.X)` 且不带参数发送：

| 消息 | 内容 |
|---------|---------|
| `DailyQuestGetAllReward` | 每日任务 |
| `TaskRewardGetDayAct` | 活动点数 |
| `VipGetEveryDayReward` | VIP 每日礼物 |
| `ReceiveBattlePassAllReward` | 战斗通行证 |
| `PveTaskRewardGetAll` | PVE 任务奖励 |

**相关状态：**

- `VIPManager.vipinfo` → `everyDayReward` (1=可用), `vipLv`
- `DailyTaskManager` → `dailyQuestTasks`, `DailyQuestGetAllTaskReward`
- `TaskManager` → `GetCanReceivedMainList()`, `GetCanReceivedList` (state=1)
- `BuildManager:UseNewResBatchCollect()` → bool — 收集气泡 ✅
- `ItemManager`, `ArenaManager`, `HeroBountyDataManager`
  (`StartHeroBountyTask`), `MonthCardNewManager`

### 9.0 收集奖励 —— `gather.collect.reward` ✅ (嗅探器)

完成的采集战会累积待领取的奖励。UI 发送 `gather.collect reward <array-lua uuids>`（一次性发送所有待处理项，用 33 个 UUID 捕获）。

来源：`CollectRewardDataManager.collectRewardList` (`uuid → obj`)。
领取：将列表中所有 UUID 组成数组并发送。

```lua
local gu = {}
for u in pairs(DataCenter.CollectRewardDataManager.collectRewardList or {}) do
  gu[#gu+1] = u
end
if #gu > 0 then
  SFSNetwork.SendMessage('gather.collect.reward', gu)
end
```

监听器每 45 秒领取一次（触发 `gather`）。同时也捕获了：
`add.like <playerUid> <tipo>`（个人资料中的点赞 — 非自动化操作，暂无每日领取限制）。

### 9.1 英雄燃料/效果技能 —— `HeroEffectSkillManager` ✅

通过嗅探器在点击建筑上方的气泡时捕获：
`use.hero.effect.skill <effectId> <num>`（例如 `30301 100.0` = 燃料）。

| `dataDict[effectId]` 字段 | 含义 |
|------------------------------|--------------|
| `heroId`, `skillId` | 拥有该技能的英雄及其技能 ID |
| `num` | 待领取数量 — **num>0 表示有待领取项** |
| `rest` (`GetRestNum`) | 剩余可用次数 |
| `time` | 最后使用时间戳 |
| `costNum` | 始终为 `INT_MAX`（无实际消耗） |

```lua
local m = DataCenter.HeroEffectSkillManager
for id, d in pairs(m.dataDict) do
  if m:CanUse(id) and (tonumber(d.num) or 0) > 0 then
    pcall(function() m:Use(id) end)   -- 检查仓库 + 仅发送请求
  end
end
```

⚠️ `num=0` 但 `CanUse=true` = Buff 已生效 — `m:Use` 会发送，但服务器会忽略（`rest` 不会减少）。建议筛选 `num>0`，否则监听器会在每个 tick 重复发送空请求。

### 9.2 任务 —— “全部领取”按钮 ✅ (嗅探器)

点击真实按钮会发送 **`DailyQuestGetAllReward`** (`receive.daily.task.and.stage.reward`) — 一次性完成每日任务及关卡奖励的领取，无需参数。服务器响应 `push.task.complete`, `push.achievement.update` 以及实际奖励。

本地守卫（切勿盲目触发）：
`DailyTaskManager.dailyQuestTasks` → `state==1` = 可领取,
`0`=进行中, `2`=已领取。
⚠️ **陷阱**：通过 `GetCanReceivedMainList`/`GetCanReceivedList` 调用 `TaskManager.ReceiveOneTask(id)` **不会在服务器端进行领取操作**——它仅从客户端列表中移除任务 ID（发送操作基于一个缓存的引用，且不触发响应）。已确认：这样“领取”的任务在服务器端仍然处于待处理状态。请使用 `DailyQuestGetAllReward`。
`TaskRewardGetDayAct` (`task.reward.get.day.act`) = 活动点数里程碑——需在同一个面板内进行单独的发送操作。

---

## 10. UIManager

- `UIManager.Instance`（而非 `GetInstance`）。通过 `getmetatable(um).__index` 调用方法：`GetWindow(name)` → win|nil，`DestroyWindow(name)`，`GetWindowConfig`。
- `_G.UIWindowNames` — 枚举名 -> 名。
- **已打开的窗口** = 字典 `um.windows`（名称 → {Name, PrefabPath, State}）。`um.windowsConfig` = 会话中注册的；`otherWindowStack`/`windowStack` = 内部栈。
- 领取奖励后的“拾取”弹窗为 **`UICommonRewardPopUp`**（Lua 中有 97 处引用——许多视图都会打开它）。其他曾见过的名称包括：`UIPresentGetRewardView`, `UIGiftPackageRewardGet`, `UIRewardBox`, `*RewardGet`, `*ResultPanel`, `*PopUp`, `*Success*`。
- **关闭** — 通过通用模式处理（固定列表无法覆盖）：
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
- ⚠️ **时序问题**：弹窗是由服务器对您的 `SendMessage` 的**异步响应**打开的——如果在同一执行上下文中发送消息后立即尝试关闭，会发生在弹窗尚未创建之前（始终导致关闭 0 个窗口）。请务必将其作为独立步骤进行关闭（约 2 秒后或在下一个 tick）。
- ⚠️ **医院/修理**：`UI_SUBuildRepair`, `UIHospitalView`, `UIHospitalMainView` 在 `otherWindows` 中即使窗口已打开也会返回 nil —— 实际注册的名称未识别。视图存在于 `UIHospitalView` (`DOHospitalCure`) + `UIHospitalCtrl` 中。要定位窗口对象，请在面板打开时枚举 `UIManager.Instance.otherWindows`。
## 11. 模式与技术

### 方法访问

```lua
getmetatable(m).__index.NombreMetodo   -- 类上的方法
m:Metodo()                             -- 当方法在实例上时
```

### 通用规则

- **int64**：UUID 是精确的 Lua 整数（`math.type=='integer'`）—— 直接传递它们，永远不要重新解析或格式化。
- 安全遍历：`for k,v in pairs(t or {})`.
- 检查存在性：`local ok,e = pcall(m.Metodo, m, args)` 并报告错误 `e`。
- `SendMessage` 的返回值（递增的 seq-id）**不是**服务器的确认 —— 通过读取管理器来验证效果。

### 消息嗅探器 (`_G.__sniff_log`)

当消息在无错误情况下发出但服务器忽略时，通过包裹 `SendMessage` 捕获 UI 发出的**实际**发送：

```lua
_G.__sniff_log = {}
_G.__sniff_pat = 'march|formation|detect'   -- 深度转储的模式
local orig = SFSNetwork.SendMessage
_G.__sniff_orig = orig
local function deep(x, d)                    -- 递归转储
  if d<=0 or type(x)~='table' then return tostring(x):sub(1,22) end
  if x.ToLuaTable then                       -- SFSObject/SFSArray → 表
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
SFSNetwork.SendMessage = function(md, ...)   -- DOT call! md = string 名称
  local a = {...}
  pcall(function()
    local line = '1:'..tostring(md)
    for i,v in ipairs(a) do
      line = line..' '..(i+1)..':'..tostring(v):sub(1,160)
    end
    local L = _G.__sniff_log
    L[#L+1] = line
    if #L > 60 then table.remove(L,1) end
    if tostring(md):match(_G.__sniff_pat or '') then   -- 深度转储
      local out = tostring(md)..' |'
      for i,v in ipairs(a) do out = out..i..':{'..deep(v,8)..'} ' end
      _G.__march_dump4 = (_G.__march_dump4 or '')..'\n'..out
    end
  end)
  return orig(md, ...)
end
```

1. 使用 `exec` 安装（即使你断开连接也会持久存在于 `_G`）。
2. 在 UI 上手动执行操作。
3. 读取：`exec "return table.concat(_G.__sniff_log,' | ')"` 以及用于深度转储的 `exec "return _G.__march_dump4"`。
4. 热更改深度过滤器：`exec "_G.__sniff_pat='queue|alliance'"`（或 `'.'` 表示全部）。
**已学到的陷阱 (12-20):**
- `SendMessage` 是 **DOT-call**: 签名为 `function(md, ...)`，其中 `md` 是消息名的字符串——而非 `function(self, md, ...)`（self 会是自身名称，导致 `md` 错位 → `md==...` 的校验永远无法匹配）。
- `{...}` 在 `pcall(function() ... end)` 内部是 **静默编译错误**（`...` 不能跨越嵌套函数）→ `load()` 失败且监听器无响应。请在 `pcall` 之前捕获 `local a={...}`。
- `MsgDefines.X` **是字符串**（如 `'world.march.formation.new'`），而非对象——且许多名称不存在（例如 `MsgDefines.GetDetectInfo`=nil，尽管发送 `'get.detect.info'` 是有效的）。
- `SFSObject`/`SFSArray` 是通过 `.New()`、`PutLong/PutInt/` `PutUtfString/PutSFSArray/PutSFSObject`、`AddSFSObject` 和 `ToLuaTable()`（用于检查）构建的类（注意：`PutLuaArray` **不会**转换嵌套表——而是直接丢弃；需手动使用 `New()` + `AddSFSObject` 构造）。
- 每个 `SendMessage` 包装器都会捕获前一个函数作为 upvalue——通过 `debug.getupvalue(func, n)` 可提取隐藏的 `orig` 并重建干净的字符串链（每个 wrapper → orig），而无需重启。

相比之下，`print` 仅在存在 attached 的代理时通过 dbg 通道输出——因此缓冲区会保存在 `_G` 中。重置游戏时会清空该缓冲区。因此捕获到了 `hospital.cure`（在大约 15 次失败格式化之后）。

### 入站嗅探器 (`_G.__sniff_in`)

与前者对称，但针对 **入站分发器**——捕获服务器推送的消息名称（以发现哪个 push 对应某个事件）：

```lua
_G.__sniff_in = {buf={}, n=0}
local orig = SFSNetwork.HandleMessage
SFSNetwork.HandleMessage = function(...)
  local e = _G.__sniff_in
  e.n = e.n + 1
  e.buf[e.n] = tostring(select(1, ...))   -- arg1 = 消息名称
  if e.n > 300 then e.n = 0 end           -- 循环
  return orig(...)
end
-- 读取：exec "return table.concat(_G.__sniff_in.buf,' ')"
```

观察到的真实流量包括：`push.al.help.new`、`push.al.help.update.batch`、`push.queue.*`、`push.building.info`、`user.res.syn.new.batch`、`push.item.add`、`push.achievement.update`、`push.all.notice` 等。

### push 处理器中的 Hooks（基于事件的反应）

为避免轮询，要针对服务器的特定事件做出反应，可包裹管理器中被 `*Message.HandleMessage` 调用的方法名称（在反编译的 `.luac` 字符串中可见），调用原始方法并在之后执行自定义逻辑：

```lua
local qdt = getmetatable(DataCenter.QueueDataManager).__index
local ofin = qdt.QueueFinishHandle
qdt.QueueFinishHandle = function(self, ...)
  local r = ofin(self, ...)        -- 游戏先更新其数据
  pcall(_G.__queue_onchange)       -- 我们的逻辑，始终使用 pcall
  return r
end
```
规则：(1) 钩子存在于类表中 → 会影响所有实例并在 `_G` 中**在分离期间持续存在**（游戏会在重启时清理；需使用标志 `_G.__hook_vN` 重新安装）；(2) 始终使用 `pcall` — 内部错误会破坏游戏的实际处理器；(3)**按 UUID 去重** — 管理器的状态不会反映已发送消息的效果，直到服务器响应，因此若无去重机制，每次推送都会重复转发；(4) 登录的 `get.*` 响应**不**通过这些处理器 —— 预存在状态需要备份扫描。