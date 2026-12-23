# Last Z — 내부 Lua API

클라이언트 자동화를 위한 Lua 표면 참조입니다.
**여기서 문서화된 모든 내용은 실제 게임에서 검증되었습니다.** — 각 메시지와 필드는 성공적으로 관찰된 호출이나 캡처된 실제 트래픽에서 유래합니다.

> **상태 규약:** ✅ 라이브로 검증됨 · ⚠️ 부분적/알려진 함정 · ❌ 작동하지 않음

## 목차

- [1. 전송 및 샌드박스](#1-전송-및-샌드박스)
- [2. 서버로 메시지 발송](#2-서버로-메시지-발송)
- [3. 동맹](#3-동맹)
- [4. 우편 V4](#4-우편-v4)
- [5. 레이더](#5-레이더)
- [6. 병원](#6-병원)
- [7. 채팅](#7-채팅)
- [8. 멤버 및 랭킹](#8-멤버-및-랭킹)
- [9. 일일 클레임](#9-일일-클레임)
- [10. UIManager](#10-uimanager)
- [11. 패턴 및 기법](#11-패턴-및-기법)

---

## 1. 전송 및 샌드박스

주입된 코드는 **메인 스레드 **(UpdateBeat) 에서 **Lua 5.3 Chunk** 로 실행됩니다. 샌드박스 규칙:

| 규칙 | 설명 |
|-------|---------|
| 반환값 | Chunk 는 `return <string>` 으로 끝나야 하며 — 값은 오케스트레이터로 돌아갑니다 |
| 오류 처리 | 서비스/CS/managers 에 대한 호출을 **항상** `pcall` 으로 감싸세요 |
| `load` | ✅ 존재함 |
| `loadstring` | ❌ 존재하지 않음 |
| `CS.System.IO.File.WriteAllText` | ❌ 충돌 (AOT 빌드에서 제거됨) — Lua 에서 파일 작성 불가 |

**유용한 글로벌**: `DataCenter`, `SFSNetwork`, `MsgDefines`, `ChatInterface`,
`ChatManager2`, `UIManager`, `UIWindowNames`, `EventManager`, `SFSArray`,
`SFSObject`, `MailInternalGroup`, `DetectEventState`, `DetectEventTypeSpecial`,
`NewQueueType`.

---

## 2. 서버로 메시지 발송

```lua
local ok, err = pcall(SFSNetwork.SendMessage, MsgDefines.<NOMBRE>, <params...>)
```

- `params` 는 각 메시지 클래스의 `OnCreate` 에 따라 **위치 인자 **(positional) 입니다.
- 메시지가 내부적으로 `SFSArray` 를 생성한다면, 직접 구축한 `SFSArray` 가 아닌 **Lua 테이블** 을 전달하세요.
- 또한, 문자열로 메시지를 **원시 이름** (raw name) 이라도 받습니다 (`'hospital.cure'`, `'queue.finish'`) — 이는 `MsgDefines` 의 항목이 존재할 때와 동일합니다.
- `pcall` 은 메시지가 성공적으로 보냈을 경우 `true` 를 반환하지만 — 서버가 처리했는지 **보장하지 않습니다 **(거절은 침묵적입니다). 반드시 해당 매니저를 읽어서 효과를 확인해야 합니다.
## 3. 연맹 (Alliance)

### 3.1 `AllianceScienceDataManager` — 기술 기증

**상태**

| 필드 | 의미 |
|-------|-------------|
| `useNum` | 오늘 남은 기증 횟수 |
| `maxNum` | 일일 한도 (=20) |
| `recommendId` | R4/R5 에서 ★ 표시된 기술의 ID — `alScienceList[id].star==1` 로 해당됨 |
| `refreshTimeBlock` | 1080000 ms (~18 분) — 각 차전지 (Charge) 의 재충전 간격 |
| `timePoint` | 다음 재충전 틱의 타임스탬프 |
| `alScienceList` | `id → {scienceId, curLevel, state, star, currentPro, needPro, resNum, research_consume}`; `state=1` 은 조사 중, `star=1` 은 추천됨 |

ID: `2xx` = 전투 탭 · `1xx`/`3xx` = 기타 탭.
`2060100` = **수리 키트** (전투 — 2026 년 12 월 추천).

**행동** ✅ `SFSNetwork.SendMessage(MsgDefines.AlScienceDonate, sci.recommendId)`

**경제적 효과** — 실시간 측정:

| 행동 | `accPoint` (스토어 통화) | `alliancePoint` (연맹 풀) |
|--------|:---:|:---:|
| 기술 기증 | 변화 없음 | 상승 (+268k 관측됨) |
| 연맹원 도움 | 변화 없음 | — |
| 선물 상자 열기 | **상승** — 알려진 유일한 출처 | — |

### 3.2 `AllianceHelpDataManager` — 도움 요청

**상태**

| 필드 | 의미 |
|-------|-------------|
| `otherHelpInfoList` | `uuid → {helpId(GUID str), name, nowCount, maxCount, helpType, stats}` — 도움을 줄 수 있는 항목들 |
| `myHelpInfoList` | 나의 요청사항 — 자기 자신을 돕을 수는 없음 |
| `helpNum` | 오늘 남은 도움 횟수 |
| `todayHelpPoint` | 오늘의 도움 점수 (한도 1000) |

**행동**

| 메시지 | 상태 | 주석 |
|---------|--------|------|
| `AllianceRenderHelp` + `helpId` | ✅ | 버튼의 실제 흐름 — `otherHelpInfoList` 를 비움 |
| `getmetatable(m).__index.OnHelpAll(m)` | ✅ | "모두 돕기" 버튼의 실제 핸들러 |
| `AlHelpAll` | ❌ | 자동 도움말 프리미엄 — 월간 카드 없이는 효과 없음 |

### 3.3 `AllianceGiftDataManager` — 선물

| 필드 | 의미 |
|-------|-------------|
| `giftNum` | 대기 중인 열기 예정 선물 수 |
| `giftInfoList`, `curLevel`, `curExp` | 상세 정보 및 진행도 |

✅ `AllianceReceiveAllGift` — 모두 열기 (`giftNum → 0`). **`accPoint` 의 출처.**

### 3.4 `AllianceShopDataManager` — 연맹 스토어 통화

| 필드 | 의미 |
|-------|-------------|
| `accPoint` | 자신의 연맹 통화 잔액 (예: 8 시간 방패 = 810) |
| `alliancePoint` | 연맹 포인트 풀 |
| `allianceBagList` | 판매 중인 아이템 (`id`, `price`) |

---
## 4. 메일 V4

⚠️ `MailDataManager.mailList` 는 **구식**(legacy) 코드이므로 비어 있습니다. 사용 금지.

메일은 **그룹**(`_G.MailInternalGroup`)에서 관리됩니다:

| gid | 그룹명 | gid | 그룹명 |
|-----|--------|-----|--------|
| 1 | system | 10 | battle |
| 2 | report | 11 | blackKnight |
| 3 | gather | 12 | expedDuel |
| 4 | alliance | 13/14 | trucks |
| 5 | favor | 15 | Activity |
| 6 | scout | 16 | Season |
| 7/8 | resSupport | 17 | Recharge |
| 9 | monsterReward | 18 | DestroyBuild |

**구조** — `DataCenter.MailFacade._groupManager:GetGroup(gid)` →
`g.mails`/`g.mailDict`(우측 `uid → mail`)에서, `mail.rewardStatus == 0`이면 미수상 상태입니다.
`g.unreadCount`는 읽지 않은 개수로, 무거운 스캔 수행 전의 가볍게 체크하는 역할을 합니다.

**버튼으로 인한 보상 전부 수상의 실제 확인** ✅(확인됨: 18 개 그룹, 736 건 메일, 미수상 0 건):

```lua
local rm = DataCenter.MailFacade._rewardManager
local rmt = getmetatable(rm).__index
pcall(rmt.SetAllReward, rm, true)
for gid = 1, 18 do pcall(rmt.ReadAndRewardGroup, rm, gid) end
```

- 수동 배치: `MailFacade._commandSender.SendRewardBatch(cs, {uid,...})`
- 목록 새로고침: `MailGetMutiV4, 0, 50, '0'`
## 5. 레이더

### `RadarCenterDataManager`

**상태** — `events` (`uuid → event`):

| 필드 | 의미 |
|-------|-------------|
| `uuid` | 정확한 int64 — 직접 전달, 절대 재파싱하지 마세요 |
| `eventId`, `pointId`, `relatedUuid` | 식별자 |
| `state` | 아래 열거형 확인 |
| `startTime`, `endTime` | 이벤트 윈도우 |
| `rewardList` | 보상 목록 |
| `completeByHelper` | 동맹원에 의해 완료됨 |

`_G.DetectEventState`: `0`=진행 중 · `1`=FINISHED (클레임 가능) ·
`2`=REWARDED · `3`=EXPIRED · `4`=HIDDEN.

**동작**

| 메시지 | 상태 | 메모 |
|---------|--------|------|
| `BatchDetectEventRewardReceive` + `{uuid,...}` | ✅ | UUID Lua 테이블 — 메시지가 SFSArray 를 생성함 |
| `DetectEventRewardReceive` + `uuid` | ✅ | 개별 클레임 |
| `AutoFinishDetectEvent` | ❌ | 효과 없음 (월간 카드) |
| `DetectInfoGetMessage` | ✅ | 이벤트 갱신 |
| `detect.event.help.start`/`end` + `uuid` | ✅ | 동맹원 지원 (type=19), 두 메시지가 연달아 전송됨 |

`DetectEventTemplateManager.detectEventTemplateDic[eventId]` → `.type`:
`19`=동맹원 지원 · `21`=월드 이벤트 (marcha) · `22`=NPC (marcha target=47).

### 5.1 레이더로 이벤트 이동 — `world.march.formation.new` (sniffer)

완전한 와이어캡처 (레이더 흐름 → 이벤트 → "이동" → "공격" →
형성 → "진군"):

```
world.march.formation.new <formationUuid> <target> <targetUid>
    '<srcPoint>;<dstPoint>' 0 -1 true <formationParam:SFSObject>
    101 -1 false -1 false 0
```

| Arg | 값 | 메모 |
|-----|-------|------|
| 1 `formationUuid` | int64 | 진군하는 형성 |
| 2 `target` | `2`=자원 / `47`=NPC | `47`=ATTACK_NPC_CITY (type=22) |
| 3 `targetUid` | `0` / `e.relatedUuid` | 레이더 이벤트의 relatedUuid |
| 4 `path` | `'342327;318316'` | `world_main_pos`;`이벤트.pointId` |
| 8 `autoBackHome` | `true` | 자동으로 집으로 돌아감 |
| 9 `formationParam` | `SFSObject` | 아래 스키마 확인 |
| 10 `targetServer` | `101` | 월드 서버 |

`formationParam` (dataHolder) — `SFSObject.New()` 로 생성:

```lua
fp:PutSFSArray('formations', <3 개 dataHolder 의 SFSArray>)
fp:PutSFSArray('heroInfos',   <진군하는 형성의 SFSArray>)
fp:PutLong('uuid',  formationUuid)
fp:PutLong('power', FormationUtil.GetFormationPowerByUuid(uuid))
```

각 형성 dataHolder 는 `user.save.formation.temp.hero` 와 동일한 형식을 따릅니다: `{heroInfos=<{heroUuid=long,index=int} 의 SFSArray>, uuid=<long>, power=<long>}` — **heroInfos 는 영웅들**입니다 (`{heroUuid, index}`). 병사들은 전송되지 않습니다. 서버는 이미 저장된 형성의 구성을 알고 있습니다.

데이터: `ArmyFormationDataManager:GetOneArmyInfoByIndex(1..3)` →
`ArmyFormationInfo{uuid,index,heroes={heroUuid=index},soldiers={id=n},
state(0=libre),ownerUid,overlordUuid,maxNum}`. 소유 도시:
`LuaEntry.Player.world_main_pos` (int, 예: 342327).

로딩된 헬퍼: `_G.__march_send(fid, dstPoint, target, targetUid)` — 실제 '전투' 이벤트에 대한 검증이 필요합니다.
## 6. 병원

**SFSNetwork.SendMessage** 스니퍼에 의해 발견된 포맷 (참조: [§11](#11-patrones-y-técnicas)) — 실제 포맷이 포착되기 전, 서버는 실수 없이 무려 약 15 개의 다른 포맷을 묵묵히 무시했습니다.

### 6.1 상태 — `DataCenter.HospitalManager`

| 필드/메서드 | 의미 |
|--------------|-------------|
| `IsHaveInjuredSolider()` | 병원에 부상자가 있는 경우 |
| `GetHospitalCount()` / `GetHospitalMaxCount()` | 점유율 / 수용 능력 |
| `allHospital` | `armyId → {dead=치유 대기 중, heal=치료 중}` |
| `CheckSendFinish()` | 송금 주기가 미결제 상태인가요? |
| `helpNum` | 현재 배치에 대한 미처리 지원 요청 수 |

### 6.2 대기열 — `QueueDataManager:GetQueueByType(NewQueueType.Hospital)` (type=3)

| 필드 | 의미 |
|-------|-------------|
| `uuid` | **메시지에 사용됨** |
| `funcUuid` | ⚠️ 다른 UUID 입니다 — 메시지에서는 절대 사용하지 마세요 |
| `isHelped` | 0/1 — 이미 해당 대기열에 대해 동맹의 지원을 요청한 경우 |
| `IsEnd()` | 대기열 종료, 송금 대기 중 |
| `startTime`, `endTime` | 소요 시간 (약 2 시간, 배치 100/32/42 기준) |
| `state`, `qid`, `type` | 대기열 메타데이터 |

### 6.3 실제 흐름 (UI 의 "치유" 버튼을 누르면 포착됨)

| # | 메시지 | 매개변수 | 효과 |
|---|---------|--------|--------|
| 1 | `hospital.cure` | `{arr={[armyId]=healNum,...}, gold=0}` | 배치 추가 — `arr` 은 **id→num 맵**이며 객체 배열이 아님 |
| 2 | `al.call.help` | `q.uuid, 1, q.type, q.itemId` | 해당 대기열에 대한 동맹 지원 요청 |
| 3 | `queue.ccd.m.new` | `{isGold=0, qUUID=q.uuid, itemIDs='200241;6'}` | 아이템으로 대기열 가속화 — ✅ 봇에서 사용됨 |
| 4 | `queue.finish` | `{uuid=q.uuid}` | 종료된 대기열에 대한 송금 실행 |

**지원 요청을 위한 최적의 방법** (손잡기 버튼) ✅ —
`AllianceHelpDataManager.SendCallHelp(m, uuid, helpType, itemId)` 를 통해 ( `getmetatable(m).__index` ) 내부적으로 `AllianceHelpType`( `Building=0`, `Queue=1`, `FIX_BUILDING=2`, `None=-1`) 을 처리합니다. 대기열의 경우 `q.uuid, 1, q.type…`를 사용하여 단순히 병원에만 붙여넣는다는 원래 `al.call.help` 메시지를 수정합니다. `state==2` 및 `isHelped==0`(및 `funcUuid ~= 0`, 빈 슬롯 제외) 인 모든 것을 `GetAllQueue()` 로 반복하세요.

⚠️ 원래 `al.call.help`: `PutLong uuid, PutInt type(=1 Queue), PutInt qType, PutUtfString itemId` — `itemId` 는 상수 `'1;0'` 가 아닌 **대기열 필드**(`'107107;140;0'` 등) 입니다.

⚠️ **주요 함정:** `uuid` ≠ `funcUuid`. 메시지는 2 번, 3 번, 4 번은 `uuid` 를 사용합니다. `funcUuid` 를 보내면 침묵으로 실패합니다.

### 6.4 대기열 푸시 — 이벤트에 따른 반응

대기열 푸시는 `SFSNetwork.HandleMessage` → `MsgDefines.<이름>.HandleMessage` → 관리자의 메서드로 전달됩니다:

| 푸시 | `QueueDataManager` 핸들러 | 의미 |
|------|-------------------------------|-------------|
| `push.queue.update` | `QueueFinishHandle` | 대기열이 **종료됨** → 송금 대기 중 |
| `push.queue.add` | `UpdateQueueData` | 새로운 대기열 생성 (`isHelped=0` 로 표시됨) |
| `push.queue.del` | `DeleteQueueByUuid` | 대기열 삭제 (송금 후) |
`watch` 는 `LUA_HOOK_QUEUES`, `_G.__qhook_v1` 같은 후크 (hooks) 를 설치하여 `QueueFinishHandle` 과 `UpdateQueueData` 를 감싸고 있습니다. 원본 함수를 호출한 직후에는 `__queue_onchange` 가 실행되어 전체 큐의 `IsEnd`(즉, `queue.finish`) 상태를 확인하고 병원 일괄 처리 (batch) 를 대기열에 추가하며 `isHelped==0`인 경우 (`SendCallHelp`) 도움을 요청합니다. 종료 → 수거 → 치유 → 도움요청까지의 전체 연쇄는 1 초 이내에 완료되며, 폴링 없이 자동으로 처리됩니다.

⚠️ **중복 제거가 필수적** (`_G.__fin_sent`, `__help_sent`를 UUID 기반으로 사용): 큐는 서버가 처리할 때까지 `IsEnd` 또는 `isHelped==0` 상태를 유지합니다. 중복 제거 기능이 없는 경우, 매번 푸시 (push) 가 오면 메시지가 다시 전송됩니다. 후크로 처리되지 않는 상황으로는 로그인 **전**에 이미 종료된 큐가 `get.*` 응답으로 전달되는 경우가 있으며, 이를 백업 스캔 (`LUA_WATCH_QUEUES`, 60 초마다 실행) 이 처리합니다.

### 6.5 명령어

```bash
python -u lastz_agent.py heal
```

논리 (`LUA_HEAL`): `IsEnd`인 경우 큐를 수거하고, `heal==0`인 군대에 대해 `{107207=100, 107107=32, 107007=42}`와 같이 일괄 처리를 담은 배열 (`arr`) 을 생성한 뒤 `hospital.cure` 를 보냅니다. 이후 다시 큐를 재조회하여 `al.call.help` 를 전송합니다. `watch` 에서 사이클을 트리거하는 것은 푸시 후크 (§6.4)이며, 60 초 스캔은 백업용으로 남아있습니다. 큐가 `isHelped` 없이 실행 중이라면 새로운 일괄 처리가 있더라도 도움이 필요하면 요청합니다.

### 6.6 큐 속도 향상 — `queue.ccd.m.new` ✅ (스니퍼)

UI 는 `{isGold=0, qUUID=<uuid>, itemIDs='<id>;<n>'}`을 전송하며, 한 번의 전송에 id;n 쌍 하나씩 포함됩니다. 봇은 이 정보를 치유 (`_G.__su_apply`, `LUA_SU_FN`) 에 적용합니다: 인벤토리는 `ItemData.ItemInfos`(필드 `count`) 에서 확인하고, 아이템당 소요 시간은 `ItemTemplateManager:GetItemTemplate(id).para1`(`'5;m'`, `'8;h'`, `'1;d'`) 에서 확인하며, **카테고리는 `type2`**입니다.

| type2 | 패밀리 | 명명법 |
|-------|---------|----------------|
| 1 | 200200-207 | 1m→5d |
| 3 | 200230-235 | 1m→8h |
| 4 | 200240-246 | 1m→8h — **치유** (실시간 검증 완료) |
| 6 | 200220-227 | 1m→5d |
| 7 | 200210-217 | 1m→5d |

⚠️ **서버는 적용되지 않는 type2 를 조용히 거부**합니다 (테스트 결과: type2=3 을 병원에 적용하면 전송은 성공하지만 효과는 없고 아이템은 그대로 남음). 각 큐 타입마다 스니퍼에서 포착한 type2 만 사용하세요.

그레디디 알고리즘: 큰 것从小→작은 것 순서로 처리, `floor(rest/sec)` 계산 및 90 초 미만 잔여 시간은 작은 아이템이 큐를 종료시키지 않는 한 소모하지 않음.
**중복 제거 `_G.__su_sent`는 `uuid→endTime`으로 수행** (UUID 만으로는 안 됨): 서버가 각 아이템마다 `endTime`을 줄이기 때문에, 스윕은 상태가 진행될 때만 재적용합니다. `true`로 표시하면 첫 번째 패스 이후 큐를 영구적으로 막아버립니다 (12 월 20 일 버그: 약 2 시간 남은 큐가 다시 속도가 나지 않음). 전송 **전**에 표시하여 푸시가 도달할 때까지 이중 소모를 방지합니다. 게이트: `config.json`의 `heal_speedup`(기본값 true) 사용. 검증 결과: 한 패스당 15 개 아이템 소비, `endTime`이 44 분 감소.

⚠️ **ItemInfos 는 내부 슬롯 키로 인덱싱되며, itemId 로는 아닙니다** — `ItemInfos[200240]`는 존재하는 아이템임에도 nil 을 반환합니다. 이를테이션하여 `info.itemId` 및 `info.count`를 읽어야 합니다. 큐: 실제 사전은 `QueueDataManager.queueDic`(실제에는 `queueList` 가 없음; 스윕은 `GetAllQueue()` 사용) 입니다.
**소스 코드** — `lua_all/slg/HospitalManager.luac`, `net/HospitalCureMessage.luac` (`OnCreate`에서 `param`을 `pairs` 로 반복하여 `PutUtfString armyId` + `PutInt healNum` + `gold`/`hospitalType`/`itemIDs` 를 설정함), `ui_other_5/UIHospitalView.luac` (`DOHospitalCure`, 치유 버튼), `ui_other_5/UIHospitalCtrl.luac`.

---

## 7. 채팅

### `ChatInterface` / `ChatManager2`

**읽기** ✅ `ChatInterface.getRoomData(rid).msgs` → `seqId`, `senderName`, `msg`, `serverTime`.

**방 ID**

| 방 이름 | 접근 방법 |
|--------|----------|
| 동맹 채팅 | `ChatInterface.getAllianceRoomId()` |
| R4/R5 장교 채팅 | `ChatManager2.Instance.Room.r4r5RoomId` |
| 기타 | `ChatManager2.Instance.Room` 내의 `countryRoomId`, `strongKingdomRoomId`, `crossServerRoomId`, `svsRoomId`, `seasonRoomId`, `momentRoomId`, `dragonRoomId` |

**전송** ✅ (검증됨 — `true` 를 반환함):

```lua
local mgr = ChatInterface.getRoomMgr(rid)
local m = mgr:CreateChatMessage({})
m.msg = '텍스트'  m.roomId = rid  m.media = ''
ChatManager2.Instance.Ctrl:OnChatSendMsg(m)
```

⚠️ 채팅을 위해 `EventManager:Broadcast` 를 사용하지 마세요 — 메신저는 UI 가 등록되어 있을 때만 존재합니다.

---

## 8. 구성원 및 랭킹

### `AllianceMemberDataManager`

`allianceMembers` (`uid` → `member`):

| 필드 | 의미 |
|------|------|
| `name`, `rank`(1~5) | 사용자 식별 정보 |
| `power`, `mainCityLv`, `armyKill` | 성과 지표 |
| `online`, `offLineTime` | 접속 상태 및 오프라인 시간 |
| `uid`, `curServerId`, `joinTime` | 고유 식별자 |

기타: `r4orR5List`(개수), `alliancePositionDic`.

**헌공 랭킹** ✅ — `DailyAllianceDonaterRank` / `WeekAllianceDonaterRank` → `donaterRankList` 에 저장됨.
## 9. 일일 클레임

모든 ✅ 항목은 매개변수 없이 `SFSNetwork.SendMessage(MsgDefines.X)` 를 통해 전송합니다:

| 메시지 | 클레임 |
|---------|---------|
| `DailyQuestGetAllReward` | 일일 퀘스트 |
| `TaskRewardGetDayAct` | 활동 포인트 |
| `VipGetEveryDayReward` | 일일 VIP 선물 |
| `ReceiveBattlePassAllReward` | 배틀 패스 |
| `PveTaskRewardGetAll` | PVE 보상 |

**관련 상태:**

- `VIPManager.vipinfo` → `everyDayReward` (1=이용 가능), `vipLv`
- `DailyTaskManager` → `dailyQuestTasks`, `DailyQuestGetAllTaskReward`
- `TaskManager` → `GetCanReceivedMainList()`, `GetCanReceivedList` (state=1)
- `BuildManager:UseNewResBatchCollect()` → bool — 버블 모으기 ✅
- `ItemManager`, `ArenaManager`, `HeroBountyDataManager` (`StartHeroBountyTask`), `MonthCardNewManager`

### 9.0 수집 보상 — `gather.collect.reward` ✅ (sniffer)

마무리된 수집 행진은 청구 가능한 보상을 축적합니다.
UI 는 `gather.collect reward <lua-uuid 배열>` 을 전송합니다 (미처리 대기 중인 모든 항목을 한 번에 — 33 개 uuid 캡처).

출처: `CollectRewardDataManager.collectRewardList` (`uuid → obj`).
클레임: 리스트의 uuids → 배열로 전송.

```lua
local gu = {}
for u in pairs(DataCenter.CollectRewardDataManager.collectRewardList or {}) do
  gu[#gu+1] = u
end
if #gu > 0 then
  SFSNetwork.SendMessage('gather.collect.reward', gu)
end
```

워치 (watch) 는 45 초마다 청구합니다 (`gather` 방출). 또한 다음 항목이 캡처되었습니다:
`add.like <playerUid> <type>` (프로필 좋아요 — 자동화 불가, 일일 게이트 없음).

### 9.1 연료/히어로 효과 스킬 — `HeroEffectSkillManager` ✅

건물 위의 버블을 누를 때 스니퍼로 캡처됨:
`use.hero.effect.skill <effectId> <num>` (예: `30301 100.0` = 연료).

| `dataDict[effectId]` 필드 | 의미 |
|------------------------------|---------------------------------------------|
| `heroId`, `skillId` | 소유 히어로 및 해당 스킬 |
| `num` | 청구 가능한 수량 — **num>0 = 미처리 클레임 있음** |
| `rest` (`GetRestNum`) | 남은 사용 횟수 |
| `time` | 마지막 사용 타임스탬프 |
| `costNum` | 항상 `INT_MAX` (실제 비용 없음) |

```lua
local m = DataCenter.HeroEffectSkillManager
for id, d in pairs(m.dataDict) do
  if m:CanUse(id) and (tonumber(d.num) or 0) > 0 then
    pcall(function() m:Use(id) end)   -- 재고 확인 및 단일 전송
  end
end
```

⚠️ `num=0` 이지만 `CanUse=true` 인 경우 = 이미 활성 버프 — `m:Use` 는 전송되지만 서버는 무시 (rest 감소 안 됨). `num>0` 으로 필터링하거나 워치는 매 틱마다 빈 전송을 스팸합니다.

### 9.2 퀘스트 — "전체 청구" 버튼 ✅ (sniffer)

실제 버튼을 누르면 **`DailyQuestGetAllReward`**가 전송됩니다 (`receive.daily.task.and.stage.reward`).
이 메시지는 일일 퀘스트와 스테이지 보상을 한 번의 전송으로 모두 처리하며 매개변수는 필요하지 않습니다. 서버는 `push.task.complete`, `push.achievement.update` 및 보상 항목으로 응답합니다.

로컬 게이트 (맹목적으로 실행 금지):
`DailyTaskManager.dailyQuestTasks` → `state==1` = 청구 가능,
`0`=진행 중, `2`=청구됨.
⚠️ **덫 (Trap)**: `TaskManager.ReceiveOneTask(id)` (via
`GetCanReceivedMainList`/`GetCanReceivedList`) 는 **서버에서 아이템을 수거하지 않습니다** — 단순히 클라이언트 목록에서 id 를 제거할 뿐입니다 (전송은 캐싱된 참조를 통해 이루어지며, 이 과정에서는 이벤트가 발생하지 않습니다). 확인됨: 이렇게 "수거"된 태스크들은 여전히 서버에서 대기 상태였습니다. `DailyQuestGetAllReward` 사용 권장.
`TaskRewardGetDayAct` (`task.reward.get.day.act`) = 활동 점수 마일스톤 — 별도의 전송 (send) 을 같은 패널에서 수행합니다.

---

## 10. UIManager

- `UIManager.Instance` 사용 (`.GetInstance` 는 아님). 메서드는
  `getmetatable(um).__index`: 를 통해 호출: `GetWindow(name)` → win|nil,
  `DestroyWindow(name)`, `GetWindowConfig`.
- `_G.UIWindowNames` — name 에 대한 enum 이름 매핑.
- **열린 윈도우** = dict `um.windows` (name → {Name, PrefabPath,
  State}). `um.windowsConfig` 는 세션에 등록됨;
  `otherWindowStack`/`windowStack` 은 내부 스택임.
- "수거 완료" 모달은 **`UICommonRewardPopUp`** 입니다 (루아에서 97 회 참조 — 많은 뷰에서 이를 엽니다). 기타 관찰된 이름:
  `UIPresentGetRewardView`, `UIGiftPackageRewardGet`, `UIRewardBox`,
  `*RewardGet`, `*ResultPanel`, `*PopUp`, `*Success*`.
- **닫기** — 일반적인 패턴 사용 (고정된 리스트로는 부족함):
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
- ⚠️ **타이밍**: 모달은 서버에서 온 **ASYNCHRONOUS 응답**으로 열립니다 (자신의 `SendMessage` 에 대한 응답). 동일한 실행 순서에서의 dismiss 는 팝업이 생성되기 전에 수행되어 항상 0 개의 창을 닫습니다. 따로 단계로 닫기 (~2 초 후 또는 다음 틱).
- ⚠️ 병원/수리: `UI_SUBuildRepair`, `UIHospitalView`,
  `UIHospitalMainView` 는 `otherWindows` 에서 nil 을 반환하며, 윈도우가 열려 있어도 실제 등록된 이름을 식별하지 못합니다. 해당 뷰는 `UIHospitalView` (`DOHospitalCure`) + `UIHospitalCtrl` 에서 살아있습니다. 윈도우 객체를 찾기 위해 패널이 열린 상태에서 `UIManager.Instance.otherWindows` 를 열거하세요.

---
## 11. 패턴과 기법

### 메서드 접근

```lua
getmetatable(m).__index.NombreMetodo   -- 클래스 내의 메서드
m:Metodo()                             -- 인스턴스에 있는 경우 메서드 호출
```

### 일반 규칙

- **int64**: UUID 는 Lua 의 정수 타입 (`math.type=='integer'`) 으로 정확한 값이어야 합니다. 직접 전달해야 하며, 재해석하거나 포맷팅해서는 안 됩니다.
- 안전한 반복: `for k,v in pairs(t or {})` 사용.
- 존재 확인: `local ok,e = pcall(m.Metodo, m, args)`를 사용하여 호출 후 에러 `e` 를 보고하세요.
- `SendMessage` 의 반환 값 (증가하는 seq-id) 은 서버의 승인을 의미하는 것이 아닙니다. 상태를 확인하려면 매니저를 읽어야 합니다.

### 메시지 스니퍼 (`_G.__sniff_log`)

메시지가 에러 없이 전송되지만 서버에서 무시되는 경우, UI 에서 `SendMessage` 을 감싸 실제 송신을 포착해야 합니다.

```lua
_G.__sniff_log = {}
_G.__sniff_pat = 'march|formation|detect'   -- 깊은 덤프를 위한 패턴
local orig = SFSNetwork.SendMessage
_G.__sniff_orig = orig
local function deep(x, d)                    -- 재귀적 덤핑 함수
  if d<=0 or type(x)~='table' then return tostring(x):sub(1,22) end
  if x.ToLuaTable then                       -- SFSObject/SFSArray → 테이블로 변환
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
SFSNetwork.SendMessage = function(md, ...)   -- DOT 콜! md 는 문자열 이름입니다.
  local a = {...}
  pcall(function()
    local line = '1:'..tostring(md)
    for i,v in ipairs(a) do
      line = line..' '..(i+1)..':'..tostring(v):sub(1,160)
    end
    local L = _G.__sniff_log
    L[#L+1] = line
    if #L > 60 then table.remove(L,1) end
    if tostring(md):match(_G.__sniff_pat or '') then   -- 깊은 덤핑 수행
      local out = tostring(md)..' |'
      for i,v in ipairs(a) do out = out..i..':{'..deep(v,8)..'} ' end
      _G.__march_dump4 = (_G.__march_dump4 or '')..'\n'..out
    end
  end)
  return orig(md, ...)
end
```

1. `exec` 명령어로 설치하세요 (디시 연결 후에도 `_G` 에 유지됩니다).
2. UI 에서 수동으로 작업을 수행합니다.
3. 다음 명령어를 실행하여 로그를 확인하세요: `exec "return table.concat(_G.__sniff_log,' | ')"`.
   깊은 덤프 확인은 `exec "return _G.__march_dump4"` 를 실행하십시오.
4. 실시간으로 깊은 덤프 필터링을 변경할 수 있습니다:
   `exec "_G.__sniff_pat='queue|alliance'"` (또는 전체를 보고 싶다면 `'.'` 사용).
**피트폴스 (Pitfalls) 학습 (20-12):**
- `SendMessage`는 **DOT-call**입니다: 시그니처 `function(md, ...)`이며 여기서 `md`는 메시지 이름 문자열입니다. 이는 `function(self, md, ...)`과 다릅니다 (여기서 self는 클래스/객체 자기 참조이므로). 만약 `self`를 사용했다면 인자가 맞지 않게 되어 `md`가 정렬되지 않으므로 `md==...`와 같은 확인식 매칭이 결코 일어나지 않습니다.
- `{...}`는 `pcall(function() ... end)` 내부에서 **침묵 컴파일 오류**입니다 (`...` 은 중첩된 함수를 넘겨받지 못함) → `load()`가 실패하고 리스너가 응답하지 않습니다. `{...}`를 pcall 앞에 있는 `local a={...}` 로 먼저 캡처하세요.
- `MsgDefines.X`들은 **문자열**입니다 (`'world.march.formation.new'`). 객체가 아닙니다. 또한 여러 이름은 존재하지 않습니다 (`MsgDefines.GetDetectInfo`=nil 임에도 불구하고 `'get.detect.info'`를 보내는 것은 작동함).
- `SFSObject`/`SFSArray`는 `.New()`, `PutLong/PutInt/PutUtfString/PutSFSArray/PutSFSObject`, `AddSFSObject` 및 인스펙션 (`PutLuaTable`)을 위해 사용되는 클래스입니다. (`PutLuaArray`는 중첩된 테이블을 변환하지 않고 이를 제외시킵니다. 따라서 `New()`와 `AddSFSObject`를 사용하여 수동으로 빌드해야 합니다).
- `SendMessage`의 각 래퍼 (wrapper) 는 이전 래퍼를 업밸류 (upvalue) 로 포착합니다 — `debug.getupvalue(func, n)`을 사용하면 매장된 `orig`을 추출하여 재구성할 수 있습니다 (재시작 없이 한 래퍼 → orig 으로).

반면 `print`은 게임이 재시작될 때까지 애그전트가 연결되어 있는 동안에만 dbg 채널을 통해 전달됩니다. 이것이 `_G`의 버퍼가 존재하는 이유입니다. 이는 게임을 재시작함으로써 클리닝됩니다. 따라서 ~15 회 실패한 포맷 후에도 `hospital.cure`를 성공적으로 캡처할 수 있었습니다.

### 입력 스니퍼 (`_G.__sniff_in`)

이전과 대칭적이지만 **입력 디스패처**에 대해 적용됩니다 — 서버에서 푸시하는 메시지 이름을 포착합니다 (어떤 이벤트가 어떤 푸시에 대응되는지 발견하기 위해):

```lua
_G.__sniff_in = {buf={}, n=0}
local orig = SFSNetwork.HandleMessage
SFSNetwork.HandleMessage = function(...)
  local e = _G.__sniff_in
  e.n = e.n + 1
  e.buf[e.n] = tostring(select(1, ...))   -- arg1 = 메시지 이름
  if e.n > 300 then e.n = 0 end           -- 원형 버퍼
  return orig(...)
end
-- 읽기: exec "return table.concat(_G.__sniff_in.buf,' ')"
```

관찰된 실제 트래픽: `push.al.help.new`, `push.al.help.update.batch`, `push.queue.*`, `push.building.info`, `user.res.syn.new.batch`, `push.item.add`, `push.achievement.update`, `push.all.notice`...

### 푸시 핸들러의 후크 (이벤트 기반 반응)

서버 이벤트에 polling 없이 반응하기 위해, `*Message.HandleMessage`가 호출하는 매니저 메소드를 래핑하여 원래 함수를 호출한 후 동작합니다 (`.luac` 디컴파일된 문자열에서 볼 수 있는 이름):

```lua
local qdt = getmetatable(DataCenter.QueueDataManager).__index
local ofin = qdt.QueueFinishHandle
qdt.QueueFinishHandle = function(self, ...)
  local r = ofin(self, ...)        -- 게임이 먼저 데이터를 업데이트합니다
  pcall(_G.__queue_onchange)       -- 우리의 로직 (항상 pcall 사용)
  return r
end
```
규칙: (1) 훅은 클래스 테이블에 존재하므로 모든 인스턴스에 영향을 미치며, **_G에서 detache 사이에도 지속**됩니다(게임이 재시작 시 클리닝됨; 플래그 `_G.__hook_vN`로 다시 설치 가능); (2) `pcall`를 반드시 사용해야 함 — 내부에서 오류가 발생하면 게임의 실제 핸들러가 파괴될 수 있음; (3) **UUID별 중복 방지** — 매니저 상태는 서버가 응답할 때까지 전송된 메시지의 효과를 반영하지 않으므로, dedup 없으면 각 푸시가 재전송됨; (4) 로그인 관련 `get.*` 응답은 이 핸들러를 거치지 않음 — 사전에 존재하는 상태는 백업 스킨이 필요합니다.