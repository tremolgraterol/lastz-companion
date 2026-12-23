# Last Z — API Lua interna

Referência de superfície Lua do cliente para automação.
**Tudo documentado aqui foi verificado no jogo real** — cada mensagem e
campo provém de uma chamada bem-sucedida observada ou tráfego real capturado.

> **Convencões de estado:** ✅ verificado em tempo real · ⚠️ parcial/armadilha conhecida · ❌ não funciona

## Conteúdo

- [1. Transporte e sandbox](#1-transporte-e-sandbox)
- [2. Envio de mensagens para o servidor](#2-envio-de-mensagens-para-o-servidor)
- [3. Aliança](#3-aliança)
- [4. Correio V4](#4-correio-v4)
- [5. Radar](#5-radar)
- [6. Hospital](#6-hospital)
- [7. Chat](#7-chat)
- [8. Membros e rankings](#8-membros-e-rankings)
- [9. Claims diários](#9-claims-diários)
- [10. UIManager](#10-uimanager)
- [11. Padrões e técnicas](#11-padrões-e-técnicas)

---

## 1. Transporte e sandbox

O código injetado executa como **chunk Lua 5.3 no thread principal**
(UpdateBeat). Regras do sandbox:

| Regra | Detalhe |
|-------|---------|
| Retorno | O chunk deve terminar com `return <string>` — o valor retorna ao orquestrador |
| Erros | Envolver SEMPRE em `pcall` chamadas a serviços/CS/managers |
| `load` | ✅ existe |
| `loadstring` | ❌ não existe |
| `CS.System.IO.File.WriteAllText` | ❌ crashea (removido na build AOT) — não é possível escrever arquivos desde Lua |

**Globais úteis:** `DataCenter`, `SFSNetwork`, `MsgDefines`, `ChatInterface`,
`ChatManager2`, `UIManager`, `UIWindowNames`, `EventManager`, `SFSArray`,
`SFSObject`, `MailInternalGroup`, `DetectEventState`, `DetectEventTypeSpecial`,
`NewQueueType`.

---

## 2. Envio de mensagens para o servidor

```lua
local ok, err = pcall(SFSNetwork.SendMessage, MsgDefines.<NOME>, <params...>)
```

- `params` são **posicionais** de acordo com o `OnCreate` de cada classe de mensagem.
- Se a mensagem cria um `SFSArray` internamente, passar **tabela Lua**, nunca
  um `SFSArray` construído à mão.
- Também aceita o **nome cru** da mensagem como string
  (`'hospital.cure'`, `'queue.finish'`) — equivalente à entrada em
  `MsgDefines` quando existe.
- `pcall` retorna `true` se a mensagem saiu — **não** garante que o
  servidor processou (as rejeições são silenciosas). Verifique sempre o
  efeito lendo o manager correspondente.
## 3. Aliança

### 3.1 `AllianceScienceDataManager` — Doação de Tecnologia

**Estado**

| Campo | Significado |
|-------|-------------|
| `useNum` | Doações restantes hoje |
| `maxNum` | Limite diário (=20) |
| `recommendId` | ID da tecnologia marcada ★ por R4/R5 — aponta para `alScienceList[id].star==1` |
| `refreshTimeBlock` | 1080000 ms (~18 min) — intervalo de recarga de cada carregamento |
| `timePoint` | Timestamp do próximo tick de recarga |
| `alScienceList` | `id → {scienceId, curLevel, state, star, currentPro, needPro, resNum, research_consume}`; `state=1` pesquisando, `star=1` recomendada |

IDs: `2xx` = aba Conflito · `1xx`/`3xx` = outras abas.
`2060100` = **Kit de reparação** (Conflito — recomendado dez-2026).

**Ação** ✅ `SFSNetwork.SendMessage(MsgDefines.AlScienceDonate, sci.recommendId)`

**Efeito econômico** — medido ao vivo:

| Ação | `accPoint` (moeda da loja) | `alliancePoint` (pool da aliança) |
|--------|:---:|:---:|
| Doar tecnologia | sem alteração | aumenta (+268k observado) |
| Ajudar aliado | sem alteração | — |
| Abrir presentes | **aumenta** — única fonte conhecida | — |

### 3.2 `AllianceHelpDataManager` — ajudas

**Estado**

| Campo | Significado |
|-------|-------------|
| `otherHelpInfoList` | `uuid → {helpId(GUID str), name, nowCount, maxCount, helpType, stats}` — as que VOCÊ PODE ajudar |
| `myHelpInfoList` | Suas solicitações — NÃO auto-ajudável |
| `helpNum` | Ajudas por dar restantes hoje |
| `todayHelpPoint` | Pontos de ajuda do dia (limite 1000) |

**Ações**

| Mensagem | Estado | Nota |
|---------|--------|------|
| `AllianceRenderHelp` + `helpId` | ✅ | Fluxo real do botão — esvazia `otherHelpInfoList` |
| `getmetatable(m).__index.OnHelpAll(m)` | ✅ | Handler real do botão "ajudar a todos" |
| `AlHelpAll` | ❌ | Auto-ajuda premium — sem efeito sem o cartão mensal |

### 3.3 `AllianceGiftDataManager` — presentes

| Campo | Significado |
|-------|-------------|
| `giftNum` | Presentes pendentes para abrir |
| `giftInfoList`, `curLevel`, `curExp` | Detalhes e progresso |

✅ `AllianceReceiveAllGift` — abre todos (`giftNum → 0`). **Fonte de `accPoint`.**

### 3.4 `AllianceShopDataManager` — moeda da loja

| Campo | Significado |
|-------|-------------|
| `accPoint` | Saldo próprio da moeda da aliança (ex: escudo 8h = 810) |
| `alliancePoint` | Pool de pontos da aliança |
| `allianceBagList` | Itens à venda (`id`, `price`) |

---
## 4. Email V4

⚠️ `MailDataManager.mailList` é **legado** — permanece vazio. Não usar.

O email reside em **grupos** (`_G.MailInternalGroup`):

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

**Estrutura** — `DataCenter.MailFacade._groupManager:GetGroup(gid)` →
`g.mails`/`g.mailDict` (`uid → mail`); `mail.rewardStatus == 0` = pendente.
`g.unreadCount` = não lidos (porta barata antes do scan pesado).

**Claim-all real do botão** ✅ (verificado: 18 grupos, 736 emails, 0 pendentes):

```lua
local rm = DataCenter.MailFacade._rewardManager
local rmt = getmetatable(rm).__index
pcall(rmt.SetAllReward, rm, true)
for gid = 1, 18 do pcall(rmt.ReadAndRewardGroup, rm, gid) end
```

- Lote manual: `MailFacade._commandSender.SendRewardBatch(cs, {uid,...})`
- Atualizar lista: `MailGetMutiV4, 0, 50, '0'`
## 5. Radar

### `RadarCenterDataManager`

**Estado** — `events` (`uuid → event`):

| Campo | Significado |
|-------|-------------|
| `uuid` | int64 exato — passar diretamente, nunca reparsear |
| `eventId`, `pointId`, `relatedUuid` | Identificadores |
| `state` | Ver enum abaixo |
| `startTime`, `endTime` | Janela do evento |
| `rewardList` | Recompensas |
| `completeByHelper` | Completado por aliado |

`_G.DetectEventState`: `0`=em curso · `1`=CONCLUÍDO (recuperável) ·
`2`=RECOMPENSADO · `3`=EXPIRADO · `4`=OCULTO.

**Ações**

| Mensagem | Estado | Nota |
|---------|--------|------|
| `BatchDetectEventRewardReceive` + `{uuid,...}` | ✅ | Tabela Lua de uuids — a mensagem arma o SFSArray |
| `DetectEventRewardReceive` + `uuid` | ✅ | Claim individual |
| `AutoFinishDetectEvent` | ❌ | Sem efeito (cartão mensal) |
| `DetectInfoGetMessage` | ✅ | Recarregar de eventos |
| `detect.event.help.start`/`end` + `uuid` | ✅ | Ajuda aliado (type=19), ambos envios seguidos |

`DetectEventTemplateManager.detectEventTemplateDic[eventId]` → `.type`:
`19`=ajudar aliado · `21`=evento de mundo (marcha) · `22`=NPC (marcha
target=47).

### 5.1 Marchar para evento de radar — `world.march.formation.new` (sniffer)

Cable completo capturado (fluxo radar → evento → "Ir" → "Atacar" →
formação → "Marchar"):

```
world.march.formation.new <formationUuid> <target> <targetUid>
    '<srcPoint>;<dstPoint>' 0 -1 true <formationParam:SFSObject>
    101 -1 false -1 false 0
```

| Arg | Valor | Nota |
|-----|-------|------|
| 1 `formationUuid` | int64 | formação que marcha |
| 2 `target` | `2` recurso / `47` NPC | `47`=ATTACK_NPC_CITY (type=22) |
| 3 `targetUid` | `0` / `e.relatedUuid` | relatedUuid do evento radar |
| 4 `path` | `'342327;318316'` | `world_main_pos`;`evento.pointId` |
| 8 `autoBackHome` | `true` | volta sozinho |
| 9 `formationParam` | `SFSObject` | ver esquema abaixo |
| 10 `targetServer` | `101` | servidor do mundo |

`formationParam` (dataHolder) — construído com `SFSObject.New()`:

```lua
fp:PutSFSArray('formations', <SFSArray de 3 dataHolders>)
fp:PutSFSArray('heroInfos',   <SFSArray da formação que marcha>)
fp:PutLong('uuid',  formationUuid)
fp:PutLong('power', FormationUtil.GetFormationPowerByUuid(uuid))
```

Cada dataHolder de formação (mesmo formato que
`user.save.formation.temp.hero`): `{heroInfos=<SFSArray de
{heroUuid=long,index=int}>, uuid=<long>, power=<long>}` — **heroInfos
são HERÓIS** (`{heroUuid, index}`), não soldados. Os soldados não são
enviados — o servidor já conhece a composição da formação guardada.

Dados: `ArmyFormationDataManager:GetOneArmyInfoByIndex(1..3)` →
`ArmyFormationInfo{uuid,index,heroes={heroUuid=index},soldiers={id=n},
state(0=livre),ownerUid,overlordUuid,maxNum}`. Cidade própria:
`LuaEntry.Player.world_main_pos` (int, e.g. 342327).

Helper carregado: `_G.__march_send(fid, dstPoint, target, targetUid)` —
pendente de verificação sobre um evento 'Luta' real.

---
## 6. Hospital

Formato descoberto pelo **sniffer de `SFSNetwork.SendMessage`** (ver [§11](#11-patrones-y-técnicas)) — ~15 formatos cegos foram ignorados silenciosamente pelo servidor antes de capturar o real.

### 6.1 Estado — `DataCenter.HospitalManager`

| Campo/método | Significado |
|--------------|-------------|
| `IsHaveInjuredSolider()` | Existem feridos no hospital |
| `GetHospitalCount()` / `GetHospitalMaxCount()` | Ocupação / capacidade |
| `allHospital` | `armyId → {dead=esperando cura, heal=en tratamento}` |
| `CheckSendFinish()` | Ciclo de cobrança pendente? |
| `helpNum` | Auxílios pendentes do lote atual |

### 6.2 Fila — `QueueDataManager:GetQueueByType(NewQueueType.Hospital)` (type=3)

| Campo | Significado |
|-------|-------------|
| `uuid` | **O usado pelos mensagens** |
| `funcUuid` | ⚠️ Outro UUID diferente — NÃO usar em mensagens |
| `isHelped` | 0/1 — já foi pedido ajuda da aliança para esta fila |
| `IsEnd()` | Fila terminada, pendente de cobrança |
| `startTime`, `endTime` | Duração (~2h natural para lotes 100/32/42) |
| `state`, `qid`, `type` | Metadados da fila |

### 6.3 Fluxo real (capturado ao clicar em "Curar" na UI)

| # | Mensagem | Params | Efeito |
|---|---------|--------|--------|
| 1 | `hospital.cure` | `{arr={[armyId]=healNum,...}, gold=0}` | Adiciona fila — `arr` é **mapa id→num**, não array de objetos |
| 2 | `al.call.help` | `q.uuid, 1, q.type, q.itemId` | Pedido de ajuda da aliança para a fila |
| 3 | `queue.ccd.m.new` | `{isGold=0, qUUID=q.uuid, itemIDs='200241;6'}` | Acelera fila com itens — ✅ usado pelo bot |
| 4 | `queue.finish` | `{uuid=q.uuid}` | Cobra a fila terminada |

**Melhor caminho para pedir ajuda** (botão "mãos dadas") ✅ —
`AllianceHelpDataManager.SendCallHelp(m, uuid, helpType, itemId)` via
`getmetatable(m).__index`: despacha internamente por `AllianceHelpType`
(`Building=0, Queue=1, FIX_BUILDING=2, None=-1`) — para filas usa
`q.uuid, 1, q.type…` corrigindo o `al.call.help` cru que só colava no hospital.
Iterar `GetAllQueue()` com `state==2` e `isHelped==0` (e `funcUuid ~= 0` — descarta slots vazios).

⚠️ `al.call.help` cru: `PutLong uuid, PutInt type(=1 Queue), PutInt qType,
PutUtfString itemId` — `itemId` é campo DA FILA (`'107107;140;0'` em tropas),
não constante `'1;0'`.

⚠️ **Armadilha principal:** `uuid` ≠ `funcUuid`. Mensagens 2-4 usam `uuid`.
Enviar `funcUuid` falha silenciosamente.

### 6.4 Push de filas — reação por eventos

Os pushes de fila chegam via `SFSNetwork.HandleMessage` →
`MsgDefines.<Nome>.HandleMessage` → método do manager:

| Push | Handler em `QueueDataManager` | Significado |
|------|-------------------------------|-------------|
| `push.queue.update` | `QueueFinishHandle` | A fila **terminou** → pendente de cobrança |
| `push.queue.add` | `UpdateQueueData` | Nova fila criada (aparece com `isHelped=0`) |
| `push.queue.del` | `DeleteQueueByUuid` | Fila eliminada (após cobrar) |
O comando `watch` instala ganchos (`LUA_HOOK_QUEUES`, `_G.__qhook_v1`) que envolvem a `QueueFinishHandle` e a `UpdateQueueData`. Após chamar o original, executa-se `__queue_onchange`: recebe toda a fila com `IsEnd` (`queue.finish`, encoda o lote do hospital e pede ajuda nas filas com `isHelped==0` (`SendCallHelp`). A cadeia completa termina→recebe→cura→pede-ajuda em <1s, sem polling.

⚠️ **Deducação essencial** (`_G.__fin_sent`/`__help_sent` por UUID): a fila segue `IsEnd`/`isHelped==0` até que o server procese — sem deduplicação, cada push reenviaria a mensagem. Caso não coberto pelos ganchos: filas já terminadas **antes do login** chegam via resposta `get.*`, não por push — estas são tratadas pela varredura de reserva (`LUA_WATCH_QUEUES`, a cada 60s).

### 6.5 Comando

```bash
python -u lastz_agent.py heal
```

Lógica (`LUA_HEAL`): recebe a fila se `IsEnd` → constrói `arr` com lotes `{107207=100, 107107=32, 107007=42}` por exército com `heal==0` → envia `hospital.cure` → releitura da fila e envio de `al.call.help`. No `watch`, o ciclo é disparado pelos ganchos de push (§6.4); a varredura de 60s permanece como reserva. Se a fila corre sem `isHelped`, solicita-se mesmo que não haja novo lote.

### 6.6 Speedups da fila — `queue.ccd.m.new` ✅ (sniffer)

A UI envia `{isGold=0, qUUID=<uuid>, itemIDs='<id>;<n>'}` — um par id;n por envio. O bot aplica isso nas curas (`_G.__su_apply`, `LUA_SU_FN`): inventário em `ItemData.ItemInfos` (campo `count`), tempo por item em `ItemTemplateManager:GetItemTemplate(id).para1` (`'5;m'`, `'8;h'`, `'1;d'`) e **categoria em `type2`**.

| type2 | família | denominações |
|-------|---------|----------------|
| 1 | 200200-207 | 1m→5d |
| 3 | 200230-235 | 1m→8h |
| 4 | 200240-246 | 1m→8h — **curas** (verificado ao vivo) |
| 6 | 200220-227 | 1m→5d |
| 7 | 200210-217 | 1m→5d |

⚠️ **O server REJEITA silenciosamente um type2 que não se aplica** à fila (testado: type2=3 sobre fila hospital = envio ok, zero efeito, item intacto). Use apenas o type2 capturado pelo sniffer para cada tipo de fila.

Algoritmo greedy: grandes→pequenos, `floor(rest/sec)`, resto <90s não gasta salvo que o item menor feche a fila.
**Deducação `_G.__su_sent` por `uuid→endTime`** (não apenas por UUID): o server reduz `endTime` após cada item, assim a varredura re-aplica apenas quando o estado avança — marcar `true` bloqueava a fila para sempre após a primeira passada (bug 20-dez: fila com ~2h restantes nunca voltava a acelerar). Marcar **ANTES** do envio evita gasto duplicado enquanto o push chega. Gate: `heal_speedup` em config.json (default true). Verificado: 15 itens consumidos numa passada, `endTime` -44min.

⚠️ **ItemInfos é indexado por slot interno, NÃO por itemId** — `ItemInfos[200240]` devolve nil mesmo que o item exista. Iterar e ler `info.itemId` + `info.count`. Fila: o dicionário real é `QueueDataManager.queueDic` (`queueList` não existe; a varredura usa `GetAllQueue()`).
**Fontes** — `lua_all/slg/HospitalManager.luac`,
`net/HospitalCureMessage.luac` (`OnCreate` itera `param` por `pairs` →
`PutUtfString armyId` + `PutInt healNum` + `gold`/`hospitalType`/`itemIDs`),
`ui_other_5/UIHospitalView.luac` (`DOHospitalCure`, botão Curar),
`ui_other_5/UIHospitalCtrl.luac`.

---

## 7. Chat

### `ChatInterface` / `ChatManager2`

**Ler** ✅ `ChatInterface.getRoomData(rid).msgs` → `seqId`, `senderName`,
`msg`, `serverTime`.

**ID das Salas**

| Sala | Acesso |
|------|--------|
| Aliança | `ChatInterface.getAllianceRoomId()` |
| Oficiais R4/R5 | `ChatManager2.Instance.Room.r4r5RoomId` |
| Outras | `countryRoomId`, `strongKingdomRoomId`, `crossServerRoomId`, `svsRoomId`, `seasonRoomId`, `momentRoomId`, `dragonRoomId` em `ChatManager2.Instance.Room` |

**Enviar** ✅ (verificado — retorna `true`):

```lua
local mgr = ChatInterface.getRoomMgr(rid)
local m = mgr:CreateChatMessage({})
m.msg = 'texto'  m.roomId = rid  m.media = ''
ChatManager2.Instance.Ctrl:OnChatSendMsg(m)
```

⚠️ NO utilizar `EventManager:Broadcast` para o chat — os mensageiros só existem com a UI registada.

---

## 8. Membros e classificações

### `AllianceMemberDataManager`

`allianceMembers` (`uid → member`):

| Campo | Significado |
|-------|-------------|
| `name`, `rank` (1–5) | Identidade |
| `power`, `mainCityLv`, `armyKill` | Métricas |
| `online`, `offLineTime` | Presença |
| `uid`, `curServerId`, `joinTime` | Identificadores |

Outros: `r4orR5List` (count), `alliancePositionDic`.

**Classificações de contribuição** ✅ — `DailyAllianceDonaterRank` /
`WeekAllianceDonaterRank` → aterram em `donaterRankList`.
## 9. Reclamações Diárias

Todos ✅ enviam como `SFSNetwork.SendMessage(MsgDefines.X)` sem parâmetros:

| Mensagem | Reclamação |
|-----------|------------|
| `DailyQuestGetAllReward` | Missões diárias |
| `TaskRewardGetDayAct` | Pontos de atividade |
| `VipGetEveryDayReward` | Presente VIP diário |
| `ReceiveBattlePassAllReward` | Passe de batalha |
| `PveTaskRewardGetAll` | Recompensas PVE |

**Estado relacionado:**

- `VIPManager.vipinfo` → `everyDayReward` (1=disponível), `vipLv`
- `DailyTaskManager` → `dailyQuestTasks`, `DailyQuestGetAllTaskReward`
- `TaskManager` → `GetCanReceivedMainList()`, `GetCanReceivedList` (state=1)
- `BuildManager:UseNewResBatchCollect()` → bool — recolhe bolhas ✅
- `ItemManager`, `ArenaManager`, `HeroBountyDataManager` (`StartHeroBountyTask`), `MonthCardNewManager`

### 9.0 Recompensas de recolhimento — `gather.collect.reward` ✅ (sniffer)

As marchas de recolhimento terminadas acumulam recompensas reclamáveis.
A UI envia `gather.collect.reward <array-lua de uuids>` (um envio com todos os pendentes — capturado com 33 uuids).

Fonte: `CollectRewardDataManager.collectRewardList` (`uuid → obj`).
Reclamação: uuids da lista → envio com o array.

```lua
local gu = {}
for u in pairs(DataCenter.CollectRewardDataManager.collectRewardList or {}) do
  gu[#gu+1] = u
end
if #gu > 0 then
  SFSNetwork.SendMessage('gather.collect.reward', gu)
end
```

O watch cobra a cada 45s (emit `gather`). Também capturado:
`add.like <playerUid> <tipo>` (likes em perfis — não automatizado, sem gate claro de diárias).

### 9.1 Combustível / skills de efeito de herói — `HeroEffectSkillManager` ✅

Capturado com sniffer ao pressionar a bolha sobre o edifício:
`use.hero.effect.skill <effectId> <num>` (ex. `30301 100.0` = combustível).

| Campo de `dataDict[effectId]` | Significado |
|-------------------------------|-------------|
| `heroId`, `skillId` | Herói dono e sua skill |
| `num` | Quantidade reclamável — **num>0 = há claim pendente** |
| `rest` (`GetRestNum`) | Usos que restam |
| `time` | Timestamp do último uso |
| `costNum` | `INT_MAX` sempre (sem custo real) |

```lua
local m = DataCenter.HeroEffectSkillManager
for id, d in pairs(m.dataDict) do
  if m:CanUse(id) and (tonumber(d.num) or 0) > 0 then
    pcall(function() m:Use(id) end)   -- verifica armazém + envia apenas
  end
end
```

⚠️ `num=0` com `CanUse=true` = buff já ativo — `m:Use` envia mas o server ignora (rest não diminui). Filtrar por `num>0` ou o watch spamea envios vazios a cada tick.

### 9.2 Tarefas — botão "Reclamar tudo" ✅ (sniffer)

Pressionar o botão real envia **`DailyQuestGetAllReward`**
(`receive.daily.task.and.stage.reward`) — cobre missões diárias E recompensas de stage num único envio, sem parâmetros. O server responde com `push.task.complete`, `push.achievement.update` e as recompensas.

Gate local (não disparar cegamente):
`DailyTaskManager.dailyQuestTasks` → `state==1` = reclamável,
`0`=em andamento, `2`=cobrado.
⚠️ **Trampa**: `TaskManager.ReceiveOneTask(id)` (via `GetCanReceivedMainList`/`GetCanReceivedList`) **não é reclamado no servidor** — apenas remove o ID da lista do cliente (o envio ocorre via uma referência em cache que não emite). Confirmado: as tarefas "reclamadas" dessa forma permaneciam pendentes no servidor. Use `DailyQuestGetAllReward`.
`TaskRewardGetDayAct` (`task.reward.get.day.act`) = marcos de pontos de atividade — envio separado no mesmo painel.

---

## 10. UIManager

- `UIManager.Instance` (não `GetInstance`). Métodos via `getmetatable(um).__index`: `GetWindow(name)` → win|nil, `DestroyWindow(name)`, `GetWindowConfig`.
- `_G.UIWindowNames` — enum nome→nome.
- Janelas ABRIRAS = dicionário `um.windows` (nome → {Name, PrefabPath, State}). `um.windowsConfig` = registradas na sessão; `otherWindowStack`/`windowStack` = pilhas internas.
- O modal de "o que foi coletado" após claims é **`UICommonRewardPopUp`** (97 refs em lua — muitas vistas o abrem). Outros nomes vistos: `UIPresentGetRewardView`, `UIGiftPackageRewardGet`, `UIRewardBox`, `*RewardGet`, `*ResultPanel`, `*PopUp`, `*Success*`.
- Fechar — GERAL por padrão (as listas fixas não bastam):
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
- ⚠️ **Timing**: o modal é aberto pela RESPOSTA ASSÍNCRONA do servidor ao seu `SendMessage` — um dismiss no mesmo exec que os envios roda ANTES da existência do popup (sempre fechava 0). Fechar como passo separado (~2s depois ou no tick seguinte).
- ⚠️ Hospital/reparo: `UI_SUBuildRepair`, `UIHospitalView`, `UIHospitalMainView` retornam nil em `otherWindows` mesmo com a janela aberta — nome real registrado não identificado. A vista vive em `UIHospitalView` (`DOHospitalCure`) + `UIHospitalCtrl`. Para localizar o objeto janela, enumerar `UIManager.Instance.otherWindows` com o painel aberto.

---
## 11. Padrões e Técnicas

### Acesso a Métodos

```lua
getmetatable(m).__index.NombreMetodo   -- método na classe
m:Metodo()                             -- quando o método está na instância
```

### Regras Gerais

- **int64**: os UUIDs são inteiros exatos do Lua (`math.type=='integer'`) —
  passe-os diretamente, nunca reparse ou formateie.
- Iteração segura: `for k,v in pairs(t or {})`.
- Verificar existência: `local ok,e = pcall(m.Metodo, m, args)` e reportar `e`.
- O retorno de `SendMessage` (seq-id crescente) **não** é confirmação do
  servidor — verifique o efeito lendo o gestor.

### Sniffer de Mensagens (`_G.__sniff_log`)

Quando uma mensagem sai sem erro mas o servidor a ignora, capture o envio
real da UI envolvendo `SendMessage`:

```lua
_G.__sniff_log = {}
_G.__sniff_pat = 'march|formation|detect'   -- padrão para o dump profundo
local orig = SFSNetwork.SendMessage
_G.__sniff_orig = orig
local function deep(x, d)                    -- dump recursivo
  if d<=0 or type(x)~='table' then return tostring(x):sub(1,22) end
  if x.ToLuaTable then                       -- SFSObject/SFSArray → tabela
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
SFSNetwork.SendMessage = function(md, ...)   -- CHAMADA DOT! md = string nome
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

1. Instalar com `exec` (persiste em `_G` mesmo que você desconecte).
2. Execute a ação manualmente na UI.
3. Ler: `exec "return table.concat(_G.__sniff_log,' | ')"` e
   `exec "return _G.__march_dump4"` para o dump profundo.
4. Alterar o filtro profundo em tempo de execução:
   `exec "_G.__sniff_pat='queue|alliance'"` (ou `'.'` para tudo).
**Pitfalls aprendidos (20-dez):**
- `SendMessage` é uma chamada **DOT**: a assinatura é `function(md, ...)` onde `md` é o string nome da mensagem — NÃO `function(self, md, ...)` (self seria o próprio nome e `md` ficaria desalinhado → os checks `md==...` nunca batem).
- `{...}` dentro de `pcall(function() ... end)` é um **erro de compilação** silencioso (`...` não atravessa funções aninhadas) → `load()` falha e o listener não responde. Capture `local a={...}` ANTES do pcall.
- Os `MsgDefines.X` **são strings** (`'world.march.formation.new'`), não objetos — e vários nomes não existem (`MsgDefines.GetDetectInfo`=nil embora o envio `'get.detect.info'` funcione).
- `SFSObject`/`SFSArray` são classes com `.New()`, `PutLong/PutInt/ PutUtfString/PutSFSArray/PutSFSObject`, `AddSFSObject` e `ToLuaTable()` para inspeção (`PutLuaArray` NÃO converte tabelas aninhadas — as descarta; construa manualmente com `New()`+`AddSFSObject`).
- Cada wrapper sobre `SendMessage` captura o anterior como upvalue — `debug.getupvalue(func, n)` permite extrair o `orig` enterrado e reconstruir uma cadeia limpa (um wrapper → orig) sem reiniciar.

Os `print`, por outro lado, só chegam pelo canal dbg enquanto há um agente attachado — por isso o buffer em `_G`. Limpa-se ao reiniciar o jogo. Foi assim que se capturou `hospital.cure` após ~15 formatos falhados.

### Sniffer de entrada (`_G.__sniff_in`)

Simétrico ao anterior mas sobre o **dispatcher de entrada** — captura os nomes das mensagens empurradas pelo server (para descobrir qual push corresponde a um evento):

```lua
_G.__sniff_in = {buf={}, n=0}
local orig = SFSNetwork.HandleMessage
SFSNetwork.HandleMessage = function(...)
  local e = _G.__sniff_in
  e.n = e.n + 1
  e.buf[e.n] = tostring(select(1, ...))   -- arg1 = nome da mensagem
  if e.n > 300 then e.n = 0 end           -- circular
  return orig(...)
end
-- ler: exec "return table.concat(_G.__sniff_in.buf,' ')"
```

Tráfego real observado: `push.al.help.new`, `push.al.help.update.batch`, `push.queue.*`, `push.building.info`, `user.res.syn.new.batch`, `push.item.add`, `push.achievement.update`, `push.all.notice`…

### Hooks em handlers de push (reação por eventos)

Para reagir a um evento do server sem polling: envolva o método do manager que o `*Message.HandleMessage` invoca (nome visível em strings do `.luac` descompilado), chame o original e aja depois:

```lua
local qdt = getmetatable(DataCenter.QueueDataManager).__index
local ofin = qdt.QueueFinishHandle
qdt.QueueFinishHandle = function(self, ...)
  local r = ofin(self, ...)        -- o jogo atualiza seus dados primeiro
  pcall(_G.__queue_onchange)       -- nossa lógica, sempre pcall
  return r
end
```
Regras: (1) o hook reside na tabela da classe → afeta todas as instâncias e **persiste em `_G` entre desanexos** (o jogo limpa ao reiniciar; reinstale com a flag `_G.__hook_vN`); (2) `pcall` sempre — um erro dentro quebraria o handler real do jogo; (3) **deduplicação por uuid** — o estado do gerenciador não reflete o efeito da mensagem enviada até que o servidor responda, então sem deduplicação cada push reenviaria; (4) as respostas `get.*` do login **não** passam por esses handlers — um estado pré-existente precisa de uma varredura de backup.