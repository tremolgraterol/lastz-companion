# Last Z — API Lua nội bộ

Tham chiếu bề mặt Lua của khách hàng để tự động hóa.
**Tất cả những gì được tài liệu hóa ở đây đều đã được xác minh trong trò chơi thực** — mọi tin nhắn và trường dữ liệu đều xuất phát từ một cuộc gọi thành công được quan sát hoặc lưu lượng truy cập thực tế được ghi lại.

> **Quy ước trạng thái:** ✅ đã xác minh trực tiếp · ⚠️ bộ phận/bẫy đã biết · ❌ không hoạt động

## Nội dung

- [1. Vận chuyển và sandbox](#1-vận-chuyển-và-sandbox)
- [2. Gửi tin nhắn đến máy chủ](#2-gửi-tin-nhắn-đến-máy-chủ)
- [3. Đồng minh](#3-đồng-minh)
- [4. Email V4](#4-email-v4)
- [5. Radar](#5-radar)
- [6. Bệnh viện](#6-bệnh-viện)
- [7. Chat](#7-chat)
- [8. Thành viên và bảng xếp hạng](#8-thành-viên-và-bảng-xếp-hạng)
- [9. Lời hứa hàng ngày](#9-lời-hứa-hàng-ngày)
- [10. UIManager](#10-uimanager)
- [11. Mẫu và kỹ thuật](#11-mẫu-và-kỹ-thuật)

---

## 1. Vận chuyển và sandbox

Mã được tiêm chạy như **chunk Lua 5.3 trên luồng chính** (UpdateBeat). Các quy tắc của sandbox:

| Quy tắc | Chi tiết |
|---------|----------|
| Trả về giá trị | Chunk phải kết thúc bằng `return <string>` — giá trị sẽ quay lại bộ điều phối |
| Lỗi | Luôn bao bọc các cuộc gọi đến dịch vụ/CS/managers trong `pcall` |
| `load` | ✅ tồn tại |
| `loadstring` | ❌ không tồn tại |
| `CS.System.IO.File.WriteAllText` | ❌ gây treo (bị xóa trong build AOT) — không thể ghi tệp từ Lua |

**Biến toàn cục hữu ích:** `DataCenter`, `SFSNetwork`, `MsgDefines`, `ChatInterface`,
`ChatManager2`, `UIManager`, `UIWindowNames`, `EventManager`, `SFSArray`,
`SFSObject`, `MailInternalGroup`, `DetectEventState`, `DetectEventTypeSpecial`,
`NewQueueType`.

---

## 2. Gửi tin nhắn đến máy chủ

```lua
local ok, err = pcall(SFSNetwork.SendMessage, MsgDefines.<NOMBRE>, <params...>)
```

- `params` là **vị trí** theo `OnCreate` của mỗi lớp tin nhắn.
- Nếu tin nhắn tự động tạo ra một `SFSArray` bên trong, hãy truyền **bảng Lua**, tuyệt đối không phải một `SFSArray` được xây dựng thủ công.
- Cũng chấp nhận **tên thô** của tin nhắn dưới dạng chuỗi (`'hospital.cure'`, `'queue.finish'`) — tương đương với mục nhập trong `MsgDefines` khi có sẵn.
- `pcall` trả về `true` nếu tin nhắn đã gửi — **không** đảm bảo rằng máy chủ đã xử lý nó (các từ chối là âm thầm). Luôn kiểm tra hiệu quả bằng cách đọc bộ quản lý tương ứng.
## 3. Liên minh

### 3.1 `AllianceScienceDataManager` — Đóng góp công nghệ

**Trạng thái**

| Trường hợp | Ý nghĩa |
|-------|-------------|
| `useNum` | Số lượt đóng góp còn lại hôm nay |
| `maxNum` | Giới hạn mỗi ngày (=20) |
| `recommendId` | Id của công nghệ được đánh dấu ★ bởi R4/R5 — chỉ vào `alScienceList[id].star==1` |
| `refreshTimeBlock` | 1080000 ms (~18 phút) — khoảng thời gian nạp lại mỗi lần |
| `timePoint` | Thời điểm của nhịp tick nạp lại tiếp theo |
| `alScienceList` | `id → {scienceId, curLevel, state, star, currentPro, needPro, resNum, research_consume}`; `state=1` đang nghiên cứu, `star=1` được đề xuất |

Ids: `2xx` = tab Đấu tranh · `1xx`/`3xx` = các tab khác.
`2060100` = **Bộ sửa chữa** (Đấu tranh — được đề xuất tháng 12/2026).

**Hành động** ✅ `SFSNetwork.SendMessage(MsgDefines.AlScienceDonate, sci.recommendId)`

**Hiệu ứng kinh tế** — đo lường trực tiếp:

| Hành động | `accPoint` (tiền cửa hàng) | `alliancePoint` (tổ chức liên minh) |
|--------|:---:|:---:|
| Đóng góp công nghệ | không đổi | tăng (+268k quan sát được) |
| Hỗ trợ đồng minh | không đổi | — |
| Mở quà tặng | **tăng** — nguồn duy nhất đã biết | — |

### 3.2 `AllianceHelpDataManager` — hỗ trợ

**Trạng thái**

| Trường hợp | Ý nghĩa |
|-------|-------------|
| `otherHelpInfoList` | `uuid → {helpId(GUID str), name, nowCount, maxCount, helpType, stats}` — những người bạn ĐỂ CÓ THỂ hỗ trợ |
| `myHelpInfoList` | Các yêu cầu của bạn — KHÔNG tự giúp được |
| `helpNum` | Số lượt hỗ trợ còn lại hôm nay |
| `todayHelpPoint` | Điểm hỗ trợ mỗi ngày (giới hạn 1000) |

**Hành động**

| Tin nhắn | Trạng thái | Ghi chú |
|---------|--------|------|
| `AllianceRenderHelp` + `helpId` | ✅ | Dòng chảy thực tế của nút — làm trống `otherHelpInfoList` |
| `getmetatable(m).__index.OnHelpAll(m)` | ✅ | Handler thực tế của nút "hỗ trợ tất cả" |
| `AlHelpAll` | ❌ | Tự động hỗ trợ cao cấp — không có hiệu quả mà không có thẻ hàng tháng |

### 3.3 `AllianceGiftDataManager` — quà tặng

| Trường hợp | Ý nghĩa |
|-------|-------------|
| `giftNum` | Quà tặng chưa mở |
| `giftInfoList`, `curLevel`, `curExp` | Chi tiết và tiến độ |

✅ `AllianceReceiveAllGift` — mở tất cả (`giftNum → 0`). **Nguồn của `accPoint`.**

### 3.4 `AllianceShopDataManager` — tiền cửa hàng

| Trường hợp | Ý nghĩa |
|-------|-------------|
| `accPoint` | Số dư riêng của tiền liên minh (ví dụ: khiên 8h = 810) |
| `alliancePoint` | Tổ chức điểm của liên minh |
| `allianceBagList` | Các vật phẩm bán (`id`, `price`) |

---
## 4. Thư Tin V4

⚠️ `MailDataManager.mailList` là **quá khứ** — để trống. Không sử dụng.

Thư tin nằm trong các **nhóm** (`_G.MailInternalGroup`):

| gid | Nhóm | gid | Nhóm |
|-----|-------|-----|-------|
| 1 | system | 10 | battle |
| 2 | report | 11 | blackKnight |
| 3 | gather | 12 | expedDuel |
| 4 | alliance | 13/14 | trucks |
| 5 | favor | 15 | Activity |
| 6 | scout | 16 | Season |
| 7/8 | resSupport | 17 | Recharge |
| 9 | monsterReward | 18 | DestroyBuild |

**Cấu trúc** — `DataCenter.MailFacade._groupManager:GetGroup(gid)` →
`g.mails`/`g.mailDict` (`uid → mail`); `mail.rewardStatus == 0` = chưa nhận.
`g.unreadCount` = tin nhắn chưa đọc (cửa ngõ rẻ tiền trước khi quét nặng).

**Nhận tất cả phần thưởng thực từ nút** ✅ (đã xác minh: 18 nhóm, 736 tin nhắn, 0 còn chờ):

```lua
local rm = DataCenter.MailFacade._rewardManager
local rmt = getmetatable(rm).__index
pcall(rmt.SetAllReward, rm, true)
for gid = 1, 18 do pcall(rmt.ReadAndRewardGroup, rm, gid) end
```

- Xử lý lô thủ công: `MailFacade._commandSender.SendRewardBatch(cs, {uid,...})`
- Làm mới danh sách: `MailGetMutiV4, 0, 50, '0'`
## 5. Radar

### `RadarCenterDataManager`

**Trạng thái** — `events` (`uuid → event`):

| Trường | Ý nghĩa |
|-------|-------------|
| `uuid` | int64 chính xác — truyền thẳng, không bao giờ phân giải lại |
| `eventId`, `pointId`, `relatedUuid` | Mã định danh |
| `state` | Xem enum bên dưới |
| `startTime`, `endTime` | Cửa sổ sự kiện |
| `rewardList` | Phần thưởng |
| `completeByHelper` | Hoàn thành bởi đồng minh |

`_G.DetectEventState`: `0`=đang diễn ra · `1`=FINISHED (có thể nhận thưởng) ·
`2`=REWARDED · `3`=EXPIRED · `4`=HIDDEN.

**Hành động**

| Tin nhắn | Trạng thái | Ghi chú |
|---------|--------|------|
| `BatchDetectEventRewardReceive` + `{uuid,...}` | ✅ | Bảng Lua các uuid — tin nhắn này tạo SFSArray |
| `DetectEventRewardReceive` + `uuid` | ✅ | Nhận thưởng riêng lẻ |
| `AutoFinishDetectEvent` | ❌ | Không có tác dụng (thẻ hàng tháng) |
| `DetectInfoGetMessage` | ✅ | Làm mới sự kiện |
| `detect.event.help.start`/`end` + `uuid` | ✅ | Hỗ trợ đồng minh (type=19), gửi cả hai tin nhắn liên tiếp |

`DetectEventTemplateManager.detectEventTemplateDic[eventId]` → `.type`:
`19`=hỗ trợ đồng minh · `21`=sự kiện thế giới (di chuyển) · `22`=NPC (di chuyển
target=47).

### 5.1 Di chuyển đến sự kiện radar — `world.march.formation.new` (sniffer)

Dữ liệu wire đầy đủ được bắt (luồng radar → sự kiện → "Đi" → "Tấn công" →
hình thành đội hình → "Di chuyển"):

```
world.march.formation.new <formationUuid> <target> <targetUid>
    '<srcPoint>;<dstPoint>' 0 -1 true <formationParam:SFSObject>
    789 -1 false -1 false 0
```

| Arg | Giá trị | Ghi chú |
|-----|-------|------|
| 1 `formationUuid` | int64 | đội hình đang di chuyển |
| 2 `target` | `2`=tài nguyên / `47`=NPC | `47`=ATTACK_NPC_CITY (type=22) |
| 3 `targetUid` | `0` / `e.relatedUuid` | relatedUuid của sự kiện radar |
| 4 `path` | `'342327;318316'` | `world_main_pos`;`sự kiện.pointId` |
| 8 `autoBackHome` | `true` | tự động trở về nhà |
| 9 `formationParam` | `SFSObject` | xem sơ đồ bên dưới |
| 10 `targetServer` | `789` | server của thế giới |

`formationParam` (dataHolder) — được xây dựng bằng `SFSObject.New()`:

```lua
fp:PutSFSArray('formations', <SFSArray gồm 3 dataHolder>)
fp:PutSFSArray('heroInfos',   <SFSArray của đội hình đang di chuyển>)
fp:PutLong('uuid',  formationUuid)
fp:PutLong('power', FormationUtil.GetFormationPowerByUuid(uuid))
```

Mỗi dataHolder của đội hình (cùng định dạng như
`user.save.formation.temp.hero`): `{heroInfos=<SFSArray của
{heroUuid=long,index=int}>, uuid=<long>, power=<long>}` — **heroInfos là NHÂN VẬT** (`{heroUuid, index}`), không phải lính đánh thuê. Lính đánh thuê không được gửi — server đã biết thành phần của đội hình đã lưu.

Dữ liệu: `ArmyFormationDataManager:GetOneArmyInfoByIndex(1..3)` →
`ArmyFormationInfo{uuid,index,heroes={heroUuid=index},soldiers={id=n},
state(0=free),ownerUid,overlordUuid,maxNum}`. Thành phố chính mình:
`LuaEntry.Player.world_main_pos` (int, e.g. 342327).

Helper được nạp: `_G.__march_send(fid, dstPoint, target, targetUid)` — chờ xác minh về một sự kiện 'Trận chiến' thực tế.

---
## 6. Bệnh viện

Định dạng được phát hiện bởi **sniffer của `SFSNetwork.SendMessage`** (xem [§11](#11-mẫu-và-kỹ-thuật)) — ~15 định dạng mù đã bị máy chủ bỏ qua im lặng trước khi bắt được định dạng thực tế.

### 6.1 Trạng thái — `DataCenter.HospitalManager`

| Trường/phương thức | Ý nghĩa |
|--------------------|---------|
| `IsHaveInjuredSolider()` | Có quân nhân bị thương trong bệnh viện |
| `GetHospitalCount()` / `GetHospitalMaxCount()` | Mức độ sử dụng / năng lực |
| `allHospital` | `armyId → {dead=đang chờ chữa, heal=đang điều trị}` |
| `CheckSendFinish()` | Có chu kỳ thu phí chưa hoàn thành? |
| `helpNum` | Số lượng hỗ trợ chưa gửi từ lô hiện tại |

### 6.2 Hàng đợi — `QueueDataManager:GetQueueByType(NewQueueType.Hospital)` (type=3)

| Trường | Ý nghĩa |
|--------|---------|
| `uuid` | **ID mà tin nhắn sử dụng** |
| `funcUuid` | ⚠️ Một UUID khác — KHÔNG nên dùng trong tin nhắn |
| `isHelped` | 0/1 — đã yêu cầu hỗ trợ liên minh cho hàng đợi này chưa |
| `IsEnd()` | Hàng đợi hoàn thành, đang chờ thu phí |
| `startTime`, `endTime` | Thời gian (~2h tự nhiên cho lô 100/32/42) |
| `state`, `qid`, `type` | Metadata của hàng đợi |

### 6.3 Lồng luồng thực tế (bắt được khi nhấn "Chữa" trong giao diện UI)

| # | Tin nhắn | Params | Hiệu ứng |
|---|----------|--------|----------|
| 1 | `hospital.cure` | `{arr={[armyId]=healNum,...}, gold=0}` | Thêm lô vào hàng — `arr` là **bản đồ id→num**, không phải mảng đối tượng |
| 2 | `al.call.help` | `q.uuid, 1, q.type, q.itemId` | Yêu cầu hỗ trợ liên minh cho hàng đợi |
| 3 | `queue.ccd.m.new` | `{isGold=0, qUUID=q.uuid, itemIDs='200241;6'}` | Tăng tốc hàng đợi bằng vật phẩm — ✅ được bot sử dụng |
| 4 | `queue.finish` | `{uuid=q.uuid}` | Thu phí hàng đợi hoàn thành |

**Con đường tốt nhất để yêu cầu hỗ trợ** (nút "tay nắm tay") ✅ —
`AllianceHelpDataManager.SendCallHelp(m, uuid, helpType, itemId)` qua
`getmetatable(m).__index`: tự động dispatch bên trong qua `AllianceHelpType`
(`Building=0, Queue=1, FIX_BUILDING=2, None=-1`) — đối với hàng đợi dùng
`q.uuid, 1, q.type…` để sửa tin nhắn thô `al.call.help` vốn chỉ dán cứng vào bệnh viện. Lặp lại `GetAllQueue()` với `state==2` và `isHelped==0`
(và `funcUuid ~= 0` — loại bỏ các khe trống).

⚠️ Tin nhắn thô `al.call.help`: `PutLong uuid, PutInt type(=1 Queue), PutInt qType, PutUtfString itemId` — `itemId` là TRƯỜNG CỦA HÀNG ĐỢI (`'107107;140;0'` với quân đội), không phải hằng số `'1;0'`.

⚠️ **Bẫy chính:** `uuid` ≠ `funcUuid`. Các tin nhắn 2-4 đều dùng `uuid`. Gửi `funcUuid` sẽ thất bại im lặng.

### 6.4 Push hàng đợi — phản ứng theo sự kiện

Các push hàng đợi đến qua `SFSNetwork.HandleMessage` →
`MsgDefines.<Tên>.HandleMessage` → phương thức của manager:

| Push | Handler trong `QueueDataManager` | Ý nghĩa |
|------|---------------------------------|---------|
| `push.queue.update` | `QueueFinishHandle` | Hàng đợi **hoàn thành** → chờ thu phí |
| `push.queue.add` | `UpdateQueueData` | Hàng đợi mới được tạo (xuất hiện với `isHelped=0`) |
| `push.queue.del` | `DeleteQueueByUuid` | Hàng đợi bị xóa (sau khi thu phí) |
`watch` cài đặt các hooks (`LUA_HOOK_QUEUES`, `_G.__qhook_v1`) bao bọc `QueueFinishHandle` và `UpdateQueueData` — sau khi gọi hàm gốc sẽ thực thi `__queue_onchange`: thu thập toàn bộ hàng đợi `IsEnd` (`queue.finish`), xếp hàng loạt bệnh viện và xin hỗ trợ cho các hàng đợi có `isHelped==0` (`SendCallHelp`). Chuỗi hoạt động hoàn chỉnh kết thúc→thu thập→khử độc→xin hỗ trợ trong <1s, không cần polling.

⚠️ **Dedup là điều kiện tiên quyết** (dùng `_G.__fin_sent`/`__help_sent` theo uuid): hàng đợi vẫn theo dõi `IsEnd`/`isHelped==0` cho đến khi server xử lý — nếu không có dedup, mỗi lần push sẽ gửi lại thông điệp. Trong các trường hợp không được hooks bảo vệ: các hàng đợi đã kết thúc **trước khi đăng nhập** sẽ nhận được qua phản hồi `get.*`, chứ không phải qua push — chúng được quét bởi cơ chế dự phòng (`LUA_WATCH_QUEUES`, mỗi 60s).

### 6.5 Lệnh

```bash
python -u lastz_agent.py heal
```

Logic (`LUA_HEAL`): thu thập hàng đợi nếu `IsEnd` → xây dựng mảng `arr` với các lô `{107207=100, 107107=32, 107007=42}` cho quân đoàn có `heal==0` → gửi `hospital.cure` → đọc lại hàng đợi và gửi `al.call.help`. Trong `watch`, chu kỳ này được kích hoạt bởi các hooks push (§6.4); cơ chế quét 60s chỉ là dự phòng. Nếu hàng đợi chạy không có `isHelped`, sẽ yêu cầu dù không có lô mới nào.

### 6.6 Tối ưu tốc độ hàng đợi — `queue.ccd.m.new` ✅ (sniffer)

Giao diện gửi `{isGold=0, qUUID=<uuid>, itemIDs='<id>;<n>'}` — mỗi lần gửi gồm một cặp id;n. Bot áp dụng cho quá trình chữa bệnh (`_G.__su_apply`, `LUA_SU_FN`): kho trong `ItemData.ItemInfos` (trường `count`), thời gian xử lý trên mỗi mặt hàng trong `ItemTemplateManager:GetItemTemplate(id).para1` (`'5;m'`, `'8;h'`, `'1;d'`) và **chủng loại trong `type2`**.

| type2 | Gia đình | Tên gọi |
|-------|----------|---------|
| 1 | 200200-207 | 1m→5d |
| 3 | 200230-235 | 1m→8h |
| 4 | 200240-246 | 1m→8h — **chữa bệnh** (đã kiểm chứng trực tiếp) |
| 6 | 200220-227 | 1m→5d |
| 7 | 200210-217 | 1m→5d |

⚠️ **Server TỪ CHỐI trong im lặng các type2 không áp dụng** cho hàng đợi (đã kiểm chứng: type2=3 trên hàng đợi bệnh viện = gửi thành công, hiệu quả bằng 0, mặt hàng nguyên vẹn). Chỉ sử dụng loại `type2` được sniffer nắm bắt cho từng loại hàng đợi.

Thuật toán tham lam: lớn→nhỏ, `floor(rest/sec)`, phần dư <90s không tiêu hao trừ khi mặt hàng nhỏ hơn đóng lại hàng đợi.
**Dedup `_G.__su_sent` theo `uuid→endTime`** (không chỉ theo uuid thuần túy): server giảm giá trị `endTime` sau mỗi mặt hàng, nên việc quét chỉ tái áp dụng khi trạng thái tiến triển — đánh dấu `true` sẽ khóa vĩnh viễn hàng đợi sau lần quét đầu tiên (lỗi ngày 20-t12: hàng đợi còn ~2h chưa bao giờ tăng tốc lại). Đánh dấu **TRƯỚC** khi gửi tránh tiêu hao kép trong khi chờ push. Cổng điều khiển: `heal_speedup` trong config.json (mặc định true). Đã kiểm chứng: 15 mặt hàng được tiêu thụ trong một lượt, `endTime` giảm -44 phút.

⚠️ **ItemInfos sử dụng chỉ số khe chứa nội bộ làm khóa, KHÔNG phải itemId** — `ItemInfos[200240]` trả về nil mặc dù mặt hàng tồn tại. Cần lặp vòng và đọc `info.itemId` + `info.count`. Các hàng đợi: từ điển thực tế là `QueueDataManager.queueDic` (`queueList` không tồn tại; cơ chế quét dùng `GetAllQueue()`).
**Nguồn** — `lua_all/slg/HospitalManager.luac`,
`net/HospitalCureMessage.luac` (`OnCreate` lặp lại `param` bằng cách dùng `pairs` →
`PutUtfString armyId` + `PutInt healNum` + `gold`/`hospitalType`/`itemIDs`),
`ui_other_5/UIHospitalView.luac` (`DOHospitalCure`, nút Chữa lành),
`ui_other_5/UIHospitalCtrl.luac`.

---

## 7. Trò chuyện

### `ChatInterface` / `ChatManager2`

**Đọc** ✅ `ChatInterface.getRoomData(rid).msgs` → `seqId`, `senderName`,
`msg`, `serverTime`.

**RoomIds**

| Phòng | Truy cập |
|------|--------|
| Đồng minh | `ChatInterface.getAllianceRoomId()` |
| Chỉ huy R4/R5 | `ChatManager2.Instance.Room.r4r5RoomId` |
| Khác | `countryRoomId`, `strongKingdomRoomId`, `crossServerRoomId`, `svsRoomId`, `seasonRoomId`, `momentRoomId`, `dragonRoomId` trong `ChatManager2.Instance.Room` |

**Gửi** ✅ (kiểm tra — trả về `true`):

```lua
local mgr = ChatInterface.getRoomMgr(rid)
local m = mgr:CreateChatMessage({})
m.msg = 'texto'  m.roomId = rid  m.media = ''
ChatManager2.Instance.Ctrl:OnChatSendMsg(m)
```

⚠️ KHÔNG sử dụng `EventManager:Broadcast` cho trò chuyện — các bộ phát chỉ tồn tại khi có giao diện người dùng (UI) đã đăng ký.

---

## 8. Thành viên và bảng xếp hạng

### `AllianceMemberDataManager`

`allianceMembers` (`uid → member`):

| Trường | Ý nghĩa |
|-------|-------------|
| `name`, `rank` (1–5) | Danh tính |
| `power`, `mainCityLv`, `armyKill` | Chỉ số |
| `online`, `offLineTime` | Hiện diện |
| `uid`, `curServerId`, `joinTime` | Mã định danh |

Khác: `r4orR5List` (số lượng), `alliancePositionDic`.

**Bảng xếp hạng đóng góp** ✅ — `DailyAllianceDonaterRank` /
`WeekAllianceDonaterRank` → cập nhật xuống `donaterRankList`.
## 9. Claims diarios

Tất cả ✅ đều gửi bằng `SFSNetwork.SendMessage(MsgDefines.X)` không kèm tham số:

| Tin nhắn | Quyền lợi |
|---|---|
| `DailyQuestGetAllReward` | Nhiệm vụ hàng ngày |
| `TaskRewardGetDayAct` | Điểm hoạt động |
| `VipGetEveryDayReward` | Quà VIP hàng ngày |
| `ReceiveBattlePassAllReward` | Danh sách cấp battle pass |
| `PveTaskRewardGetAll` | Phần thưởng PVE |

**Trạng thái liên quan:**

- `VIPManager.vipinfo` → `everyDayReward` (1=hiện có), `vipLv`
- `DailyTaskManager` → `dailyQuestTasks`, `DailyQuestGetAllTaskReward`
- `TaskManager` → `GetCanReceivedMainList()`, `GetCanReceivedList` (state=1)
- `BuildManager:UseNewResBatchCollect()` → bool — thu gom bong bóng ✅
- `ItemManager`, `ArenaManager`, `HeroBountyDataManager`
  (`StartHeroBountyTask`), `MonthCardNewManager`

### 9.0 Phần thưởng thu gom — `gather.collect.reward` ✅ (sniffer)

Các lần đi dạo thu gom đã kết thúc sẽ tích lũy phần thưởng có thể yêu cầu.
Giao diện người dùng gửi `gather.collect.reward <array-lua các uuid>` (một lệnh gửi tất cả số dư—bắt được với 33 uuid).

Nguồn: `CollectRewardDataManager.collectRewardList` (`uuid → obj`).
Yêu cầu: uuids trong danh sách → gửi kèm mảng.

```lua
local gu = {}
for u in pairs(DataCenter.CollectRewardDataManager.collectRewardList or {}) do
  gu[#gu+1] = u
end
if #gu > 0 then
  SFSNetwork.SendMessage('gather.collect.reward', gu)
end
```

Watch sẽ thu tiền mỗi 45s (phát `gather`). Cũng bắt được:
`add.like <playerUid> <loại>` (thích trên hồ sơ—không tự động hóa,
không có gate rõ ràng cho hàng ngày).

### 9.1 Nhiên liệu/kỹ năng hiệu ứng anh hùng — `HeroEffectSkillManager` ✅

Bắt được bằng sniffer khi nhấp bong bóng lên công trình:
`use.hero.effect.skill <effectId> <num>` (ví dụ: `30301 100.0` = nhiên liệu).

| Trường của `dataDict[effectId]` | Ý nghĩa |
|---|---|
| `heroId`, `skillId` | Anh hùng chủ nhân và kỹ năng của họ |
| `num` | Số lượng có thể yêu cầu — **num>0 = có quyền lợi chưa yêu cầu** |
| `rest` (`GetRestNum`) | Lần sử dụng còn lại |
| `time` | Thời gian đóng dấu lần cuối sử dụng |
| `costNum` | Luôn là `INT_MAX` (không có chi phí thực tế) |

```lua
local m = DataCenter.HeroEffectSkillManager
for id, d in pairs(m.dataDict) do
  if m:CanUse(id) and (tonumber(d.num) or 0) > 0 then
    pcall(function() m:Use(id) end)   -- kiểm tra kho + chỉ gửi nếu thỏa
  end
end
```

⚠️ `num=0` với `CanUse=true` = buff đã kích hoạt — `m:Use` vẫn gửi nhưng server bỏ qua (rest không giảm). Lọc theo `num>0` hoặc watch sẽ spam các lệnh rỗng mỗi tick.

### 9.2 Nhiệm vụ — nút "Yêu cầu tất cả" ✅ (sniffer)

Nhấp vào nút thực sự sẽ gửi **`DailyQuestGetAllReward`**
(`receive.daily.task.and.stage.reward`) — bao phủ nhiệm vụ hàng ngày VÀ phần thưởng stage trong một lệnh gửi, không kèm tham số. Server phản hồi bằng `push.task.complete`, `push.achievement.update` và các phần thưởng.

Gate địa phương (không bắn mù quáng):
`DailyTaskManager.dailyQuestTasks` → `state==1` = có thể yêu cầu,
`0`=đang diễn ra, `2`=đã thu tiền.
⚠️ **Bẫy**: `TaskManager.ReceiveOneTask(id)` (thông qua `GetCanReceivedMainList`/`GetCanReceivedList`) **không lấy hàng trên server** — chỉ lấy id từ danh sách phía khách hàng (phía gửi đi thông qua một tham chiếu được lưu cache, không sinh ra sự kiện). Đã xác nhận: các nhiệm vụ "đã lấy hàng" theo cách này vẫn đang ở trạng thái chờ trên server. Sử dụng `DailyQuestGetAllReward`.
`TaskRewardGetDayAct` (`task.reward.get.day.act`) = mốc điểm hoạt động — gửi riêng trên cùng một bảng điều khiển.

---

## 10. UIManager

- `UIManager.Instance` (không phải `GetInstance`). Các phương thức truy cập thông qua `getmetatable(um).__index`: `GetWindow(name)` → win|nil, `DestroyWindow(name)`, `GetWindowConfig`.
- `_G.UIWindowNames` — enum ánh xạ tên→tên.
- Cửa sổ **ĐANG MỞ** = từ điển `um.windows` (Tên → {Name, PrefabPath, State}). `um.windowsConfig` = các cửa sổ đã đăng ký trong phiên; `otherWindowStack`/`windowStack` = các ngăn xếp nội bộ.
- Hộp thoại thông báo "đã nhận phần thưởng" sau khi lấy hàng là **`UICommonRewardPopUp`** (97 điểm tham chiếu trong lua — rất nhiều giao diện mở ra hộp này). Các tên khác đã được quan sát thấy: `UIPresentGetRewardView`, `UIGiftPackageRewardGet`, `UIRewardBox`, `*RewardGet`, `*ResultPanel`, `*PopUp`, `*Success*`.
- Đóng cửa sổ — DUNG HÒA theo mẫu (danh sách cố định không thể bao quát hết):
  ```lua
  local keep = {UIAlarm=1, UINoticeTips=1, MainUI_SU=1, -- + cơ bản UI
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
- ⚠️ **Thời điểm**: hộp thoại này được mở bởi PHẢN HỒI ASYNC của server đối với `SendMessage` của bạn — việc đóng (dismiss) trong cùng hàm thực thi với các lệnh gửi đi sẽ XẢY RA TRƯỚC khi popup tồn tại (luôn đóng 0 cửa sổ). Hãy đóng nó như một bước riêng biệt (~2 giây sau đó hoặc trong tick tiếp theo).
- ⚠️ Bệnh viện/sửa chữa: `UI_SUBuildRepair`, `UIHospitalView`, `UIHospitalMainView` trả về nil trong `otherWindows` ngay cả khi cửa sổ đang mở — tên đăng ký thực tế không được xác định. Giao diện sống trong `UIHospitalView` (`DOHospitalCure`) + `UIHospitalCtrl`. Để tìm đối tượng cửa sổ, hãy liệt kê `UIManager.Instance.otherWindows` với bảng điều khiển đang mở.
## 11. Mẫu và kỹ thuật

### Truy cập phương thức

```lua
getmetatable(m).__index.NombreMetodo   -- phương thức trong lớp
m:Metodo()                             -- khi phương thức nằm trong instance
```

### Quy tắc chung

- **int64**: các uuid là số nguyên chính xác của Lua (`math.type=='integer'`) —
  hãy truyền đi trực tiếp, tuyệt đối không cần phân tích lại hay định dạng.
- Lặp an toàn: `for k,v in pairs(t or {})`.
- Kiểm tra sự tồn tại: `local ok,e = pcall(m.Metodo, m, args)` và báo cáo `e`.
- Giá trị trả về của `SendMessage` (tăng dần seq-id) **không** là xác nhận từ server — hãy xác minh hiệu ứng bằng cách đọc qua manager.

### Sniffer thông điệp (`_G.__sniff_log`)

Khi một tin nhắn được gửi đi không có lỗi nhưng server bỏ qua, hãy bắt giữ
phép gửi **thực tế** của UI bằng cách bao bọc `SendMessage`:

```lua
_G.__sniff_log = {}
_G.__sniff_pat = 'march|formation|detect'   -- mẫu cho việc dump sâu
local orig = SFSNetwork.SendMessage
_G.__sniff_orig = orig
local function deep(x, d)                    -- dump đệ quy
  if d<=0 or type(x)~='table' then return tostring(x):sub(1,22) end
  if x.ToLuaTable then                       -- SFSObject/SFSArray → bảng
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
SFSNetwork.SendMessage = function(md, ...)   -- Gọi DOT! md = chuỗi tên
  local a = {...}
  pcall(function()
    local line = '1:'..tostring(md)
    for i,v in ipairs(a) do
      line = line..' '..(i+1)..':'..tostring(v):sub(1,160)
    end
    local L = _G.__sniff_log
    L[#L+1] = line
    if #L > 60 then table.remove(L,1) end
    if tostring(md):match(_G.__sniff_pat or '') then   -- dump sâu
      local out = tostring(md)..' |'
      for i,v in ipairs(a) do out = out..i..':{'..deep(v,8)..'} ' end
      _G.__march_dump4 = (_G.__march_dump4 or '')..'\n'..out
    end
  end)
  return orig(md, ...)
end
```

1. Cài đặt bằng `exec` (bền trong `_G` ngay cả khi bạn ngắt kết nối).
2. Thực hiện thao tác bằng tay trên giao diện người dùng (UI).
3. Đọc: `exec "return table.concat(_G.__sniff_log,' | ')"` và
   `exec "return _G.__march_dump4"` cho việc dump sâu.
4. Thay đổi bộ lọc sâu ngay lập tức:
   `exec "_G.__sniff_pat='queue|alliance'"` (hoặc `'.'` để tất cả).
**Bẫy đã học (20-tháng Chạp):**
- `SendMessage` là **tham chiếu DOT-call**: ký hiệu `function(md, ...)` trong đó `md` là chuỗi tên tin nhắn — KHÔNG phải `function(self, md, ...)` (nếu dùng `self` sẽ trở thành chính tên nó và `md` bị lệch → các kiểm tra `md==...` không bao giờ khớp).
- `{...}` bên trong `pcall(function() ... end)` là **lỗi biên dịch** im lặng (`...` không vượt qua hàm lồng nhau) → `load()` thất bại và listener không phản hồi. Hãy bắt giữ `local a={...}` TRƯỚC khi gọi pcall.
- Các `MsgDefines.X` là **chuỗi** (`'world.march.formation.new'`), không phải đối tượng — và nhiều tên không tồn tại (`MsgDefines.GetDetectInfo`=nil mặc dù gửi `'get.detect.info'` vẫn hoạt động).
- `SFSObject`/`SFSArray` là các lớp với `.New()`, `PutLong/PutInt/ PutUtfString/PutSFSArray/PutSFSObject`, `AddSFSObject` và `ToLuaTable()` để kiểm tra (`PutLuaArray` KHÔNG chuyển đổi bảng lồng nhau — nó bỏ qua; hãy xây dựng thủ công bằng `New()`+`AddSFSObject`).
- Mỗi lớp bao quanh `SendMessage` đều bắt giữ lớp trước đó làm upvalue — `debug.getupvalue(func, n)` cho phép trích xuất `orig` bị chôn và tái tạo chuỗi sạch (một wrapper → orig) mà không cần khởi động lại.

Trong khi đó, các lệnh `print` chỉ hiển thị qua kênh dbg khi có một agent đang attach — do đó buffer trong `_G`. Nó được xóa khi khởi động lại game. Nhờ vậy mới bắt được `hospital.cure` sau ~15 lần định dạng thất bại.

### Trình phân tích lưu lượng tin nhắn đầu vào (`_G.__sniff_in`)

Đối xứng với cái trước nhưng áp dụng lên **bộ phân phối đầu vào** — bắt giữ các tên tin nhắn mà server đẩy (để phát hiện sự tương ứng giữa một push và một sự kiện):

```lua
_G.__sniff_in = {buf={}, n=0}
local orig = SFSNetwork.HandleMessage
SFSNetwork.HandleMessage = function(...)
  local e = _G.__sniff_in
  e.n = e.n + 1
  e.buf[e.n] = tostring(select(1, ...))   -- arg1 = tên tin nhắn
  if e.n > 300 then e.n = 0 end           // vòng lặp
  return orig(...)
end
-- đọc: exec "return table.concat(_G.__sniff_in.buf,' ')"
```

Lưu lượng thực tế quan sát được: `push.al.help.new`, `push.al.help.update.batch`, `push.queue.*`, `push.building.info`, `user.res.syn.new.batch`, `push.item.add`, `push.achievement.update`, `push.all.notice`…

### Hooks trong các handler push (phản ứng theo sự kiện)

Để phản ứng với sự kiện của server mà không cần polling: bao quanh phương thức của manager mà `*Message.HandleMessage` gọi (tên hiển thị trong chuỗi của `.luac` đã giải mã), gọi hàm gốc và thực hiện hành động sau đó:

```lua
local qdt = getmetatable(DataCenter.QueueDataManager).__index
local ofin = qdt.QueueFinishHandle
qdt.QueueFinishHandle = function(self, ...)
  local r = ofin(self, ...)        // game cập nhật dữ liệu của nó trước
  pcall(_G.__queue_onchange)       // logic của chúng ta, luôn dùng pcall
  return r
end
```
Quy tắc: (1) hook nằm trong bảng lớp → ảnh hưởng đến tất cả các instance và **bền vững trong `_G` giữa các lần detach** (trò chơi sẽ xóa sạch khi khởi động lại; cần cài đặt lại bằng cờ `_G.__hook_vN`); (2) luôn dùng `pcall` — một lỗi bên trong sẽ phá vỡ bộ xử lý thực tế của trò chơi; (3) **bản sao theo UUID** — trạng thái của manager không phản ánh hiệu ứng của tin nhắn đã gửi cho đến khi server phản hồi, nên nếu không có cơ chế dedup mỗi lần push sẽ bị gửi lại; (4) các phản hồi `get.*` của quá trình đăng nhập **không** được chuyển qua các bộ xử lý này — một trạng thái tồn tại trước đó cần quét dự phòng.