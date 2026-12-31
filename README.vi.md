<p align="center">
  <img src="img/banner.jpeg" width="900" alt="lastz-companion">
</p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.fr.md">Français</a> · <a href="README.id.md">Indonesia</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.tr.md">Türkçe</a> · <b>Tiếng Việt</b> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

**Trợ lý toàn diện cho Last Z: Survival Shooter** — bot tự động nhiệm vụ hằng ngày, công cụ quản lý liên minh, cố vấn công nghệ riêng tư, mô-đun Intel trinh sát máy chủ độc lập và chatbot LLM cục bộ. Tất cả hoạt động bằng tiêm Lua trực tiếp trong tiến trình game: không click chuột, không macro, không OCR.

<sub>Dự án cộng đồng không chính thức. *Last Z: Survival Shooter* là thương hiệu của nhà phát hành; không sử dụng tài nguyên game.</sub>

🌐 **Trang tài liệu hỗ trợ chuyển ngôn ngữ**:
[tremolgraterol.github.io/lastz-companion](https://tremolgraterol.github.io/lastz-companion/)

> Tự động hóa game trực tuyến có thể vi phạm Điều khoản Dịch vụ (ToS).
> Tự chịu trách nhiệm khi sử dụng — dự án này nhằm **giảm thao tác lặp lại mỗi ngày và hỗ trợ các sĩ quan liên minh (R4/R5) quản lý cộng đồng**.

[![Release](https://img.shields.io/github/v/release/tremolgraterol/lastz-companion?color=blue)](https://github.com/tremolgraterol/lastz-companion/releases/latest) [![Downloads](https://img.shields.io/github/downloads/tremolgraterol/lastz-companion/total?color=brightgreen)](https://github.com/tremolgraterol/lastz-companion/releases/latest)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)
[![PayPal](https://img.shields.io/badge/PayPal-Support-00457C?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/jagmediaserv)
[![Binance Pay](https://img.shields.io/badge/Binance_Pay-ID%20229027053-F0B90B?style=for-the-badge&logo=binance&logoColor=black)](https://app.binance.com/uni-qr/FNRs2Xz9)

---

## Tính năng chính

| | |
|---|---|
| **`daily`** | Chuỗi nhiệm vụ hằng ngày đầy đủ: quyên góp công nghệ, giúp đồng minh, nhận thư (18 nhóm), nhiệm vụ ngày, năng động, quà liên minh, VIP, battle pass, PVE, thu tài nguyên & nhiên liệu, sự kiện radar |
| **`watch`** | Dịch vụ nền 24/7: mỗi 45 giây tự giúp đồng minh · nhận radar xong · thư · quà · **chữa thương bệnh viện theo lô (~2 giờ)** · **tự đóng cửa sổ phần thưởng** · **tin tức chính thức & gift code** · **cảnh báo bị tấn công** (thông báo Windows + âm thanh). Hàng đợi phản ứng theo sự kiện (<1 giây) + quét dự phòng 60 giây |
| **`dashboard`** | Bảng điều khiển desktop (`lastz-companion.exe`, ghim `📌` & **chọn giao diện theo mùa `🎨 ❄ S2 Everfrost` / `Classic`**): **Status** (KPI liên minh `#hạng/N`, thanh **Đối đầu VS hôm nay** + Top 5, ô **Sức khỏe liên minh** + nhật ký trực tiếp), **Activity** (trạng thái online Hôm nay/Tuần/Tổng), **Reports** (bộ lọc KPI bấm trực tiếp gồm cả **Cựu thành viên**, `Score 0–100`, `ΔLực chiến`, `ΔTiêu diệt`, `Đóng góp`, `VS`, nhấp đúp mở **Thẻ chi tiết người chơi** & **Xuất CSV**), **Tech** (cố vấn riêng cho 21 nhánh nghiên cứu với **5 thẻ KPI lọc nhanh** & thanh tiến độ — không bao giờ gửi ra chat), **Intel** (trinh sát độc lập + sàng lọc đơn xin gia nhập), **Logs**, **About** và **Settings** |
| **`🛰 Intel`** | **Mô-đun tình báo tách biệt 100%** dùng [Last Z Radar API v1 chính thức](https://api.lastzradar.com/) (không Frida, không nối chat, bộ nhớ đệm SQLite riêng `intel_cache.db`, chạy cả khi tắt game): **Phân hạng đe dọa S2 (`S / A / B / C` + `★ Máy chủ của bạn`)**, bộ nhớ đệm lạnh 30 ngày & nút **`⚡ Competitive`** (tiết kiệm ~82% hạn mức), hồ sơ liên minh (phân bổ HQ, loại quân, 4 đội hình, tọa độ Hive, bản đồ trực tiếp) & **Sàng lọc ứng viên 3 nguồn (`🧾 Applies`, 100% chỉ đọc)** kèm chế độ **`⚡ Cache only (0 req)`** |
| **`chatbot`** | Theo dõi chat liên minh + phòng sĩ quan R4/R5; trả lời câu hỏi về game bằng LLM cục bộ (`LM Studio`, `game_knowledge.md`, đa ngôn ngữ kể cả không có dấu `?`). Tự động đăng **nhắc nhở VS hằng ngày** + báo cáo trực tiếp trên chat (`!duel`, `!vs`, `!report`, `!top`, `!nooutput`, `!loss`, `!inactive`, `!player <tên>`, `!cmds`) |
| **`rank`** | Đọc đủ 4 bảng xếp hạng liên minh (lực chiến, tiêu diệt, đóng góp ngày/tuần) + danh sách thành viên — **dữ liệu máy chủ chính xác không cần OCR**, tự động lưu mỗi ~30 phút vào SQLite (`ranking/lastz.db`) kèm **sao lưu tự động hằng tuần** (`ranking/backups/`) |
| **`do`** | **Ngôn ngữ tự nhiên → Lua trong game.** LLM đọc API nội bộ đã tài liệu hóa (`bot/game_api.md`), sinh mã và thực thi |

<p align="center">
  <img src="img/info.jpeg" width="760" alt="Tổng quan lastz-companion">
</p>

### Bảng điều khiển Desktop (Giao diện `❄ S2 Everfrost` & `Classic`)

<p align="center">
  <img src="img/dashboard-status.png" width="840" alt="Bảng điều khiển lastz-companion — Status">
</p>

| Reports (Lọc KPI · Score · Biến động · VS) | Cố vấn Tech (21 nhánh · KPI · Thanh tiến độ) |
| :---: | :---: |
| ![Reports](img/dashboard-reports.png) | ![Tech](img/dashboard-tech.png) |
| **Intel (Hạng S2 · Trinh sát · Đơn gia nhập)** | **Activity (Online trực tiếp · Giờ chơi)** |
| ![Intel](img/dashboard-intel.png) | ![Activity](img/dashboard-activity.png) |

<sub>Tất cả ảnh chụp màn hình sử dụng dữ liệu minh họa ẩn danh. Chuyển nhanh giữa <b>❄ S2 Everfrost</b> và <b>Classic</b> ngay trên thanh tiêu đề — có thể thêm giao diện mùa mới vào <code>img/themes/</code> mà không cần biên dịch lại.</sub>

## Bắt đầu nhanh

### 1. Bộ cài đặt Windows (khuyên dùng — không cần Python)
1. Tải [`lastz-companion-setup.exe`](https://github.com/tremolgraterol/lastz-companion/releases/latest) (hoặc bản nén `lastz-companion.zip`) từ Release mới nhất.
2. Cài đặt và mở **lastz-companion** khi game (`Survival.exe`) đang chạy. Các tệp `config.json` và `ranking/lastz.db` được giữ nguyên khi cập nhật.
3. Chọn ngôn ngữ (**`🌐 EN / ES / Auto`**) và giao diện (**`🎨 S2 Everfrost / Classic`**) ở thanh trên. Vào **Settings** để chỉnh chatbot, LLM, `heal_speedup`, `donate_gold_cap` (mặc định **`0`** kim cương/ngày cho người chơi F2P), **API Key Last Z Radar** (chỉ lưu cục bộ trong `config.local.json`), và **Sao lưu / Khôi phục SQLite**.

> **Antivirus/SmartScreen**: bản phát hành chính thức được **ký Authenticode qua SignPath**, nhưng cơ chế tiêm Frida đôi khi vẫn kích hoạt cảnh báo lần đầu. Toàn bộ mã nguồn đều mở và có thể kiểm tra. Xem thêm tại [FAQ Wiki](https://github.com/tremolgraterol/lastz-companion/wiki/FAQ).

### 2. Chạy từ mã nguồn (Dành cho lập trình viên)
Nhấp đúp [`install.bat`](install.bat) — tự động cài Python (qua `winget` nếu thiếu) và `frida`:

```bash
pip install frida
cd bot
python -u lastz_agent.py daily        # chạy toàn bộ nhiệm vụ ngày
python -u lastz_agent.py watch        # dịch vụ tự động 24/7
python -u dashboard.py                # mở bảng điều khiển
```

## Phương pháp tính Score (0–100) & Tóm tắt Intel

- **Điểm công bằng (`0–100`):** `Score = (Đầu ra × 0.85) + (Hoạt động hiệu quả × 0.15)` — tính theo phân vị loại trừ acc farm (VS tuần 25, Đóng góp tuần 22, `ΔTiêu diệt` 15, `ΔLực chiến` 10, Đóng góp ngày 8, VS 4 tuần 5) có **bảo vệ chiến tranh**; treo máy AFK không có đóng góp được `0` điểm.
- **Last Z Radar Intel (`🛰 Intel`):** tạo API key miễn phí tại `https://api.lastzradar.com/` (`1.000 req/ngày` miễn phí) và dán vào **🛰 Intel → 🔑 Key**. **`⚡ Competitive`** tiết kiệm ~82% hạn mức; **`🧾 Applies`** kiểm tra chéo ứng viên ở chế độ chỉ đọc (Game + Radar + `lastz.db`).

## Tài liệu đầy đủ & Wiki

- [Wiki (hướng dẫn & FAQ)](https://github.com/tremolgraterol/lastz-companion/wiki/Home.vi)
- Tài liệu kỹ thuật đầy đủ: [README.md](README.md) (EN) · [README.es.md](README.es.md) (ES) · [Architecture](docs/ARCHITECTURE.md) · [Intel](docs/INTEL.md) · [Chatbot & Score](docs/CHATBOT_AND_SCORING.md) · [CLI](docs/CLI_AND_AUTOMATION.md) · [`bot/game_api.md`](bot/game_api.md)

## Tác giả & Giấy phép

Dự án mã nguồn mở cộng đồng. Giấy phép: **GPL-3.0**.
