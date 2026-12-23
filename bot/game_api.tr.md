# Last Z — İç Lua API

Müşteri tarafı Lua yüzeyi referansı otomasyon için.
**Burada dokümantasyona alınan her şey gerçek oyunda doğrulanmıştır** — her mesaj ve alan, gözlemlenmiş başarılı bir çağrıdan veya yakalanan gerçek trafiğin bir parçasıdır.

> **Durum konvansiyonları:** ✅ canlıda doğrulandı · ⚠️ kısmi/bilinmiş tuzaak · ❌ çalışmıyor

## İçindekiler

- [1. Taşıma ve sandbox](#1-taşıma-ve-sandbox)
- [2. Sunucuya mesaj gönderme](#2-sunucuya-mesaj-gönderme)
- [3. İttifak](#3-ittifak)
- [4. Posta V4](#4-posta-v4)
- [5. Radar](#5-radar)
- [6. Hastane](#6-hastane)
- [7. Sohbet](#7-sohbet)
- [8. Üyeler ve sıralamalar](#8-üyeler-ve-sıralamalar)
- [9. Günlük tescil alanları](#9-günlük-tescil-alanları)
- [10. UIManager](#10-uimanager)
- [11. Desenler ve teknikler](#11-desenler-ve-teknikler)

---

## 1. Taşıma ve sandbox

Enjekte edilen kod **ana iş parçacığında çalışan Lua 5.3 parçacığı** olarak çalışır (UpdateBeat). Sandbox kuralları:

| Kural | Detay |
|-------|---------|
| Dönüş | Parçacık `return <string>` ile bitmelidir — değer orkestratöre döner |
| Hatalar | Hizmet/CS/yöneticilere yönelik çağrıları HER ZAMAN `pcall` içinde sarın |
| `load` | ✅ var |
| `loadstring` | ❌ yok |
| `CS.System.IO.File.WriteAllText` | ❌ çöker (AOT derlemesinde stripping yapılmıştır) — Lua'dan dosya yazılamaz |

**Yararlı küreseller:** `DataCenter`, `SFSNetwork`, `MsgDefines`, `ChatInterface`, `ChatManager2`, `UIManager`, `UIWindowNames`, `EventManager`, `SFSArray`, `SFSObject`, `MailInternalGroup`, `DetectEventState`, `DetectEventTypeSpecial`, `NewQueueType`.

---

## 2. Sunucuya mesaj gönderme

```lua
local ok, err = pcall(SFSNetwork.SendMessage, MsgDefines.<NOMBRE>, <params...>)
```

- `params` her mesaj sınıfının `OnCreate`'ına göre **konumsal**dır.
- Mesaj içeride bir `SFSArray` oluşturuyorsa, elle inşa edilmiş bir `SFSArray` yerine **Lua tablosu** geçirin.
- Ayrıca `MsgDefines` girişi mevcut olduğunda **'hospital.cure'**, `'queue.finish'` gibi mesajın **çıplak adını** string olarak da kabul eder.
- `pcall`, mesajın gitmesi durumunda `true` döner — ancak sunucunun işlenmesini garanti etmez (reddetmeler sessizdir). Etkiyi doğrulamak için her zaman ilgili yöneticiyi okuyun.
## 3. İttifak

### 3.1 `AllianceScienceDataManager` — Teknoloji Bağışı

**Durum**

| Alan | Anlam |
|-------|-------------|
| `useNum` | Bugünkü kalan bağışlar |
| `maxNum` | Günlük limit (=20) |
| `recommendId` | R4/R5 tarafından ★ işareti konulan teknolojinin ID'si — `alScienceList[id].star==1`'e işaret eder |
| `refreshTimeBlock` | 1080000 ms (~18 dk) — her yükleme için yenileme aralığı |
| `timePoint` | Sonraki yenileme tik'inin zaman damgası |
| `alScienceList` | `id → {scienceId, curLevel, state, star, currentPro, needPro, resNum, research_consume}`; `state=1` araştırılıyor, `star=1` önerilen |

ID'ler: `2xx` = Dövüş tablosu · `1xx`/`3xx` = Diğer tablolar.
`2060100` = **Onarım Seti** (Dövüş — Aralık 2026 önerilen).

**Eylem** ✅ `SFSNetwork.SendMessage(MsgDefines.AlScienceDonate, sci.recommendId)`

**Ekonomik Etki** — canlı olarak ölçüldü:

| Eylem | `accPoint` (dükkan parası) | `alliancePoint` (ittifak havuzu) |
|--------|:---:|:---:|
| Teknoloji bağışlamak | değişiklik yok | artar (+268k gözlemlendi) |
| Dost yardım etmek | değişiklik yok | — |
| Hediyeleri açmak | **artar** — tek bilinen kaynak | — |

### 3.2 `AllianceHelpDataManager` — yardımlar

**Durum**

| Alan | Anlam |
|-------|-------------|
| `otherHelpInfoList` | `uuid → {helpId(GUID str), name, nowCount, maxCount, helpType, stats}` — YARARLANABİLECEĞİNİZ yardımlar |
| `myHelpInfoList` | Tesisatınızın talepleri — KENDİNE yardım edilemez |
| `helpNum` | Bugünkü kalan yardım etmesi gerekenler |
| `todayHelpPoint` | Günlük yardım puanı (limit 1000) |

**Eylemler**

| Mesaj | Durum | Not |
|---------|--------|------|
| `AllianceRenderHelp` + `helpId` | ✅ | Butonun gerçek akışı — `otherHelpInfoList`'i boşaltır |
| `getmetatable(m).__index.OnHelpAll(m)` | ✅ | "Tümüne Yardım Et" butonunun gerçek işleyicisi |
| `AlHelpAll` | ❌ | Otomatik yardım premium — aylık kart olmadan etki yok |

### 3.3 `AllianceGiftDataManager` — hediyeler

| Alan | Anlam |
|-------|-------------|
| `giftNum` | Açılacak bekleyen hediyeler |
| `giftInfoList`, `curLevel`, `curExp` | Detay ve ilerleme |

✅ `AllianceReceiveAllGift` — tümünü açar (`giftNum → 0`). **`accPoint` kaynağıdır.**

### 3.4 `AllianceShopDataManager` — dükkan parası

| Alan | Anlam |
|-------|-------------|
| `accPoint` | İttifak parasının kendi bakiyesi (örn. 8s saatlik kalkan = 810) |
| `alliancePoint` | İttifak puan havuzu |
| `allianceBagList` | Satışta olan öğeler (`id`, `price`) |

---
## 4. Mail V4

⚠️ `MailDataManager.mailList` **legacy** durumundadır — boştur. Kullanılmayın.

Mail artık **gruplar** (`_G.MailInternalGroup`) içinde yaşamaktadır:

| gid | Grup | gid | Grup |
|-----|-------|-----|-------|
| 1 | system | 10 | battle |
| 2 | report | 11 | blackKnight |
| 3 | gather | 12 | expedDuel |
| 4 | alliance | 13/14 | trucks |
| 5 | favor | 15 | Activity |
| 6 | scout | 16 | Season |
| 7/8 | resSupport | 17 | Recharge |
| 9 | monsterReward | 18 | DestroyBuild |

**Yapı** — `DataCenter.MailFacade._groupManager:GetGroup(gid)` →
`g.mails`/`g.mailDict` (`uid → mail`); `mail.rewardStatus == 0` = bekleyen.
`g.unreadCount` = okunmamış (ağır taramadan önce hızlı filtre).

**Butonla tümünü al** ✅ (doğrulandı: 18 grup, 736 mail, 0 bekleyen):

```lua
local rm = DataCenter.MailFacade._rewardManager
local rmt = getmetatable(rm).__index
pcall(rmt.SetAllReward, rm, true)
for gid = 1, 18 do pcall(rmt.ReadAndRewardGroup, rm, gid) end
```

- Manuel toplu: `MailFacade._commandSender.SendRewardBatch(cs, {uid,...})`
- Listeyi yenileme: `MailGetMutiV4, 0, 50, '0'`
## 5. Radar

### `RadarCenterDataManager`

**Durum** — `events` (`uuid → event`):

| Alan | Anlamı |
|-------|-------------|
| `uuid` | tam int64 — doğrudan aktarın, asla yeniden işleme yapmayın |
| `eventId`, `pointId`, `relatedUuid` | Kimlikler |
| `state` | Aşağıdaki sayısal değerlere bakın |
| `startTime`, `endTime` | Olay penceresi |
| `rewardList` | Ödüller |
| `completeByHelper` | Müttefik tarafından tamamlandı |

`_G.DetectEventState`: `0`=devam ediyor · `1`=FINISHED (iade edilebilir) · `2`=ÖDÜLLENDİRİLDİ · `3`=SÜRESİ DOLDU · `4`=GİZLİ.

**Hareketler**

| Mesaj | Durum | Not |
|---------|--------|------|
| `BatchDetectEventRewardReceive` + `{uuid,...}` | ✅ | uuid'lerin Lua tablosu — mesaj SFSArray'yı oluşturur |
| `DetectEventRewardReceive` + `uuid` | ✅ | Bireysel iade |
| `AutoFinishDetectEvent` | ❌ | Etkisi yoktur (aylık kart) |
| `DetectInfoGetMessage` | ✅ | Olaylar yenilenir |
| `detect.event.help.start`/`end` + `uuid` | ✅ | Müttefike yardım (type=19), her iki gönderim de ardışık olarak yapılır |

`DetectEventTemplateManager.detectEventTemplateDic[eventId]` → `.type`:
`19`=müttefik yardımı · `21`=dünya olayı (hareket) · `22`=NPC (hareket target=47).

### 5.1 Radar olayına yürüme — `world.march.formation.new` (sniffer)

Tam yakalanan hattan (radar akışı → olay → "Git" → "Saldıra" → formasyon → "Yürü"):

```
world.march.formation.new <formationUuid> <target> <targetUid>
    '<srcPoint>;<dstPoint>' 0 -1 true <formationParam:SFSObject>
    101 -1 false -1 false 0
```

| Arg | Değer | Not |
|-----|-------|------|
| 1 `formationUuid` | int64 | yürüyen formasyon |
| 2 `target` | `2` kaynak / `47` NPC | `47`=ATTACK_NPC_CITY (type=22) |
| 3 `targetUid` | `0` / `e.relatedUuid` | radar olayının relatedUuid'si |
| 4 `path` | `'342327;318316'` | `world_main_pos`; `olay.pointId` |
| 8 `autoBackHome` | `true` | kendiliğinden döner |
| 9 `formationParam` | `SFSObject` | aşağıdaki şemaya bakın |
| 10 `targetServer` | `101` | dünya sunucusu |

`formationParam` (dataHolder) — `SFSObject.New()` ile oluşturulur:

```lua
fp:PutSFSArray('formations', <3 dataHolder'dan oluşan SFSArray>)
fp:PutSFSArray('heroInfos',   <yürüyen formasyonun SFSArray'i>)
fp:PutLong('uuid',  formationUuid)
fp:PutLong('power', FormationUtil.GetFormationPowerByUuid(uuid))
```

Her bir formasyon dataHolder'ı (`user.save.formation.temp.hero` ile aynı formatta): `{heroInfos=<{heroUuid=long,index=int} içeren SFSArray>, uuid=<long>, power=<long>}` — **heroInfos BÜYÜK HARFLERLE İŞLENEN KAHRAMANLARDIR** (`{heroUuid, index}`), askerler değil. Askerler gönderilmez — sunucu zaten saklanmış formasyonun bileşimini bilir.

Veriler: `ArmyFormationDataManager:GetOneArmyInfoByIndex(1..3)` → `ArmyFormationInfo{uuid,index,heroes={heroUuid=index},soldiers={id=n}, state(0=serbest),ownerUid,overlordUuid,maxNum}`. Kendi şehir: `LuaEntry.Player.world_main_pos` (int, örn. 342327).

Yüklenen Yardımcı: `_G.__march_send(fid, dstPoint, target, targetUid)` — gerçek bir 'Savaş' olayı üzerine bekleyen doğrulama işlemi.
## 6. Hastane

`SFSNetwork.SendMessage` **sniffer**'i tarafından keşfedilen format (bkz. [§11](#11-patrones-y-técnicas)) — Gerçek format yakalanmadan önce sunucu tarafından sessizce ~15 farklı format görmezden gelindi.

### 6.1 Durum — `DataCenter.HospitalManager`

| Alan/İşlev | Anlamı |
|------------|---------|
| `IsHaveInjuredSolider()` | Hastanede yaralılar var mı? |
| `GetHospitalCount()` / `GetHospitalMaxCount()` | İşgüç / Kapasite |
| `allHospital` | `armyId → {dead=tedavi bekliyor, heal=tedavide}` |
| `CheckSendFinish()` | Ödeme döngüsü bekliyor mu? |
| `helpNum` | Ongoing lot için bekleyen yardımlar |

### 6.2 Kuyruk — `QueueDataManager:GetQueueByType(NewQueueType.Hospital)` (type=3)

| Alan | Anlamı |
|------|---------|
| `uuid` | **Mesajlar tarafından kullanılan** |
| `funcUuid` | ⚠️ Farklı bir uuid — Mesajlarda kullanılmamalıdır |
| `isHelped` | 0/1 — Bu kuyruk için ittifak yardımı istendi mi? |
| `IsEnd()` | Kuyruk bitti, ödeme bekliyor |
| `startTime`, `endTime` | Süre (~2 saat doğal, 100/32/42 lotları için) |
| `state`, `qid`, `type` | Kuyruk meta verileri |

### 6.3 Gerçek akış (UI'da "İyileştir" butonuna basarak yakalandı)

| # | Mesaj | Parametreler | Etki |
|---|-------|--------------|------|
| 1 | `hospital.cure` | `{arr={[armyId]=healNum,...}, gold=0}` | Lot kuyruğa alınır — `arr` **id→sayı haritasıdır**, nesne dizisi değildir |
| 2 | `al.call.help` | `q.uuid, 1, q.type, q.itemId` | Kuyruk için ittifak yardımı ister |
| 3 | `queue.ccd.m.new` | `{isGold=0, qUUID=q.uuid, itemIDs='200241;6'}` | İtemlerle kuyruğu hızlandırır — ✅ bot tarafından kullanılır |
| 4 | `queue.finish` | `{uuid=q.uuid}` | Tamamlanan kuyruk ödeme yapar |

**Yardım istemek için en iyi yol** ( "tutulmuş eller" butonu) ✅ —
`AllianceHelpDataManager.SendCallHelp(m, uuid, helpType, itemId)` üzerinden,
`getmetatable(m).__index` yoluyla; içeride `AllianceHelpType` üzerinden yönlendirir
(`Building=0, Queue=1, FIX_BUILDING=2, None=-1`) — kuyruklar için
`q.uuid, 1, q.type…` kullanılır ve sadece hastaneye yapıştıran ham `al.call.help`'i düzeltir.
`GetAllQueue()` üzerinde `state==2`, `isHelped==0` (ve `funcUuid ~= 0` — boş slotları reddeder) ile gezinilir.

⚠️ Ham `al.call.help`: `PutLong uuid, PutInt type(=1 Queue), PutInt qType,
PutUtfString itemId` — `itemId`, kuyruk alanıdır (`'107107;140;0'` askerlerde gibi), `'1;0'` sabiti değildir.

⚠️ **Ana tuzağ:** `uuid` ≠ `funcUuid`. Mesajlar 2-4 `uuid` ile gider.
`funcUuid` gönderimi sessizce başarısız olur.

### 6.4 Kuyruk itme — olay tepkileri

Kuyruk itmeleri, `SFSNetwork.HandleMessage` →
`MsgDefines.<Ad>.HandleMessage` → manager metodu yoluyla gelir:

| İtme | `QueueDataManager`'daki İşleyici | Anlamı |
|------|----------------------------------|---------|
| `push.queue.update` | `QueueFinishHandle` | Kuyruk **bitti** → ödeme bekliyor |
| `push.queue.add` | `UpdateQueueData` | Yeni kuyruk oluşturuldu (`isHelped=0` ile görünür) |
| `push.queue.del` | `DeleteQueueByUuid` | Kuyruk silindi (ödemenin ardından) |
`watch` kancaları kurar (`LUA_HOOK_QUEUES`, `_G.__qhook_v1`) ki bunlar `QueueFinishHandle` ve `UpdateQueueData` fonksiyonlarını sarar; orijinal çağrıyı yaptıktan sonra `__queue_onchange` fonksiyonunu çalıştırır: tüm kuyruğun son durumu (`IsEnd`, `queue.finish`) alır, hastane lotu ekler ve `isHelped==0` olan kuyruklarda yardım ister (`SendCallHelp`). Tam zincir (bitti → alındı → iyileştirildi → yardım istendi) <1 saniyede gerçekleşir, polling olmadan.

⚠️ **Çift gönderim önleme zorunludur** (`_G.__fin_sent`/`__help_sent` uuid'ye göre): kuyruk `IsEnd` veya `isHelped==0` durumuna kadar server işlemez — çift gönderim önlenmediği her push, mesajı tekrar yönlendirir. Kancalar tarafından kaplanmamış durum: Giriş yapmadan **önce** bitmiş kuyruklar, push ile değil `get.*` cevabı yoluyla gelir — bunları 60 saniyelik yedek tarama döngüsü (`LUA_WATCH_QUEUES`) yakar.

### 6.5 Komut

```bash
python -u lastz_agent.py heal
```

Mantık (`LUA_HEAL`): `IsEnd` durumu varsa kuyruğu alır → `heal==0` olan ordu için `{107207=100, 107107=32, 107007=42}` formatında lotlar içeren `arr` dizisini oluşturur → `hospital.cure` gönderir → kuyruğu tekrar okuyup `al.call.help` gönderir. `watch` modunda döngüyü push kancaları (§6.4) tetikler; 60 saniyelik tarama yedek olarak kalır. Kuyruk `isHelped` olmadan ilerliyorsa, yeni lot olmasa bile yardım istenir.

### 6.6 Kuyruk İyileştirme Hızları — `queue.ccd.m.new` ✅ (sniffer)

UI `{isGold=0, qUUID=<uuid>, itemIDs='<id>;<n>'}` formatında gönderir — her gönderimde id;n çifti. Bot bunu iyileştirmelerde uygular (`_G.__su_apply`, `LUA_SU_FN`): envanter `ItemData.ItemInfos` (alan `count`) üzerinde, ürün başına süre `ItemTemplateManager:GetItemTemplate(id).para1` (`'5;m'`, `'8;h'`, `'1;d'`) ve **kategori `type2`** ile belirlenir.

| type2 | Aile ID Aralığı | Adımlar |
|-------|-----------------|---------|
| 1 | 200200-207 | 1m→5d |
| 3 | 200230-235 | 1m→8h |
| 4 | 200240-246 | 1m→8h — **iyileştirme** (canlı test edildi) |
| 6 | 200220-227 | 1m→5d |
| 7 | 200210-217 | 1m→5d |

⚠️ **Server, uygulanmayan bir `type2`'yi sessizce reddeder** (test edildi: hastane kuyruğuna `type2=3` gönderildi → gönderim başarılı, etki yok, ürün değişmedi). Sadece sniffer ile her kuyruk türü için yakalanan `type2` kullanın.

Greedy algoritma: büyükten küçüğe, `floor(rest/sec)` hesaplama; kalan <90s item harcamaz, ancak küçük item kuyruğu bitiriyorsa bu istisnadır.  
⚠️ **Çift gönderim önleme `_G.__su_sent` uuid'ye göre değil, `uuid→endTime` ikilisine yapılır**: server her item sonrası `endTime` değerini düşürür; bu yüzden tarama sadece durum ilerledikçe yeniden uygular — ilk geçişten sonra `true` işareti kuyruğu kalıcı olarak bloklar (20 Aralık bug: ~2 saat kalan bir kuyruk hiç hızlanmaz). Gönderimden **önce** işaretlemek, push gelene kadar çift harcayı önler. Kapı: `config.json` içindeki `heal_speedup` (varsayılan true). Test edildi: bir geçişte 15 item tüketildi, `endTime` -44 dakika oldu.

⚠️ **ItemInfos slot ID'sine göre anahtarlıdır, itemId'ye değil** — örneğin `ItemInfos[200240]` item var olsa bile nil döner. Döngü kurup `info.itemId` ve `info.count` okumalısınız. Kuyruklar: gerçek sözlük `QueueDataManager.queueDic`'dir (`queueList` yoktur; tarama `GetAllQueue()` kullanır).
**Kaynaklar** — `lua_all/slg/HospitalManager.luac`,
`net/HospitalCureMessage.luac` (`OnCreate` `param` üzerinde `pairs` ile iterasyon →
`PutUtfString armyId` + `PutInt healNum` + `gold`/`hospitalType`/`itemIDs`),
`ui_other_5/UIHospitalView.luac` (`DOHospitalCure`, İyileştirme Butonu),
`ui_other_5/UIHospitalCtrl.luac`.

---

## 7. Sohbet

### `ChatInterface` / `ChatManager2`

**Okuma** ✅ `ChatInterface.getRoomData(rid).msgs` → `seqId`, `senderName`,
`msg`, `serverTime`.

**Oda Kimlikleri**

| Oda | Erişim |
|------|--------|
| İttifak | `ChatInterface.getAllianceRoomId()` |
| R4/R5 Subaylar | `ChatManager2.Instance.Room.r4r5RoomId` |
| Diğer | `countryRoomId`, `strongKingdomRoomId`, `crossServerRoomId`, `svsRoomId`, `seasonRoomId`, `momentRoomId`, `dragonRoomId` (tümü `ChatManager2.Instance.Room` içinde) |

**Gönderme** ✅ (doğrulanmış — `true` döner):

```lua
local mgr = ChatInterface.getRoomMgr(rid)
local m = mgr:CreateChatMessage({})
m.msg = 'metin'  m.roomId = rid  m.media = ''
ChatManager2.Instance.Ctrl:OnChatSendMsg(m)
```

⚠️ Sohbet için `EventManager:Broadcast` kullanmayın — mesajlayıcılar yalnızca UI kayıtlı olduğunda mevcut olur.

---

## 8. Üyeler ve Sıralamalar

### `AllianceMemberDataManager`

`allianceMembers` (`uid → member`):

| Alan | Anlamı |
|-------|-------------|
| `name`, `rank` (1–5) | Kimlik |
| `power`, `mainCityLv`, `armyKill` | Metrikler |
| `online`, `offLineTime` | Durum |
| `uid`, `curServerId`, `joinTime` | Tanımlayıcılar |

Diğer: `r4orR5List` (count), `alliancePositionDic`.

**Katkı Sıralamaları** ✅ — `DailyAllianceDonaterRank` /
`WeekAllianceDonaterRank` → `donaterRankList`'e aktarılır.
## 9. Günlük Hak İsteme

Tümü ✅ `SFSNetwork.SendMessage(MsgDefines.X)` parametresiz gönderilir:

| Mesaj | Hak İste |
|---------|---------|
| `DailyQuestGetAllReward` | Günlük görevler |
| `TaskRewardGetDayAct` | Aktivite puanı |
| `VipGetEveryDayReward` | Günlük VIP hediye |
| `ReceiveBattlePassAllReward` | Savaş geçidi |
| `PveTaskRewardGetAll` | PvE ödülleri |

**İlgili Durum:**

- `VIPManager.vipinfo` → `everyDayReward` (1=mevcut), `vipLv`
- `DailyTaskManager` → `dailyQuestTasks`, `DailyQuestGetAllTaskReward`
- `TaskManager` → `GetCanReceivedMainList()`, `GetCanReceivedList` (state=1)
- `BuildManager:UseNewResBatchCollect()` → bool — köpükleri toplar ✅
- `ItemManager`, `ArenaManager`, `HeroBountyDataManager`
  (`StartHeroBountyTask`), `MonthCardNewManager`

### 9.0 Toplama Ödülleri — `gather.collect.reward` ✅ (sniffer)

Bitmiş toplama yürüyüşleri, istenebilir ödüller biriktirir.
UI, `gather.collectreward <uuid dizisi-lua>` gönderir (tümüyle tek seferde gönderilen bekleyenler — 33 uuid ile yakalanmıştır).

Kaynak: `CollectRewardDataManager.collectRewardList` (`uuid → obj`).
İste: Liste uuid'leri → dizilerle gönderim.

```lua
local gu = {}
for u in pairs(DataCenter.CollectRewardDataManager.collectRewardList or {}) do
  gu[#gu+1] = u
end
if #gu > 0 then
  SFSNetwork.SendMessage('gather.collect.reward', gu)
end
```

Watch, her 45 saniyede bir tahsil eder (`emit gather`). Ayrıca yakalanan:
`add.like <playerUid> <tür>` (profil beğenileri — otomatize edilmemiş,
günlükli için açık kapı yok).

### 9.1 Yakıt / Yetenek Etkisi Kahramanı — `HeroEffectSkillManager` ✅

Bina üzerindeki köpüğe basıldığında sniffer ile yakalanır:
`use.hero.effect.skill <effectId> <num>` (örnek: `30301 100.0` = yakıt).

| `dataDict[effectId]` Alanı | Anlamı |
|------------------------------|---------|
| `heroId`, `skillId` | Sahip kahraman ve yeteneği |
| `num` | İstenebilir miktar — **num>0 = bekleyen istek var** |
| `rest` (`GetRestNum`) | Kalan kullanımlar |
| `time` | Son kullanım zaman damgası |
| `costNum` | Her zaman `INT_MAX` (gerçek maliyet yok) |

```lua
local m = DataCenter.HeroEffectSkillManager
for id, d in pairs(m.dataDict) do
  if m:CanUse(id) and (tonumber(d.num) or 0) > 0 then
    pcall(function() m:Use(id) end)   -- depo kontrolü yapar + sadece gönderir
  end
end
```

⚠️ `num=0` ve `CanUse=true` = zaten aktif buff — `m:Use` gönderir ancak
sunucu bu durumu yoksayar (rest düşmez). `num>0` ile filtreleme yapılmalı ya da watch, boş gönderimlerle her tick spam yapar.

### 9.2 Görevler — "Hepsi İste" butonu ✅ (sniffer)

Gerçek butona basmak **`DailyQuestGetAllReward`** gönderir
(`receive.daily.task.and.stage.reward`) — günlük görevleri ve tek seferde, parametresiz stage ödüllerini kapsar. Sunucu `push.task.complete`, `push.achievement.update` ve ödülleri yanıt verir.

Yerel kapı (cebe basmadan gönderme):
`DailyTaskManager.dailyQuestTasks` → `state==1` = istenebilir,
`0`=süreçte, `2`=tahsil edilmiş.
⚠️ **Tuzak**: `TaskManager.ReceiveOneTask(id)` (`GetCanReceivedMainList`/`GetCanReceivedList` üzerinden) **sunucu tarafında talep edilmez** — sadece istemci listesinden id çıkarılır (gönderim, emit etmeyen önbelleğe alınmış bir ref üzerinden gerçekleşir). Onaylandı: bu şekilde "talep edilen" görevler sunucuda hala bekletiliyordu. `DailyQuestGetAllReward` kullanılmalıdır.
`TaskRewardGetDayAct` (`task.reward.get.day.act`) = Aktivite puanı kilometre taşlarıdır — aynı panelden ayrı bir gönderim yapılır.

---

## 10. UIManager

- `UIManager.Instance` (NOT `GetInstance`). Metodlar `getmetatable(um).__index` üzerinden: `GetWindow(name)` → win|nil, `DestroyWindow(name)`, `GetWindowConfig`.
- `_G.UIWindowNames` — enum name→name.
- AÇIK PENCERELER = dict `um.windows` (adi → {Name, PrefabPath, State}). `um.windowsConfig` = oturumda kaydedilmiş; `otherWindowStack`/`windowStack` = iç stack'ler.
- "Alınan ödüller" modalı **`UICommonRewardPopUp`**'dır (Lua'da 97 ref — çok sayıda görünümü açar). Görülen diğer adlar: `UIPresentGetRewardView`, `UIGiftPackageRewardGet`, `UIRewardBox`, `*RewardGet`, `*ResultPanel`, `*PopUp`, `*Success*`.
- Kapatma — Genişletilmiş (sabit listeler yetmez) pattern üzerinden (GENEL):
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
- ⚠️ **Zamanlama**: Modal, sunucunun senin `SendMessage`'ine gelen ASYNC YANIT tarafından açılır — gönderimlerin aynı exec'teki bir dismiss, popup var olmadan ÖNCE çalışır (sürekli 0 kapatırdı). Kapatma, ayrı bir adım olarak yapılmalıdır (~2 saniye sonra veya bir sonraki tick'te).
- ⚠️ Hastane/onarım: `UI_SUBuildRepair`, `UIHospitalView`, `UIHospitalMainView` pencereleri açık olsa dahi `otherWindows`'da nil döndürür — gerçek kayıtlı ad tanınmaz. Görünüm, pencere nesnesini bulmak için `UIManager.Instance.otherWindows` ile sayım yaparak açılan panelde bulunur (`UIHospitalView` (`DOHospitalCure`) + `UIHospitalCtrl`).
## 11. Desen ve Teknikler

### Metod Erişimi

```lua
getmetatable(m).__index.NombreMetodo   -- sınıf metodudur
m:Metodo()                             -- metod örneklemdeyse
```

### Genel Kurallar

- **int64**: uuid'ler tam Lua tamsayılarıdır (`math.type=='integer') — bunları doğrudan geçirin, tekrar parse etmeyin veya biçimlendirmeyin.
- Güvenli döngü: `for k,v in pairs(t or {})`.
- Varlık kontrolü: `local ok,e = pcall(m.Metodo, m, args)` ve `e`'yi raporlayın.
- `SendMessage` dönüşü (artan seq-id) server onayı **değildir** — manager'i okuyarak etkiyi doğrulayın.

### Mesaj Snifferi (`_G.__sniff_log`)

Bir mesaj hata vermeden giderken sunucu görmezden geliyorsa, `SendMessage`'i sarf ederek UI'nin **gerçek** gönderimini yakalayın:

```lua
_G.__sniff_log = {}
_G.__sniff_pat = 'march|formation|detect'   -- derin boşaltma kalıbı
local orig = SFSNetwork.SendMessage
_G.__sniff_orig = orig
local function deep(x, d)                    -- rekürsif boşaltma
  if d<=0 or type(x)~='table' then return tostring(x):sub(1,22) end
  if x.ToLuaTable then                       -- SFSObject/SFSArray → tablo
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
SFSNetwork.SendMessage = function(md, ...)   -- NOKTALI ÇAĞRI! md = string ad
  local a = {...}
  pcall(function()
    local line = '1:'..tostring(md)
    for i,v in ipairs(a) do
      line = line..' '..(i+1)..':'..tostring(v):sub(1,160)
    end
    local L = _G.__sniff_log
    L[#L+1] = line
    if #L > 60 then table.remove(L,1) end
    if tostring(md):match(_G.__sniff_pat or '') then   -- derin boşaltma
      local out = tostring(md)..' |'
      for i,v in ipairs(a) do out = out..i..':{'..deep(v,8)..'} ' end
      _G.__march_dump4 = (_G.__march_dump4 or '')..'\n'..out
    end
  end)
  return orig(md, ...)
end
```

1. `exec` ile kurun (bağlantınızı kesebilirsiniz). `_G` içinde kalıcı olur.
2. Eylemi manuel olarak UI'de yapın.
3. Okuyun: `exec "return table.concat(_G.__sniff_log,' | ')"` ve
   derin boşaltma için `exec "return _G.__march_dump4"`.
4. Derin filtrelemeyi anında değiştirin:
   `exec "_G.__sniff_pat='queue|alliance'"` (veya tümü için `'.'`).
**Pitfalls öğrenildi (20-ara):**
- `SendMessage` **DOT-call**'dir: imzası `function(md, ...)` şeklindedir; burada `md`, mesajın string ismi olup — `function(self, md, ...)` değildir (self burada kendi ismini tutardı ve `md` hizasız kalırdı → `md==...` kontrolleri asla eşleşmezdi).
- `{...}` içi `pcall(function() ... end)` içinde **sessiz derleme hatasıdır** (`...` içe gömülü fonksiyonları geçemez) → `load()` başarısız olur ve listener yanıt vermez. `local a={...}`'yi pcall'dan ÖNCE yakalayın.
- `MsgDefines.X` **stringlerdir** (`'world.march.formation.new'` gibi), nesneler değildir — ve birden fazla isim yoktur (örneğin `'get.detect.info'` gönderimi çalışırken bile `MsgDefines.GetDetectInfo`=nil'dir).
- `SFSObject`/`SFSArray` nesnelerdir; `.New()`, `PutLong/PutInt/ PutUtfString/PutSFSArray/PutSFSObject`, `AddSFSObject` ve inceleme için `ToLuaTable()` metodlarına sahiptir. (`PutLuaArray` iç gömülü tabloları dönüştürmez — bunları reddeder; bu yüzden el ile `New()`+`AddSFSObject` ile inşa etmek gerekir).
- Her bir `SendMessage` wrapper'ı, öncekini upvalue olarak yakalar — `debug.getupvalue(func, n)` ile gömülü `orig` çıkarılabilir ve yeniden yapılıp temiz bir dize oluşturulabilir (wrapper → orig) ancak sıfırlama gerektirmeden.

Buna karşın `print` ifadeleri yalnızca bir agent bağlı olduğu sürece dbg kanalı üzerinden ulaşır — bu yüzden `_G` içinde bir tampon oluşur. Bu tampon oyunun yeniden başlatılmasıyla temizlenir. Böylece ~15 başarısız formatlamadan sonra `hospital.cure` yakalandı.

### Giriş Snifferi (`_G.__sniff_in`)

Buna simetrik olup **giriş dispatcher** üzerinde çalışır — sunucunun itelediği mesaj isimlerini yakalar (hangi push'un bir olaya karşılık geldiğini keşfetmek için):

```lua
_G.__sniff_in = {buf={}, n=0}
local orig = SFSNetwork.HandleMessage
SFSNetwork.HandleMessage = function(...)
  local e = _G.__sniff_in
  e.n = e.n + 1
  e.buf[e.n] = tostring(select(1, ...))   -- arg1 = mesaj ismi
  if e.n > 300 then e.n = 0 end           -- circular
  return orig(...)
end
-- okumak: exec "return table.concat(_G.__sniff_in.buf,' ')"
```

Gerçek gözlemlenen trafik: `push.al.help.new`, `push.al.help.update.batch`, `push.queue.*`, `push.building.info`, `user.res.syn.new.batch`, `push.item.add`, `push.achievement.update`, `push.all.notice`…

### Push handlerlarında kancalar (eventlere tepki verme)

Sunucunun bir olayına polling olmadan tepki vermek için, `*Message.HandleMessage`'nin çağırduğu manager metodunu sarıp, görünür isim `.luac` decompilasyon stringlerinde bulunabilir — orijinali çağırmayı ve ardından harekete geçmeyi gerektirir:

```lua
local qdt = getmetatable(DataCenter.QueueDataManager).__index
local ofin = qdt.QueueFinishHandle
qdt.QueueFinishHandle = function(self, ...)
  local r = ofin(self, ...)        -- oyun önce verilerini günceller
  pcall(_G.__queue_onchange)       -- bizim mantığımız, her zaman pcall
  return r
end
```
Kural 1: Hook, sınıf tablosunda yer alır → tüm instance'ları etkiler ve **detach'ler arasında `_G` içinde kalıcıdır** (oyun yeniden başlatıldığında temizlenir; tekrar yüklemek için `_G.__hook_vN` bayrağı kullanılmalıdır);
Kural 2: `pcall` her zaman kullanılmalı — oyunun gerçek handler'ı içinde bir hata oluşursa bu bozulacaktır;
Kural 3: **UUID ile dedup** — manager'ın durumu, sunucunun yanıt vermesine kadar gönderilen mesajın etkisini yansıtmadığı için, dedup yapılmazsa her push tekrar gönderilir;
Kural 4: Giriş yapma sırasında gelen `get.*` yanıtları bu handler'lardan geçmez — mevcut bir durum varsa yedek taraması yapılmalıdır.