<p align="center"><img src="img/banner.jpeg" alt="lastz-companion" width="900"></p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.fr.md">Français</a> · <a href="README.id.md">Indonesia</a> · <a href="README.ja.md">日本語</a> · <b>한국어</b> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

> **팬 프로젝트 — Florere Game과 무관합니다.** Last Z®는 소유자의 등록
> 상표입니다. 이 저장소는 게임 에셋을 사용하지 않습니다.

**Last Z: Survival Shooter용 봇** — 게임 클라이언트(Windows)와 함께
PC에서 실행됩니다. 일일 루틴을 자동화하고, 연맹 채팅에서 질문에 답하며,
공식 소식을 게시합니다 — 24/7.

🌐 [English](README.md) · [Español](README.es.md) ·
[Português](README.pt.md) · [Tiếng Việt](README.vi.md) ·
[Türkçe](README.tr.md) · [Bahasa Indonesia](README.id.md) ·
[Deutsch](README.de.md) · [Français](README.fr.md) ·
[Русский](README.ru.md) · **한국어** · [](README.ja.md) ·
[](README.zh-CN.md)

## 기능

| 명령어 | 설명 |
|--------|------|
| **`daily`** | 전체 루틴: 테크 기부, 연맹 지원, 우편, 퀘스트, VIP, 배틀패스, 레이더, 자원 + 연료 수집 |
| **`watch`** | 자율 데몬 — 게임이 열려 있는 동안 실행: 멤버 지원, 보상 수령, 병원 치료, 팝업 닫기 |
| **챗봇** | 연맹 채팅에서 게임 질문에 답변 (`auto` 자동 답변 / `suggest` 제안 / `off`) |
| **뉴스** | 공식 공지 + 기프트 코드를 연맹 게시판에 ~8분마다 게시 |
| **VS 브리핑** | 매일 VS Duel 알림을 게시판에 |
| **`status`/`donate`/`helpall`/`mail`/`radar`/`heal`/`gift`** | 개별 명령어 |
| **`say`/`chat`** | 연맹 채팅 읽기 및 메시지 보내기 |

## 설치 (원클릭)

**필요**: Windows 10/11 + 실행 중인 게임 클라이언트 (Survival.exe).

1. ZIP 다운로드: 이 페이지의 초록색 **Code → Download ZIP** 버튼, 압축 해제
2. `install.bat` **더블클릭** — Python이 없으면 자동 설치(`winget`,
   조작 불필요), 의존성 설치 후 Windows 자동 시작 여부를 물음
3. 완료 — 게임이 열린 상태에서 테스트:

```bash
cd bot
python -u lastz_agent.py daily    # 전체 루틴
python -u lastz_agent.py watch    # 자율 데몬
python -u auto_bot.py             # 또는: 게임 감시 후 watch 자동 실행
```

## 24/7 동작

```
Windows 부팅 → auto_bot.py가 10초마다 Survival.exe 검색
  게임 실행 → watch 시작 (수령 45초 + 채팅 15초 + 큐 + 병원)
  게임 종료 → watch 정지, 감시는 계속
로그: %TEMP%\lastz_auto_bot.log
```

봇이 안 돌면: `bot\auto_bot.bat` 더블클릭.

## 전체 문서

기술 상세 (게임 내부 API, 고급 명령어, 랭킹 파이프라인):
[README.md](README.md) (영어) · [README.es.md](README.es.md)
(스페인어).

## 제작자

<p align="left"><img src="img/perfil.png" alt="Tr3w0L" width="160"></p>

**Tr3w0L** — OMEGA 연맹 R4, zone #789. 커뮤니티가, 커뮤니티를 위해.
