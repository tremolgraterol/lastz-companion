# Last Z — API Lua interna (verificada en juego real)

Este documento describe la superficie Lua usable del juego para escribir
automatizacion. Todo lo aqui listado fue probado en vivo dentro del proceso.

## Transporte / sandbox

- Tu codigo corre como chunk Lua 5.3 en el hilo principal (UpdateBeat).
- Debe terminar con `return <string>` — el valor vuelve al orquestador.
- Usa SIEMPRE `pcall` alrededor de llamadas a servicios/CS.
- `load` existe; `loadstring` NO. `CS.System.IO.File.WriteAllText` crashea (stripped).
- Globales utiles: `DataCenter`, `SFSNetwork`, `MsgDefines`, `ChatInterface`,
  `ChatManager2`, `UIManager`, `UIWindowNames`, `EventManager`, `SFSArray`,
  `SFSObject`, `MailInternalGroup`, `DetectEventState`, `DetectEventTypeSpecial`.

## Enviar comandos al servidor

```lua
local ok, err = pcall(SFSNetwork.SendMessage, MsgDefines.<NOMBRE>, <params...>)
-- el server valida; params posicionales segun el OnCreate del mensaje.
-- si el mensaje arma SFSArray interno, pasar TABLA LUA (no SFSArray).
```

## Managers verificados (DataCenter.*)

### AllianceScienceDataManager (donacion tech)
- `useNum` (restantes hoy), `maxNum` (=20), `recommendId` (tech recomendada)
- `refreshTimeBlock` = 1080000 ms (18 min) — cada carga de donacion se recarga
  cada ~18min; `timePoint` = timestamp del proximo tick de recarga
- Donar: `SFSNetwork.SendMessage(MsgDefines.AlScienceDonate, sci.recommendId)`
- `alScienceList` (id->tech): campos `scienceId`, `curLevel`, `state`
  (1=investigando), `star` (1=★ marcada como recomendada por R4/R5 —
  coincide con `recommendId`), `currentPro`/`needPro` (progreso de fondos),
  `resNum`, `research_consume`
- ids: `2xx` = tab Lucha, `1xx`/`3xx` = otros tabs.
  2060100 = **Kit de reparacion** (tab Lucha, recomendada dic-2026)
- Donar sube `AllianceShopDataManager.alliancePoint` (pool de la alianza);
  NO acredita `accPoint` (moneda personal de tienda) — esa sale de abrir
  regalos de alianza (verificado: acc 8840 sin cambio tras donar)

### AllianceHelpDataManager (ayudas)
- `otherHelpInfoList` (uuid->helpData, las que PUEDES ayudar): campos
  `helpId` (string GUID), `name`, `nowCount`, `maxCount`, `helpType`, `stats`
- `myHelpInfoList` (tus propias solicitudes — NO puedes auto-ayudar)
- `helpNum` (contador), `GetHelpNum()`
- Ayudar una: `SFSNetwork.SendMessage(MsgDefines.AllianceRenderHelp, helpId)` VERIFICADO
- `AlHelpAll` NO funciona sin tarjeta mensual — preferir OnHelpAll o por helpId:
  `getmetatable(m).__index.OnHelpAll(m)` (handler del boton "ayudar a todos")

### RadarCenterDataManager (eventos de radar)
- `events` (uuid->event): `eventId`, `uuid` (int64 exacto), `state`, `pointId`,
  `startTime`, `endTime`, `rewardList`, `completeByHelper`, `relatedUuid`
- Estados (`_G.DetectEventState`): 0=NOT_FINISH, 1=FINISHED(reclamable),
  2=REWARDED, 3=EXPIRED, 4=HIDDEN
- Claim batch VERIFICADO:
  `SFSNetwork.SendMessage(MsgDefines.BatchDetectEventRewardReceive, {uuid1,...})`
  (tabla lua de uuids — el mensaje arma el SFSArray)
- Tambien: `AutoFinishDetectEvent` (uuidarr, sin efecto sin tarjeta),
  `DetectEventRewardReceive` (single uuid), `DetectInfoGetMessage`

### AllianceGiftDataManager (regalos)
- `giftNum` (pendientes), `giftInfoList`, `curLevel`, `curExp`
- Claim all VERIFICADO: `SFSNetwork.SendMessage(MsgDefines.AllianceReceiveAllGift)` (giftNum->0)

### Correo V4 (MailFacade / MailDataManager)
- `MailDataManager.mailList` es LEGACY (vacia) — NO usar.
- Grupos por `_G.MailInternalGroup` (1=system 2=report 3=gather 4=alliance 5=favor
  6=scout 7/8=resSupport 9=monsterReward 10=battle 11=blackKnight 12=expedDuel
  13/14=trucks 15=Activity 16=Season 17=Recharge 18=DestroyBuild, 99=MAX)
- Estructura: `DataCenter.MailFacade._groupManager:GetGroup(gid)` →
  `g.mails`/`g.mailDict` (uid->mail); mail.rewardStatus==0 = pendiente
- Reclamar todo (VERIFICADO, camino del boton):
  ```lua
  local rm = DataCenter.MailFacade._rewardManager
  local rmt = getmetatable(rm).__index
  pcall(rmt.SetAllReward, rm, true)
  for gid=1,18 do pcall(rmt.ReadAndRewardGroup, rm, gid) end
  ```
- Batch manual: `MailFacade._commandSender.SendRewardBatch(cs, {uid,...})`
  (metodo via getmetatable(cs).__index)
- Fetch lista: `SFSNetwork.SendMessage(MsgDefines.MailGetMutiV4, 0, 50, '0')`

### BuildManager (recursos de la base)
- `m:UseNewResBatchCollect()` → bool. Recolecta todo lo listo. VERIFICADO.
- `GetCanGetResourceBuildUuidByResourceType`, `OneClickResourceCollection(oriParam)`

### ChatInterface / ChatManager2 (chat)
- Leer: `ChatInterface.getRoomData(rid).msgs` — campos `seqId`, `senderName`,
  `msg`, `serverTime`
- RoomIds: `ChatInterface.getAllianceRoomId()` (alianza),
  `ChatManager2.Instance.Room.r4r5RoomId` (oficiales),
  `countryRoomId`, `strongKingdomRoomId`, `crossServerRoomId`, `svsRoomId`,
  `seasonRoomId`, `momentRoomId`, `dragonRoomId` en `ChatManager2.Instance.Room`
- Enviar VERIFICADO:
  ```lua
  local mgr=ChatInterface.getRoomMgr(rid)
  local m=mgr:CreateChatMessage({})
  m.msg='texto' m.roomId=rid m.media=''
  ChatManager2.Instance.Ctrl:OnChatSendMsg(m)  -- devuelve true
  ```
- NO usar EventManager:Broadcast para chat (messengers solo viven con la UI)

### AllianceMemberDataManager (miembros)
- `allianceMembers` (uid->member): `name`, `rank` (1-5), `power`, `mainCityLv`,
  `online`, `offLineTime`, `armyKill`, `joinTime`, `uid`, `curServerId`
- `r4orR5List` (count), `alliancePositionDic`

### Otros managers utiles
- `VIPManager.vipinfo` → `everyDayReward` (1=disponible), `vipLv`
- `DailyTaskManager` → `dailyQuestTasks`, `DailyQuestGetAllTaskReward` (handler)
- `TaskManager` → `GetCanReceivedMainList()`, `GetCanReceivedList` (state=1)
- `DailyQuestGetAllReward`, `TaskRewardGetDayAct`, `VipGetEveryDayReward`,
  `ReceiveBattlePassAllReward`, `PveTaskRewardGetAll` — todos envian como
  `SFSNetwork.SendMessage(MsgDefines.X)` sin params — VERIFICADOS
- `ItemManager` (items/recursos), `ArenaManager` (arena), `HeroBountyDataManager`
  (bounty + `StartHeroBountyTask`), `MonthCardNewManager`

## UIManager / ventanas

- `UIManager.Instance` (NO `GetInstance`). Metodos via `getmetatable(um).__index`:
  `GetWindow(name)`→win|nil, `DestroyWindow(name)`, `GetWindowConfig`
- Ventanas reward que quedan abiertas tras claims:
  `UIPresentGetRewardView`, `UIGiftPackageRewardGet`, `UIRewardBox`
- Cerrar: `pcall(mt.DestroyWindow, um, 'UIPresentGetRewardView')`
- `_G.UIWindowNames` — enum de nombres de ventana (string->string)
- Hospital/repair: `UI_SUBuildRepair`, `UIHospitalView`, `UIHospitalMainView`
  aparecen nil en `otherWindows` incluso con la ventana abierta — el nombre
  registrado real no se identifico; la vista usa `UIHospitalView:DOHospitalCure`
  (boton Curar) y `UIHospitalCtrl`. Si se necesita el objeto ventana, enumerar
  `UIManager.Instance.otherWindows` con el panel abierto.

## Patrones

- Acceso a metodos de un manager: `getmetatable(m).__index.NombreMetodo` o `m:Metodo()`
  cuando el metodo esta en la clase. Funciones en la instancia van directas.
- int64: los uuid de radar son enteros Lua exactos — pasar `e.uuid` directo a
  las tablas de params, nunca reparsear.
- Iterar seguro: `for k,v in pairs(t or {})`.
- Chequear existencia: `local ok,e = pcall(m.Metodo, m, args)` y reportar e.
- Sniffer de sends: si un mensaje se envia sin error pero el server lo ignora
  (~15 formatos fallidos con hospital.cure), wrappear SFSNetwork.SendMessage
  grabando args en `_G.__sniff_log` (buffer persistente — los print solo llegan
  con agente attachado). Hacer la accion a mano en la UI y leer el buffer con
  exec. Asi se capturo el formato real de hospital.cure.

## Hospital (VERIFICADO — formato capturado con sniffer de SendMessage)

- `DataCenter.HospitalManager`:
  `IsHaveInjuredSolider()`, `GetHospitalCount()` (dentro), `GetHospitalMaxCount()`,
  `allHospital` = {armyId={dead=esperando_cura, heal=en_tratamiento}},
  `CheckSendFinish()`, `helpNum` (ayudas pendientes del lote)
- Cola: `DataCenter.QueueDataManager:GetQueueByType(NewQueueType.Hospital)` (type=3)
  campos: `uuid` (el que usan los mensajes!), `funcUuid` (otro uuid — NO usar),
  `isHelped` (0/1 ayuda ya pedida), `IsEnd()`, `startTime`, `endTime`
  (~2h natural para lotes 100/32/42)
- Flujo real (capturado al pulsar "curar"):
  ```
  hospital.cure  {arr={[armyId]=healNum, ...}, gold=0}   <- arr = MAPA id->num, no array
  al.call.help   uuid, 1, 3, '1;0'                        <- pedir ayuda alianza a la cola
  queue.ccd.m.new {isGold=0, qUUID=uuid, itemIDs='200241;6'}  <- acelerar con items (opcional)
  queue.finish   {uuid=uuid}                              <- cobrar cola terminada
  ```
- `python -u lastz_agent.py heal` — comando: cobra cola si IsEnd, envia hospital.cure
  con lotes {107207=100,107107=32,107007=42} por ejercito con heal==0, pide ayuda.
  Integrado al ciclo del watch. ERROR COMUN: usar funcUuid — los mensajes van con uuid.
- Fuentes: `lua_all/slg/HospitalManager.luac`, `net/HospitalCureMessage.luac`
  (OnCreate itera `param` por pairs -> PutUtfString armyId + PutInt healNum +
  gold/hospitalType/itemIDs), `ui_other_5/UIHospitalView.luac` (DOHospitalCure)
