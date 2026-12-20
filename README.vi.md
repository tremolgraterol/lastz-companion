<p align="center"><img src="img/banner.jpeg" alt="lastz-companion" width="900"></p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.fr.md">Français</a> · <a href="README.id.md">Indonesia</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.tr.md">Türkçe</a> · <b>Tiếng Việt</b> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

> **Dự án fan-made — không liên kết với Florere Game.** Last Z® là thương
> hiệu của chủ sở hữu. Repo không dùng tài nguyên nào của game.

**Bot cho Last Z: Survival Shooter** chạy trên PC cùng client game
(Windows). Tự động hóa routine hằng ngày, trả lời câu hỏi trong chat liên
minh và đăng tin tức chính thức — 24/7.

🌐 [English](README.md) · [Español](README.es.md) ·
[Português](README.pt.md) · **Tiếng Việt** · [Türkçe](README.tr.md) ·
[Bahasa Indonesia](README.id.md) · [Deutsch](README.de.md) ·
[Français](README.fr.md) · [Русский](README.ru.md) ·
[한국어](README.ko.md) · [](README.ja.md) · [](README.zh-CN.md)

## Chức năng

| Lệnh | Mô tả |
|------|-------|
| **`daily`** | Routine đầy đủ: donate tech, help liên minh, thư, nhiệm vụ, VIP, battle pass, radar, thu tài nguyên + nhiên liệu |
| **`watch`** | Daemon tự động — chạy khi game mở: help thành viên, nhận thưởng, chữa hospital, đóng popup |
| **Chatbot** | Trả lời câu hỏi game trong chat liên minh (`auto` tự trả lời / `suggest` gợi ý / `off`) |
| **Tin tức** | Đăng tin chính thức + gift code lên bảng thông báo liên minh ~8 phút/lần |
| **VS briefing** | Nhắc điểm VS Duel hằng ngày trên bảng thông báo |
| **`status`/`donate`/`helpall`/`mail`/`radar`/`heal`/`gift`** | Lệnh riêng lẻ |
| **`say`/`chat`** | Đọc và gửi tin nhắn chat liên minh |

## Cài đặt (1 cú click)

**Yêu cầu**: Windows 10/11 + client game (Survival.exe) đang mở.

1. Tải ZIP: nút xanh **Code → Download ZIP** ở trang này, rồi giải nén
2. **Click đúp** vào `install.bat` — nó tự cài Python nếu thiếu (qua
   `winget`, không cần thao tác), cài dependencies và hỏi có muốn khởi
   động cùng Windows không
3. Xong — với game đang mở, thử:

```bash
cd bot
python -u lastz_agent.py daily    # routine đầy đủ
python -u lastz_agent.py watch    # daemon tự động
python -u auto_bot.py             # hoặc: canh game rồi chạy watch luôn
```

**Lưu ý**: khi cửa sổ đen hiện "Press any key" / "Presiona una tecla" —
đó chỉ là dừng màn hình, **bấm phím bất kỳ** (Enter/phím cách) để tiếp
tục. Không phải nhập key/mật khẩu!

## Chạy 24/7

```
Windows bật → auto_bot.py canh Survival.exe mỗi 10s
  game mở   → chạy watch (claims 45s + chat 15s + queue + hospital)
  game tắt  → dừng watch, tiếp tục canh
log: %TEMP%\lastz_auto_bot.log
```

Nếu bot không chạy: click đúp `bot\auto_bot.bat`.

## Tài liệu đầy đủ

Chi tiết kỹ thuật (API nội bộ, lệnh nâng cao, pipeline ranking):
[README.md](README.md) (tiếng Anh) · [README.es.md](README.es.md)
(tiếng Tây Ban Nha).

## Tác giả

<p align="left"><img src="img/perfil.png" alt="Tr3w0L" width="160"></p>

**Tr3w0L** — R4 liên minh OMEGA, zone #789. Dự án của cộng đồng, cho
cộng đồng.
