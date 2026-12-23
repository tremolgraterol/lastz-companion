# Last Z — API Lua interne

Référence de la surface Lua du client pour l'automatisation.
**Tout ce qui est documenté ici a été vérifié dans le jeu réel** — chaque message et
champ provient d'un appel réussi observé ou d'un trafic réel capturé.

> **Convventions d'état :** ✅ vérifié en direct · ⚠️ partiel/piège connu · ❌ ne fonctionne pas

## Contenu

- [1. Transport et sandbox](#1-transport-et-sandbox)
- [2. Envoi de messages au serveur](#2-envoi-de-messages-au-serveur)
- [3. Alliance](#3-alliance)
- [4. Mail V4](#4-mail-v4)
- [5. Radar](#5-radar)
- [6. hôpital](#6-hôpital)
- [7. Chat](#7-chat)
- [8. Membres et rangs](#8-membres-et-rangs)
- [9. Réclamations quotidiennes](#9-reclamations-quotidiennes)
- [10. UIManager](#10-uimanager)
- [11. Schémas et techniques](#11-schémas-et-techniques)

---

## 1. Transport et sandbox

Le code injecté s'exécute comme **chunk Lua 5.3 dans le fil principal**
(UpdateBeat). Règles du sandbox :

| Règle | Détail |
|-------|---------|
| Retour | Le chunk doit se terminer par `return <string>` — la valeur retourne à l'orchestrateur |
| Erreurs | Toujours envelopper dans `pcall` les appels aux services/CS/managers |
| `load` | ✅ existe |
| `loadstring` | ❌ n'existe pas |
| `CS.System.IO.File.WriteAllText` | ❌ plante (stripped en build AOT) — impossible d'écrire des fichiers depuis Lua |

**Globals utiles :** `DataCenter`, `SFSNetwork`, `MsgDefines`, `ChatInterface`,
`ChatManager2`, `UIManager`, `UIWindowNames`, `EventManager`, `SFSArray`,
`SFSObject`, `MailInternalGroup`, `DetectEventState`, `DetectEventTypeSpecial`,
`NewQueueType`.

---

## 2. Envoi de messages au serveur

```lua
local ok, err = pcall(SFSNetwork.SendMessage, MsgDefines.<NOMBRE>, <params...>)
```

- `params` sont **positionnels** selon le `OnCreate` de chaque classe de message.
- Si le message construit un `SFSArray` intérieurement, passer une **table Lua**, jamais
  un `SFSArray` construit manuellement.
- Accepte également le **nom brut** du message sous forme de chaîne
  (`'hospital.cure'`, `'queue.finish'`) — équivalent à l'entrée dans
  `MsgDefines` lorsqu'il existe.
- `pcall` retourne `true` si le message est parti — **pas** garantie que le
  serveur le traite (les rejets sont silencieux). Toujours vérifier l'effet en lisant
  le manager correspondant.
## 3. Alliance

### 3.1 `AllianceScienceDataManager` — donation technologique

**État**

| Champ | Signification |
|-------|----------------|
| `useNum` | Dons restants aujourd'hui |
| `maxNum` | Limite quotidienne (=20) |
| `recommendId` | ID de la technologie marquée ★ par R4/R5 — pointe vers `alScienceList[id].star==1` |
| `refreshTimeBlock` | 1080000 ms (~18 min) — intervalle de recharge pour chaque chargement |
| `timePoint` | Timestamp du prochain tick de recharge |
| `alScienceList` | `id → {scienceId, curLevel, state, star, currentPro, needPro, resNum, research_consume}`; `state=1` en cours de recherche, `star=1` recommandée |

IDs : `2xx` = onglet Combat · `1xx`/`3xx` = autres onglets.
`2060100` = **Kit de réparation** (Combat — recommandé déc-2026).

**Action** ✅ `SFSNetwork.SendMessage(MsgDefines.AlScienceDonate, sci.recommendId)`

**Impact économique** — mesuré en direct :

| Action | `accPoint` (monnaie boutique) | `alliancePoint` (piscine alliance) |
|--------|:---:|:---:|
| Don technologique | sans changement | augmente (+268k observé) |
| Aider un allié | sans changement | — |
| Ouvrir des cadeaux | **augmente** — seule source connue | — |

### 3.2 `AllianceHelpDataManager` — aides

**État**

| Champ | Signification |
|-------|----------------|
| `otherHelpInfoList` | `uuid → {helpId(GUID str), name, nowCount, maxCount, helpType, stats}` — celles que vous POUVEZ aider |
| `myHelpInfoList` | Vos demandes — ne peut pas s'auto-aider soi-même |
| `helpNum` | Aides restantes à donner aujourd'hui |
| `todayHelpPoint` | Points d'aide de la journée (limite 1000) |

**Actions**

| Message | État | Note |
|---------|--------|------|
| `AllianceRenderHelp` + `helpId` | ✅ | Flux réel du bouton — vide `otherHelpInfoList` |
| `getmetatable(m).__index.OnHelpAll(m)` | ✅ | Gestionnaire réel du bouton "aider tous" |
| `AlHelpAll` | ❌ | Auto-help premium — sans effet sans carte mensuelle |

### 3.3 `AllianceGiftDataManager` — cadeaux

| Champ | Signification |
|-------|----------------|
| `giftNum` | Cadeaux en attente d'ouverture |
| `giftInfoList`, `curLevel`, `curExp` | Détails et progression |

✅ `AllianceReceiveAllGift` — ouvre tout (`giftNum → 0`). **Source de `accPoint`.**

### 3.4 `AllianceShopDataManager` — monnaie boutique

| Champ | Signification |
|-------|----------------|
| `accPoint` | Solde personnel de la monnaie alliance (ex. bouclier 8h = 810) |
| `alliancePoint` | Piscine de points d'alliance |
| `allianceBagList` | Objets en vente (`id`, `price`) |

---
## 4. Email V4

⚠️ `MailDataManager.mailList` est **legacy** — elle reste vide. Ne pas utiliser.

L'email vit dans des **groupes** (`_G.MailInternalGroup`) :

| gid | Groupe | gid | Groupe |
|-----|--------|-----|--------|
| 1 | system | 10 | battle |
| 2 | report | 11 | blackKnight |
| 3 | gather | 12 | expedDuel |
| 4 | alliance | 13/14 | trucks |
| 5 | favor | 15 | Activity |
| 6 | scout | 16 | Season |
| 7/8 | resSupport | 17 | Recharge |
| 9 | monsterReward | 18 | DestroyBuild |

**Structure** — `DataCenter.MailFacade._groupManager:GetGroup(gid)` →
`g.mails`/`g.mailDict` (`uid → mail`) ; `mail.rewardStatus == 0` = en attente.
`g.unreadCount` = non lus (passerelle peu coûteuse avant le scan lourd).

**Réclamer tout via le bouton** ✅ (vérifié : 18 groupes, 736 emails, 0 en attente) :

```lua
local rm = DataCenter.MailFacade._rewardManager
local rmt = getmetatable(rm).__index
pcall(rmt.SetAllReward, rm, true)
for gid = 1, 18 do pcall(rmt.ReadAndRewardGroup, rm, gid) end
```

- Batch manuel : `MailFacade._commandSender.SendRewardBatch(cs, {uid,...})`
- Rafraîchir la liste : `MailGetMutiV4, 0, 50, '0'`
## 5. Radar

### `RadarCenterDataManager`

**État** — `events` (`uuid → event`) :

| Champ | Signification |
|-------|----------------|
| `uuid` | int64 exact — passer directement, jamais reparser |
| `eventId`, `pointId`, `relatedUuid` | Identifiants |
| `state` | Voir l'énum ci-dessous |
| `startTime`, `endTime` | Fenêtre de l'événement |
| `rewardList` | Récompenses |
| `completeByHelper` | Terminé par un allié |

`_G.DetectEventState` : `0`=en cours · `1`=FINISHED (récupérable) ·
`2`=REWARDED · `3`=EXPIRED · `4`=HIDDEN.

**Actions**

| Message | État | Note |
|---------|--------|------|
| `BatchDetectEventRewardReceive` + `{uuid,...}` | ✅ | Tableau Lua d'uuids — le message arme le SFSArray |
| `DetectEventRewardReceive` + `uuid` | ✅ | Réclamation individuelle |
| `AutoFinishDetectEvent` | ❌ | Sans effet (carte mensuelle) |
| `DetectInfoGetMessage` | ✅ | Rafraîchissement d'événements |
| `detect.event.help.start`/`end` + `uuid` | ✅ | Aide allié (type=19), les deux envois successifs |

`DetectEventTemplateManager.detectEventTemplateDic[eventId]` → `.type`:
`19`=aide allié · `21`=événement de monde (marche) · `22`=NPC (marche
target=47).

### 5.1 Marche vers un événement radar — `world.march.formation.new` (sniffer)

Wire complet capturé (flux radar → événement → "Aller" → "Attaquer" →
formation → "Marcher") :

```
world.march.formation.new <formationUuid> <target> <targetUid>
    '<srcPoint>;<dstPoint>' 0 -1 true <formationParam:SFSObject>
    101 -1 false -1 false 0
```

| Arg | Valeur | Note |
|-----|--------|------|
| 1 `formationUuid` | int64 | formation qui marche |
| 2 `target` | `2` ressource / `47` NPC | `47`=ATTACK_NPC_CITY (type=22) |
| 3 `targetUid` | `0` / `e.relatedUuid` | relatedUuid de l'événement radar |
| 4 `path` | `'342327;318316'` | `world_main_pos`;`événement.pointId` |
| 8 `autoBackHome` | `true` | revient seule |
| 9 `formationParam` | `SFSObject` | voir schéma ci-dessous |
| 10 `targetServer` | `101` | serveur du monde |

`formationParam` (dataHolder) — construit avec `SFSObject.New()` :

```lua
fp:PutSFSArray('formations', <SFSArray de 3 dataHolders>)
fp:PutSFSArray('heroInfos',   <SFSArray de la formation qui marche>)
fp:PutLong('uuid',  formationUuid)
fp:PutLong('power', FormationUtil.GetFormationPowerByUuid(uuid))
```

Chaque dataHolder de formation (même format que
`user.save.formation.temp.hero`) : `{heroInfos=<SFSArray de
{heroUuid=long,index=int}>, uuid=<long>, power=<long>}` — **heroInfos
sont des HÉROS** (`{heroUuid, index}`), pas des soldats. Les soldats ne
sont pas envoyés — le serveur connaît déjà la composition de la formation
sauvegardée.

Données : `ArmyFormationDataManager:GetOneArmyInfoByIndex(1..3)` →
`ArmyFormationInfo{uuid,index,heroes={heroUuid=index},soldiers={id=n},
state(0=libre),ownerUid,overlordUuid,maxNum}`. Ville propre :
`LuaEntry.Player.world_main_pos` (int, e.g. 342327).

Helper chargé : `_G.__march_send(fid, dstPoint, target, targetUid)` —
en attente de vérification sur un événement 'Combat' réel.
## 6. Hospital

Formato découvert par le **sniffer de `SFSNetwork.SendMessage`** (voir
[§11](#11-patrones-y-técnicas)) — ~15 formats ignorés à l'aveugle ont été silencieusement négligés par le serveur avant la capture du format réel.

### 6.1 État — `DataCenter.HospitalManager`

| Champ/méthode | Signification |
|---------------|---------------|
| `IsHaveInjuredSolider()` | Il y a des blessés dans l'hôpital |
| `GetHospitalCount()` / `GetHospitalMaxCount()` | Occupation / Capacité |
| `allHospital` | `armyId → {dead=en attente de soin, heal=soignement en cours}` |
| `CheckSendFinish()` | Y a-t-il un cycle de paiement en attente ? |
| `helpNum` | Aides en attente pour le lot en cours |

### 6.2 File d'attente — `QueueDataManager:GetQueueByType(NewQueueType.Hospital)` (type=3)

| Champ | Signification |
|-------|---------------|
| `uuid` | **Celui utilisé par les messages** |
| `funcUuid` | ⚠️ Un autre UUID différent — NE PAS utiliser dans les messages |
| `isHelped` | 0/1 — une demande d'aide de l'alliance a déjà été faite pour cette file d'attente |
| `IsEnd()` | File d'attente terminée, en attente de paiement |
| `startTime`, `endTime` | Durée (~2h naturel pour les lots 100/32/42) |
| `state`, `qid`, `type` | Métadonnées de la file d'attente |

### 6.3 Flux réel (capturé au clic sur "Guérir" dans l'interface)

| # | Message | Params | Effet |
|---|---------|--------|-------|
| 1 | `hospital.cure` | `{arr={[armyId]=healNum,...}, gold=0}` | File le lot — `arr` est une **map id→num**, pas un tableau d'objets |
| 2 | `al.call.help` | `q.uuid, 1, q.type, q.itemId` | Demande de l'aide de l'alliance pour la file d'attente |
| 3 | `queue.ccd.m.new` | `{isGold=0, qUUID=q.uuid, itemIDs='200241;6'}` | Accélère la file d'attente avec des objets — ✅ utilisé par le bot |
| 4 | `queue.finish` | `{uuid=q.uuid}` | Paye la file d'attente terminée |

**Meilleur moyen de demander de l'aide** (bouton "poignées jointes") ✅ —
`AllianceHelpDataManager.SendCallHelp(m, uuid, helpType, itemId)` via
`getmetatable(m).__index` : dépaie intérimairement selon `AllianceHelpType`
(`Building=0, Queue=1, FIX_BUILDING=2, None=-1`) — pour les files d'attente, utilise
`q.uuid, 1, q.type… ` en corrigeant le brut `al.call.help` qui ne collait que dans l'hôpital. Parcourir `GetAllQueue()` avec `state==2` et `isHelped==0`
(et `funcUuid ~= 0` — élimine les slots vides).

⚠️ `al.call.help` brut : `PutLong uuid, PutInt type(=1 Queue), PutInt qType,
PutUtfString itemId` — `itemId` est un champ DE LA FILE D'ATTENTE (`'107107;140;0'` pour les troupes), pas une constante `'1;0'`.

⚠️ **Piège principal :** `uuid` ≠ `funcUuid`. Les messages 2-4 utilisent `uuid`.
Envoyer `funcUuid` échoue silencieusement.

### 6.4 Push de files d'attente — réactions aux événements

Les pushes de files d'attente arrivent via `SFSNetwork.HandleMessage` →
`MsgDefines.<Nom>.HandleMessage` → méthode du manager :

| Push | Handler dans `QueueDataManager` | Signification |
|------|---------------------------------|---------------|
| `push.queue.update` | `QueueFinishHandle` | La file d'attente **a fini** → en attente de paiement |
| `push.queue.add` | `UpdateQueueData` | Nouvelle file d'attente créée (apparaît avec `isHelped=0`) |
| `push.queue.del` | `DeleteQueueByUuid` | File d'attente supprimée (après paiement) |
Le `watch` installe des hooks (`LUA_HOOK_QUEUES`, `_G.__qhook_v1`) qui enveloppent `QueueFinishHandle` et `UpdateQueueData` — après avoir appelé l'original, ils exécutent `__queue_onchange` : ils récupèrent toute file d'attente avec `IsEnd` (`queue.finish`), placent le lot d'hôpital et demandent de l'aide dans les files d'attente où `isHelped==0` (`SendCallHelp`). La chaîne complète (terminer → récupérer → soigner → demander de l'aide) se termine en <1s, sans polling.

⚠️ **Déduplication impérative** (`_G.__fin_sent`/`__help_sent` par uuid) : la file suit `IsEnd`/`isHelped==0` tant que le serveur ne l'a pas traitée — sans déduplication, chaque push réenverrait le message. Cas non couvert par les hooks : les files d'attente déjà terminées **avant la connexion** arrivent via la réponse `get.*`, et non par push — elles sont couvertes par le balayage de sauvegarde (`LUA_WATCH_QUEUES`, toutes les 60s).

### 6.5 Commande

```bash
python -u lastz_agent.py heal
```

Logique (`LUA_HEAL`) : récupérer la file si `IsEnd` → construire `arr` avec des lots `{107207=100, 107107=32, 107007=42}` par armée avec `heal==0` → envoyer `hospital.cure` → relire la file et envoyer `al.call.help`. Dans le `watch`, le cycle est déclenché par les hooks de push (§6.4) ; le balayage de 60s reste un filet de sécurité. Si la file tourne sans `isHelped`, on la demande même s'il n'y a pas de nouveau lot.

### 6.6 Speedups de file — `queue.ccd.m.new` ✅ (sniffer)

L'interface utilisateur envoie `{isGold=0, qUUID=<uuid>, itemIDs='<id>;<n>'}` — une paire id;n par envoi. Le bot l'applique dans les soins (`_G.__su_apply`, `LUA_SU_FN`) :
- inventaire dans `ItemData.ItemInfos` (champ `count`)
- temps par article dans `ItemTemplateManager:GetItemTemplate(id).para1` (`'5;m'`, `'8;h'`, `'1;d'`)
- et **catégorie dans `type2`**.

| type2 | famille | dénominations |
|-------|---------|----------------|
| 1 | 200200-207 | 1m→5d |
| 3 | 200230-235 | 1m→8h |
| 4 | 200240-246 | 1m→8h — **soins** (vérifié en direct) |
| 6 | 200220-227 | 1m→5d |
| 7 | 200210-217 | 1m→5d |

⚠️ **Le serveur REJETTE silencieusement un type2 qui ne s'applique pas** à la file (testé : type2=3 sur une file d'hôpital = envoi ok, zéro effet, article intact). Utiliser uniquement le type2 capturé par le sniffer pour chaque type de file.

Algorithme glouton : grands→petits, `floor(rest/sec)`, le reste <90s ne coûte rien sauf si l'article le plus petit ferme la file.
**Déduplication `_G.__su_sent` par `uuid→endTime`** (pas par uuid seul) : le serveur réduit `endTime` après chaque article, de sorte que le balayage réapplique uniquement lorsque l'état avance — marquer `true` bloquerait la file pour toujours après le premier passage (bug 20-déc : une file avec ~2h restantes ne reprenait jamais d'accélération). Marquer **AVANT** l'envoi évite la double-dépense tant que le push arrive. Porte : `heal_speedup` dans config.json (valeur par défaut true). Vérifié : 15 articles consommés en un seul passage, `endTime` -44min.

⚠️ **ItemInfos est indexé par l'emplacement interne, PAS par itemId** — `ItemInfos[200240]` renvoie nil même si l'article existe. Il faut itérer et lire `info.itemId` + `info.count`. Files : le dictionnaire réel est `QueueDataManager.queueDic` (`queueList` n'existe pas ; le balayage utilise `GetAllQueue()`).
**Sources** — `lua_all/slg/HospitalManager.luac`,
`net/HospitalCureMessage.luac` (`OnCreate` itère `param` par `pairs` →
`PutUtfString armyId` + `PutInt healNum` + `gold`/`hospitalType`/`itemIDs`),
`ui_other_5/UIHospitalView.luac` (`DOHospitalCure`, bouton Guérir),
`ui_other_5/UIHospitalCtrl.luac`.

---

## 7. Chat

### `ChatInterface` / `ChatManager2`

**Lire** ✅ `ChatInterface.getRoomData(rid).msgs` → `seqId`, `senderName`,
`msg`, `serverTime`.

**Identifiants de salle**

| Salle | Accès |
|-------|-------|
| Alliance | `ChatInterface.getAllianceRoomId()` |
| Officiers R4/R5 | `ChatManager2.Instance.Room.r4r5RoomId` |
| Autres | `countryRoomId`, `strongKingdomRoomId`, `crossServerRoomId`, `svsRoomId`, `seasonRoomId`, `momentRoomId`, `dragonRoomId` dans `ChatManager2.Instance.Room` |

**Envoyer** ✅ (vérifié — retourne `true`) :

```lua
local mgr = ChatInterface.getRoomMgr(rid)
local m = mgr:CreateChatMessage({})
m.msg = 'texte'  m.roomId = rid  m.media = ''
ChatManager2.Instance.Ctrl:OnChatSendMsg(m)
```

⚠️ N'utilisez **PAS** `EventManager:Broadcast` pour le chat — les messagers n'existent qu'avec l'interface utilisateur enregistrée.

---

## 8. Membres et classements

### `AllianceMemberDataManager`

`allianceMembers` (`uid → membre`) :

| Champ | Signification |
|-------|---------------|
| `name`, `rank` (1–5) | Identité |
| `power`, `mainCityLv`, `armyKill` | Métriques |
| `online`, `offLineTime` | Présence |
| `uid`, `curServerId`, `joinTime` | Identifiants |

Autres : `r4orR5List` (count), `alliancePositionDic`.

**Classements de contribution** ✅ — `DailyAllianceDonaterRank` /
`WeekAllianceDonaterRank` → aboutissent dans `donaterRankList`.
## 9. Reclamations quotidiennes

Tous ✅ envoient via `SFSNetwork.SendMessage(MsgDefines.X)` sans paramètres :

| Message | Réclamation |
|---------|-------------|
| `DailyQuestGetAllReward` | Quêtes quotidiennes |
| `TaskRewardGetDayAct` | Points d'activité |
| `VipGetEveryDayReward` | Cadeau VIP quotidien |
| `ReceiveBattlePassAllReward` | Passe de combat |
| `PveTaskRewardGetAll` | Récompenses PVE |

**État lié :**

- `VIPManager.vipinfo` → `everyDayReward` (1=disponible), `vipLv`
- `DailyTaskManager` → `dailyQuestTasks`, `DailyQuestGetAllTaskReward`
- `TaskManager` → `GetCanReceivedMainList()`, `GetCanReceivedList` (state=1)
- `BuildManager:UseNewResBatchCollect()` → bool — récolte les bulles ✅
- `ItemManager`, `ArenaManager`, `HeroBountyDataManager` (`StartHeroBountyTask`), `MonthCardNewManager`

### 9.0 Récompenses de collecte — `gather.collect.reward` ✅ (sniffer)

Les marches de collecte terminées accumulent des récompenses réclamables.
L'interface utilisateur envoie `gather.collect.reward <tableau-lua de uuids>` (un envoi avec
tous les pendings — capturé avec 33 uuids).

Source : `CollectRewardDataManager.collectRewardList` (`uuid → obj`).
Réclamation : uuids de la liste → envoi avec le tableau.

```lua
local gu = {}
for u in pairs(DataCenter.CollectRewardDataManager.collectRewardList or {}) do
  gu[#gu+1] = u
end
if #gu > 0 then
  SFSNetwork.SendMessage('gather.collect.reward', gu)
end
```

Le watch encaisse toutes les 45s (émet `gather`). Capturé également :
`add.like <playerUid> <type>` (likes sur les profils — non automatisé,
sans gate clair de quotidiens).

### 9.1 Carburant / compétences d'effet héroïque — `HeroEffectSkillManager` ✅

Capturé avec sniffer en cliquant sur la bulle au-dessus du bâtiment :
`use.hero.effect.skill <effectId> <num>` (p. ex. `30301 100.0` = carburant).

| Champ de `dataDict[effectId]` | Signification |
|------------------------------|---------------|
| `heroId`, `skillId` | Héros propriétaire et sa compétence |
| `num` | Quantité réclamable — **num>0 = il y a une réclamation en attente** |
| `rest` (`GetRestNum`) | Utilisations restantes |
| `time` | Timestamp de la dernière utilisation |
| `costNum` | `INT_MAX` toujours (pas de coût réel) |

```lua
local m = DataCenter.HeroEffectSkillManager
for id, d in pairs(m.dataDict) do
  if m:CanUse(id) and (tonumber(d.num) or 0) > 0 then
    pcall(function() m:Use(id) end)   -- vérifie l'entrepôt + envoie uniquement
  end
end
```

⚠️ `num=0` avec `CanUse=true` = buff déjà actif — `m:Use` envoie mais le
serveur l'ignore (`rest` ne baisse pas). Filtrer par `num>0` sinon le watch spame
des envois vides à chaque tick.

### 9.2 Tâches — bouton "Réclamer tout" ✅ (sniffer)

Appuyer sur le bouton réel envoie **`DailyQuestGetAllReward`**
(`receive.daily.task.and.stage.reward`) — couvre les quêtes quotidiennes ET
les récompenses de stage dans un seul envoi, sans paramètres. Le serveur répond
avec `push.task.complete`, `push.achievement.update` et les récompenses.

Gate local (ne pas déclencher aveuglément) :
`DailyTaskManager.dailyQuestTasks` → `state==1` = réclamable,
`0`=en cours, `2`=encaissé.
⚠️ **Piège** : `TaskManager.ReceiveOneTask(id)` (via
`GetCanReceivedMainList`/`GetCanReceivedList`) **NE réclame PAS côté serveur** — il ne fait que récupérer l'id depuis la liste cliente (l'envoi utilise une référence mis en cache qui n'émet pas). Confirmé : les tâches "réclamées" ainsi restaient toujours en attente côté serveur. Utiliser `DailyQuestGetAllReward`.
`TaskRewardGetDayAct` (`task.reward.get.day.act`) = repères de points d'activité — envoi séparé dans le même panneau.

---

## 10. UIManager

- `UIManager.Instance` (PAS `GetInstance`). Méthodes via
  `getmetatable(um).__index` : `GetWindow(name)` → win|nil,
  `DestroyWindow(name)`, `GetWindowConfig`.
- `_G.UIWindowNames` — énumération nom→nom.
- Fenêtres OUVERTES = dictionnaire `um.windows` (nom → {Name, PrefabPath,
  State}). `um.windowsConfig` = enregistrées dans la session ;
  `otherWindowStack`/`windowStack` = tas internes.
- La fenêtre modale des "récompenses récupérées" après les réclamations est **`UICommonRewardPopUp`**
  (97 refs dans Lua — de nombreuses vues l'ouvrent). Autres noms observés :
  `UIPresentGetRewardView`, `UIGiftPackageRewardGet`, `UIRewardBox`,
  `*RewardGet`, `*ResultPanel`, `*PopUp`, `*Success*`.
- Fermeture — GÉNÉRIQUE par le motif (les listes fixes sont insuffisantes) :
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
- ⚠️ **Timing** : la fenêtre modale est ouverte par la RÉPONSE ASYNCHRONE du serveur à votre
  `SendMessage` — un dismiss dans le même exec que les envois se produit AVANT
  que le popup n'existe (fermait toujours 0). Le fermer comme étape distincte
  (~2s plus tard ou dans le tick suivant).
- ⚠️ Hôpital/réparation : `UI_SUBuildRepair`, `UIHospitalView`,
  `UIHospitalMainView` retournent nil dans `otherWindows` même avec la
  fenêtre ouverte — le nom enregistré réel n'est pas identifié. La vue vit
  dans `UIHospitalView` (`DOHospitalCure`) + `UIHospitalCtrl`. Pour localiser
  l'objet fenêtre, énumérer `UIManager.Instance.otherWindows` avec le panneau ouvert.

---
## 11. Patterns et techniques

### Accès aux méthodes

```lua
getmetatable(m).__index.NombreMetodo   -- méthode de la classe
m:Metodo()                             -- lorsque la méthode est dans l'instance
```

### Règles générales

- **int64** : les UUID sont des entiers Lua exacts (`math.type=='integer`) — passez-les tels quels, ne jamais les répéter ni les formater.
- Itération sûre : `for k,v in pairs(t or {})`.
- Vérifier l'existence : `local ok,e = pcall(m.Metodo, m, args)` et signaler `e`.
- Le retour de `SendMessage` (seq-id croissant) **ne constitue pas** une confirmation du serveur — vérifiez l'effet en lisant le manager.

### Sniffeur de messages (`_G.__sniff_log`)

Lorsqu'un message sort sans erreur mais que le serveur l'ignore, capturer l'envoi **réel** de l'UI en enveloppant `SendMessage` :

```lua
_G.__sniff_log = {}
_G.__sniff_pat = 'march|formation|detect'   -- motif du dump profond
local orig = SFSNetwork.SendMessage
_G.__sniff_orig = orig
local function deep(x, d)                    -- dump récursif
  if d<=0 or type(x)~='table' then return tostring(x):sub(1,22) end
  if x.ToLuaTable then                       -- SFSObject/SFSArray → tableau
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
SFSNetwork.SendMessage = function(md, ...)   -- ¡DOT call! md = string nom
  local a = {...}
  pcall(function()
    local line = '1:'..tostring(md)
    for i,v in ipairs(a) do
      line = line..' '..(i+1)..':'..tostring(v):sub(1,160)
    end
    local L = _G.__sniff_log
    L[#L+1] = line
    if #L > 60 then table.remove(L,1) end
    if tostring(md):match(_G.__sniff_pat or '') then   -- dump profond
      local out = tostring(md)..' |'
      for i,v in ipairs(a) do out = out..i..':{'..deep(v,8)..'} ' end
      _G.__march_dump4 = (_G.__march_dump4 or '')..'\n'..out
    end
  end)
  return orig(md, ...)
end
```

1. Installer avec `exec` (persiste dans `_G` même si vous vous déconnectez).
2. Effectuer l'action manuellement dans l'UI.
3. Lire : `exec "return table.concat(_G.__sniff_log,' | ')"` et
   `exec "return _G.__march_dump4"` pour le dump profond.
4. Modifier le filtre profond à chaud :
   `exec "_G.__sniff_pat='queue|alliance'"` (ou `'.'` pour tout).
**Pitfalls appris (20-décembre) :**
- `SendMessage` est un appel **DOT-call** : la signature est `function(md, ...)` où `md` est le nom string du message — PAS `function(self, md, ...)` (`self` serait le propre nom et `md` se déalignerait → les vérifications `md==...` ne correspondent jamais).
- `{...}` à l'intérieur de `pcall(function() ... end)` est une **erreur de compilation** silencieuse (`...` ne traverse pas les fonctions imbriquées) → `load()` échoue et le listener ne répond pas. Capturer `local a={...}` AVANT le pcall.
- Les `MsgDefines.X` **sont des strings** (`'world.march.formation.new'`), pas des objets — et plusieurs noms n'existent pas (`MsgDefines.GetDetectInfo`=nil bien que l'envoi `'get.detect.info'` fonctionne).
- `SFSObject`/`SFSArray` sont des classes avec `.New()`, `PutLong/PutInt/PutUtfString/PutSFSArray/PutSFSObject`, `AddSFSObject` et `ToLuaTable()` pour l'inspection (`PutLuaArray` NE convertit pas les tableaux imbriqués — il les jette ; construire à la main avec `New()`+`AddSFSObject`).
- Chaque wrapper sur `SendMessage` capture le précédent comme upvalue — `debug.getupvalue(func, n)` permet d'extraire l'`orig` enterré et de reconstruire une chaîne propre (un wrapper → orig) sans réinitialiser.

Les `print` en revanche n'arrivent que par le canal dbg tant qu'un agent est attaché — c'est pour cela que le buffer dans `_G` s'accumule. Il se nettoie au redémarrage du jeu. Ainsi, on a capturé `hospital.cure` après ~15 formats échoués.

### Sniffer d'entrée (`_G.__sniff_in`)

Symétrique à l'autre mais sur le **dispatcher d'entrée** — capture les noms de messages que le serveur pousse (pour découvrir quel push correspond à un événement) :

```lua
_G.__sniff_in = {buf={}, n=0}
local orig = SFSNetwork.HandleMessage
SFSNetwork.HandleMessage = function(...)
  local e = _G.__sniff_in
  e.n = e.n + 1
  e.buf[e.n] = tostring(select(1, ...))   -- arg1 = nom du message
  if e.n > 300 then e.n = 0 end           -- circulaire
  return orig(...)
end
-- lire : exec "return table.concat(_G.__sniff_in.buf,' ')"
```

Trafic réel observé : `push.al.help.new`, `push.al.help.update.batch`, `push.queue.*`, `push.building.info`, `user.res.syn.new.batch`, `push.item.add`, `push.achievement.update`, `push.all.notice`…

### Hooks dans les handlers de push (réaction par événements)

Pour réagir à un événement du serveur sans polling : envelopper la méthode du manager que le `*Message.HandleMessage` invoque (nom visible en strings dans le `.luac` décompilé), appeler l'original et agir ensuite :

```lua
local qdt = getmetatable(DataCenter.QueueDataManager).__index
local ofin = qdt.QueueFinishHandle
qdt.QueueFinishHandle = function(self, ...)
  local r = ofin(self, ...)        -- le jeu met à jour ses données d'abord
  pcall(_G.__queue_onchange)       -- notre logique, toujours en pcall
  return r
end
```
Règles : (1) le hook réside dans la table de classe → il affecte toutes les instances et **persiste dans `_G` entre detaches** (le jeu nettoie au redémarrage ; réinstaller avec le drapeau `_G.__hook_vN`) ; (2) `pcall` toujours — une erreur à l'intérieur briserait le gestionnaire réel du jeu ; (3) **déduplication par uuid** — l'état du manager ne reflète pas l'effet du message envoyé tant que le serveur n'a pas répondu, donc sans dédup, chaque push réenvoyerait ; (4) les réponses `get.*` du login **n'**passent PAS par ces gestionnaires — un état préexistant nécessite une balayage de sauvegarde.