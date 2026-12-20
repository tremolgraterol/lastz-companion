# Last Z — Внутренний API Lua

Lua-поверхность для автоматизации клиента.
**Всё, что документировано здесь, было проверено в реальной игре** — каждый пакет и поле происходят из успешно зафиксированного вызова или реального перехваченного трафика.

> **Конвенции состояния:** ✅ проверено вживую · ⚠️ частичная/известная ловушка · ❌ не работает

## Содержание

- [1. Транспорт и песочница](#1-транспорт-и-песочница)
- [2. Отправка сообщений на сервер](#2-отправка-сообщений-на-сервер)
- [3. Союз](#3-союз)
- [4. Почта V4](#4-почта-v4)
- [5. Радар](#5-радар)
- [6. Больница](#6-больница)
- [7. Чат](#7-чат)
- [8. Участники и рейтинги](#8-участники-и-рейтинги)
- [9. Ежедневные территории](#9-ежедневные-территории)
- [10. UIManager](#10-uimanager)
- [11. Паттерны и техники](#11-паттерны-и-техники)

---

## 1. Транспорт и песочница

Внедрённый код выполняется как **chunk Lua 5.3 в главном потоке** (UpdateBeat). Правила песочницы:

| Правило | Детали |
|-------|---------|
| Возврат | Chunk должен заканчиваться на `return <string>` — значение возвращается оркестратору |
| Ошибки | ВСЕГДА оборачивать вызовы к сервисам/CS/managers в `pcall` |
| `load` | ✅ существует |
| `loadstring` | ❌ не существует |
| `CS.System.IO.File.WriteAllText` | ❌ вызывает краш (stripped в AOT-сборке) — файлы из Lua записывать нельзя |

**Полезные глобальные переменные:** `DataCenter`, `SFSNetwork`, `MsgDefines`, `ChatInterface`, `ChatManager2`, `UIManager`, `UIWindowNames`, `EventManager`, `SFSArray`, `SFSObject`, `MailInternalGroup`, `DetectEventState`, `DetectEventTypeSpecial`, `NewQueueType`.

---

## 2. Отправка сообщений на сервер

```lua
local ok, err = pcall(SFSNetwork.SendMessage, MsgDefines.<НАЗВАНИЕ>, <params...>)
```

- `params` являются **позиционными** в соответствии с `OnCreate` каждого класса сообщения.
- Если сообщение внутренне создаёт `SFSArray`, передавайте **таблицу Lua**, никогда не конструируйте вручную `SFSArray`.
- Также принимает **сырое имя** сообщения как строку (`'hospital.cure'`, `'queue.finish'`) — эквивалент записи в `MsgDefines`, когда она существует.
- `pcall` возвращает `true`, если сообщение отправлено — это **не гарантирует**, что сервер его обработает (отказы происходят без звука). Всегда проверяйте эффект, читая соответствующий менеджер.
## 3. Союз

### 3.1 `AllianceScienceDataManager` — пожертвования технологий

**Состояние**

| Поле | Значение |
|-------|-------------|
| `useNum` | Остаток пожертвований сегодня |
| `maxNum` | Дневной лимит (=20) |
| `recommendId` | Идентификатор технологии, отмеченной звездой ★ для R4/R5 — ссылается на `alScienceList[id].star==1` |
| `refreshTimeBlock` | 1080000 мс (~18 мин) — интервал перезагрузки для каждого цикла |
| `timePoint` | Временная метка следующего тика перезагрузки |
| `alScienceList` | `id → {scienceId, curLevel, state, star, currentPro, needPro, resNum, research_consume}`; `state=1` означает исследование, `star=1` — рекомендована |

Идентификаторы: `2xx` = вклад «Бой» · `1xx`/`3xx` = другие вклады.
`2060100` = **Набор для ремонта** (Бой — рекомендуется на декабрь 2026 года).

**Действие** ✅ `SFSNetwork.SendMessage(MsgDefines.AlScienceDonate, sci.recommendId)`

**Экономический эффект** — измерено в реальном времени:

| Действие | `accPoint` (валюта магазина) | `alliancePoint` (пул союза) |
|--------|:---:|:---:|
| Пожертвование технологий | без изменений | увеличивается (+268к наблюдалось) |
| Помощь союзнику | без изменений | — |
| Открытие подарков | **увеличивается** — единственная известная источник | — |

### 3.2 `AllianceHelpDataManager` — помощь

**Состояние**

| Поле | Значение |
|-------|-------------|
| `otherHelpInfoList` | `uuid → {helpId(GUID str), name, nowCount, maxCount, helpType, stats}` — те, кому можно помочь |
| `myHelpInfoList` | Ваши запросы — нельзя помочь себе самому |
| `helpNum` | Остаток помощи для предоставления сегодня |
| `todayHelpPoint` | Дневные очки помощи (лимит 1000) |

**Действия**

| Сообщение | Состояние | Примечание |
|---------|--------|------|
| `AllianceRenderHelp` + `helpId` | ✅ | Реальный поток кнопки — очищает `otherHelpInfoList` |
| `getmetatable(m).__index.OnHelpAll(m)` | ✅ | Обработчик реальной кнопки «Помочь всем» |
| `AlHelpAll` | ❌ | Премиум-помощь самому себе — без действия без платной ежемесячной карты |

### 3.3 `AllianceGiftDataManager` — подарки

| Поле | Значение |
|-------|-------------|
| `giftNum` | Ожидание открытия подарков |
| `giftInfoList`, `curLevel`, `curExp` | Детали и прогресс |

✅ `AllianceReceiveAllGift` — открывает все (`giftNum → 0`). **Источник `accPoint`.**

### 3.4 `AllianceShopDataManager` — валюта магазина

| Поле | Значение |
|-------|-------------|
| `accPoint` | Баланс собственной валюты союза (напр., щит 8ч = 810) |
| `alliancePoint` | Пул очков союза |
| `allianceBagList` | Товары в продаже (`id`, `price`) |

---
## 4. Почта V4

⚠️ `MailDataManager.mailList` — **устаревший** объект — он пустой. Не использовать.

Почта хранится в **группах** (`_G.MailInternalGroup`):

| gid | Группа | gid | Группа |
|-----|--------|-----|--------|
| 1   | system | 10  | battle |
| 2   | report | 11  | blackKnight |
| 3   | gather | 12  | expedDuel |
| 4   | alliance | 13/14 | trucks |
| 5   | favor | 15  | Activity |
| 6   | scout | 16  | Season |
| 7/8 | resSupport | 17  | Recharge |
| 9   | monsterReward | 18  | DestroyBuild |

**Структура** — `DataCenter.MailFacade._groupManager:GetGroup(gid)` → `g.mails`/`g.mailDict` (`uid → mail`); `mail.rewardStatus == 0` = ожидает получения.
`g.unreadCount` = непрочитанные письма (быстрая проверка перед тяжелым сканированием).

**Получить всё через кнопку** ✅ (проверено: 18 групп, 736 писем, 0 ожидающих):

```lua
local rm = DataCenter.MailFacade._rewardManager
local rmt = getmetatable(rm).__index
pcall(rmt.SetAllReward, rm, true)
for gid = 1, 18 do pcall(rmt.ReadAndRewardGroup, rm, gid) end
```

- Пакетная ручная выдача: `MailFacade._commandSender.SendRewardBatch(cs, {uid,...})`
- Обновление списка: `MailGetMutiV4, 0, 50, '0'`
## 5. Радар

### `RadarCenterDataManager`

**Состояние** — `events` (`uuid → event`):

| Поле | Значение |
|-------|-------------|
| `uuid` | точное int64 — передавать напрямую, никогда не парсить повторно |
| `eventId`, `pointId`, `relatedUuid` | идентификаторы |
| `state` | См. enum ниже |
| `startTime`, `endTime` | окно события |
| `rewardList` | награды |
| `completeByHelper` | завершено союзником |

`_G.DetectEventState`: `0`=в процессе · `1`=FINISHED (можно забрать) · `2`=REWARDED · `3`=EXPIRED · `4`=HIDDEN.

**Действия**

| Сообщение | Состояние | Примечание |
|---------|--------|------|
| `BatchDetectEventRewardReceive` + `{uuid,...}` | ✅ | Lua-таблица uuid — сообщение формирует SFSArray |
| `DetectEventRewardReceive` + `uuid` | ✅ | Индивидуальное начисление |
| `AutoFinishDetectEvent` | ❌ | Без эффекта (ежемесячная карта) |
| `DetectInfoGetMessage` | ✅ | Обновление информации о событиях |
| `detect.event.help.start`/`end` + `uuid` | ✅ | Помощь союзнику (type=19), оба сообщения отправляются подряд |

`DetectEventTemplateManager.detectEventTemplateDic[eventId]` → `.type`:
`19`=помощь союзнику · `21`=событие мира (моб) · `22`=NPC (моб, target=47).

### 5.1 Моб в событие радара — `world.march.formation.new` (sniffer)

Полный захваченный телеграм (поток радара → событие → "Идти" → "Атаковать" → формирование → "Моб"):

```
world.march.formation.new <formationUuid> <target> <targetUid>
    '<srcPoint>;<dstPoint>' 0 -1 true <formationParam:SFSObject>
    789 -1 false -1 false 0
```

| Арг | Значение | Примечание |
|-----|-------|------|
| 1 `formationUuid` | int64 | формирование, которое мобится |
| 2 `target` | `2` ресурс / `47` NPC | `47`=ATTACK_NPC_CITY (type=22) |
| 3 `targetUid` | `0` / `e.relatedUuid` | relatedUuid радарного события |
| 4 `path` | `'342327;318316'` | `world_main_pos`;`evento.pointId` |
| 8 `autoBackHome` | `true` | возвращается самолично |
| 9 `formationParam` | `SFSObject` | см. схему ниже |
| 10 `targetServer` | `789` | сервер мира |

`formationParam` (dataHolder) — строится через `SFSObject.New()`:

```lua
fp:PutSFSArray('formations', <SFSArray из 3 dataHolders>)
fp:PutSFSArray('heroInfos',   <SFSArray мобующегося формирования>)
fp:PutLong('uuid',  formationUuid)
fp:PutLong('power', FormationUtil.GetFormationPowerByUuid(uuid))
```

Каждый dataHolder формирования (тот же формат, что и `user.save.formation.temp.hero`): `{heroInfos=<SFSArray из {heroUuid=long,index=int}>, uuid=<long>, power=<long>}` — **heroInfos это ГЕРОИ** (`{heroUuid, index}`), а не солдаты. Солдаты не отправляются — сервер уже знает состав сохраненного формирования.

Данные: `ArmyFormationDataManager:GetOneArmyInfoByIndex(1..3)` → `ArmyFormationInfo{uuid,index,heroes={heroUuid=index},soldiers={id=n}, state(0=libre),ownerUid,overlordUuid,maxNum}`. Собственный город: `LuaEntry.Player.world_main_pos` (int, напр. 342327).

Загруженный хелпер: `_G.__march_send(fid, dstPoint, target, targetUid)` — требуется проверка на реальное событие 'Битва'.

---
## 6. Hospital

Формат обнаружен **сниффером `SFSNetwork.SendMessage`** (см.
[§11](#11-patrones-y-técnicas)) — ~15 форматов были проигнорированы сервером молча перед записью реального формата.

### 6.1 Статус — `DataCenter.HospitalManager`

| Поле/метод | Значение |
|--------------|-------------|
| `IsHaveInjuredSolider()` | Есть ли раненые в госпитале |
| `GetHospitalCount()` / `GetHospitalMaxCount()` | Заполняемость / ёмкость |
| `allHospital` | `armyId → {dead=ожидают лечения, heal=в лечении}` |
| `CheckSendFinish()` | Есть ли pending цикл списания? |
| `helpNum` | Помощь pending для текущей партии |

### 6.2 Очередь — `QueueDataManager:GetQueueByType(NewQueueType.Hospital)` (type=3)

| Поле | Значение |
|-------|-------------|
| `uuid` | **То, что используют сообщения** |
| `funcUuid` | ⚠️ Другой UUID — НЕ использовать в сообщениях |
| `isHelped` | 0/1 — помощь альянса для этой очереди уже была запрошена |
| `IsEnd()` | Очередь завершена, ожидает списания |
| `startTime`, `endTime` | Длительность (~2 часа естественный срок для партий 100/32/42) |
| `state`, `qid`, `type` | Метаданные очереди |

### 6.3 Реальный поток (зафиксировано после нажатия "Лечить" в интерфейсе)

| # | Сообщение | Параметры | Эффект |
|---|---------|--------|--------|
| 1 | `hospital.cure` | `{arr={[armyId]=healNum,...}, gold=0}` | Партия добавляется в очередь — `arr` это **карта id→num**, не массив объектов |
| 2 | `al.call.help` | `q.uuid, 1, q.type, q.itemId` | Запрос помощи альянса для очереди |
| 3 | `queue.ccd.m.new` | `{isGold=0, qUUID=q.uuid, itemIDs='200241;6'}` | Ускорение очереди предметами — ✅ используется ботом |
| 4 | `queue.finish` | `{uuid=q.uuid}` | Списывает завершённую очередь |

**Лучший способ запросить помощь** (кнопка "сжатые ладони") ✅ —
`AllianceHelpDataManager.SendCallHelp(m, uuid, helpType, itemId)` через
`getmetatable(m).__index`: внутренне диспатчит по `AllianceHelpType`
(`Building=0, Queue=1, FIX_BUILDING=2, None=-1`) — для очередей используется
`q.uuid, 1, q.type… `, исправляя грубый `al.call.help`, который просто клеил
значение только под госпиталь. Итерировать `GetAllQueue()` с `state==2` и
`isHelped==0` (и `funcUuid ~= 0` — исключаем пустые слоты).

⚠️ Грубый `al.call.help`: `PutLong uuid, PutInt type(=1 Queue), PutInt qType,
PutUtfString itemId` — `itemId` это поле ОЧЕРЕДИ (`'107107;140;0'` в войсках), не константа `'1;0'`.

⚠️ **Главная ловушка:** `uuid` ≠ `funcUuid`. Сообщения 2-4 используют `uuid`.
Отправка `funcUuid` вызывает молчаливый сбой.

### 6.4 Push очередей — реакция на события

Pushи очередей приходят через `SFSNetwork.HandleMessage` →
`MsgDefines.<Nombre>.HandleMessage` → метод менеджера:

| Push | Обработчик в `QueueDataManager` | Значение |
|------|-------------------------------|-------------|
| `push.queue.update` | `QueueFinishHandle` | Очередь **завершена** → ожидает списания |
| `push.queue.add` | `UpdateQueueData` | Новая очередь создана (появляется с `isHelped=0`) |
| `push.queue.del` | `DeleteQueueByUuid` | Очередь удалена (после списания) |
Энтр `watch` устанавливает хуки (`LUA_HOOK_QUEUES`, `_G.__qhook_v1`), которые оборачивают `QueueFinishHandle` и `UpdateQueueData` — после вызова оригинала они выполняют `__queue_onchange`: забраняют всю очередь `IsEnd` (`queue.finish`), вставляют пакет больницы и запрашивают помощь в очередях `isHelped==0` (`SendCallHelp`). Полная цепочка завершение→забрать→вылечить→попросить-помощи занимает <1с, без опроса.

⚠️ **Дедупликация обязательна** (`_G.__fin_sent`/`__help_sent` по uuid): очередь следует `IsEnd`/`isHelped==0`, пока сервер не обработает — без дедупликации каждый пуш повторно отправлял бы сообщение. Случай, не покрытый хуками: очереди, завершённые **до входа в систему**, приходят через ответ `get.*`, а не через пуш — их обрабатывает резервный прогон (`LUA_WATCH_QUEUES`, каждые 60с).

### 6.5 Команда

```bash
python -u lastz_agent.py heal
```

Логика (`LUA_HEAL`): забрать очередь, если `IsEnd` → собрать `arr` с пакетами `{107207=100, 107107=32, 107007=42}` для армии с `heal==0` → отправить `hospital.cure` → перечитать очередь и отправить `al.call.help`. В `watch` цикл запускают хуки пуша (§6.4); 60-секундный прогон остаётся резервным. Если очередь работает без `isHelped`, запрос отдают, даже если нет нового пакета.

### 6.6 Ускорения очереди — `queue.ccd.m.new` ✅ (сниффер)

UI отправляет `{isGold=0, qUUID=<uuid>, itemIDs='<id>;<n>'}` — пару id;n на одно сообщение. Бот применяет это в лечении (`_G.__su_apply`, `LUA_SU_FN`): инвентарь в `ItemData.ItemInfos` (поле `count`), время за предмет в `ItemTemplateManager:GetItemTemplate(id).para1` (`'5;m'`, `'8;h'`, `'1;d'`) и **категория в `type2`**.

| type2 | семья | названия |
|-------|---------|----------------|
| 1 | 200200-207 | 1м→5д |
| 3 | 200230-235 | 1м→8ч |
| 4 | 200240-246 | 1м→8ч — **лечение** (подтверждено в живых тестах) |
| 6 | 200220-227 | 1м→5д |
| 7 | 200210-217 | 1м→5д |

⚠️ **Сервер молча ОТКЛЮЧАЕТ type2, который не применим** к очереди (проверено: type2=3 для очередей больницы = отправка ок, нулевой эффект, предмет целый). Использовать только type2, захваченный сниффером для каждого типа очереди.

Алгоритм жадного выбора: большие→маленькие, `floor(rest/sec)`, остаток <90с не тратится, кроме случая, если меньший предмет закроет очередь.
**Дедупликация `_G.__su_sent` по `uuid→endTime`** (не просто по uuid): сервер уменьшает `endTime` после каждого предмета, поэтому прогон повторно применяет только тогда, когда состояние меняется — отметка `true` блокировала бы очередь навсегда после первого прохода (баг 20-дек: очередь с ~2ч оставшимися никогда не ускорялась снова). Отметка **ДО** отправки предотвращает двойные траты, пока приходит пуш. Шлюз: `heal_speedup` в config.json (по умолчанию true). Проверено: 15 предметов потрачено за один проход, `endTime` -44мин.

⚠️ **ItemInfos адресован внутреннему слоту, НЕ по itemId** — `ItemInfos[200240]` возвращает nil, даже если предмет существует. Итерировать и читать `info.itemId` + `info.count`. Очереди: реальный словарь — `QueueDataManager.queueDic` (`queueList` не существует; прогон использует `GetAllQueue()`).
**Источники** — `lua_all/slg/HospitalManager.luac`,
`net/HospitalCureMessage.luac` (`OnCreate` итерирует `param` по `pairs` →
`PutUtfString armyId` + `PutInt healNum` + `gold`/`hospitalType`/`itemIDs`),
`ui_other_5/UIHospitalView.luac` (`DOHospitalCure`, кнопка Лечить),
`ui_other_5/UIHospitalCtrl.luac`.

---

## 7. Чат

### `ChatInterface` / `ChatManager2`

**Чтение** ✅ `ChatInterface.getRoomData(rid).msgs` → `seqId`, `senderName`,
`msg`, `serverTime`.

**ID комнат**

| Комната | Доступ |
|---------|--------|
| Альянс | `ChatInterface.getAllianceRoomId()` |
| Офицеры R4/R5 | `ChatManager2.Instance.Room.r4r5RoomId` |
| Другие | `countryRoomId`, `strongKingdomRoomId`, `crossServerRoomId`, `svsRoomId`, `seasonRoomId`, `momentRoomId`, `dragonRoomId` в `ChatManager2.Instance.Room` |

**Отправка** ✅ (проверено — возвращает `true`):

```lua
local mgr = ChatInterface.getRoomMgr(rid)
local m = mgr:CreateChatMessage({})
m.msg = 'текст'  m.roomId = rid  m.media = ''
ChatManager2.Instance.Ctrl:OnChatSendMsg(m)
```

⚠️ НЕ использовать `EventManager:Broadcast` для чата — мессенджеры существуют только при регистрации UI.

---

## 8. Участники и рейтинги

### `AllianceMemberDataManager`

`allianceMembers` (`uid → member`):

| Поле | Значение |
|------|----------|
| `name`, `rank` (1–5) | Идентификация |
| `power`, `mainCityLv`, `armyKill` | Метрики |
| `online`, `offLineTime` | Наличие в сети |
| `uid`, `curServerId`, `joinTime` | Идентификаторы |

Другое: `r4orR5List` (счетчик), `alliancePositionDic`.

**Рейтинги донатов** ✅ — `DailyAllianceDonaterRank` /
`WeekAllianceDonaterRank` → попадают в `donaterRankList`.
## 9. Заявки на ежедневные награды

Все ✅ отсылают команду `SFSNetwork.SendMessage(MsgDefines.X)` без параметров:

| Сообщение | Награда |
|-----------|---------|
| `DailyQuestGetAllReward` | Ежедневные квесты |
| `TaskRewardGetDayAct` | Точки активности |
| `VipGetEveryDayReward` | Ежедневный подарок VIP |
| `ReceiveBattlePassAllReward` | Платный пропуск (Battle Pass) |
| `PveTaskRewardGetAll` | Награды PVE |

**Связанный статус:**

- `VIPManager.vipinfo` → `everyDayReward` (1 = доступно), `vipLv`
- `DailyTaskManager` → `dailyQuestTasks`, `DailyQuestGetAllTaskReward`
- `TaskManager` → `GetCanReceivedMainList()`, `GetCanReceivedList` (state=1)
- `BuildManager:UseNewResBatchCollect()` → bool — собирает пузырьки ✅
- `ItemManager`, `ArenaManager`, `HeroBountyDataManager` (`StartHeroBountyTask`), `MonthCardNewManager`

### 9.0 Награды сбора — `gather.collect.reward` ✅ (сниффер)

Завершённые марши сбора аккумулируют невыплаченные награды.
Интерфейс отправляет `gather.collect reward <массив uuid-ов в формате Lua>` (одна отправка со всеми ожидающими — захвачено 33 uuid).

Источник: `DataCenter.CollectRewardDataManager.collectRewardList` (`uuid → obj`).
Заявка: uuid из списка → отправка массива.

```lua
local gu = {}
for u in pairs(DataCenter.CollectRewardDataManager.collectRewardList or {}) do
  gu[#gu+1] = u
end
if #gu > 0 then
  SFSNetwork.SendMessage('gather.collect.reward', gu)
end
```

Наблюдатель (watch) забирает награды каждые 45с (эмит `gather`). Также захвачено:
`add.like <playerUid> <тип>` (лайки на профилях — не автоматизировано,
нет чёткого гейта ежедневных заданий).

### 9.1 Топливо / навыки героев-эффектов — `HeroEffectSkillManager` ✅

Захвачено сниффером при нажатии пузырька на здание:
`use.hero.effect.skill <effectId> <num>` (например, `30301 100.0` = топливо).

| Поле в `dataDict[effectId]` | Значение |
|------------------------------|----------|
| `heroId`, `skillId` | Герой-владелец и его навык |
| `num` | Количество для получения — **num>0 = есть невыплаченная заявка** |
| `rest` (`GetRestNum`) | Оставшееся количество utilisov |
| `time` | Временная метка последнего использования |
| `costNum` | Всегда `INT_MAX` (реальной стоимости нет) |

```lua
local m = DataCenter.HeroEffectSkillManager
for id, d in pairs(m.dataDict) do
  if m:CanUse(id) and (tonumber(d.num) or 0) > 0 then
    pcall(function() m:Use(id) end)   -- проверяет склад и отправляет только если возможно
  end
end
```

⚠️ `num=0` с `CanUse=true` = бафф уже активирован — `m:Use` отправляет, но сервер игнорирует (rest не уменьшается). Фильтровать по `num>0`, иначе спам пустыми отправлениями каждый тик.

### 9.2 Задания — кнопка "Получить всё" ✅ (сниффер)

Нажатие реальной кнопки отправляет **`DailyQuestGetAllReward`**
(`receive.daily.task.and.stage.reward`) — покрывает ежедневные квесты И награды за этап в одной отправке, без параметров. Сервер отвечает `push.task.complete`, `push.achievement.update` и наградами.

Локальный гейт (не нажимать вслепую):
`DailyTaskManager.dailyQuestTasks` → `state==1` = доступно для получения,
`0`=в процессе, `2`=получено.
⚠️ **Ловушка**: метод `TaskManager.ReceiveOneTask(id)` (через `GetCanReceivedMainList`/`GetCanReceivedList`) **не заявляет задачу на сервере** — он просто извлекает ID из локального клиентского списка (отправка осуществляется через кэшированную ссылку, которая не триггерит события). Подтверждено: задачи «заявленные» таким способом оставались выполненными на сервере. Используйте `DailyQuestGetAllReward`.
`TaskRewardGetDayAct` (`task.reward.get.day.act`) = достижения активности — отдельная отправка в том же интерфейсе панели.

---

## 10. UIManager

- `UIManager.Instance` (НЕ `GetInstance`). Методы через `getmetatable(um).__index`: `GetWindow(name)` → win|nil, `DestroyWindow(name)`, `GetWindowConfig`.
- `_G.UIWindowNames` — enum имена→названия.
- Открытые окна = словарь `um.windows` (имя → {Name, PrefabPath, State}). `um.windowsConfig` = зарегистрировано в сессии; `otherWindowStack`/`windowStack` = внутренние стеки.
- Модал для «сбора награды» после claims — это **`UICommonRewardPopUp`** (97 ссылок в Lua — его открывают множественные представления). Другие встреченные названия: `UIPresentGetRewardView`, `UIGiftPackageRewardGet`, `UIRewardBox`, `*RewardGet`, `*ResultPanel`, `*PopUp`, `*Success*`.
- Закрытие — ОБЩАЯ ШАБЛОНОМ (фиксированные списки не подходят):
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
- ⚠️ **Тайминг**: модал открывается АСИНХРОННЫМ ОТВЕТом сервера на ваш `SendMessage` — отмена (dismiss), выполненная в том же exec, где идут отправленные сообщения, происходит ДО появления попапа (всегда закрывало 0). Закрывайте его как отдельный шаг (~2 сек позже или в следующем тике).
- ⚠️ Больница/ремонт: `UI_SUBuildRepair`, `UIHospitalView`, `UIHospitalMainView` возвращают nil в `otherWindows`, даже если окно открыто — реальное зарегистрированное имя не идентифицируется. Представление живет в `UIHospitalView` (`DOHospitalCure`) + `UIHospitalCtrl`. Чтобы найти объект окна, перечислите `UIManager.Instance.otherWindows` с открытой панелью.
## 11. Паттерны и техники

### Доступ к методам

```lua
getmetatable(m).__index.NombreMetodo   -- метод класса
m:Metodo()                             -- когда метод находится в инстанции
```

### Общие правила

- **int64**: uuid являются точными целыми числами Lua (`math.type=='integer'`) — передавайте их напрямую, никогда не преобразуйте и не форматируйте повторно.
- Безопасный перебор: `for k,v in pairs(t or {})`.
- Проверка существования: `local ok,e = pcall(m.Metodo, m, args)` и сообщать об ошибке `e`.
- Возврат от `SendMessage` (увеличивающийся seq-id) **не** является подтверждением со стороны сервера — проверяйте эффект, читая менеджер.

### Сниффер сообщений (`_G.__sniff_log`)

Когда сообщение уходит без ошибок, но игнорируется сервером, перехватите **реальное** отправленное UI сообщение, обернув `SendMessage`:

```lua
_G.__sniff_log = {}
_G.__sniff_pat = 'march|formation|detect'   -- паттерн для глубокого дампа
local orig = SFSNetwork.SendMessage
_G.__sniff_orig = orig
local function deep(x, d)                    -- рекурсивный дамп
  if d<=0 or type(x)~='table' then return tostring(x):sub(1,22) end
  if x.ToLuaTable then                       -- SFSObject/SFSArray → таблица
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
SFSNetwork.SendMessage = function(md, ...)   -- ДОТ вызов! md = строка имени
  local a = {...}
  pcall(function()
    local line = '1:'..tostring(md)
    for i,v in ipairs(a) do
      line = line..' '..(i+1)..':'..tostring(v):sub(1,160)
    end
    local L = _G.__sniff_log
    L[#L+1] = line
    if #L > 60 then table.remove(L,1) end
    if tostring(md):match(_G.__sniff_pat or '') then   -- глубокий дамп
      local out = tostring(md)..' |'
      for i,v in ipairs(a) do out = out..i..':{'..deep(v,8)..'} ' end
      _G.__march_dump4 = (_G.__march_dump4 or '')..'\n'..out
    end
  end)
  return orig(md, ...)
end
```

1. Установить через `exec` (сохраняется в `_G`, даже если вы отключитесь).
2. Произвести действие вручную в интерфейсе.
3. Прочитать: `exec "return table.concat(_G.__sniff_log,' | ')"` и
   `exec "return _G.__march_dump4"` для глубокого дампа.
4. Изменить фильтр глубокого анализа в режиме работы:
   `exec "_G.__sniff_pat='queue|alliance'"` (или `'.'` для всего).
**Извлеченные ошибки (20 декабря):**
- Вызов `SendMessage` должен быть сделан как **DOT-call**: сигнатура `function(md, ...)` где `md` — строковое имя сообщения — НЕ `function(self, md, ...)` (`self` должно быть именем самого класса, а `md` сдвинется вправо → проверки `md==...` никогда не совпадут).
- `{...}` внутри `pcall(function() ... end)` является **тихим ошибкой компиляции** (`...` не выходит за пределы вложенных функций) → `load()` падает, и слушатель не реагирует. Захватите `local a={...}` ДО `pcall`.
- `MsgDefines.X` — это **строки** (`'world.march.formation.new'`), а не объекты — и некоторые имена несуществуютут (`MsgDefines.GetDetectInfo`=nil, хотя отправка `'get.detect.info'` работает).
- `SFSObject`/`SFSArray` — классы с методами `.New()`, `PutLong/PutInt/ PutUtfString/PutSFSArray/PutSFSObject`, `AddSFSObject` и `ToLuaTable()` для инспекции (`PutLuaArray` НЕ конвертирует вложенные таблицы — они отбрасываются; стройте вручную через `New()`+`AddSFSObject`).
- Каждый обёртка над `SendMessage` перехватывает предыдущую как upvalue — `debug.getupvalue(func, n)` позволяет извлечь зарытый `orig` и восстановить чистую цепочку (обёртка → orig) без перезапуска.

В отличие от этого, вызовы `print` видны только через канал dbg, пока агент прикреплён — поэтому буфер хранится в `_G`. Он очищается при перезапуске игры. Так был перехвачен `hospital.cure` после ~15 неудачных форматов.

### Сниффер ввода (`_G.__sniff_in`)

Симметричен предыдущему, но для **диспетчера ввода** — перехватывает имена сообщений, которые пушит сервер (для обнаружения того, какой пуш соответствует событию):

```lua
_G.__sniff_in = {buf={}, n=0}
local orig = SFSNetwork.HandleMessage
SFSNetwork.HandleMessage = function(...)
  local e = _G.__sniff_in
  e.n = e.n + 1
  e.buf[e.n] = tostring(select(1, ...))   -- arg1 = имя сообщения
  if e.n > 300 then e.n = 0 end           -- циркулярный
  return orig(...)
end
-- чтение: exec "return table.concat(_G.__sniff_in.buf,' ')"
```

Наблюдаемый реальный трафик: `push.al.help.new`, `push.al.help.update.batch`, `push.queue.*`, `push.building.info`, `user.res.syn.new.batch`, `push.item.add`, `push.achievement.update`, `push.all.notice`…

### Хуки в обработчиках push (реакция на события)

Для реакции на событие от сервера без опроса: оберните метод менеджера, который вызывает `*Message.HandleMessage` (название видно в строках декомпилированного `.luac`), вызовите оригинал и действуйте после него:

```lua
local qdt = getmetatable(DataCenter.QueueDataManager).__index
local ofin = qdt.QueueFinishHandle
qdt.QueueFinishHandle = function(self, ...)
  local r = ofin(self, ...)        -- игра сначала обновляет свои данные
  pcall(_G.__queue_onchange)       -- наша логика, всегда через pcall
  return r
end
```
Reglas: (1) хук находится в таблице класса → влияет на все экземпляры и **сохраняется в `_G` между откреплениями** (игра очищает его при перезапуске; переустановка с флагом `_G.__hook_vN`); (2) всегда `pcall` — ошибка внутри разорвёт реальный обработчик игры; (3) **дублирование по UUID** — состояние менеджера не отражает эффект отправленного сообщения, пока сервер ответит, поэтому без дедупликации каждый пуш будет пересылаться повторно; (4) ответы `get.*` от входа **не** проходят через эти обработчики — для существующего состояния требуется резервное сканирование.