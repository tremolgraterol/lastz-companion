# Last Z — API Lua interna

Referencia de la superficie Lua del cliente para automatización.
**Todo lo documentado aquí fue verificado en juego real** — cada mensaje y
campo proviene de una llamada exitosa observada o de tráfico real capturado.

> **Convenciones de estado:** ✅ verificado en vivo · ⚠️ parcial/trampa conocida · ❌ no funciona

## Contenido

- [1. Transporte y sandbox](#1-transporte-y-sandbox)
- [2. Envío de mensajes al servidor](#2-envío-de-mensajes-al-servidor)
- [3. Alianza](#3-alianza)
- [4. Correo V4](#4-correo-v4)
- [5. Radar](#5-radar)
- [6. Hospital](#6-hospital)
- [7. Chat](#7-chat)
- [8. Miembros y rankings](#8-miembros-y-rankings)
- [9. Claims diarios](#9-claims-diarios)
- [10. UIManager](#10-uimanager)
- [11. Patrones y técnicas](#11-patrones-y-técnicas)

---

## 1. Transporte y sandbox

El código inyectado corre como **chunk Lua 5.3 en el hilo principal**
(UpdateBeat). Reglas del sandbox:

| Regla | Detalle |
|-------|---------|
| Retorno | El chunk debe terminar con `return <string>` — el valor vuelve al orquestador |
| Errores | Envolver SIEMPRE en `pcall` llamadas a servicios/CS/managers |
| `load` | ✅ existe |
| `loadstring` | ❌ no existe |
| `CS.System.IO.File.WriteAllText` | ❌ crashea (stripped en build AOT) — no se puede escribir archivos desde Lua |

**Globales útiles:** `DataCenter`, `SFSNetwork`, `MsgDefines`, `ChatInterface`,
`ChatManager2`, `UIManager`, `UIWindowNames`, `EventManager`, `SFSArray`,
`SFSObject`, `MailInternalGroup`, `DetectEventState`, `DetectEventTypeSpecial`,
`NewQueueType`.

---

## 2. Envío de mensajes al servidor

```lua
local ok, err = pcall(SFSNetwork.SendMessage, MsgDefines.<NOMBRE>, <params...>)
```

- `params` son **posicionales** según el `OnCreate` de cada clase de mensaje.
- Si el mensaje arma un `SFSArray` internamente, pasar **tabla Lua**, nunca
  un `SFSArray` construido a mano.
- También acepta el **nombre crudo** del mensaje como string
  (`'hospital.cure'`, `'queue.finish'`) — equivalente a la entrada en
  `MsgDefines` cuando existe.
- `pcall` devuelve `true` si el mensaje salió — **no** garantiza que el
  server lo procese (los rechazos son silenciosos). Verificar siempre el
  efecto leyendo el manager correspondiente.

---

## 3. Alianza

### 3.1 `AllianceScienceDataManager` — donación de tecnología

**Estado**

| Campo | Significado |
|-------|-------------|
| `useNum` | ⚠️ Caché de donaciones restantes (queda en `0` sin abrir el panel; NO confiar solo en este campo) |
| `GetResDonateRestCount()` | ✅ Donaciones gratuitas reales disponibles ahora (calculadas con `UITimeManager:GetServerTime()`, `timePoint` y `refreshTimeBlock`) |
| `CanDonateScience(id)` | ✅ Comprueba si la tech `id` admite donaciones ahora |
| `maxNum` | Cap diario (=20) |
| `recommendId` | Id de la tech marcada ★ por R4/R5 — apunta a `alScienceList[id].star==1` |
| `refreshTimeBlock` | 1080000 ms (~18 min) — intervalo de recarga de cada carga |
| `timePoint` | Timestamp del próximo tick de recarga |
| `alScienceList` | `id → {scienceId, curLevel, state, star, currentPro, needPro, resNum, research_consume}`; `state=1` investigando, `star=1` recomendada |

Ids: `2xx` = tab Lucha · `1xx`/`3xx` = otros tabs.
`2060100` = **Kit de reparación** (Lucha — recomendada dic-2026).

**Acciones** ✅
- `SFSNetwork.SendMessage(MsgDefines.AlScienceNumFresh, scienceId)` (`al.science.refreshNum`, requiere `scienceId`) — sincroniza `useNum` y `timePoint` desde el server.
- `SFSNetwork.SendMessage(MsgDefines.AlScienceDonate, scienceId)` — dona 1 carga gratuita.

**Efecto económico** — medido en vivo:

| Acción | `accPoint` (moneda tienda) | `alliancePoint` (pool alianza) |
|--------|:---:|:---:|
| Donar tech | sin cambio | sube (+268k observado) |
| Ayudar aliado | sin cambio | — |
| Abrir regalos | **sube** — única fuente conocida | — |

### 3.1b `ScienceDataManager` / `ScienceManager` / `ScienceTemplateManager` — investigación personal

Lectura 100% pasiva en memoria local (sin sniffear ni enviar mensajes al servidor):

| Manager / Campo | Significado |
|-----------------|-------------|
| `ScienceDataManager.allScience` | `itemId → {itemId, level}` — todas las tecnologías personales desbloqueadas (~156 entradas) |
| `ScienceTemplateManager.scienceTabTemplateDic` | `tabId → {id, name, unlock_level, order, ...}` — las 21 ramas del Laboratorio (`ulv` codifica `LabLv\|reqTab;reqPct`) |
| `ScienceTemplateManager:GetScienceTabPro(tabId)` | Progreso exacto `0.0..1.0` de la rama |
| `ScienceTemplateManager:GetTabState(tabId)` | `1` = desbloqueada, `0`/`3` = bloqueada |
| `ScienceManager:GetSearchingScienceTemplate()` | Template de la investigación actualmente en curso (`nil` si el Lab está libre) |

Ramas principales verificadas vía `Localization.GetString(t.name)` (`tabId` + `unlock_level`):
- Solo recursos (sin insignias): `1` Nuevo Hogar / New Home (`ulv=1`), `6` Construcción de Refugio / Shelter Building (`5`), `7` Tropas de Élite / Elite Troops (`8`), `8` Gestión de la Sede General / HQ Management (`14\|6;100`), `12` Construcción rápida / Rapid Growth (`22\|8;100`).
- Con insignias / badges (priorizar miércoles): `4` Reconocimiento de la alianza / Alliance Recognition (`10\|1;50`), `5` Alianza Totalmente Armada / Fully Armed Alliance (`10\|1;50`), `22` Entrenamiento de héroes / Hero Training (`8`), `9` Estrategias Militares / Military Strategies (`16\|7;100`), `10` Asedio para Tomar / Siege to Seize (`18\|9;15`), `11` Escudo de Paz / Peace Shield (`18\|9;45`), `13` Campo / Field Research (`22\|10;100`), `14` Desarrollo Militar / Army Building (`25\|11;100`), `21` Entrenamiento de Soldados / UST (`30`), `23–25` Motoristas/Asaltantes/Tiradores (`25\|13;100`), `26` Era de Acero (`30`), `27` Maestro Táctico (`31\|14;100`), `28` Expansión del ejército (`33\|12;50`), `29` Voluntad del líder (`35\|27;80`).

### 3.2 `AllianceHelpDataManager` — ayudas

**Estado**

| Campo | Significado |
|-------|-------------|
| `otherHelpInfoList` | `uuid → {helpId(GUID str), name, nowCount, maxCount, helpType, stats}` — las que PUEDES ayudar |
| `myHelpInfoList` | Tus solicitudes — NO auto-ayudable |
| `helpNum` | Ayudas por dar restantes hoy |
| `todayHelpPoint` | Puntos de ayuda del día (cap 1000) |

**Acciones**

| Mensaje | Estado | Nota |
|---------|--------|------|
| `AllianceRenderHelp` + `helpId` | ✅ | Ayuda una solicitud por `helpId` |
| `al.help.all` + `ts_ms` | ✅ | **Wire real de la "manito"** (sniffer): un mensaje ayuda a TODOS — `ts` = epoch ms como watermark |
| `getmetatable(m).__index.OnHelpAll(m)` | ✅ | Handler local del botón "ayudar a todos" |
| `UpdateHelpInfoList` (push) | — | Actualiza `otherHelpInfoList`; el watch la envuelve (`__hhook_v2`) para ayudar en <1s |
| `al.show.help` | ✅ | Abrir el panel de ayuda (sniffer, click manual) |
| `alliance.reward.list` | ✅ | Consulta recompensas de alianza (sniffer) |
| `AlHelpAll` (`MsgDefines`) | ❌ | Auto-help premium — sin efecto sin tarjeta mensual |

Nota: `al.help.all` (literal, con `ts_ms`) es lo que emite el botón manual —
distinto del `AlHelpAll` de `MsgDefines` (auto-help de la tarjeta mensual).

### 3.3 `AllianceGiftDataManager` — regalos

| Campo | Significado |
|-------|-------------|
| `giftNum` | Regalos pendientes por abrir |
| `giftInfoList`, `curLevel`, `curExp` | Detalle y progreso |

✅ `AllianceReceiveAllGift` — abre todos (`giftNum → 0`). **Fuente de `accPoint`.**

### 3.4 `AllianceShopDataManager` — moneda de tienda

| Campo | Significado |
|-------|-------------|
| `accPoint` | Saldo propio de moneda de alianza (ej. escudo 8h = 810) |
| `alliancePoint` | Pool de puntos de la alianza |
| `allianceBagList` | Items en venta (`id`, `price`) |

---

## 4. Correo V4

⚠️ `MailDataManager.mailList` es **legacy** — queda vacía. No usar.

El correo vive en **grupos** (`_G.MailInternalGroup`):

| gid | Grupo | gid | Grupo |
|-----|-------|-----|-------|
| 1 | system | 10 | battle |
| 2 | report | 11 | blackKnight |
| 3 | gather | 12 | expedDuel |
| 4 | alliance | 13/14 | trucks |
| 5 | favor | 15 | Activity |
| 6 | scout | 16 | Season |
| 7/8 | resSupport | 17 | Recharge |
| 9 | monsterReward | 18 | DestroyBuild |

**Estructura** — `DataCenter.MailFacade._groupManager:GetGroup(gid)` →
`g.mails`/`g.mailDict` (`uid → mail`); `mail.rewardStatus == 0` = pendiente.
`g.unreadCount` = no leídos (gate barato antes del scan pesado).

**Claim-all real del botón** ✅ (verificado: 18 grupos, 736 mails, 0 pendientes):

```lua
local rm = DataCenter.MailFacade._rewardManager
local rmt = getmetatable(rm).__index
pcall(rmt.SetAllReward, rm, true)
for gid = 1, 18 do pcall(rmt.ReadAndRewardGroup, rm, gid) end
```

- Batch manual: `MailFacade._commandSender.SendRewardBatch(cs, {uid,...})`
- Refrescar lista: `MailGetMutiV4, 0, 50, '0'`

---

## 5. Radar

### `RadarCenterDataManager`

**Estado** — `events` (`uuid → event`):

| Campo | Significado |
|-------|-------------|
| `uuid` | int64 exacto — pasar directo, nunca reparsear |
| `eventId`, `pointId`, `relatedUuid` | Identificadores |
| `state` | Ver enum abajo |
| `startTime`, `endTime` | Ventana del evento |
| `rewardList` | Recompensas |
| `completeByHelper` | Completado por aliado |

`_G.DetectEventState`: `0`=en curso · `1`=FINISHED (reclamable) ·
`2`=REWARDED · `3`=EXPIRED · `4`=HIDDEN.

**Acciones**

| Mensaje | Estado | Nota |
|---------|--------|------|
| `BatchDetectEventRewardReceive` + `{uuid,...}` | ✅ | Tabla Lua de uuids — el mensaje arma el SFSArray |
| `DetectEventRewardReceive` + `uuid` | ✅ | Claim individual |
| `AutoFinishDetectEvent` | ❌ | Sin efecto (tarjeta mensual) |
| `DetectInfoGetMessage` | ✅ | Refresh de eventos |
| `detect.event.help.start`/`end` + `uuid` | ✅ | Ayuda a aliado (type=19), ambos sends seguidos |

`DetectEventTemplateManager.detectEventTemplateDic[eventId]` → `.type`:
`19`=ayuda aliado · `21`=evento de mundo (marcha) · `22`=NPC (marcha
target=47).

### 5.1 Marcha a evento de radar — `world.march.formation.new` (sniffer)

Wire completo capturado (flujo radar → evento → "Ir" → "Ataque" →
formación → "Marchar"):

```
world.march.formation.new <formationUuid> <target> <targetUid>
    '<srcPoint>;<dstPoint>' 0 -1 true <formationParam:SFSObject>
    101 -1 false -1 false 0
```

| Arg | Valor | Nota |
|-----|-------|------|
| 1 `formationUuid` | int64 | formación que marcha |
| 2 `target` | `2` recurso / `47` NPC | `47`=ATTACK_NPC_CITY (type=22) |
| 3 `targetUid` | `0` / `e.relatedUuid` | relatedUuid del evento radar |
| 4 `path` | `'342327;318316'` | `world_main_pos`;`evento.pointId` |
| 8 `autoBackHome` | `true` | vuelve sola |
| 9 `formationParam` | `SFSObject` | ver esquema abajo |
| 10 `targetServer` | `101` | server del mundo |

`formationParam` (dataHolder) — construido con `SFSObject.New()`:

```lua
fp:PutSFSArray('formations', <SFSArray de 3 dataHolders>)
fp:PutSFSArray('heroInfos',   <SFSArray de la formación que marcha>)
fp:PutLong('uuid',  formationUuid)
fp:PutLong('power', FormationUtil.GetFormationPowerByUuid(uuid))
```

Cada dataHolder de formación (mismo formato que
`user.save.formation.temp.hero`): `{heroInfos=<SFSArray de
{heroUuid=long,index=int}>, uuid=<long>, power=<long>}` — **heroInfos
son HÉROES** (`{heroUuid, index}`), no soldados. Los soldados no se
envían — el server ya conoce la composición de la formación guardada.

Datos: `ArmyFormationDataManager:GetOneArmyInfoByIndex(1..3)` →
`ArmyFormationInfo{uuid,index,heroes={heroUuid=index},soldiers={id=n},
state(0=libre),ownerUid,overlordUuid,maxNum}`. Ciudad propia:
`LuaEntry.Player.world_main_pos` (int, e.g. 342327).

Helper cargado: `_G.__march_send(fid, dstPoint, target, targetUid)` —
persistente en `LUA_HOOK_QUEUES` (se reinstala sola tras reinicio del
juego). Pendiente verificación final sobre un evento 'Lucha' real.

### 5.2 Marcha automática a eventos (watch, sección 7 claims)

El watch dispara `__march_send` solo cuando: evento `state=0` +
`type∈{21,22}` + formación libre (`ArmyFormationInfo.state==0`,
índices 1-3) + no enviada ya. Mapeo: `21→target=2,targetUid=0` ·
`22→target=47,targetUid=e.relatedUuid`. Dedup por uuid de evento en
`_G.__march_sent` + check de marcha en curso por `targetPos`.
Emits: `marchok` / `marchwait` (sin formación). Gate: `radar_march`
en config.json (default true).

### 5.3 Ataques entrantes — `RadarAlarmDataManager` ✅

El MISMO manager con el que el juego pinta sus alertas rojas del radar:

| Pieza | Uso |
|-------|-----|
| `ram:IsMarchInMyAlarm(march)` | bool — ¿esta marcha va contra mí? |
| `ram.alarm` | `uuid → RadarAlarmData` (alarmas activas) |
| `ram:GetAllMarches()` | marchas en alarma |
| `ram:GetWarningType()` | tipo de warning |

Las marchas del mundo viven en `WorldMarchDataManager.allMarches`
(`uuid → march`). Campos clave de una marcha: `ownerUid`, `ownerName`,
`allianceAbbr`, `target` (tipo destino — mismos valores que arg3 del
send: 2=recurso, 47=NPC...), `targetPos`, `finalTargetPos`,
`targetUuid`, `endTime`, `status`, `speed`. Propias:
`WorldMyMarchDataManager.allMarches`.

El watch (sección 6 claims) clasifica `allMarches` cada ciclo → dedup
`_G.__alarm_sent` → emit `incoming=N` + `inc=nombre|abbr|eta_s,...`.
Python dispara `_alert_attack`: **toast nativo de Windows**
(`ToastNotificationManager` — el NotifyIcon/balloon está silenciado por
Focus Assist en Win10/11) + sonido alarma + `alert_webhook` opcional
(POST JSON). Gate: `attack_alerts` (default true). Verificado en vivo:
el toast nativo sí aparece como alarma de Windows.

### 5.4 Puntos VS — `AllianceCompeteDataManager`

| Campo | Contenido |
|-------|-----------|
| `myAllianceDailyRank` | lista `{uid,name,score,...}` — mi score del día VS (96 poblados, NO lazy) |
| `enemyAllianceDailyRank` | idem del equipo rival |
| `vsAllianceList` | alianzas rivales `{alName,abbr,alScore,winScore,win}` |
| `vsAllianceList_isWin`, `vsAllianceList_finishTime` | estado del cruce |

Watch emite `vsme` (mi score, uid propio) + `vsteam` (suma equipo) +
`vsfoe` (suma rival) cada ciclo → Python registra deltas en state
(`vsme`): `[watch] VS: +N pts (hoy=X | equipo=A vs rival=B)`. Reset
diario detectado cuando el score baja. Cierra el loop: correlaciona
acciones del bot (claims/speedups/marchas) con puntos reales.

---

## 6. Hospital

Formato descubierto por **sniffer de `SFSNetwork.SendMessage`** (ver
[§11](#11-patrones-y-técnicas)) — ~15 formatos a ciegas fueron ignorados
silenciosamente por el server antes de capturar el real.

### 6.1 Estado — `DataCenter.HospitalManager`

| Campo/método | Significado |
|--------------|-------------|
| `IsHaveInjuredSolider()` | Hay heridos en el hospital |
| `GetHospitalCount()` / `GetHospitalMaxCount()` | Ocupación / capacidad |
| `allHospital` | `armyId → {dead=esperando cura, heal=en tratamiento}` |
| `CheckSendFinish()` | ¿Ciclo de cobro pendiente? |
| `helpNum` | Ayudas pendientes del lote en curso |

### 6.2 Cola — `QueueDataManager:GetQueueByType(NewQueueType.Hospital)` (type=3)

| Campo | Significado |
|-------|-------------|
| `uuid` | **El que usan los mensajes** |
| `funcUuid` | ⚠️ Otro uuid distinto — NO usar en mensajes |
| `isHelped` | 0/1 — ya se pidió ayuda de alianza para esta cola |
| `IsEnd()` | Cola terminada, pendiente de cobro |
| `startTime`, `endTime` | Duración (~2h natural para lotes 100/32/42) |
| `state`, `qid`, `type` | Metadatos de la cola |

### 6.3 Flujo real (capturado al pulsar "Curar" en la UI)

| # | Mensaje | Params | Efecto |
|---|---------|--------|--------|
| 1 | `hospital.cure` | `{arr={[armyId]=healNum,...}, gold=0}` | Encola lote — `arr` es **mapa id→num**, no array de objetos |
| 2 | `al.call.help` | `q.uuid, 1, q.type, q.itemId` | Pide ayuda de alianza para la cola |
| 3 | `queue.ccd.m.new` | `{isGold=0, qUUID=q.uuid, itemIDs='200241;6'}` | Acelera cola con items — ✅ usado por el bot |
| 4 | `queue.finish` | `{uuid=q.uuid}` | Cobra la cola terminada |

Secuencia manual completa re-verificada por sniffer (dic-2026, 3 toques del
usuario): `queue.finish` → `get.dead.army.record` (refresh bajas) →
`al.show.help` (abrir panel) → `hospital.cure` → `queue.ccd.m.new` →
`al.call.help <uuid>,1,3,'1;0'` — el bot replica los 4 wires operativos
byte a byte.

**Mejor vía para pedir ayuda** (botón "manos estrechadas") ✅ —
`AllianceHelpDataManager.SendCallHelp(m, uuid, helpType, itemId)` via
`getmetatable(m).__index`: despacha internamente por `AllianceHelpType`
(`Building=0, Queue=1, FIX_BUILDING=2, None=-1`) — para colas usa
`q.uuid, 1, q.type… ` corrigiendo el `al.call.help` crudo que solo pegaba
en hospital. Iterar `GetAllQueue()` con `state==2` e `isHelped==0`
(y `funcUuid ~= 0` — descarta slots vacíos).

⚠️ `al.call.help` crudo: `PutLong uuid, PutInt type(=1 Queue), PutInt qType,
PutUtfString itemId` — `itemId` es campo DE LA COLA (`'107107;140;0'` en
tropas), no constante `'1;0'`.

⚠️ **Trampa principal:** `uuid` ≠ `funcUuid`. Los mensajes 2-4 van con `uuid`.
Enviar `funcUuid` falla en silencio.

### 6.4 Push de colas — reacción por eventos

Los pushes de cola llegan por `SFSNetwork.HandleMessage` →
`MsgDefines.<Nombre>.HandleMessage` → método del manager:

| Push | Handler en `QueueDataManager` | Significado |
|------|-------------------------------|-------------|
| `push.queue.update` | `QueueFinishHandle` | La cola **terminó** → pendiente de cobro |
| `push.queue.add` | `UpdateQueueData` | Cola nueva creada (aparece con `isHelped=0`) |
| `push.queue.del` | `DeleteQueueByUuid` | Cola eliminada (tras cobrar) |

El `watch` instala hooks (`LUA_HOOK_QUEUES`, `_G.__qhook_v1`) que envuelven
`QueueFinishHandle` y `UpdateQueueData` — tras llamar al original ejecutan
`__queue_onchange`: cobra toda cola `IsEnd` (`queue.finish`), encola el
lote de hospital y pide ayuda en colas `isHelped==0` (`SendCallHelp`).
Cadena completa termina→cobra→cura→pide-ayuda en <1s, sin polling.

⚠️ **Dedup imprescindible** (`_G.__fin_sent`/`__help_sent` por uuid): la
cola sigue `IsEnd`/`isHelped==0` hasta que el server procesa — sin dedup
cada push reenviaría el mensaje. Caso no cubierto por hooks: colas ya
terminadas **antes del login** llegan por respuesta `get.*`, no por push
— las cubre el barrido de respaldo (`LUA_WATCH_QUEUES`, cada 60s).

### 6.5 Comando

```bash
python -u lastz_agent.py heal
```

Lógica (`LUA_HEAL`): cobra la cola si `IsEnd` → construye `arr` con lotes
`{107207=100, 107107=32, 107007=42}` por ejército con `heal==0` → envía
`hospital.cure` → re-lee la cola y envía `al.call.help`. En el `watch` el
ciclo lo disparan los hooks de push (§6.4); el barrido de 60s queda de
respaldo. Si la cola corre sin `isHelped`, la pide aunque no haya lote nuevo.

### 6.6 Speedups de cola — `queue.ccd.m.new` ✅ (sniffer)

La UI envía `{isGold=0, qUUID=<uuid>, itemIDs='<id>;<n>'}` — un par id;n
por send. El bot lo aplica en curas (`_G.__su_apply`, `LUA_SU_FN`):
inventario en `ItemData.ItemInfos` (campo `count`), tiempo por item en
`ItemTemplateManager:GetItemTemplate(id).para1` (`'5;m'`, `'8;h'`, `'1;d'`)
y **categoría en `type2`**.

| type2 | familia | denominaciones |
|-------|---------|----------------|
| 1 | 200200-207 | 1m→5d |
| 3 | 200230-235 | 1m→8h |
| 4 | 200240-246 | 1m→8h — **curas** (verificado en vivo) |
| 6 | 200220-227 | 1m→5d |
| 7 | 200210-217 | 1m→5d |

⚠️ **El server RECHAZA en silencio un type2 que no aplica** a la cola
(probado: type2=3 sobre cola hospital = send ok, cero efecto, item
intacto). Solo usar el type2 capturado por sniffer para cada tipo de cola.

Algoritmo greedy: grandes→chicos, `floor(rest/sec)`, resto <90s no gasta
salvo que el item menor cierre la cola.
**Dedup `_G.__su_sent` por `uuid→endTime`** (no por uuid a secas): el
server rebaja `endTime` tras cada item, así que el sweep re-aplica solo
cuando el estado avanza — marcar `true` bloqueaba la cola para siempre
tras la primera pasada (bug 20-dic: cola con ~2h restantes nunca volvía
a acelerar). Marcar ANTES de enviar evita doble-gasto mientras llega el
push. Gate: `heal_speedup` en config.json (default true). Verificado:
15 items consumidos en una pasada, `endTime` -44min.

⚠️ **ItemInfos va keyed por slot interno, NO por itemId** —
`ItemInfos[200240]` devuelve nil aunque el item exista. Iterar y leer
`info.itemId` + `info.count`. Colas: el diccionario real es
`QueueDataManager.queueDic` (`queueList` no existe; el sweep usa
`GetAllQueue()`).

**Fuentes** — `lua_all/slg/HospitalManager.luac`,
`net/HospitalCureMessage.luac` (`OnCreate` itera `param` por `pairs` →
`PutUtfString armyId` + `PutInt healNum` + `gold`/`hospitalType`/`itemIDs`),
`ui_other_5/UIHospitalView.luac` (`DOHospitalCure`, botón Curar),
`ui_other_5/UIHospitalCtrl.luac`.

---

## 7. Chat

### `ChatInterface` / `ChatManager2`

**Leer** ✅ `ChatInterface.getRoomData(rid).msgs` → `seqId`, `senderName`,
`msg`, `serverTime`.

**RoomIds**

| Sala | Acceso |
|------|--------|
| Alianza | `ChatInterface.getAllianceRoomId()` |
| Oficiales R4/R5 | `ChatManager2.Instance.Room.r4r5RoomId` |
| Otras | `countryRoomId`, `strongKingdomRoomId`, `crossServerRoomId`, `svsRoomId`, `seasonRoomId`, `momentRoomId`, `dragonRoomId` en `ChatManager2.Instance.Room` |

**Enviar** ✅ (verificado — devuelve `true`):

```lua
local mgr = ChatInterface.getRoomMgr(rid)
local m = mgr:CreateChatMessage({})
m.msg = 'texto'  m.roomId = rid  m.media = ''
ChatManager2.Instance.Ctrl:OnChatSendMsg(m)
```

⚠️ NO usar `EventManager:Broadcast` para chat — los messengers solo existen
con la UI registrada.

---

## 8. Miembros y rankings

### `AllianceMemberDataManager`

`allianceMembers` (`uid → member`):

| Campo | Significado |
|-------|-------------|
| `name`, `rank` (1–5) | Identidad |
| `power`, `mainCityLv`, `armyKill` | Métricas |
| `online`, `offLineTime` | Presencia |
| `uid`, `curServerId`, `joinTime` | Identificadores |

Otros: `r4orR5List` (count), `alliancePositionDic`.

**Rankings de contribución** ✅ — `DailyAllianceDonaterRank` /
`WeekAllianceDonaterRank` → aterrizan en `donaterRankList`.

### `PlayerInfoDataManager` — consulta de perfil por UID ✅

- Solicitud: `SFSNetwork.SendMessage(MsgDefines.GetNewUserInfo, uid)` (`get.new.user.info`, `uid` como string).
- Respuesta en memoria: `DataCenter.PlayerInfoDataManager.otherPlayerData[uid]` → `name`, `alAbbr`, `allianceName`, `rank`, `baseLevel`, `power`, `armyKill`, `serverId`, `banType`. Permite conocer la alianza/servidor actual (y cambios de nombre) de ex-miembros con `uid` real.

---

## 9. Claims diarios

Todos ✅ envían como `SFSNetwork.SendMessage(MsgDefines.X)` sin params:

| Mensaje | Reclama |
|---------|---------|
| `DailyQuestGetAllReward` | Quests diarias |
| `TaskRewardGetDayAct` | Puntos de actividad |
| `VipGetEveryDayReward` | Regalo VIP diario |
| `ReceiveBattlePassAllReward` | Pase de batalla |
| `PveTaskRewardGetAll` | Recompensas PVE |

**Estado relacionado:**

- `VIPManager.vipinfo` → `everyDayReward` (1=disponible), `vipLv`
- `DailyTaskManager` → `dailyQuestTasks`, `DailyQuestGetAllTaskReward`
- `TaskManager` → `GetCanReceivedMainList()`, `GetCanReceivedList` (state=1)
- `BuildManager:UseNewResBatchCollect()` → bool — recolecta burbujas ✅
- `ItemManager`, `ArenaManager`, `HeroBountyDataManager`
  (`StartHeroBountyTask`), `MonthCardNewManager`

### 9.0 Recompensas de recolección — `gather.collect.reward` ✅ (sniffer)

Las marchas de recolección terminadas acumulan recompensas reclamables.
La UI envía `gather.collect.reward <array-lua de uuids>` (un send con
todos los pendientes — capturado con 33 uuids).

Fuente: `CollectRewardDataManager.collectRewardList` (`uuid → obj`).
Claim: uuids de la lista → send con el array.

```lua
local gu = {}
for u in pairs(DataCenter.CollectRewardDataManager.collectRewardList or {}) do
  gu[#gu+1] = u
end
if #gu > 0 then
  SFSNetwork.SendMessage('gather.collect.reward', gu)
end
```

El watch lo cobra cada 45s (emit `gather`). Capturado también:
`add.like <playerUid> <tipo>` (likes en perfiles — no automatizado,
sin gate claro de diarias).

### 9.1 Combustible / skills de efecto de héroe — `HeroEffectSkillManager` ✅

Capturado con sniffer al pulsar la burbuja sobre el edificio:
`use.hero.effect.skill <effectId> <num>` (p. ej. `30301 100.0` = fuel).

| Campo de `dataDict[effectId]` | Significado |
|------------------------------|-------------|
| `heroId`, `skillId` | Héroe dueño y su skill |
| `num` | Cantidad reclamable — **num>0 = hay claim pendiente** |
| `rest` (`GetRestNum`) | Usos que quedan |
| `time` | Timestamp del último uso |
| `costNum` | `INT_MAX` siempre (sin coste real) |

```lua
local m = DataCenter.HeroEffectSkillManager
for id, d in pairs(m.dataDict) do
  if m:CanUse(id) and (tonumber(d.num) or 0) > 0 then
    pcall(function() m:Use(id) end)   -- chequea almacén + envía solo
  end
end
```

⚠️ `num=0` con `CanUse=true` = buff ya activo — `m:Use` envía pero el
server lo ignora (rest no baja). Filtrar por `num>0` o el watch spamea
sends vacíos cada tick.

### 9.2 Tareas — botón "Reclamar todo" ✅ (sniffer)

Pulsar el botón real envía **`DailyQuestGetAllReward`**
(`receive.daily.task.and.stage.reward`) — cubre quests diarias Y
recompensas de stage en un solo send, sin params. El server responde
con `push.task.complete`, `push.achievement.update` y los rewards.

Gate local (no disparar a ciegas):
`DailyTaskManager.dailyQuestTasks` → `state==1` = reclamable,
`0`=en curso, `2`=cobrada.

⚠️ **Trampa**: `TaskManager.ReceiveOneTask(id)` (via
`GetCanReceivedMainList`/`GetCanReceivedList`) **NO reclama en el
server** — solo saca el id de la lista cliente (el send va por una ref
cacheada que no emite). Confirmado: las tareas "reclamadas" así seguían
pendientes en el server. Usar `DailyQuestGetAllReward`.
`TaskRewardGetDayAct` (`task.reward.get.day.act`) = milestones de
puntos de actividad — send aparte en el mismo panel.

---

## 10. UIManager

- `UIManager.Instance` (NO `GetInstance`). Métodos vía
  `getmetatable(um).__index`: `GetWindow(name)` → win|nil,
  `DestroyWindow(name)`, `GetWindowConfig`.
- `_G.UIWindowNames` — enum nombre→nombre.
- Ventanas ABIERTAS = dict `um.windows` (nombre → {Name, PrefabPath,
  State}). `um.windowsConfig` = registradas en la sesión;
  `otherWindowStack`/`windowStack` = stacks internos.
- El modal de "lo recogido" tras claims es **`UICommonRewardPopUp`**
  (97 refs en lua — lo abren montones de vistas). Otros nombres vistos:
  `UIPresentGetRewardView`, `UIGiftPackageRewardGet`, `UIRewardBox`,
  `*RewardGet`, `*ResultPanel`, `*PopUp`, `*Success*`.
- Cerrar — GENÉRICO por patrón (las listas fijas no alcanzan):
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
- ⚠️ **Timing**: el modal lo abre la RESPUESTA ASYNC del server a tu
  `SendMessage` — un dismiss en el mismo exec que los sends corre ANTES
  de que el popup exista (cerraba 0 siempre). Cerrarlo como paso aparte
  (~2s después o en el tick siguiente).
- ⚠️ Hospital/repair: `UI_SUBuildRepair`, `UIHospitalView`,
  `UIHospitalMainView` devuelven nil en `otherWindows` incluso con la
  ventana abierta — nombre registrado real no identificado. La vista vive
  en `UIHospitalView` (`DOHospitalCure`) + `UIHospitalCtrl`. Para localizar
  el objeto ventana, enumerar `UIManager.Instance.otherWindows` con el
  panel abierto.

---

## 11. Patrones y técnicas

### Acceso a métodos

```lua
getmetatable(m).__index.NombreMetodo   -- método en la clase
m:Metodo()                             -- cuando el método esta en la instancia
```

### Reglas generales

- **int64**: los uuid son enteros Lua exactos (`math.type=='integer'`) —
  pasarlos directo, nunca reparsear ni formatear.
- Iterar seguro: `for k,v in pairs(t or {})`.
- Chequear existencia: `local ok,e = pcall(m.Metodo, m, args)` y reportar `e`.
- El retorno de `SendMessage` (seq-id creciente) **no** es confirmación del
  server — verificar el efecto leyendo el manager.

### Sniffer de mensajes (`_G.__sniff_log`)

Cuando un mensaje sale sin error pero el server lo ignora, capturar el envío
**real** de la UI envolviendo `SendMessage`:

```lua
_G.__sniff_log = {}
_G.__sniff_pat = 'march|formation|detect'   -- patrón del dump profundo
local orig = SFSNetwork.SendMessage
_G.__sniff_orig = orig
local function deep(x, d)                    -- dump recursivo
  if d<=0 or type(x)~='table' then return tostring(x):sub(1,22) end
  if x.ToLuaTable then                       -- SFSObject/SFSArray → tabla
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
SFSNetwork.SendMessage = function(md, ...)   -- ¡DOT call! md = string nombre
  local a = {...}
  pcall(function()
    local line = '1:'..tostring(md)
    for i,v in ipairs(a) do
      line = line..' '..(i+1)..':'..tostring(v):sub(1,160)
    end
    local L = _G.__sniff_log
    L[#L+1] = line
    if #L > 60 then table.remove(L,1) end
    if tostring(md):match(_G.__sniff_pat or '') then   -- dump profundo
      local out = tostring(md)..' |'
      for i,v in ipairs(a) do out = out..i..':{'..deep(v,8)..'} ' end
      _G.__march_dump4 = (_G.__march_dump4 or '')..'\n'..out
    end
  end)
  return orig(md, ...)
end
```

1. Instalar con `exec` (persiste en `_G` aunque te desconectes).
2. Hacer la acción a mano en la UI.
3. Leer: `exec "return table.concat(_G.__sniff_log,' | ')"` y
   `exec "return _G.__march_dump4"` para el dump profundo.
4. Cambiar el filtro profundo en caliente:
   `exec "_G.__sniff_pat='queue|alliance'"` (o `'.'` para todo).

**Pitfalls aprendidos (20-dic):**
- `SendMessage` es **DOT-call**: firma `function(md, ...)` donde `md` es
  el string nombre del mensaje — NO `function(self, md, ...)` (self sería
  el propio nombre y `md` quedaría desalineado → los checks `md==...`
  nunca matchean).
- `{...}` dentro de `pcall(function() ... end)` es **error de compilación**
  silencioso (`...` no cruza funciones anidadas) → `load()` falla y el
  listener no responde. Capturar `local a={...}` ANTES del pcall.
- Los `MsgDefines.X` **son strings** (`'world.march.formation.new'`), no
  objetos — y varios nombres no existen (`MsgDefines.GetDetectInfo`=nil
  aunque el send `'get.detect.info'` funcione).
- `SFSObject`/`SFSArray` son clases con `.New()`, `PutLong/PutInt/
  PutUtfString/PutSFSArray/PutSFSObject`, `AddSFSObject` y `ToLuaTable()`
  para inspección (`PutLuaArray` NO convierte tablas anidadas — las
  descarta; construir a mano con `New()`+`AddSFSObject`).
- Cada wrapper sobre `SendMessage` captura el anterior como upvalue —
  `debug.getupvalue(func, n)` permite extraer el `orig` enterrado y
  reconstruir una cadena limpia (un wrapper → orig) sin reiniciar.

Los `print` en cambio solo llegan por el canal dbg mientras hay un agente
attachado — por eso el buffer en `_G`. Se limpia al reiniciar el juego.
Así se capturó `hospital.cure` tras ~15 formatos fallidos.

Variante de larga duración (`_G.__sniff_log3`, dic-2026): un **wrapper
adicional** sobre `SendMessage` que guarda hasta 3000 líneas con
`os.time()` de prefijo — el log corto de 60 rota en ~10 min por el
tráfico propio del bot. Drenado incremental con el watermark
`_G.__s3pos` (leer `L[p+1..#L]`, luego `__s3pos=#L`). Cada wrapper
extra encadena sobre el anterior como upvalue — el overhead es un
pcall+log por send, despreciable.

### Sniffer de entrada (`_G.__sniff_in`)

Simétrico al anterior pero sobre el **dispatcher de entrada** — captura los
nombres de mensajes que empuja el server (para descubrir qué push corresponde
a un evento):

```lua
_G.__sniff_in = {buf={}, n=0}
local orig = SFSNetwork.HandleMessage
SFSNetwork.HandleMessage = function(...)
  local e = _G.__sniff_in
  e.n = e.n + 1
  e.buf[e.n] = tostring(select(1, ...))   -- arg1 = nombre del mensaje
  if e.n > 300 then e.n = 0 end           -- circular
  return orig(...)
end
-- leer: exec "return table.concat(_G.__sniff_in.buf,' ')"
```

Tráfico real observado: `push.al.help.new`, `push.al.help.update.batch`,
`push.queue.*`, `push.building.info`, `user.res.syn.new.batch`,
`push.item.add`, `push.achievement.update`, `push.all.notice`…

### Hooks en handlers de push (reacción por eventos)

Para reaccionar a un evento del server sin polling: envolver el método del
manager que el `*Message.HandleMessage` invoca (nombre visible en strings
del `.luac` decompilado), llamar al original y actuar después:

```lua
local qdt = getmetatable(DataCenter.QueueDataManager).__index
local ofin = qdt.QueueFinishHandle
qdt.QueueFinishHandle = function(self, ...)
  local r = ofin(self, ...)        -- el juego actualiza sus datos primero
  pcall(_G.__queue_onchange)       -- nuestra lógica, siempre pcall
  return r
end
```

Reglas: (1) el hook vive en la tabla de clase → afecta a todas las
instancias y **persiste en `_G` entre detaches** (el juego lo limpia al
reiniciar; reinstalar con flag `_G.__hook_vN`); (2) `pcall` siempre — un
error dentro rompería el handler real del juego; (3) **dedup por uuid** —
el estado del manager no refleja el efecto del mensaje enviado hasta que
el server responde, así que sin dedup cada push reenviaría; (4) las
respuestas `get.*` del login **no** pasan por estos handlers — un estado
preexistente necesita un barrido de respaldo.
