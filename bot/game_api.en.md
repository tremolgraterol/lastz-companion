# Last Z — Internal Lua API

Lua client-side surface reference for automation.
**Everything documented here has been verified in-game** — every message and field comes from a successful observed call or captured real traffic.

> **Status conventions:** ✅ verified live · ⚠️ partial/known trap · ❌ not working

## Contents

- [1. Transport and Sandbox](#1-transporte-y-sandbox)
- [2. Sending Messages to the Server](#2-envío-de-mensajes-al-servidor)
- [3. Alliance](#3-alianza)
- [4. Mail V4](#4-correo-v4)
- [5. Radar](#5-radar)
- [6. Hospital](#6-hospital)
- [7. Chat](#7-chat)
- [8. Members and Rankings](#8-miembros-y-rankings)
- [9. Daily Claims](#9-claims-diarios)
- [10. UIManager](#10-uimanager)
- [11. Patterns and Techniques](#11-patrones-y-técnicas)

---

## 1. Transport and Sandbox

Injected code runs as a **Lua 5.3 chunk on the main thread** (UpdateBeat). Sandbox rules:

| Rule | Detail |
|-------|---------|
| Return | The chunk must end with `return <string>` — the value returns to the orchestrator |
| Errors | Always wrap calls to services/CS/managers in `pcall` |
| `load` | ✅ exists |
| `loadstring` | ❌ does not exist |
| `CS.System.IO.File.WriteAllText` | ❌ crashes (stripped in AOT build) — files cannot be written from Lua |

**Useful Globals:** `DataCenter`, `SFSNetwork`, `MsgDefines`, `ChatInterface`, `ChatManager2`, `UIManager`, `UIWindowNames`, `EventManager`, `SFSArray`, `SFSObject`, `MailInternalGroup`, `DetectEventState`, `DetectEventTypeSpecial`, `NewQueueType`.

---

## 2. Sending Messages to the Server

```lua
local ok, err = pcall(SFSNetwork.SendMessage, MsgDefines.<NOMBRE>, <params...>)
```

- `params` are **positional** according to the `OnCreate` of each message class.
- If the message constructs an `SFSArray` internally, pass a **Lua table**, never a manually constructed `SFSArray`.
- It also accepts the **raw name** of the message as a string (`'hospital.cure'`, `'queue.finish'`) — equivalent to the entry in `MsgDefines` when it exists.
- `pcall` returns `true` if the message was sent — **does not** guarantee the server processed it (rejections are silent). Always verify the effect by reading the corresponding manager.
## 3. Alliance

### 3.1 `AllianceScienceDataManager` — Technology Donation

**Status**

| Field | Meaning |
|-------|-------------|
| `useNum` | Remaining donations today |
| `maxNum` | Daily cap (=20) |
| `recommendId` | ID of the tech marked ★ by R4/R5 — points to `alScienceList[id].star==1` |
| `refreshTimeBlock` | 1080000 ms (~18 min) — recharge interval for each load |
| `timePoint` | Timestamp of the next recharge tick |
| `alScienceList` | `id → {scienceId, curLevel, state, star, currentPro, needPro, resNum, research_consume}`; `state=1` researching, `star=1` recommended |

IDs: `2xx` = Combat tab · `1xx`/`3xx` = other tabs.
`2060100` = **Repair Kit** (Combat — recommended Dec-2026).

**Action** ✅ `SFSNetwork.SendMessage(MsgDefines.AlScienceDonate, sci.recommendId)`

**Economic Effect** — measured live:

| Action | `accPoint` (shop currency) | `alliancePoint` (alliance pool) |
|--------|:---:|:---:|
| Donate tech | no change | increases (+268k observed) |
| Help ally | no change | — |
| Open gifts | **increases** — only known source | — |

### 3.2 `AllianceHelpDataManager` — Help Requests

**Status**

| Field | Meaning |
|-------|-------------|
| `otherHelpInfoList` | `uuid → {helpId(GUID str), name, nowCount, maxCount, helpType, stats}` — those you can help |
| `myHelpInfoList` | Your requests — not self-helpable |
| `helpNum` | Remaining help actions today |
| `todayHelpPoint` | Daily help points (cap 1000) |

**Actions**

| Message | Status | Note |
|---------|--------|------|
| `AllianceRenderHelp` + `helpId` | ✅ | Actual button flow — empties `otherHelpInfoList` |
| `getmetatable(m).__index.OnHelpAll(m)` | ✅ | Actual handler for the "help all" button |
| `AlHelpAll` | ❌ | Premium auto-help — no effect without monthly card |

### 3.3 `AllianceGiftDataManager` — Gifts

| Field | Meaning |
|-------|-------------|
| `giftNum` | Pending gifts to open |
| `giftInfoList`, `curLevel`, `curExp` | Details and progress |

✅ `AllianceReceiveAllGift` — opens all (`giftNum → 0`). **Source of `accPoint`.**

### 3.4 `AllianceShopDataManager` — Shop Currency

| Field | Meaning |
|-------|-------------|
| `accPoint` | Personal balance of alliance currency (e.g., 8h shield = 810) |
| `alliancePoint` | Alliance point pool |
| `allianceBagList` | Items for sale (`id`, `price`) |

---
## 4. V4 Mail

⚠️ `MailDataManager.mailList` is **legacy** — left empty. Do not use.

Mail now resides in **groups** (`_G.MailInternalGroup`):

| gid | Group | gid | Group |
|-----|-------|-----|-------|
| 1 | system | 10 | battle |
| 2 | report | 11 | blackKnight |
| 3 | gather | 12 | expedDuel |
| 4 | alliance | 13/14 | trucks |
| 5 | favor | 15 | Activity |
| 6 | scout | 16 | Season |
| 7/8 | resSupport | 17 | Recharge |
| 9 | monsterReward | 18 | DestroyBuild |

**Structure** — `DataCenter.MailFacade._groupManager:GetGroup(gid)` →
`g.mails`/`g.mailDict` (`uid → mail`); `mail.rewardStatus == 0` = pending.
`g.unreadCount` = unread (cheap gate before heavy scanning).

**Claim-all real from the button** ✅ (verified: 18 groups, 736 mails, 0 pending):

```lua
local rm = DataCenter.MailFacade._rewardManager
local rmt = getmetatable(rm).__index
pcall(rmt.SetAllReward, rm, true)
for gid = 1, 18 do pcall(rmt.ReadAndRewardGroup, rm, gid) end
```

- Batch manual: `MailFacade._commandSender.SendRewardBatch(cs, {uid,...})`
- Refresh list: `MailGetMutiV4, 0, 50, '0'`
## 5. Radar

### `RadarCenterDataManager`

**Status** — `events` (`uuid → event`):

| Field | Meaning |
|-------|-------------|
| `uuid` | exact int64 — pass directly, never reparsed |
| `eventId`, `pointId`, `relatedUuid` | Identifiers |
| `state` | See enum below |
| `startTime`, `endTime` | Event window |
| `rewardList` | Rewards |
| `completeByHelper` | Completed by ally |

`_G.DetectEventState`: `0`=ongoing · `1`=FINISHED (claimable) · `2`=REWARDED · `3`=EXPIRED · `4`=HIDDEN.

**Actions**

| Message | Status | Note |
|---------|--------|------|
| `BatchDetectEventRewardReceive` + `{uuid,...}` | ✅ | Lua table of uuids — the message constructs the SFSArray |
| `DetectEventRewardReceive` + `uuid` | ✅ | Claim individual |
| `AutoFinishDetectEvent` | ❌ | No effect (monthly card) |
| `DetectInfoGetMessage` | ✅ | Event refresh |
| `detect.event.help.start`/`end` + `uuid` | ✅ | Help ally (type=19), both sends followed |

`DetectEventTemplateManager.detectEventTemplateDic[eventId]` → `.type`:
`19`=help ally · `21`=world event (march) · `22`=NPC (march target=47).

### 5.1 March to radar event — `world.march.formation.new` (sniffer)

Complete captured wire (radar flow → event → "Go" → "Attack" → formation
→ "March"):

```
world.march.formation.new <formationUuid> <target> <targetUid>
    '<srcPoint>;<dstPoint>' 0 -1 true <formationParam:SFSObject>
    101 -1 false -1 false 0
```

| Arg | Value | Note |
|-----|-------|------|
| 1 `formationUuid` | int64 | formation that marches |
| 2 `target` | `2` resource / `47` NPC | `47`=ATTACK_NPC_CITY (type=22) |
| 3 `targetUid` | `0` / `e.relatedUuid` | relatedUuid of the radar event |
| 4 `path` | `'342327;318316'` | `world_main_pos`; `evento.pointId` |
| 8 `autoBackHome` | `true` | returns alone |
| 9 `formationParam` | `SFSObject` | see schema below |
| 10 `targetServer` | `101` | world server |

`formationParam` (dataHolder) — constructed with `SFSObject.New()`:

```lua
fp:PutSFSArray('formations', <SFSArray of 3 dataHolders>)
fp:PutSFSArray('heroInfos',   <SFSArray of the marching formation>)
fp:PutLong('uuid',  formationUuid)
fp:PutLong('power', FormationUtil.GetFormationPowerByUuid(uuid))
```

Each formation dataHolder (same format as
`user.save.formation.temp.hero`): `{heroInfos=<SFSArray of
{heroUuid=long,index=int}>, uuid=<long>, power=<long>}` — **heroInfos are HEROES** (`{heroUuid, index}`), not soldiers. Soldiers are not sent — the server already knows the composition of the saved formation.

Data: `ArmyFormationDataManager:GetOneArmyInfoByIndex(1..3)` →
`ArmyFormationInfo{uuid,index,heroes={heroUuid=index},soldiers={id=n},
state(0=free),ownerUid,overlordUuid,maxNum}`. Own city:
`LuaEntry.Player.world_main_pos` (int, e.g. 342327).

Helper loaded: `_G.__march_send(fid, dstPoint, target, targetUid)` — pending verification on a real 'Fight' event.

---
## 6. Hospital

Discovered format via **`SFSNetwork.SendMessage` sniffer** (see [§11](#11-patrones-y-técnicas)) — ~15 blind formats were silently ignored by the server before capturing the real one.

### 6.1 Status — `DataCenter.HospitalManager`

| Field/Method | Meaning |
|--------------|---------|
| `IsHaveInjuredSolider()` | There are injured soldiers in the hospital |
| `GetHospitalCount()` / `GetHospitalMaxCount()` | Occupancy / Capacity |
| `allHospital` | `armyId → {dead=waiting for cure, heal=in treatment}` |
| `CheckSendFinish()` | Is a payment cycle pending? |
| `helpNum` | Pending aid from the current batch |

### 6.2 Queue — `QueueDataManager:GetQueueByType(NewQueueType.Hospital)` (type=3)

| Field | Meaning |
|-------|---------|
| `uuid` | **The one used by messages** |
| `funcUuid` | ⚠️ Different uuid — DO NOT use in messages |
| `isHelped` | 0/1 — alliance aid already requested for this queue |
| `IsEnd()` | Queue finished, awaiting payment |
| `startTime`, `endTime` | Duration (~2h natural for batches 100/32/42) |
| `state`, `qid`, `type` | Queue metadata |

### 6.3 Real flow (captured by pressing "Cure" in the UI)

| # | Message | Params | Effect |
|---|---------|--------|--------|
| 1 | `hospital.cure` | `{arr={[armyId]=healNum,...}, gold=0}` | Enqueues batch — `arr` is **id→num map**, not an array of objects |
| 2 | `al.call.help` | `q.uuid, 1, q.type, q.itemId` | Requests alliance aid for the queue |
| 3 | `queue.ccd.m.new` | `{isGold=0, qUUID=q.uuid, itemIDs='200241;6'}` | Accelerates queue with items — ✅ used by the bot |
| 4 | `queue.finish` | `{uuid=q.uuid}` | Collects payment for finished queue |

**Best way to request aid** (shaking hands button) ✅ —  
`AllianceHelpDataManager.SendCallHelp(m, uuid, helpType, itemId)` via  
`getmetatable(m).__index`: internally dispatches by `AllianceHelpType`  
(`Building=0, Queue=1, FIX_BUILDING=2, None=-1`) — for queues use  
`q.uuid, 1, q.type…` correcting the raw `al.call.help` that only stuck to hospital. Iterate `GetAllQueue()` with `state==2` and `isHelped==0` (and `funcUuid ~= 0` — discards empty slots).

⚠️ Raw `al.call.help`: `PutLong uuid, PutInt type(=1 Queue), PutInt qType,  
PutUtfString itemId` — `itemId` is FIELD OF THE QUEUE (`'107107;140;0'` for troops), not constant `'1;0'`.

⚠️ **Main trap:** `uuid` ≠ `funcUuid`. Messages 2-4 go with `uuid`. Sending `funcUuid` fails silently.

### 6.4 Queue pushes — reaction to events

Queue pushes arrive via `SFSNetwork.HandleMessage` →  
`MsgDefines.<Name>.HandleMessage` → manager method:

| Push | Handler in `QueueDataManager` | Meaning |
|------|-------------------------------|---------|
| `push.queue.update` | `QueueFinishHandle` | Queue **finished** → awaiting payment |
| `push.queue.add` | `UpdateQueueData` | New queue created (appears with `isHelped=0`) |
| `push.queue.del` | `DeleteQueueByUuid` | Queue deleted (after collection) |
The `watch` installs hooks (`LUA_HOOK_QUEUES`, `_G.__qhook_v1`) wrapping `QueueFinishHandle` and `UpdateQueueData` — after calling the original, they execute `__queue_onchange`: it collects all queues with `IsEnd` (`queue.finish`), queues the hospital batch, and requests help for queues with `isHelped==0` (`SendCallHelp`). The complete chain ends→collects→cures→requests-help in <1s, without polling.

⚠️ **Dedup is essential** (`_G.__fin_sent`/`__help_sent` by uuid): the queue follows `IsEnd`/`isHelped==0` until the server processes it — without dedup, every push would re-send the message. For cases not covered by hooks: queues already finished **before login** arrive via `get.*` responses, not via push — these are covered by the backup sweep (`LUA_WATCH_QUEUES`, every 60s).

### 6.5 Command

```bash
python -u lastz_agent.py heal
```

Logic (`LUA_HEAL`): collects the queue if `IsEnd` → constructs `arr` with batches `{107207=100, 107107=32, 107007=42}` per army with `heal==0` → sends `hospital.cure` → re-reads the queue and sends `al.call.help`. In the `watch`, the cycle is triggered by push hooks (§6.4); the 60s sweep remains as backup. If the queue runs without `isHelped`, it requests help even if there is no new batch.

### 6.6 Queue Speedups — `queue.ccd.m.new` ✅ (sniffer)

The UI sends `{isGold=0, qUUID=<uuid>, itemIDs='<id>;<n>'}` — one id;n pair per send. The bot applies this in cures (`_G.__su_apply`, `LUA_SU_FN`): inventory from `ItemData.ItemInfos` (field `count`), time per item from `ItemTemplateManager:GetItemTemplate(id).para1` (`'5;m'`, `'8;h'`, `'1;d'`) and **category in `type2`**.

| type2 | family | denominations |
|-------|--------|---------------|
| 1 | 200200-207 | 1m→5d |
| 3 | 200230-235 | 1m→8h |
| 4 | 200240-246 | 1m→8h — **cures** (verified live) |
| 6 | 200220-227 | 1m→5d |
| 7 | 200210-217 | 1m→5d |

⚠️ **The server silently rejects a type2 that does not apply** to the queue (tested: type2=3 on hospital queue = send ok, zero effect, item intact). Only use the type2 captured by the sniffer for each queue type.

Greedy algorithm: large→small, `floor(rest/sec)`, remainder <90s does not spend unless the smaller item closes the queue.
**Dedup `_G.__su_sent` by `uuid→endTime`** (not by uuid alone): the server reduces `endTime` after each item, so the sweep re-applies only when the state advances — marking `true` blocked the queue permanently after the first pass (bug 20-dec: queue with ~2h remaining never accelerated again). Mark **BEFORE** sending avoids double-spending while waiting for the push. Gate: `heal_speedup` in config.json (default true). Verified: 15 items consumed in one pass, `endTime` -44min.

⚠️ **ItemInfos is keyed by internal slot, NOT by itemId** —
`ItemInfos[200240]` returns nil even if the item exists. Iterate and read `info.itemId` + `info.count`. Queues: the actual dictionary is `QueueDataManager.queueDic` (`queueList` does not exist; the sweep uses `GetAllQueue()`).
**Sources** — `lua_all/slg/HospitalManager.luac`,
`net/HospitalCureMessage.luac` (`OnCreate` iterates `param` via `pairs` →
`PutUtfString armyId` + `PutInt healNum` + `gold`/`hospitalType`/`itemIDs`),
`ui_other_5/UIHospitalView.luac` (`DOHospitalCure`, Cure button),
`ui_other_5/UIHospitalCtrl.luac`.

---

## 7. Chat

### `ChatInterface` / `ChatManager2`

**Read** ✅ `ChatInterface.getRoomData(rid).msgs` → `seqId`, `senderName`,
`msg`, `serverTime`.

**RoomIds**

| Room | Access |
|------|--------|
| Alliance | `ChatInterface.getAllianceRoomId()` |
| R4/R5 Officers | `ChatManager2.Instance.Room.r4r5RoomId` |
| Others | `countryRoomId`, `strongKingdomRoomId`, `crossServerRoomId`, `svsRoomId`, `seasonRoomId`, `momentRoomId`, `dragonRoomId` in `ChatManager2.Instance.Room` |

**Send** ✅ (verified — returns `true`):

```lua
local mgr = ChatInterface.getRoomMgr(rid)
local m = mgr:CreateChatMessage({})
m.msg = 'texto'  m.roomId = rid  m.media = ''
ChatManager2.Instance.Ctrl:OnChatSendMsg(m)
```

⚠️ DO NOT use `EventManager:Broadcast` for chat — messengers only exist with the UI registered.

---

## 8. Members and Rankings

### `AllianceMemberDataManager`

`allianceMembers` (`uid → member`):

| Field | Meaning |
|-------|---------|
| `name`, `rank` (1–5) | Identity |
| `power`, `mainCityLv`, `armyKill` | Metrics |
| `online`, `offLineTime` | Presence |
| `uid`, `curServerId`, `joinTime` | Identifiers |

Others: `r4orR5List` (count), `alliancePositionDic`.

**Contribution Rankings** ✅ — `DailyAllianceDonaterRank` /
`WeekAllianceDonaterRank` → land in `donaterRankList`.
## 9. Daily Claims

All ✅ send via `SFSNetwork.SendMessage(MsgDefines.X)` without params:

| Message | Claim Type |
|---------|-------------|
| `DailyQuestGetAllReward` | Daily Quests |
| `TaskRewardGetDayAct` | Activity Points |
| `VipGetEveryDayReward` | Daily VIP Gift |
| `ReceiveBattlePassAllReward` | Battle Pass |
| `PveTaskRewardGetAll` | PVE Rewards |

**Related State:**

- `VIPManager.vipinfo` → `everyDayReward` (1=available), `vipLv`
- `DailyTaskManager` → `dailyQuestTasks`, `DailyQuestGetAllTaskReward`
- `TaskManager` → `GetCanReceivedMainList()`, `GetCanReceivedList` (state=1)
- `BuildManager:UseNewResBatchCollect()` → bool — collects bubbles ✅
- `ItemManager`, `ArenaManager`, `HeroBountyDataManager` (`StartHeroBountyTask`), `MonthCardNewManager`

### 9.0 Collection Rewards — `gather.collect.reward` ✅ (sniffer)

Completed marches accumulate claimable rewards.
The UI sends `gather.collect reward <lua-array-of-uuids>` (one send with all pending items — captured with 33 uuids).

Source: `CollectRewardDataManager.collectRewardList` (`uuid → obj`).
Claim: list uuids → send the array.

```lua
local gu = {}
for u in pairs(DataCenter.CollectRewardDataManager.collectRewardList or {}) do
  gu[#gu+1] = u
end
if #gu > 0 then
  SFSNetwork.SendMessage('gather.collect.reward', gu)
end
```

The watch collects every 45s (emit `gather`). Also captured:
`add.like <playerUid> <tipo>` (likes on profiles — not automated,
no clear daily gate).

### 9.1 Fuel / Hero Effect Skills — `HeroEffectSkillManager` ✅

Captured via sniffer when clicking the bubble above the building:
`use.hero.effect.skill <effectId> <num>` (e.g., `30301 100.0` = fuel).

| Field of `dataDict[effectId]` | Meaning |
|------------------------------|---------|
| `heroId`, `skillId` | Owning hero and their skill |
| `num` | Claimable amount — **num>0 = pending claim** |
| `rest` (`GetRestNum`) | Remaining uses |
| `time` | Last use timestamp |
| `costNum` | Always `INT_MAX` (no real cost) |

```lua
local m = DataCenter.HeroEffectSkillManager
for id, d in pairs(m.dataDict) do
  if m:CanUse(id) and (tonumber(d.num) or 0) > 0 then
    pcall(function() m:Use(id) end)   -- checks storage + sends only
  end
end
```

⚠️ `num=0` with `CanUse=true` = buff already active — `m:Use` sends but the server ignores it (rest does not decrease). Filter by `num>0` or the watch spams empty sends every tick.

### 9.2 Tasks — "Claim All" Button ✅ (sniffer)

Clicking the real button sends **`DailyQuestGetAllReward`**
(`receive.daily.task.and.stage.reward`) — covers daily quests AND stage rewards in a single send, no params. The server responds with `push.task.complete`, `push.achievement.update`, and the rewards.

Local gate (do not fire blindly):
`DailyTaskManager.dailyQuestTasks` → `state==1` = claimable,
`0`=in progress, `2`=claimed.
⚠️ **Trap**: `TaskManager.ReceiveOneTask(id)` (via `GetCanReceivedMainList`/`GetCanReceivedList`) **does not claim on the server** — it simply removes the id from the client list (the send goes via a cached ref that does not emit). Confirmed: tasks "claimed" this way remained pending on the server. Use `DailyQuestGetAllReward`.
`TaskRewardGetDayAct` (`task.reward.get.day.act`) = activity point milestones — separate send in the same panel.

---

## 10. UIManager

- `UIManager.Instance` (NOT `GetInstance`). Methods accessed via `getmetatable(um).__index`: `GetWindow(name)` → win|nil, `DestroyWindow(name)`, `GetWindowConfig`.
- `_G.UIWindowNames` — enum mapping name→name.
- **OPEN WINDOWS** = dict `um.windows` (name → {Name, PrefabPath, State}). `um.windowsConfig` = registered in the session; `otherWindowStack`/`windowStack` = internal stacks.
- The "picked up" modal after claims is **`UICommonRewardPopUp`** (97 refs in lua — opened by many views). Other names observed: `UIPresentGetRewardView`, `UIGiftPackageRewardGet`, `UIRewardBox`, `*RewardGet`, `*ResultPanel`, `*PopUp`, `*Success*`.
- Closing — GENERIC via pattern (static lists are insufficient):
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
- ⚠️ **Timing**: the modal is opened by the ASYNC RESPONSE from the server to your `SendMessage` — a dismiss executed in the same block as the sends runs BEFORE the popup exists (always closing 0). Close it as a separate step (~2s later or in the next tick).
- ⚠️ Hospital/repair: `UI_SUBuildRepair`, `UIHospitalView`, `UIHospitalMainView` return nil in `otherWindows` even with the window open — real registered name not identified. The view lives in `UIHospitalView` (`DOHospitalCure`) + `UIHospitalCtrl`. To locate the window object, enumerate `UIManager.Instance.otherWindows` while the panel is open.
## 11. Patterns and Techniques

### Method Access

```lua
getmetatable(m).__index.NombreMetodo   -- method on the class
m:Metodo()                             -- when the method is on the instance
```

### General Rules

- **int64**: UUIDs are exact Lua integers (`math.type=='integer'`) — pass them directly, never reinterpret or format.
- Safe iteration: `for k,v in pairs(t or {})`.
- Check existence: `local ok,e = pcall(m.Metodo, m, args)` and report `e`.
- The return value of `SendMessage` (incrementing seq-id) is **not** a server confirmation — verify the effect by reading the manager.

### Message Sniffer (`_G.__sniff_log`)

When a message is sent without error but the server ignores it, capture the **actual** UI send by wrapping `SendMessage`:

```lua
_G.__sniff_log = {}
_G.__sniff_pat = 'march|formation|detect'   -- deep dump pattern
local orig = SFSNetwork.SendMessage
_G.__sniff_orig = orig
local function deep(x, d)                    -- recursive dump
  if d<=0 or type(x)~='table' then return tostring(x):sub(1,22) end
  if x.ToLuaTable then                       -- SFSObject/SFSArray → table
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
SFSNetwork.SendMessage = function(md, ...)   -- DOT call! md = string name
  local a = {...}
  pcall(function()
    local line = '1:'..tostring(md)
    for i,v in ipairs(a) do
      line = line..' '..(i+1)..':'..tostring(v):sub(1,160)
    end
    local L = _G.__sniff_log
    L[#L+1] = line
    if #L > 60 then table.remove(L,1) end
    if tostring(md):match(_G.__sniff_pat or '') then   -- deep dump
      local out = tostring(md)..' |'
      for i,v in ipairs(a) do out = out..i..':{'..deep(v,8)..'} ' end
      _G.__march_dump4 = (_G.__march_dump4 or '')..'\n'..out
    end
  end)
  return orig(md, ...)
end
```

1. Install with `exec` (persists in `_G` even if you disconnect).
2. Perform the action manually in the UI.
3. Read: `exec "return table.concat(_G.__sniff_log,' | ')"` and `exec "return _G.__march_dump4"` for the deep dump.
4. Change the deep filter on the fly:
   `exec "_G.__sniff_pat='queue|alliance'"` (or `'.'` for everything).
**Pitfalls Learned (Dec 20):**
- `SendMessage` is **DOT-call**: signature `function(md, ...)` where `md` is
  the string name of the message — NOT `function(self, md, ...)` (self would be
  the name itself and `md` would become misaligned → checks `md==...`
  never match).
- `{...}` inside `pcall(function() ... end)` is a **silent compilation error**
  (`...` does not cross nested functions) → `load()` fails and the listener
  does not respond. Capture `local a={...}` BEFORE the pcall.
- The `MsgDefines.X` **are strings** (`'world.march.formation.new'`), not
  objects — and several names do not exist (`MsgDefines.GetDetectInfo`=nil
  even though sending `'get.detect.info'` works).
- `SFSObject`/`SFSArray` are classes with `.New()`, `PutLong/PutInt/
  PutUtfString/PutSFSArray/PutSFSObject`, `AddSFSObject`, and `ToLuaTable()`
  for inspection (`PutLuaArray` does NOT convert nested tables — they are
  discarded; build manually using `New()`+`AddSFSObject`).
- Each wrapper around `SendMessage` captures the previous one as an upvalue —
  `debug.getupvalue(func, n)` allows extracting the buried `orig` and
  reconstructing a clean chain (wrapper → orig) without restarting.

In contrast, `print` messages only appear via the dbg channel while an agent
is attached — which is why the buffer ends up in `_G`. It clears upon game
restart. This was how `hospital.cure` was captured after ~15 failed formats.

### Input Sniffer (`_G.__sniff_in`)

Symmetric to the previous one but over the **input dispatcher** — captures the
names of messages pushed by the server (to discover which push corresponds to
an event):

```lua
_G.__sniff_in = {buf={}, n=0}
local orig = SFSNetwork.HandleMessage
SFSNetwork.HandleMessage = function(...)
  local e = _G.__sniff_in
  e.n = e.n + 1
  e.buf[e.n] = tostring(select(1, ...))   -- arg1 = name of the message
  if e.n > 300 then e.n = 0 end           -- circular
  return orig(...)
end
-- read: exec "return table.concat(_G.__sniff_in.buf,' ')"
```

Observed real traffic: `push.al.help.new`, `push.al.help.update.batch`,
`push.queue.*`, `push.building.info`, `user.res.syn.new.batch`,
`push.item.add`, `push.achievement.update`, `push.all.notice`…

### Hooks in push handlers (reaction to events)

To react to a server event without polling: wrap the manager method that
`*Message.HandleMessage` invokes (name visible as strings in the decompiled
`.luac`), call the original, and act afterwards:

```lua
local qdt = getmetatable(DataCenter.QueueDataManager).__index
local ofin = qdt.QueueFinishHandle
qdt.QueueFinishHandle = function(self, ...)
  local r = ofin(self, ...)        -- game updates its data first
  pcall(_G.__queue_onchange)       -- our logic, always wrapped in pcall
  return r
end
```
Rules: (1) the hook resides in the class table → affects all instances and **persists in `_G` between detaches** (the game cleans it on restart; reinstall with flag `_G.__hook_vN`); (2) always use `pcall` — an error inside would break the game's real handler; (3) **dedup by uuid** — the manager's state does not reflect the effect of a sent message until the server responds, so without dedup each push would resend; (4) `get.*` responses from login do **not** pass through these handlers — a pre-existing state requires a backup sweep.