<p align="center">
  <img src="img/banner.jpeg" width="900" alt="lastz-companion">
</p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.fr.md">Français</a> · <a href="README.id.md">Indonesia</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.tr.md">Türkçe</a> · <b>Tiếng Việt</b> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

**Trợ lý đồng hành cho Last Z: Survival Shooter** — bot tự động hóa hằng ngày, công cụ quản lý liên minh và chatbot LLM chạy cục bộ. Mọi thứ hoạt động qua tiêm Lua trực tiếp vào tiến trình game: không click chuột, không macro, không OCR.

<sub>Dự án cộng đồng, không liên kết chính thức. *Last Z: Survival Shooter* là thương hiệu của nhà phát hành; không sử dụng tài nguyên của game.</sub>

🌐 **Trang tài liệu có bộ chọn ngôn ngữ**:
[tremolgraterol.github.io/lastz-companion](https://tremolgraterol.github.io/lastz-companion/)

> Tự động hóa game trực tuyến có thể vi phạm Điều khoản Dịch vụ (ToS).
> Tự chịu trách nhiệm khi sử dụng — dự án này nhằm **giảm thao tác lặp lại hằng ngày và giúp ban quản trị liên minh điều hành cộng đồng tốt hơn**.

[![Release](https://img.shields.io/github/v/release/tremolgraterol/lastz-companion?color=blue)](https://github.com/tremolgraterol/lastz-companion/releases/latest) [![Downloads](https://img.shields.io/github/downloads/tremolgraterol/lastz-companion/total?color=brightgreen)](https://github.com/tremolgraterol/lastz-companion/releases/latest)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)

---

## Tính năng chính

| | |
|---|---|
| **`daily`** | Chuỗi nhiệm vụ hằng ngày: cống hiến công nghệ, hỗ trợ đồng minh, thư (18 nhóm), nhiệm vụ, điểm năng động, quà liên minh, VIP, battle pass, PVE, thu tài nguyên & nhiên liệu, sự kiện radar |
| **`watch`** | Chạy nền 24/7: mỗi 45 giây hỗ trợ đồng minh · nhận radar xong · thư · quà · **chữa thương bệnh viện theo đợt** · **tự đóng cửa sổ phần thưởng** · **tin tức chính thức & gift code** · **cảnh báo bị tấn công** (thông báo Windows + âm báo). Hàng đợi phản ứng theo sự kiện (<1 giây) + quét dự phòng 60 giây |
| **`dashboard`** | Bảng điều khiển (`lastz-companion.exe`): **Status** (game, watch, liên minh, người chơi, online, VS hôm nay), **Activity** (online trực tiếp), **Reports** (Lực chiến, Tiêu diệt, Cống hiến tuần/ngày, HQ, Cấp bậc & VS với **chọn tuần ISO**, tìm kiếm, lọc farm và **Xuất CSV** từ `lastz.db`), **Logs** và **chuyển ngôn ngữ nhanh `🌐 EN / ES / Auto`** |
| **`chatbot`** | Theo dõi chat liên minh + phòng R4/R5; trả lời câu hỏi về game bằng LLM cục bộ (`LM Studio`, `game_knowledge.md`). Tự động đăng **tóm tắt VS mỗi ngày** |
| **`rank`** | Đủ 4 bảng xếp hạng liên minh (lực chiến, tiêu diệt, cống hiến ngày/tuần) + danh sách thành viên — **dữ liệu máy chủ chính xác không cần OCR**, tự lưu mỗi ~30 phút vào SQLite (`lastz.db`) |
| **`do`** | **Ngôn ngữ tự nhiên → Lua trong game.** LLM đọc tài liệu API nội bộ (`bot/game_api.md`), sinh mã và thực thi |
| **`presencia`** | Quan sát online: ai vào game lúc nào → bản đồ múi giờ và mức độ hoạt động của liên minh |

<p align="center">
  <img src="img/info.jpeg" width="760" alt="Tổng quan lastz-companion">
</p>

<p align="center">
  <img src="img/dashboard-status.png" width="760" alt="Bảng điều khiển lastz-companion">
</p>

## Bắt đầu nhanh

### 1. Bộ cài Windows (khuyên dùng — không cần Python)
1. Tải [`lastz-companion-setup.exe`](https://github.com/tremolgraterol/lastz-companion/releases/latest) (hoặc bản nén `lastz-companion.zip`) từ Release mới nhất.
2. Cài đặt và mở **lastz-companion** khi game (`Survival.exe`) đang chạy.
3. Đổi ngôn ngữ giao diện chỉ 1 cú nhấp ở góc trên (**`🌐 EN / ES / Auto`**) hoặc mở **Settings** bên dưới (chế độ chatbot, LLM, `heal_speedup`, `donate_gold_cap` mặc định **`0`** kim cương/ngày để an toàn cho F2P).

> **Chống virus/SmartScreen**: kỹ thuật tiêm tiến trình (Frida) đôi khi bị cảnh báo nhầm. Toàn bộ mã nguồn đều mở và có thể kiểm tra. Xem thêm tại [Wiki FAQ](https://github.com/tremolgraterol/lastz-companion/wiki/FAQ).

### 2. Chạy từ mã nguồn (Nhà phát triển)
Nhấp đúp [`install.bat`](install.bat) — tự cài Python (qua `winget` nếu thiếu) và `frida`:

```bash
pip install frida
cd bot
python -u lastz_agent.py daily        # chuỗi nhiệm vụ hằng ngày
python -u lastz_agent.py watch        # daemon tự động
python -u dashboard.py                # bảng điều khiển
```

## Tài liệu đầy đủ & Wiki

- [Wiki (hướng dẫn & FAQ)](https://github.com/tremolgraterol/lastz-companion/wiki/Home.vi)
- Tài liệu kỹ thuật: [README.md](README.md) (EN) · [README.es.md](README.es.md) (ES) · [`bot/game_api.md`](bot/game_api.md)

## Tác giả & Giấy phép

Dự án cộng đồng mã nguồn mở. Giấy phép: **MIT**.
