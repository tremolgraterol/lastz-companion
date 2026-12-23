# Last Z — API Lua Internal

Referensi antarmuka permukaan Lua klien untuk otomatisasi.
**Semua yang didokumentasikan di sini telah diverifikasi dalam permainan nyata** — setiap pesan dan
lapangan berasal dari panggilan sukses yang diamati atau lalu lintas yang ditangkap secara nyata.

> **Konvensi Status:** ✅ terverifikasi langsung · ⚠️ parsial/cekungan yang diketahui · ❌ tidak berfungsi

## Isi

- [1. Transportasi dan sandbox](#1-transportasi-dan-sandbox)
- [2. Pengiriman pesan ke server](#2-pengiriman-pesan-ke-server)
- [3. Aliansi](#3-alianza)
- [4. Pos V4](#4-pos-v4)
- [5. Radar](#5-radar)
- [6. Rumah Sakit](#6-rumah-sakit)
- [7. Obrolan](#7-chat)
- [8. Anggota dan Peringkat](#8-anggota-dan-peringkat)
- [9. Klaim Harian](#9-klaim-harian)
- [10. UIManager](#10-uimanager)
- [11. Pola dan Teknik](#11-pola-dan-teknik)

---

## 1. Transportasi dan sandbox

Kode yang disuntikkan berjalan sebagai **chunk Lua 5.3 pada benang utama**
(UpdateBeat). Aturan sandbox:

| Aturan | Detail |
|--------|--------|
| Kembalikan | Chunk harus diakhiri dengan `return <string>` — nilainya kembali ke orkestrator |
| Kesalahan | Selalu bungkus dalam `pcall` untuk panggilan layanan/CS/managers |
| `load` | ✅ tersedia |
| `loadstring` | ❌ tidak tersedia |
| `CS.System.IO.File.WriteAllText` | ❌ menyebabkan crash (dibuang dalam build AOT) — tidak dapat menulis file dari Lua |

**Global berguna:** `DataCenter`, `SFSNetwork`, `MsgDefines`, `ChatInterface`,
`ChatManager2`, `UIManager`, `UIWindowNames`, `EventManager`, `SFSArray`,
`SFSObject`, `MailInternalGroup`, `DetectEventState`, `DetectEventTypeSpecial`,
`NewQueueType`.

---

## 2. Pengiriman Pesan ke Server

```lua
local ok, err = pcall(SFSNetwork.SendMessage, MsgDefines.<NOMBRE>, <params...>)
```

- `params` adalah **posisional** sesuai dengan `OnCreate` dari setiap kelas pesan.
- Jika pesan membuat `SFSArray` secara internal, berikan **tabel Lua**, tidak pernah
  `SFSArray` yang dibangun secara manual.
- Juga menerima **nama mentah** pesan sebagai string
  (`'hospital.cure'`, `'queue.finish'`) — ekuivalen dengan entri dalam
  `MsgDefines` jika ada.
- `pcall` mengembalikan `true` jika pesan berhasil dikirim — **tidak** menjamin bahwa server
  memprosesnya (penolakan bersifat sunyi). Selalu verifikasi efeknya dengan membaca manajer yang sesuai.
## 3. Aliansi

### 3.1 `AllianceScienceDataManager` — Donasi Teknologi

**Status**

| Kolom | Artinya |
|-------|---------|
| `useNum` | Sisa donasi hari ini |
| `maxNum` | Batas harian (=20) |
| `recommendId` | ID teknologi yang ditandai ★ oleh R4/R5 — mengarah ke `alScienceList[id].star==1` |
| `refreshTimeBlock` | 1080000 ms (~18 menit) — interval pengisian ulang setiap beban |
| `timePoint` | Timestamp untuk tick pengisian ulang berikutnya |
| `alScienceList` | `id → {scienceId, curLevel, state, star, currentPro, needPro, resNum, research_consume}`; `state=1` sedang meneliti, `star=1` direkomendasikan |

IDs: `2xx` = tab Pertarungan · `1xx`/`3xx` = tab lainnya.
`2060100` = **Kit Perbaikan** (Pertarungan — direkomendasikan des-2026).

**Tindakan** ✅ `SFSNetwork.SendMessage(MsgDefines.AlScienceDonate, sci.recommendId)`

**Efek Ekonomi** — diukur secara langsung:

| Tindakan | `accPoint` (mata uang toko) | `alliancePoint` (pool aliansi) |
|----------|:---:|:---:|
| Donasi teknologi | tanpa perubahan | naik (+268k diamati) |
| Membantu sekutu | tanpa perubahan | — |
| Membuka hadiah | **naik** — satu-satunya sumber yang diketahui | — |

### 3.2 `AllianceHelpDataManager` — bantuan

**Status**

| Kolom | Artinya |
|-------|---------|
| `otherHelpInfoList` | `uuid → {helpId(GUID str), name, nowCount, maxCount, helpType, stats}` — yang bisa Anda bantu |
| `myHelpInfoList` | Permintaan Anda — tidak bisa dibantu sendiri |
| `helpNum` | Sisa bantuan untuk diberikan hari ini |
| `todayHelpPoint` | Titik bantuan harian (batas 1000) |

**Tindakan**

| Pesan | Status | Catatan |
|-------|--------|---------|
| `AllianceRenderHelp` + `helpId` | ✅ | Aliran tombol nyata — mengosongkan `otherHelpInfoList` |
| `getmetatable(m).__index.OnHelpAll(m)` | ✅ | Handler tombol "bantu semua" |
| `AlHelpAll` | ❌ | Bantuan otomatis premium — tanpa efek tanpa kartu bulanan |

### 3.3 `AllianceGiftDataManager` — hadiah

| Kolom | Artinya |
|-------|---------|
| `giftNum` | Hadiah yang belum dibuka |
| `giftInfoList`, `curLevel`, `curExp` | Detail dan progres |

✅ `AllianceReceiveAllGift` — membuka semua (`giftNum → 0`). **Sumber `accPoint`.**

### 3.4 `AllianceShopDataManager` — mata uang toko

| Kolom | Artinya |
|-------|---------|
| `accPoint` | Saldo pribadi mata uang aliansi (mis. perisai 8j = 810) |
| `alliancePoint` | Pool titik aliansi |
| `allianceBagList` | Barang yang dijual (`id`, `price`) |

---
## 4. Pesan V4

⚠️ `MailDataManager.mailList` adalah **legacy** — kosong. Jangan digunakan.

Pesan berada di dalam **grup** (`_G.MailInternalGroup`):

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

**Struktur** — `DataCenter.MailFacade._groupManager:GetGroup(gid)` →
`g.mails`/`g.mailDict` (`uid → mail`); `mail.rewardStatus == 0` = belum diklaim.
`g.unreadCount` = yang belum dibaca (gerbang murah sebelum pemindaian berat).

**Klaim-semua sungguhan dari tombol** ✅ (diverifikasi: 18 grup, 736 pesan, 0 belum diklaim):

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

**Estado** — `events` (`uuid → event`):

| Kolom | Arti |
|-------|-------------|
| `uuid` | int64 akurat — kirim langsung, jangan parse ulang |
| `eventId`, `pointId`, `relatedUuid` | Identifikasi |
| `state` | Lihat enum di bawah |
| `startTime`, `endTime` | Jendela acara |
| `rewardList` | Imbalan |
| `completeByHelper` | Diselesaikan oleh sekutu |

`_G.DetectEventState`: `0`=berlangsung · `1`=FINISHED (dapat klaim) ·
`2`=REWARDED · `3`=EXPIRED · `4`=HIDDEN.

**Aksi**

| Pesan | Status | Catatan |
|---------|--------|------|
| `BatchDetectEventRewardReceive` + `{uuid,...}` | ✅ | Tabel Lua uuids — pesan ini menyiapkan SFSArray |
| `DetectEventRewardReceive` + `uuid` | ✅ | Klaim individual |
| `AutoFinishDetectEvent` | ❌ | Tanpa efek (kartu bulanan) |
| `DetectInfoGetMessage` | ✅ | Refresh acara |
| `detect.event.help.start`/`end` + `uuid` | ✅ | Membantu sekutu (type=19), kedua pesan terkirim berurutan |

`DetectEventTemplateManager.detectEventTemplateDic[eventId]` → `.type`:
`19`=membantu sekutu · `21`=acara dunia (marcha) · `22`=NPC (marcha
target=47).

### 5.1 Berjalan menuju acara radar — `world.march.formation.new` (sniffer)

Wire lengkap yang ditangkap (alur radar → acara → "Pergi" → "Serang" →
formasi → "Berjalan"):

```
world.march.formation.new <formationUuid> <target> <targetUid>
    '<srcPoint>;<dstPoint>' 0 -1 true <formationParam:SFSObject>
    101 -1 false -1 false 0
```

| Arg | Nilai | Catatan |
|-----|-------|------|
| 1 `formationUuid` | int64 | formasi yang berjalan |
| 2 `target` | `2` sumber daya / `47` NPC | `47`=ATTACK_NPC_CITY (type=22) |
| 3 `targetUid` | `0` / `e.relatedUuid` | relatedUuid dari acara radar |
| 4 `path` | `'342327;318316'` | `world_main_pos`;`evento.pointId` |
| 8 `autoBackHome` | `true` | pulang sendiri |
| 9 `formationParam` | `SFSObject` | lihat skema di bawah |
| 10 `targetServer` | `101` | server dunia |

`formationParam` (dataHolder) — dibuat dengan `SFSObject.New()`:

```lua
fp:PutSFSArray('formations', <SFSArray berisi 3 dataHolder>)
fp:PutSFSArray('heroInfos',   <SFSArray dari formasi yang berjalan>)
fp:PutLong('uuid',  formationUuid)
fp:PutLong('power', FormationUtil.GetFormationPowerByUuid(uuid))
```

Setiap dataHolder formasi (format sama dengan
`user.save.formation.temp.hero`): `{heroInfos=<SFSArray berisi
{heroUuid=long,index=int}>, uuid=<long>, power=<long>}` — **heroInfos
adalah Pahlawan** (`{heroUuid, index}`), bukan prajurit. Prajurit tidak
dikirim — server sudah mengetahui komposisi formasi yang disimpan.

Data: `ArmyFormationDataManager:GetOneArmyInfoByIndex(1..3)` →
`ArmyFormationInfo{uuid,index,heroes={heroUuid=index},soldiers={id=n},
state(0=bebas),ownerUid,overlordUuid,maxNum}`. Kota sendiri:
`LuaEntry.Player.world_main_pos` (int, misal 342327).

Helper yang dimuat: `_G.__march_send(fid, dstPoint, target, targetUid)` —
masih menunggu verifikasi mengenai acara 'Pertarungan' nyata.

---
## 6. Rumah Sakit

Formatum yang ditemukan oleh **sniffer `SFSNetwork.SendMessage`** (lihat
[§11](#11-pola-dan-teknik)) — ~15 formatum yang tidak terlihat sebelumnya diabaikan secara diam-diam oleh server sebelum menangkap yang sebenarnya.

### 6.1 Status — `DataCenter.HospitalManager`

| Field/metode | Artinya |
|--------------|---------|
| `IsHaveInjuredSolider()` | Ada tentara yang terluka di rumah sakit |
| `GetHospitalCount()` / `GetHospitalMaxCount()` | Pengisian / kapasitas |
| `allHospital` | `armyId → {dead=menunggu perawatan, heal=dalam perawatan}` |
| `CheckSendFinish()` | Apakah ada siklus pembayaran yang tertunda? |
| `helpNum` | Bantuan yang tertunda dari batch saat ini |

### 6.2 Antrian — `QueueDataManager:GetQueueByType(NewQueueType.Hospital)` (type=3)

| Field | Artinya |
|-------|---------|
| `uuid` | **Yang digunakan oleh pesan-pesan** |
| `funcUuid` | ⚠️ UUID yang berbeda — JANGAN gunakan dalam pesan |
| `isHelped` | 0/1 — bantuan aliansi sudah diminta untuk antrian ini |
| `IsEnd()` | Antrian selesai, menunggu pembayaran |
| `startTime`, `endTime` | Durasi (~2 jam alami untuk batch 100/32/42) |
| `state`, `qid`, `type` | Metadata antrian |

### 6.3 Aliran nyata (ditangkap saat menekan "Perawatan" di UI)

| # | Pesan | Params | Efek |
|---|---------|--------|------|
| 1 | `hospital.cure` | `{arr={[armyId]=healNum,...}, gold=0}` | Memasukkan batch ke antrian — `arr` adalah **peta id→num**, bukan array objek |
| 2 | `al.call.help` | `q.uuid, 1, q.type, q.itemId` | Meminta bantuan aliansi untuk antrian |
| 3 | `queue.ccd.m.new` | `{isGold=0, qUUID=q.uuid, itemIDs='200241;6'}` | Mempercepat antrian dengan item — ✅ digunakan oleh bot |
| 4 | `queue.finish` | `{uuid=q.uuid}` | Menerima pembayaran untuk antrian yang selesai |

**Cara terbaik untuk meminta bantuan** (tombol "genggaman tangan") ✅ —
`AllianceHelpDataManager.SendCallHelp(m, uuid, helpType, itemId)` melalui
`getmetatable(m).__index`: mendispatch secara internal berdasarkan `AllianceHelpType`
(`Building=0, Queue=1, FIX_BUILDING=2, None=-1`) — untuk antrian gunakan
`q.uuid, 1, q.type…` memperbaiki `al.call.help` mentah yang hanya menempel di rumah sakit. Iterasi `GetAllQueue()` dengan `state==2` dan `isHelped==0`
(dan `funcUuid ~= 0` — mengabaikan slot kosong).

⚠️ `al.call.help` mentah: `PutLong uuid, PutInt type(=1 Queue), PutInt qType,
PutUtfString itemId` — `itemId` adalah field DARI ANTRIAN (`'107107;140;0'` pada tentara), bukan konstanta `'1;0'`.

⚠️ **Jebakan utama:** `uuid` ≠ `funcUuid`. Pesan 2-4 menggunakan `uuid`.
Mengirim `funcUuid` akan gagal secara diam-diam.

### 6.4 Push antrian — reaksi melalui peristiwa

Push antrian diterima melalui `SFSNetwork.HandleMessage` →
`MsgDefines.<Nama>.HandleMessage` → metode manager:

| Push | Handler di `QueueDataManager` | Artinya |
|------|-------------------------------|---------|
| `push.queue.update` | `QueueFinishHandle` | Antrian **selesai** → menunggu pembayaran |
| `push.queue.add` | `UpdateQueueData` | Antrian baru dibuat (muncul dengan `isHelped=0`) |
| `push.queue.del` | `DeleteQueueByUuid` | Antrian dihapus (setelah menerima pembayaran) |
`watch` menginstall hook (`LUA_HOOK_QUEUES`, `_G.__qhook_v1`) yang membungkus `QueueFinishHandle` dan `UpdateQueueData` — setelah memanggil asalnya, mereka menjalankan `__queue_onchange`: menerima seluruh antrian `IsEnd` (`queue.finish`, memuat daftar hospital dan meminta bantuan pada antrian dengan status `isHelped==0` (`SendCallHelp`). Rantai lengkap selesai→menerima→menyembuhkan→meminta-bantuan berlangsung dalam <1s, tanpa polling.

⚠️ **Dedup mutlak diperlukan** (`_G.__fin_sent`/`__help_sent` via uuid): antrian mengikuti status `IsEnd`/`isHelped==0` sampai server memproses — tanpa dedup, setiap push akan mengirimkan ulang pesan. Kasus tidak tercakup oleh hook: antrian yang sudah selesai **sebelum login** akan diterima via respons `get.*`, bukan push — kasus ini ditangani oleh pemindaian cadangan (`LUA_WATCH_QUEUES`, setiap 60s).

### 6.5 Perintah

```bash
python -u lastz_agent.py heal
```

Logika (`LUA_HEAL`): mengambil antrian jika `IsEnd` → membangun `arr` dengan daftar `{107207=100, 107107=32, 107007=42}` per pasukan yang memiliki status `heal==0` → mengirimkan `hospital.cure` → membaca ulang antrian dan mengirimkan `al.call.help`. Pada `watch`, siklus dipicu oleh hook push (§6.4); pemindaian 60s menjadi cadangan. Jika antrian berjalan tanpa `isHelped`, ia akan diminta meskipun tidak ada paket baru.

### 6.6 Speedup Antrian — `queue.ccd.m.new` ✅ (sniffer)

UI mengirimkan `{isGold=0, qUUID=<uuid>, itemIDs='<id>;<n>'}` — sepasang id;n per pengiriman. Bot menerapkan ini pada penyembuhan (`_G.__su_apply`, `LUA_SU_FN`): inventaris di `ItemData.ItemInfos` (kolom `count`), waktu per item di `ItemTemplateManager:GetItemTemplate(id).para1` (`'5;m'`, `'8;h'`, `'1;d'`) dan **kategori di `type2`**.

| type2 | Keluarga | Istilah |
|-------|----------|---------|
| 1 | 200200-207 | 1m→5d |
| 3 | 200230-235 | 1m→8h |
| 4 | 200240-246 | 1m→8h — **penyembuhan** (diverifikasi secara langsung) |
| 6 | 200220-227 | 1m→5d |
| 7 | 200210-217 | 1m→5d |

⚠️ **Server MENOLAK dengan diam-diam `type2` yang tidak berlaku** untuk antrian (terbukti: type2=3 pada antrian rumah sakit = pengiriman ok, efek nol, item utuh). Hanya gunakan `type2` yang ditangkap oleh sniffer untuk setiap jenis antrian.

Algoritma greedy: besar→kecil, `floor(rest/sec)`, sisa <90s tidak terpakai kecuali jika item terkecil menutup antrian.
**Dedup `_G.__su_sent` via `uuid→endTime`** (bukan hanya uuid): server mengurangi `endTime` setelah setiap item, sehingga pemindaian hanya menerapkannya kembali ketika status maju — menandai `true` akan memblokir antrian selamanya setelah lintasan pertama (bug 20-dic: antrian dengan ~2 jam tersisa tidak pernah mempercepat lagi). Menandai **SEBELUM** pengiriman menghindari pengeluaran ganda selama menunggu push. Pintu gerbang: `heal_speedup` dalam config.json (default true). Diverifikasi: 15 item dikonsumsi dalam satu lintasan, `endTime` berkurang 44 menit.

⚠️ **ItemInfos diakses menggunakan kunci slot internal, BUKAN itemId** — `ItemInfos[200240]` mengembalikan nil meskipun item tersebut ada. Lakukan iterasi dan baca `info.itemId` + `info.count`. Antrian: kamus asli adalah `QueueDataManager.queueDic` (`queueList` tidak ada; pemindaian menggunakan `GetAllQueue()`).
**Sumber** — `lua_all/slg/HospitalManager.luac`,
`net/HospitalCureMessage.luac` (`OnCreate` mengiterasi `param` menggunakan `pairs` →
`PutUtfString armyId` + `PutInt healNum` + `gold`/`hospitalType`/`itemIDs`),
`ui_other_5/UIHospitalView.luac` (`DOHospitalCure`, tombol Sembuhkan),
`ui_other_5/UIHospitalCtrl.luac`.

---

## 7. Chat

### `ChatInterface` / `ChatManager2`

**Membaca** ✅ `ChatInterface.getRoomData(rid).msgs` → `seqId`, `senderName`,
`msg`, `serverTime`.

**RoomIds**

| Ruang | Akses |
|-------|-------|
| Aliansi | `ChatInterface.getAllianceRoomId()` |
| Perwira R4/R5 | `ChatManager2.Instance.Room.r4r5RoomId` |
| Lainnya | `countryRoomId`, `strongKingdomRoomId`, `crossServerRoomId`, `svsRoomId`, `seasonRoomId`, `momentRoomId`, `dragonRoomId` di dalam `ChatManager2.Instance.Room` |

**Mengirim** ✅ (diperiksa — mengembalikan `true`):

```lua
local mgr = ChatInterface.getRoomMgr(rid)
local m = mgr:CreateChatMessage({})
m.msg = 'teks'  m.roomId = rid  m.media = ''
ChatManager2.Instance.Ctrl:OnChatSendMsg(m)
```

⚠️ JANGAN gunakan `EventManager:Broadcast` untuk chat — messenger hanya ada jika UI telah terdaftar.

---

## 8. Anggota dan Peringkat

### `AllianceMemberDataManager`

`allianceMembers` (`uid → member`):

| Kolom | Makna |
|-------|-------|
| `name`, `rank` (1–5) | Identitas |
| `power`, `mainCityLv`, `armyKill` | Metrik |
| `online`, `offLineTime` | Kehadiran |
| `uid`, `curServerId`, `joinTime` | Identifikasi |

Lainnya: `r4orR5List` (jumlah), `alliancePositionDic`.

**Peringkat Kontribusi** ✅ — `DailyAllianceDonaterRank` /
`WeekAllianceDonaterRank` → mendarat di `donaterRankList`.
## 9. Klaim Harian

Semua ✅ mengirim sebagai `SFSNetwork.SendMessage(MsgDefines.X)` tanpa params:

| Pesan | Klaim |
|-------|-------|
| `DailyQuestGetAllReward` | Quest harian |
| `TaskRewardGetDayAct` | Poin aktivitas |
| `VipGetEveryDayReward` | Hadiah VIP harian |
| `ReceiveBattlePassAllReward` | Battle Pass |
| `PveTaskRewardGetAll` | Hadiah PvE |

**Status terkait:**

- `VIPManager.vipinfo` → `everyDayReward` (1=tersedia), `vipLv`
- `DailyTaskManager` → `dailyQuestTasks`, `DailyQuestGetAllTaskReward`
- `TaskManager` → `GetCanReceivedMainList()`, `GetCanReceivedList` (state=1)
- `BuildManager:UseNewResBatchCollect()` → bool — mengambil gelembung ✅
- `ItemManager`, `ArenaManager`, `HeroBountyDataManager`
  (`StartHeroBountyTask`), `MonthCardNewManager`

### 9.0 Hadiah Pengumpulan — `gather.collect.reward` ✅ (sniffer)

Misi pengumpulan yang selesai akan mengumpulkan hadiah yang dapat diklaim.
UI mengirim `gather.collectreward <array-lua uuids>` (sebuah kirim dengan
semua yang tertunggak — ditangkap dengan 33 uuid).

Sumber: `CollectRewardDataManager.collectRewardList` (`uuid → obj`).
Klaim: uuid dari list → kirim dengan array.

```lua
local gu = {}
for u in pairs(DataCenter.CollectRewardDataManager.collectRewardList or {}) do
  gu[#gu+1] = u
end
if #gu > 0 then
  SFSNetwork.SendMessage('gather.collect.reward', gu)
end
```

Watch akan mengambilnya setiap 45s (emite `gather`). Juga ditangkap:
`add.like <playerUid> <tipo>` (likes di profil — tidak otomatis,
tanpa gate jelas harian).

### 9.1 Bahan Bakar / skill efek pahlawan — `HeroEffectSkillManager` ✅

Ditangkap dengan sniffer saat menekan gelembung pada bangunan:
`use.hero.effect.skill <effectId> <num>` (mis. `30301 100.0` = bahan bakar).

| Lapangan dari `dataDict[effectId]` | Arti |
|-----------------------------------|------|
| `heroId`, `skillId` | Pahlawan pemilik dan skill-nya |
| `num` | Jumlah yang dapat diklaim — **num>0 = ada klaim tertunggak** |
| `rest` (`GetRestNum`) | Penggunaan yang tersisa |
| `time` | Timestamp penggunaan terakhir |
| `costNum` | `INT_MAX` selalu (tanpa biaya nyata) |

```lua
local m = DataCenter.HeroEffectSkillManager
for id, d in pairs(m.dataDict) do
  if m:CanUse(id) and (tonumber(d.num) or 0) > 0 then
    pcall(function() m:Use(id) end)   -- cek gudang + kirim saja
  end
end
```

⚠️ `num=0` dengan `CanUse=true` = buff sudah aktif — `m:Use` mengirim tapi server mengabaikan (rest tidak turun). Filter dengan `num>0` atau watch spamming kirim kosong setiap tick.

### 9.2 Tugas — tombol "Klaim Semua" ✅ (sniffer)

Menekan tombol asli mengirim **`DailyQuestGetAllReward`**
(`receive.daily.task.and.stage.reward`) — mencakup quest harian DAN
hadiah stage dalam satu kirim, tanpa params. Server merespons dengan
`push.task.complete`, `push.achievement.update` dan rewards.

Gate lokal (jangan menembak buta):
`DailyTaskManager.dailyQuestTasks` → `state==1` = dapat diklaim,
`0`=berlangsung, `2`=sudah diambil.
⚠️ **Perangkap**: `TaskManager.ReceiveOneTask(id)` (melalui
`GetCanReceivedMainList`/`GetCanReceivedList`) **tidak mengklaim di server** — hanya mengambil id dari daftar klien (pengiriman berjalan melalui referensi yang di-cache dan tidak memancarkan sinyal). Konfirmasi: tugas-tugas yang "diklaim" dengan cara ini tetap menunggu di server. Gunakan `DailyQuestGetAllReward`.
`TaskRewardGetDayAct` (`task.reward.get.day.act`) = milenium poin aktivitas — pengiriman terpisah pada panel yang sama.

---

## 10. UIManager

- `UIManager.Instance` (bukan `GetInstance`). Metode melalui
  `getmetatable(um).__index`: `GetWindow(name)` → win|nil,
  `DestroyWindow(name)`, `GetWindowConfig`.
- `_G.UIWindowNames` — enum nama→nama.
- Jendela **TERBUKA** = dict `um.windows` (nama → {Name, PrefabPath,
  State}). `um.windowsConfig` = terdaftar dalam sesi;
  `otherWindowStack`/`windowStack` = tumpukan internal.
- Modal "hadiah yang diambil" setelah klaim adalah **`UICommonRewardPopUp`**
  (97 referensi di lua — banyak tampilan membukanya). Nama lain yang pernah ditemukan:
  `UIPresentGetRewardView`, `UIGiftPackageRewardGet`, `UIRewardBox`,
  `*RewardGet`, `*ResultPanel`, `*PopUp`, `*Success*`.
- Menutup — UMUM menggunakan pola (daftar tetap tidak cukup):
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
- ⚠️ **Timing**: modal dibuka oleh RESPONS Async dari server ke `SendMessage` Anda — sebuah dismissal pada eksekusi yang sama dengan pengiriman berjalan SEBELUM popup ada (selalu menutup 0). Tutup sebagai langkah terpisah (~2s setelahnya atau di tick berikutnya).
- ⚠️ Rumah Sakit/perbaikan: `UI_SUBuildRepair`, `UIHospitalView`,
  `UIHospitalMainView` mengembalikan nil pada `otherWindows` bahkan dengan jendela terbuka — nama terdaftar sebenarnya tidak teridentifikasi. Tampilan hidup di `UIHospitalView` (`DOHospitalCure`) + `UIHospitalCtrl`. Untuk menemukan objek jendela, enumerasi `UIManager.Instance.otherWindows` dengan panel terbuka.
## 11. Pola dan Teknik

### Akses Metode

```lua
getmetatable(m).__index.NombreMetodo   -- metode di kelas
m:Metodo()                             -- ketika metode ada di instans
```

### Aturan Umum

- **int64**: uuid adalah integer Lua yang tepat (`math.type=='integer'`) —
  lewatkan langsung, jangan pernah reparse atau diformat.
- Iterasi aman: `for k,v in pairs(t or {})`.
- Cek keberadaan: `local ok,e = pcall(m.Metodo, m, args)` dan laporkan `e`.
- Hasil dari `SendMessage` (seq-id yang meningkat) **bukanlah** konfirmasi dari server — verifikasi efeknya dengan membaca manager.

### Sniffer Pesan (`_G.__sniff_log`)

Ketika pesan keluar tanpa error tetapi diabaikan oleh server, tangkap pengiriman
**real** dari UI dengan membungkus `SendMessage`:

```lua
_G.__sniff_log = {}
_G.__sniff_pat = 'march|formation|detect'   -- pola untuk dump mendalam
local orig = SFSNetwork.SendMessage
_G.__sniff_orig = orig
local function deep(x, d)                    -- dump rekursif
  if d<=0 or type(x)~='table' then return tostring(x):sub(1,22) end
  if x.ToLuaTable then                       -- SFSObject/SFSArray → tabel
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
SFSNetwork.SendMessage = function(md, ...)   -- Panggilan DOT! md = string nama
  local a = {...}
  pcall(function()
    local line = '1:'..tostring(md)
    for i,v in ipairs(a) do
      line = line..' '..(i+1)..':'..tostring(v):sub(1,160)
    end
    local L = _G.__sniff_log
    L[#L+1] = line
    if #L > 60 then table.remove(L,1) end
    if tostring(md):match(_G.__sniff_pat or '') then   -- dump mendalam
      local out = tostring(md)..' |'
      for i,v in ipairs(a) do out = out..i..':{'..deep(v,8)..'} ' end
      _G.__march_dump4 = (_G.__march_dump4 or '')..'\n'..out
    end
  end)
  return orig(md, ...)
end
```

1. Instal dengan `exec` (bertahan di `_G` meskipun Anda terputus sambungan).
2. Lakukan aksi secara manual di UI.
3. Baca: `exec "return table.concat(_G.__sniff_log,' | ')"` dan
   `exec "return _G.__march_dump4"` untuk dump mendalam.
4. Ubah filter mendalam secara dinamis:
   `exec "_G.__sniff_pat='queue|alliance'"` (atau `'.'` untuk semuanya).
**Kesalahan yang dipelajari (20-des):**
- `SendMessage` adalah **panggilan DOT**: tanda jadi `function(md, ...)` di mana `md` adalah
  string nama pesan — BUKAN `function(self, md, ...)` (self akan menjadi
  nama itu sendiri dan `md` akan tergeser → pemeriksaan `md==...`
  tidak pernah cocok).
- `{...}` di dalam `pcall(function() ... end)` adalah **kesalahan kompilasi**
  diam (`...` tidak melintasi fungsi bersarang) → `load()` gagal dan listener
  tidak merespon. Tangkap `local a={...}` SEBELUM pcall.
- `MsgDefines.X` **adalah string** (`'world.march.formation.new'`), bukan
  objek — dan beberapa nama tidak ada (`MsgDefines.GetDetectInfo`=nil
  meskipun pengirim `'get.detect.info'` berfungsi).
- `SFSObject`/`SFSArray` adalah kelas dengan `.New()`, `PutLong/PutInt/
  PutUtfString/PutSFSArray/PutSFSObject`, `AddSFSObject` dan `ToLuaTable()`
  untuk inspeksi (`PutLuaArray` TIDAK mengkonversi tabel bersarang — membuangnya;
  bangun sendiri dengan `New()`+`AddSFSObject`).
- Setiap pembungkus di atas `SendMessage` menangkap yang sebelumnya sebagai upvalue —
  `debug.getupvalue(func, n)` memungkinkan mengekstrak `orig` yang tersemayam dan
  membangun kembali string bersih (satu pembungkus → orig) tanpa reset.

Sebaliknya, `print` hanya sampai melalui saluran dbg selama ada agen yang
terlilit — karena itu buffer di `_G`. Dibersihkan saat permainan dimulai ulang.
Begitu pula cara `hospital.cure` ditangkap setelah ~15 format gagal.

### Sniffer input (`_G.__sniff_in`)

Simetris dengan sebelumnya tetapi pada **dispatcher input** — menangkap nama-nama pesan
yang didorong oleh server (untuk menemukan apa yang sesuai push untuk sebuah kejadian):

```lua
_G.__sniff_in = {buf={}, n=0}
local orig = SFSNetwork.HandleMessage
SFSNetwork.HandleMessage = function(...)
  local e = _G.__sniff_in
  e.n = e.n + 1
  e.buf[e.n] = tostring(select(1, ...))   -- arg1 = nama pesan
  if e.n > 300 then e.n = 0 end           -- melingkar
  return orig(...)
end
-- membaca: exec "return table.concat(_G.__sniff_in.buf,' ')"
```

Lalu lintas nyata yang diamati: `push.al.help.new`, `push.al.help.update.batch`,
`push.queue.*`, `push.building.info`, `user.res.syn.new.batch`,
`push.item.add`, `push.achievement.update`, `push.all.notice`…

### Hooks di handler push (reaksi berdasarkan kejadian)

Untuk bereaksi pada kejadian server tanpa polling: bungkus metode manajer yang
dipanggil oleh `*Message.HandleMessage` (nama terlihat di string dari `.luac` yang dekomilasi),
memanggil yang asli dan bertindak setelahnya:

```lua
local qdt = getmetatable(DataCenter.QueueDataManager).__index
local ofin = qdt.QueueFinishHandle
qdt.QueueFinishHandle = function(self, ...)
  local r = ofin(self, ...)        -- permainan memperbarui datanya terlebih dahulu
  pcall(_G.__queue_onchange)       -- logika kita, selalu pcall
  return r
end
```
Aturan: (1) hook berada di dalam tabel kelas → mempengaruhi semua instansiasi dan **bertahan di `_G` antara pemisahan** (permainanMembersihkannya saat memulai ulang; pasang ulang dengan flag `_G.__hook_vN`); (2) `pcall` selalu — kesalahan di dalamnya akan merusak handler permainan asli; (3) **dedup berdasarkan uuid** — status manajer tidak mencerminkan efek pesan yang dikirim hingga server membalas, sehingga tanpa dedup setiap push akan mengirim ulang; (4) respons `get.*` dari login **tidak** melewati handler ini — status pra-ada memerlukan pemindaian cadangan.