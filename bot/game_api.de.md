# Last Z — Inner Lua API

Referencia zur Lua-Oberfläche des Clients für die Automatisierung.
**Alle hier dokumentierten Informationen wurden im echten Spiel verifiziert** — jede Nachricht und jeder Feldwert stammt von einer erfolgreichen beobachteten Aufruf oder aus erfasstem echtem Verkehr.

> **Status-Konventionen:** ✅ live verifiziert · ⚠️ partiell/bekannte Falle · ❌ funktioniert nicht

## Inhalt

- [1. Transport und Sandbox](#1-transport-und-sandbox)
- [2. Senden von Nachrichten an den Server](#2-senden-von-nachrichten-an-den-server)
- [3. Allianz](#3-allianz)
- [4. Postfach V4](#4-postfach-v4)
- [5. Radar](#5-radar)
- [6. Krankenhaus](#6-krankenhaus)
- [7. Chat](#7-chat)
- [8. Mitglieder und Rankings](#8-mitglieder-und-rankings)
- [9. Tägliches Gebietsschutz](#9-taegliches-gebietschutz)
- [10. UIManager](#10-uimanager)
- [11. Muster und Techniken](#11-muster-und-techniken)

---

## 1. Transport und Sandbox

Der injizierte Code läuft als **Lua 5.3 Chunk im Hauptthread** (UpdateBeat). Sandbox-Regeln:

| Regel | Detail |
|-------|--------|
| Rückgabewert | Der Chunk muss mit `return <string>` enden — der Wert kehrt zum Orchestrator zurück |
| Fehler | Aufrufe an Services/CS/managers IMMER in `pcall` einwickeln |
| `load` | ✅ existiert |
| `loadstring` | ❌ existiert nicht |
| `CS.System.IO.File.WriteAllText` | ❌ stürzt ab (in AOT-Builds gestrichen) — Dateien können nicht aus Lua geschrieben werden |

**Nützliche Globale:** `DataCenter`, `SFSNetwork`, `MsgDefines`, `ChatInterface`,
`ChatManager2`, `UIManager`, `UIWindowNames`, `EventManager`, `SFSArray`,
`SFSObject`, `MailInternalGroup`, `DetectEventState`, `DetectEventTypeSpecial`,
`NewQueueType`.

---

## 2. Senden von Nachrichten an den Server

```lua
local ok, err = pcall(SFSNetwork.SendMessage, MsgDefines.<NAMEN>, <params...>)
```

- `params` sind **positional** gemäß dem `OnCreate` jeder Nachricht-Klasse.
- Wenn die Nachricht intern ein `SFSArray` erstellt, übergeben Sie eine **Lua-Tabelle**, niemals
  ein manuell erstelltes `SFSArray`.
- Akzeptiert auch den **rohen Nachrichtennamen** als String
  (`'hospital.cure'`, `'queue.finish'`) — entspricht dem Eintrag in
  `MsgDefines` wenn dieser existiert.
- `pcall` gibt `true` zurück, wenn die Nachricht gesendet wurde — **garantiert nicht**, dass der Server sie verarbeitet (Ablehnungen sind stillschweigend). Prüfen Sie immer die Wirkung, indem Sie den entsprechenden Manager auslesen.
## 3. Allianz

### 3.1 `AllianceScienceDataManager` — Technologie-Donation

**Status**

| Feld | Bedeutung |
|-------|-------------|
| `useNum` | Verbleibende Spendengrenzen für den heutigen Tag |
| `maxNum` | Tageslimit (=20) |
| `recommendId` | ID der von R4/R5 mit ★ markierten Technologie — verweist auf `alScienceList[id].star==1` |
| `refreshTimeBlock` | 1080000 ms (~18 Min.) — Neuladezeitintervall pro Ladung |
| `timePoint` | Zeitstempel für den nächsten Neulade-Tick |
| `alScienceList` | `id → {scienceId, curLevel, state, star, currentPro, needPro, resNum, research_consume}`; `state=1` forscht, `star=1` empfohlen |

IDs: `2xx` = Kampftab · `1xx`/`3xx` = andere Tabs.
`2060100` = **Reparatur-Kit** (Kampf — empfohlen seit Dez. 2026).

**Aktion** ✅ `SFSNetwork.SendMessage(MsgDefines.AlScienceDonate, sci.recommendId)`

**Ökonomischer Effekt** — live gemessen:

| Aktion | `accPoint` (Shop-Währung) | `alliancePoint` (Allianzpools) |
|--------|:---:|:---:|
| Tech spenden | keine Änderung | steigt (+268k beobachtet) |
| Verbündeten helfen | keine Änderung | — |
| Geschenke öffnen | **steigt** — einzige bekannte Quelle | — |

### 3.2 `AllianceHelpDataManager` — Hilfen

**Status**

| Feld | Bedeutung |
|-------|-------------|
| `otherHelpInfoList` | `uuid → {helpId(GUID str), name, nowCount, maxCount, helpType, stats}` — die, denen du helfen **kannst** |
| `myHelpInfoList` | Deine Anfragen — nicht selbst hilfsbereitbar |
| `helpNum` | Verbleibende Hilfen zum Geben für den heutigen Tag |
| `todayHelpPoint` | Tages-Hilfpunkte (Limit 1000) |

**Aktionen**

| Nachricht | Status | Hinweis |
|---------|--------|------|
| `AllianceRenderHelp` + `helpId` | ✅ | Echte Button-Logik — leert `otherHelpInfoList` |
| `getmetatable(m).__index.OnHelpAll(m)` | ✅ | Echter Handler für den "Allen helfen"-Button |
| `AlHelpAll` | ❌ | Premium-Self-Hilfe — ohne Monatskarte unwirksam |

### 3.3 `AllianceGiftDataManager` — Geschenke

| Feld | Bedeutung |
|-------|-------------|
| `giftNum` | Ungeöffnete geschenkte Pakete |
| `giftInfoList`, `curLevel`, `curExp` | Details und Fortschritt |

✅ `AllianceReceiveAllGift` — öffnet alle (`giftNum → 0`). **Quelle für `accPoint`.**

### 3.4 `AllianceShopDataManager` — Shop-Währung

| Feld | Bedeutung |
|-------|-------------|
| `accPoint` | Kontostand der eigenen Allianz-Währung (z. B. Schild 8h = 810) |
| `alliancePoint` | Allianz-Pool für Punkte |
| `allianceBagList` | Verkaufte Gegenstände (`id`, `price`) |

---
## 4. E-Mail V4

⚠️ `MailDataManager.mailList` ist **veraltet (legacy)** — sie bleibt leer und sollte nicht verwendet werden.

Der E-Mail-Vorgang findet in **Gruppen** (`_G.MailInternalGroup`) statt:

| gid | Gruppe | gid | Gruppe |
|-----|--------|-----|--------|
| 1   | system | 10  | battle |
| 2   | report | 11  | blackKnight |
| 3   | gather | 12  | expedDuel |
| 4   | alliance | 13/14 | trucks |
| 5   | favor | 15  | Activity |
| 6   | scout | 16  | Season |
| 7/8 | resSupport | 17  | Recharge |
| 9   | monsterReward | 18  | DestroyBuild |

**Struktur** — `DataCenter.MailFacade._groupManager:GetGroup(gid)` →
`g.mails` / `g.mailDict` (`uid → mail`); `mail.rewardStatus == 0` = ausstehend.
`g.unreadCount` = ungelesen (billiger Filter vor dem schweren Scan).

**Alle Belohnungen per Button abholen** ✅ (verifiziert: 18 Gruppen, 736 E-Mails, 0 ausstehend):

```lua
local rm = DataCenter.MailFacade._rewardManager
local rmt = getmetatable(rm).__index
pcall(rmt.SetAllReward, rm, true)
for gid = 1, 18 do pcall(rmt.ReadAndRewardGroup, rm, gid) end
```

- Manueller Batch: `MailFacade._commandSender.SendRewardBatch(cs, {uid,...})`
- Liste aktualisieren: `MailGetMutiV4, 0, 50, '0'`

---
## 5. Radar

### `RadarCenterDataManager`

**Status** — `events` (`uuid → event`):

| Feld | Bedeutung |
|-------|-------------|
| `uuid` | exaktes int64 — direkt übergeben, niemals neu parsen |
| `eventId`, `pointId`, `relatedUuid` | Identifikatoren |
| `state` | Siehe Enum unten |
| `startTime`, `endTime` | Ereignisfenster |
| `rewardList` | Belohnungen |
| `completeByHelper` | Von Verbündeten abgeschlossen |

`_G.DetectEventState`: `0`=laufend · `1`=ABGESCHLOSSEN (einlösbar) ·
`2`=BELONT · `3`=ABGELAUFEN · `4`=VERSTECKT.

**Aktionen**

| Nachricht | Status | Hinweis |
|---------|--------|------|
| `BatchDetectEventRewardReceive` + `{uuid,...}` | ✅ | Lua-Tabelle der Uuids — die Nachricht erstellt das SFSArray |
| `DetectEventRewardReceive` + `uuid` | ✅ | Individuelle Einlösung |
| `AutoFinishDetectEvent` | ❌ | Keine Wirkung (Monatskarte) |
| `DetectInfoGetMessage` | ✅ | Ereignis-Neuladung |
| `detect.event.help.start`/`end` + `uuid` | ✅ | Verbündete helfen (type=19), beide Nachrichten hintereinander senden |

`DetectEventTemplateManager.detectEventTemplateDic[eventId]` → `.type`:
`19`=Verbündeter helfen · `21`=Welt-Ereignis (Marsch) · `22`=NPC (Marsch
target=47).

### 5.1 Marsch zu Radar-Ereignis — `world.march.formation.new` (Sniffer)

Vollständiger erfasster Wire (Radar-Fluss → Ereignis → "Los" → "Angreifen" →
Formation → "Marsch"):

```
world.march.formation.new <formationUuid> <target> <targetUid>
    '<srcPoint>;<dstPoint>' 0 -1 true <formationParam:SFSObject>
    789 -1 false -1 false 0
```

| Arg | Wert | Hinweis |
|-----|-------|------|
| 1 `formationUuid` | int64 | marschierende Formation |
| 2 `target` | `2` Ressource / `47` NPC | `47`=ATTACK_NPC_CITY (type=22) |
| 3 `targetUid` | `0` / `e.relatedUuid` | relatedUuid des Radar-Ereignisses |
| 4 `path` | `'342327;318316'` | `world_main_pos`; `evento.pointId` |
| 8 `autoBackHome` | `true` | kehrt allein zurück |
| 9 `formationParam` | `SFSObject` | siehe Schema unten |
| 10 `targetServer` | `789` | Server der Welt |

`formationParam` (dataHolder) — erstellt mit `SFSObject.New()`:

```lua
fp:PutSFSArray('formations', <SFSArray von 3 dataHolders>)
fp:PutSFSArray('heroInfos',   <SFSArray der marschierenden Formation>)
fp:PutLong('uuid',  formationUuid)
fp:PutLong('power', FormationUtil.GetFormationPowerByUuid(uuid))
```

Jeder formations-DataHolder (selbes Format wie
`user.save.formation.temp.hero`): `{heroInfos=<SFSArray von
{heroUuid=long,index=int}>, uuid=<long>, power=<long>}` — **heroInfos
sind Helden** (`{heroUuid, index}`), keine Soldaten. Die Soldaten werden
nicht gesendet — der Server kennt bereits die Zusammensetzung der gespeicherten Formation.

Daten: `ArmyFormationDataManager:GetOneArmyInfoByIndex(1..3)` →
`ArmyFormationInfo{uuid,index,heroes={heroUuid=index},soldiers={id=n},
state(0=free),ownerUid,overlordUuid,maxNum}`. Eigene Stadt:
`LuaEntry.Player.world_main_pos` (int, z.B. 342327).

Geladener Helper: `_G.__march_send(fid, dstPoint, target, targetUid)` — wartet auf Überprüfung über ein echtes 'Kampf'-Ereignis.

---
## 6. Krankenhaus

Format aufgedeckt durch den **Sniffer für `SFSNetwork.SendMessage`** (siehe [§11](#11-muster-und-techniken)) — ~15 blind entdeckte Formate wurden vom Server schweigsam ignoriert, bis der echte entdeckt wurde.

### 6.1 Status — `DataCenter.HospitalManager`

| Feld/Method | Bedeutung |
|-------------|-----------|
| `IsHaveInjuredSolider()` | Gibt es Verletzte im Krankenhaus? |
| `GetHospitalCount()` / `GetHospitalMaxCount()` | Auslastung / Kapazität |
| `allHospital` | `armyId → {dead=wartet auf Heilung, heal=in Behandlung}` |
| `CheckSendFinish()` | Ist ein Abrechnungszyklus ausstehend? |
| `helpNum` | Hängebleibende Hilfen für die aktuelle Charge |

### 6.2 Warteschlange — `QueueDataManager:GetQueueByType(NewQueueType.Hospital)` (type=3)

| Feld | Bedeutung |
|------|-----------|
| `uuid` | **Der, der von Nachrichten verwendet wird** |
| `funcUuid` | ⚠️ Ein anderer UUID — NICHT in Nachrichten verwenden |
| `isHelped` | 0/1 — Hilfe der Allianz für diese Warteschlange wurde bereits angefordert |
| `IsEnd()` | Warteschlange beendet, abrechnung ausstehend |
| `startTime`, `endTime` | Dauer (~2h natürlich für Chargen 100/32/42) |
| `state`, `qid`, `type` | Warteschlangen-Metadaten |

### 6.3 Echtzeit-Flow (erfasst beim Drücken von "Heilen" in der UI)

| # | Nachricht | Params | Effekt |
|---|----------|--------|--------|
| 1 | `hospital.cure` | `{arr={[armyId]=healNum,...}, gold=0}` | Charge wird eingereiht — `arr` ist eine **id→num-Mapping-Tabelle**, kein Array von Objekten |
| 2 | `al.call.help` | `q.uuid, 1, q.type, q.itemId` | Fordert Allianz-Hilfe für die Warteschlange an |
| 3 | `queue.ccd.m.new` | `{isGold=0, qUUID=q.uuid, itemIDs='200241;6'}` | Beschleunigt Warteschlange mit Items — ✅ wird vom Bot verwendet |
| 4 | `queue.finish` | `{uuid=q.uuid}` | Beendet die beendete Warteschlange (abrechnet) |

**Bester Weg, Hilfe anzufordern** ("Hände halten" Button) ✅ —
`AllianceHelpDataManager.SendCallHelp(m, uuid, helpType, itemId)` via `getmetatable(m).__index`: Dispatchet intern nach `AllianceHelpType`
(`Building=0, Queue=1, FIX_BUILDING=2, None=-1`) — für Warteschlangen nutzt es
`q.uuid, 1, q.type…`, korrigiert den rohen `al.call.help`, der nur auf Krankenhaus traf. Iterieren `GetAllQueue()` mit `state==2` und `isHelped==0`
und `funcUuid ~= 0` (leere Slots ausschließen).

⚠️ Rohes `al.call.help`: `PutLong uuid, PutInt type(=1 Queue), PutInt qType, PutUtfString itemId` — `itemId` ist das **FELD der Warteschlange** (`'107107;140;0'` bei Truppen), keine Konstante `'1;0'`.

⚠️ **Hauptfalle:** `uuid` ≠ `funcUuid`. Nachrichten 2-4 verwenden `uuid`. Absenden von `funcUuid` führt zu schweigendem Fehler.

### 6.4 Warteschlangen-Push — Reaktion auf Ereignisse

Warteschlangen-Pushs kommen über `SFSNetwork.HandleMessage` →
`MsgDefines.<Name>.HandleMessage` → Manager-Methoden:

| Push | Handler in `QueueDataManager` | Bedeutung |
|------|------------------------------|-----------|
| `push.queue.update` | `QueueFinishHandle` | Warteschlange **beendet** → abrechnung ausstehend |
| `push.queue.add` | `UpdateQueueData` | Neue Warteschlange erstellt (erscheint mit `isHelped=0`) |
| `push.queue.del` | `DeleteQueueByUuid` | Warteschlange entfernt (nach Abrechnung) |
Der Befehl `watch` installiert Hooks (`LUA_HOOK_QUEUES`, `_G.__qhook_v1`) um `QueueFinishHandle` und `UpdateQueueData` einzuschnüren — nachdem sie aufgerufen wurden, wird die ursprüngliche Funktion ausgeführt. Danach erfolgt der Aufruf von `__queue_onchange`: Diese erfasst alle Warteschlangen mit `IsEnd` (`queue.finish`), ruft den Hospital-Batch auf und bittet um Hilfe in Warteschlangen mit `isHelped==0` (`SendCallHelp`). Die gesamte Abfolge (Erkennen→Erfassen→Heilen→Hilfe anfordern) dauert weniger als 1 Sekunde, ohne Polling.

⚠️ **Entdublikation unerlässlich** (`_G.__fin_sent`/`__help_sent` via UUID): Die Warteschlange folgt `IsEnd`/`isHelped==0`, bis der Server diese verarbeitet — ohne Entdublikation würde jeder Push die Nachricht erneut senden. Unabgedeckte Fälle durch Hooks: Warteschlangen, die **bevor dem Login bereits abgeschlossen** waren, kommen via Antwort `get.*` und nicht via Push an — diese werden vom Sicherungssweep abgedeckt (`LUA_WATCH_QUEUES`, alle 60s).

### 6.5 Befehl

```bash
python -u lastz_agent.py heal
```

Logik (`LUA_HEAL`): Erfassung der Warteschlange falls `IsEnd` → Aufbau von `arr` mit Batches `{107207=100, 107107=32, 107007=42}` pro Armee bei `heal==0` → Senden von `hospital.cure` → Neulesen der Warteschlange und Senden von `al.call.help`. Im `watch` wird der Zyklus durch die Push-Hooks (§6.4) ausgelöst; der 60-Sekunden-Sweep dient als Sicherung. Wenn die Warteschlange ohne `isHelped` läuft, wird diese angefordert, auch wenn kein neuer Batch vorliegt.

### 6.6 Warteschlangenspeedups — `queue.ccd.m.new` ✅ (Sniffer)

Die UI sendet `{isGold=0, qUUID=<uuid>, itemIDs='<id>;<n>'}` — ein Paar id;n pro Send. Der Bot wendet dies bei Heilungen an (`_G.__su_apply`, `LUA_SU_FN`): Inventar in `ItemData.ItemInfos` (Feld `count`), Zeit pro Item in `ItemTemplateManager:GetItemTemplate(id).para1` (`'5;m'`, `'8;h'`, `'1;d'`) und **Kategorie in `type2`**.

| type2 | Familie | Bezeichnungen |
|-------|---------|---------------|
| 1 | 200200-207 | 1m→5d |
| 3 | 200230-235 | 1m→8h |
| 4 | 200240-246 | 1m→8h — **Heilungen** (live verifiziert) |
| 6 | 200220-227 | 1m→5d |
| 7 | 200210-217 | 1m→5d |

⚠️ **Der Server LEHNT einen type2, der nicht auf die Warteschlange anwendbar ist, schweigend ab** (getestet: type2=3 bei Hospital-Warteschlange = Senden ok, keine Wirkung, Item intakt). Nur den vom Sniffer erfassten type2 für jeden Warteschlangentyp verwenden.

Greedy-Algorithmus: Groß→Klein, `floor(rest/sec)`, Rest <90s wird nicht verbracht, es sei denn das kleinste Item schließt die Warteschlange ab.
**Entdublikation `_G.__su_sent` via `uuid→endTime`** (nicht nur per UUID): Der Server senkt nach jedem Item das `endTime`, sodass der Sweep nur wieder anwendet, wenn sich der Status verbessert — ein Setzen auf `true` hätte die Warteschlange für immer nach dem ersten Durchgang blockiert (Bug 20. Dez.: Warteschlange mit ~2h Restdauer beschleunigte nie erneut). Das Setzen **BEVOR** das Senden erfolgt vermeidet doppelten Verbrauch, während der Push kommt. Gate: `heal_speedup` in config.json (Standard true). Verifiziert: 15 Items wurden in einem Durchgang verbraucht, `endTime` -44 Min.

⚠️ **ItemInfos wird nach internem Slot-Index adressiert, NICHT nach itemId** — `ItemInfos[200240]` gibt nil zurück, obwohl das Item existiert. Iterieren und Lesen von `info.itemId` + `info.count`. Warteschlangen: Das echte Dictionary ist `QueueDataManager.queueDic` (`queueList` existiert nicht; der Sweep verwendet `GetAllQueue()`).
**Quellen** – `lua_all/slg/HospitalManager.luac`,
`net/HospitalCureMessage.luac` (`OnCreate` iteriert über `param` mit `pairs` →
`PutUtfString armyId` + `PutInt healNum` + `gold`/`hospitalType`/`itemIDs`),
`ui_other_5/UIHospitalView.luac` (`DOHospitalCure`, Heilen-Button),
`ui_other_5/UIHospitalCtrl.luac`.

---

## 7. Chat

### `ChatInterface` / `ChatManager2`

**Lesen** ✅ `ChatInterface.getRoomData(rid).msgs` → `seqId`, `senderName`,
`msg`, `serverTime`.

**Raum-IDs**

| Raum | Zugriff |
|------|--------|
| Allianz | `ChatInterface.getAllianceRoomId()` |
| Offiziere R4/R5 | `ChatManager2.Instance.Room.r4r5RoomId` |
| Andere | `countryRoomId`, `strongKingdomRoomId`, `crossServerRoomId`, `svsRoomId`, `seasonRoomId`, `momentRoomId`, `dragonRoomId` in `ChatManager2.Instance.Room` |

**Senden** ✅ (verifiziert – gibt `true` zurück):

```lua
local mgr = ChatInterface.getRoomMgr(rid)
local m = mgr:CreateChatMessage({})
m.msg = 'texto'  m.roomId = rid  m.media = ''
ChatManager2.Instance.Ctrl:OnChatSendMsg(m)
```

⚠️ `EventManager:Broadcast` für Chat NICHT verwenden – Messenger existieren nur mit registrierter UI.

---

## 8. Mitglieder und Rankings

### `AllianceMemberDataManager`

`allianceMembers` (`uid → member`):

| Feld | Bedeutung |
|------|-----------|
| `name`, `rank` (1–5) | Identität |
| `power`, `mainCityLv`, `armyKill` | Metriken |
| `online`, `offLineTime` | Präsenz |
| `uid`, `curServerId`, `joinTime` | Identifikatoren |

Andere: `r4orR5List` (Anzahl), `alliancePositionDic`.

**Beitrags-Rankings** ✅ – `DailyAllianceDonaterRank` /
`WeekAllianceDonaterRank` → landen in `donaterRankList`.
## 9. Tägliche Belohnungen

Alle ✅ senden über `SFSNetwork.SendMessage(MsgDefines.X)` ohne Parameter:

| Nachricht | Belohnt |
|-----------|---------|
| `DailyQuestGetAllReward` | Tägliche Quests |
| `TaskRewardGetDayAct` | Aktivitätspunkte |
| `VipGetEveryDayReward` | Tägliches VIP-Geschenk |
| `ReceiveBattlePassAllReward` | Battle-Pass |
| `PveTaskRewardGetAll` | PVE-Belohnungen |

**Zugehöriger Status:**

- `VIPManager.vipinfo` → `everyDayReward` (1=verfügbar), `vipLv`
- `DailyTaskManager` → `dailyQuestTasks`, `DailyQuestGetAllTaskReward`
- `TaskManager` → `GetCanReceivedMainList()`, `GetCanReceivedList` (state=1)
- `BuildManager:UseNewResBatchCollect()` → bool – sammelt Blasen ✅
- `ItemManager`, `ArenaManager`, `HeroBountyDataManager` (`StartHeroBountyTask`), `MonthCardNewManager`

### 9.0 Sammeln-Belohnungen — `gather.collect.reward` ✅ (Sniffer)

Beendete Sammelmarchen sammeln einlösbare Belohnungen.
Die UI sendet `gather.collect.reward <array-lua der UUIDs>` (ein Send mit allen Ausstehenden – eingefangen mit 33 UUIDs).

Quelle: `CollectRewardDataManager.collectRewardList` (`uuid → obj`).
Einlösen: UUIDs der Liste → Send mit dem Array.

```lua
local gu = {}
for u in pairs(DataCenter.CollectRewardDataManager.collectRewardList or {}) do
  gu[#gu+1] = u
end
if #gu > 0 then
  SFSNetwork.SendMessage('gather.collect.reward', gu)
end
```

Der Watch löst jede 45s ab (Emission `gather`). Zusätzlich eingefangen:
`add.like <playerUid> <typ>` (Likes auf Profilen – nicht automatisiert, kein klares Gate für tägliche Aufgaben).

### 9.1 Kraftstoff / Hero-Effekt-Fähigkeiten — `HeroEffectSkillManager` ✅

Eingefangen mit Sniffer beim Drücken der Blase über dem Gebäude:
`use.hero.effect.skill <effectId> <num>` (z. B. `30301 100.0` = Kraftstoff).

| Feld von `dataDict[effectId]` | Bedeutung |
|------------------------------|-----------|
| `heroId`, `skillId` | Besitzender Held und dessen Fähigkeit |
| `num` | Einlösbarer Betrag — **num>0 = ausstehende Einlösung** |
| `rest` (`GetRestNum`) | Verbleibende Nutzungen |
| `time` | Zeitstempel der letzten Nutzung |
| `costNum` | Immer `INT_MAX` (keiner tatsächlichen Kosten) |

```lua
local m = DataCenter.HeroEffectSkillManager
for id, d in pairs(m.dataDict) do
  if m:CanUse(id) and (tonumber(d.num) or 0) > 0 then
    pcall(function() m:Use(id) end)   -- prüft Inventar + sendet nur aus
  end
end
```

⚠️ `num=0` mit `CanUse=true` = Buff bereits aktiv – `m:Use` sendet, aber der Server ignoriert es (rest sinkt nicht). Nach `num>0` filtern oder der Watch spammt jede Ticks leere Sends.

### 9.2 Aufgaben – "Alle einlösen"-Button ✅ (Sniffer)

Drücken des echten Buttons sendet **`DailyQuestGetAllReward`** (`receive.daily.task.and.stage.reward`) – deckt tägliche Quests und Stufenbelohnungen in einem einzigen Send ohne Parameter ab. Der Server antwortet mit `push.task.complete`, `push.achievement.update` und den Belohnungen.

Lokales Gate (nicht blind ausführen):
`DailyTaskManager.dailyQuestTasks` → `state==1` = einlösbar, `0`=im Gange, `2`=eingelöst.
⚠️ **Fallen**: `TaskManager.ReceiveOneTask(id)` (via
`GetCanReceivedMainList`/`GetCanReceivedList`) **does not claim on the server** — it merely retrieves the ID from the client list (the send utilizes a cached reference that does not emit). Confirmed: tasks "claimed" in this manner remained pending on the server. Use `DailyQuestGetAllReward`.
`TaskRewardGetDayAct` (`task.reward.get.day.act`) = activity point milestones — separate send on the same panel.

---

## 10. UIManager

- `UIManager.Instance` (NOT `GetInstance`). Methods via `getmetatable(um).__index`: `GetWindow(name)` → win|nil,
  `DestroyWindow(name)`, `GetWindowConfig`.
- `_G.UIWindowNames` — enum name→name.
- OPEN Windows = dict `um.windows` (name → {Name, PrefabPath, State}). `um.windowsConfig` = registered in the session;
  `otherWindowStack`/`windowStack` = internal stacks.
- The "collected" modal after claims is **`UICommonRewardPopUp`**
  (97 refs in lua — many views open it). Other names observed:
  `UIPresentGetRewardView`, `UIGiftPackageRewardGet`, `UIRewardBox`,
  `*RewardGet`, `*ResultPanel`, `*PopUp`, `*Success*`.
- Close — GENERIC via pattern (fixed lists are insufficient):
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
- ⚠️ **Timing**: the modal is opened by the ASYNC RESPONSE from the server to your `SendMessage` — a dismiss within the same exec as the sends runs BEFORE the popup exists (always closed 0). Close it as a separate step (~2s later or in the next tick).
- ⚠️ Hospital/repair: `UI_SUBuildRepair`, `UIHospitalView`,
  `UIHospitalMainView` return nil in `otherWindows` even with the window open — actual registered name not identified. The view lives in `UIHospitalView` (`DOHospitalCure`) + `UIHospitalCtrl`. To locate the window object, enumerate `UIManager.Instance.otherWindows` with the panel open.
## 11. Muster und Techniken

### Methoden-Zugriff

```lua
getmetatable(m).__index.NombreMetodo   -- Methode der Klasse
m:Metodo()                             -- wenn die Methode in der Instanz liegt
```

### Allgemeine Regeln

- **int64**: UUIDs sind exakte Lua-Ganzzahlen (`math.type=='integer'`) – diese direkt übergeben, niemals neu parsen oder formatieren.
- Sicheres Iterieren: `for k,v in pairs(t or {})`.
- Existenz prüfen: `local ok,e = pcall(m.Metodo, m, args)` und Fehler `e` melden.
- Das Rückgabewert von `SendMessage` (wachsende seq-id) **ist** keine Bestätigung durch den Server – überprüfen Sie die Wirkung durch Ablesen des Managers.

### Nachrichtensniffer (`_G.__sniff_log`)

Wenn eine Nachricht ohne Fehler gesendet wird, aber der Server sie ignoriert, erfassen Sie das **tatsächliche** Senden der UI, indem Sie `SendMessage` einwickeln:

```lua
_G.__sniff_log = {}
_G.__sniff_pat = 'march|formation|detect'   -- Muster für tiefe Ausgabelog
local orig = SFSNetwork.SendMessage
_G.__sniff_orig = orig
local function deep(x, d)                    -- rekursiver Dump
  if d<=0 or type(x)~='table' then return tostring(x):sub(1,22) end
  if x.ToLuaTable then                       -- SFSObject/SFSArray → Tabelle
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
SFSNetwork.SendMessage = function(md, ...)   -- PUNKT-Aufruf! md = string name
  local a = {...}
  pcall(function()
    local line = '1:'..tostring(md)
    for i,v in ipairs(a) do
      line = line..' '..(i+1)..':'..tostring(v):sub(1,160)
    end
    local L = _G.__sniff_log
    L[#L+1] = line
    if #L > 60 then table.remove(L,1) end
    if tostring(md):match(_G.__sniff_pat or '') then   -- tiefer Dump
      local out = tostring(md)..' |'
      for i,v in ipairs(a) do out = out..i..':{'..deep(v,8)..'} ' end
      _G.__march_dump4 = (_G.__march_dump4 or '')..'\n'..out
    end
  end)
  return orig(md, ...)
end
```

1. Mit `exec` installieren (verbleibt in `_G`, auch wenn Sie sich abmelden).
2. Manuell die Aktion in der UI ausführen.
3. Ausgeben lesen: `exec "return table.concat(_G.__sniff_log,' | ')"` und
   `exec "return _G.__march_dump4"` für den tiefen Dump.
4. Tiefenausgabe-Filter heiß ändern:
   `exec "_G.__sniff_pat='queue|alliance'"` (oder `'.'` für alles).
**Gelernte Fallen (20. Dez):**
- `SendMessage` ist ein **DOT-Aufruf**: Signatur `function(md, ...)` wobei `md` der String-Namen des Messages ist — NICHT `function(self, md, ...)` (self wäre hier der eigentliche Name und `md` würde falsch ausrichten → Checks `md==...` passen niemals).
- `{...}` innerhalb von `pcall(function() ... end)` führt zu einem **stillschweigenden Kompile-Fehler** (`...` überschreitet keine verschachtelten Funktionen) → `load()` schlägt fehl und der Listener reagiert nicht. Fassen Sie `{local a={...}}` VOR dem pcall ab.
- `MsgDefines.X` sind **Strings** (`'world.march.formation.new'`) und keine Objekte — und mehrere Namen existieren nicht (`MsgDefines.GetDetectInfo`=nil, obwohl das Senden von `'get.detect.info'` funktioniert).
- `SFSObject`/`SFSArray` sind Klassen mit `.New()`, `PutLong/PutInt/`, `PutUtfString/PutSFSArray/PutSFSObject`, `AddSFSObject` und `ToLuaTable()` zur Inspektion (`PutLuaArray` wandelt verschachtelte Tabellen NICHT um — diese werden verworfen; man muss sie selbst mit `New()`+`AddSFSObject` konstruieren).
- Jeder Wrapper über `SendMessage` fängt den vorherigen als Upvalue ab — `debug.getupvalue(func, n)` ermöglicht das Extrahieren des verborgenen `orig` und die Wiederaufbau einer sauberen Zeichenkette (ein Wrapper → orig) ohne Neustart.

`print`-Befehle hingegen werden nur über den dbg-Kanal empfangen, solange ein Agent angehängt ist — deshalb landen sie im Puffer in `_G`. Dieser wird beim Neustart des Spiels geleert. So wurde `hospital.cure` nach ~15 fehlgeschlagenen Formaten eingefangen.

### Eingabe-Sniffer (`_G.__sniff_in`)

Symmetrisch zum vorherigen, aber über den **Eingabe-Dispatcher** — er fängt die Nachrichten-Namen auf, die der Server pusht (um zu entdecken, welcher Push einem Event entspricht):

```lua
_G.__sniff_in = {buf={}, n=0}
local orig = SFSNetwork.HandleMessage
SFSNetwork.HandleMessage = function(...)
  local e = _G.__sniff_in
  e.n = e.n + 1
  e.buf[e.n] = tostring(select(1, ...))   -- arg1 = Nachrichtenname
  if e.n > 300 then e.n = 0 end           -- zirkulär
  return orig(...)
end
-- lesen: exec "return table.concat(_G.__sniff_in.buf,' ')"
```

Beobachteter Real-Traffic: `push.al.help.new`, `push.al.help.update.batch`, `push.queue.*`, `push.building.info`, `user.res.syn.new.batch`, `push.item.add`, `push.achievement.update`, `push.all.notice`…

### Hooks in Push-Handlern (Reaktion auf Events)

Um ohne Polling auf ein Server-Ereignis zu reagieren: Man umschließt die Methode des Managers, die von `*Message.HandleMessage` aufgerufen wird (Name sichtbar als String im dekomilierten `.luac`), ruft das Original auf und handelt danach:

```lua
local qdt = getmetatable(DataCenter.QueueDataManager).__index
local ofin = qdt.QueueFinishHandle
qdt.QueueFinishHandle = function(self, ...)
  local r = ofin(self, ...)            -- Das Spiel aktualisiert zuerst seine Daten
  pcall(_G.__queue_onchange)            -- Unsere Logik, immer pcall
  return r
end
```
Regeln: (1) der Hook befindet sich im Class-Tabellen-Eintrag → er betrifft alle Instanzen und **persistiert in `_G` zwischen Detach-Vorgängen** (das Spiel entfernt ihn beim Neustart; Neuinstallation mit dem Flag `_G.__hook_vN`); (2) `pcall` ist immer erforderlich — ein Fehler innerhalb würde den eigentlichen Handler des Spiels zerstören; (3) **Duplikatvermeidung via UUID** — der Zustand des Managers spiegelt die Auswirkung des gesendeten Messages nur wider, sobald der Server antwortet, daher würde ohne Deduplication jeder Push erneut gesendet werden; (4) die `get.*`-Antworten beim Login gehen **nicht** durch diese Handler — ein bestehender Zustand erfordert eine Sicherungskopie-Überprüfung.