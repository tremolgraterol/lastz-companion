<p align="center">
  <img src="img/banner.jpeg" width="900" alt="lastz-companion">
</p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.fr.md">Français</a> · <a href="README.id.md">Indonesia</a> · <a href="README.ja.md">日本語</a> · <b>한국어</b> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

**Last Z: Survival Shooter를 위한 코파일럿** — 일일 루틴 봇, 연맹 관리 도구, 로컬 LLM 챗봇. 게임 프로세스 내부의 실시간 Lua 인젝션으로 동작하며 클릭·매크로·OCR이 필요 없습니다.

<sub>팬 프로젝트(비공식). *Last Z: Survival Shooter*는 퍼블리셔의 상표이며 게임 에셋은 사용되지 않습니다.</sub>

🌐 **언어 전환 지원 문서 사이트**:
[tremolgraterol.github.io/lastz-companion](https://tremolgraterol.github.io/lastz-companion/)

> 온라인 게임 자동화는 서비스 이용약관(ToS)에 위배될 수 있습니다.
> 사용 책임은 본인에게 있으며, 본 프로젝트는 **반복적인 일일 클릭을 줄이고 연맹 임원진의 커뮤니티 운영을 돕기 위해** 제작되었습니다.

[![Release](https://img.shields.io/github/v/release/tremolgraterol/lastz-companion?color=blue)](https://github.com/tremolgraterol/lastz-companion/releases/latest) [![Downloads](https://img.shields.io/github/downloads/tremolgraterol/lastz-companion/total?color=brightgreen)](https://github.com/tremolgraterol/lastz-companion/releases/latest)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)

---

## 주요 기능

| | |
|---|---|
| **`daily`** | 전체 일일 루틴: 기술 기부, 연맹 지원, 우편(18개 그룹), 퀘스트, 활동도, 연맹 선물, VIP, 배틀패스, PVE, 자원 및 연료 수확, 레이더 이벤트 |
| **`watch`** | 24/7 데몬: 45초마다 지원 · 완료된 레이더 · 우편 · 선물 · **병원 분할 치료** · **보상 팝업 자동 닫기** · **공식 소식 & 기프트 코드** · **공격 경보** (Windows 알림 + 경고음). 이벤트 기반 대기열(<1초) + 60초 보조 점검 |
| **`dashboard`** | 데스크톱 패널 (`lastz-companion.exe`): **Status** (게임, watch, 연맹, 플레이어, 접속자, 오늘의 VS), **Activity** (실시간 접속), **Reports** (전투력, 처치수, 주간/일간 기여도, HQ, 등급, VS를 **ISO 주차 선택기**·검색·팜 제외·**CSV 내보내기**와 함께 `lastz.db`에서 조회), **Logs**, 상단 **빠른 언어 전환 `🌐 EN / ES / Auto`** |
| **`chatbot`** | 연맹 채팅 + R4/R5 임원방 감시; 로컬 LLM (`LM Studio`, `game_knowledge.md`)으로 게임 질문에 답변. 매일 **VS 브리핑** 자동 게시 |
| **`rank`** | 연맹 랭킹 4종(전투력, 처치수, 일간/주간 기여도) + 명단 — **OCR 없는 정확한 서버 데이터**, 약 30분마다 SQLite(`lastz.db`)에 자동 저장 |
| **`do`** | **자연어 → 게임 내 Lua 실행.** LLM이 문서화된 내부 API(`bot/game_api.md`)를 읽어 코드를 생성하고 실행 |
| **`presencia`** | 접속 관찰기: 누가 언제 접속하는지 기록 → 연맹 시간대 분포 및 활동 분석 |

<p align="center">
  <img src="img/info.jpeg" width="760" alt="lastz-companion 요약">
</p>

<p align="center">
  <img src="img/dashboard-status.png" width="760" alt="lastz-companion 대시보드">
</p>

## 빠른 시작

### 1. Windows 설치 프로그램 (권장 — Python 불필요)
1. 최신 릴리스에서 [`lastz-companion-setup.exe`](https://github.com/tremolgraterol/lastz-companion/releases/latest) (또는 무설치 `lastz-companion.zip`)을 다운로드합니다.
2. 설치 후 게임(`Survival.exe`)이 실행된 상태에서 **lastz-companion**을 엽니다.
3. 상단의 **`🌐 EN / ES / Auto`**로 UI 언어를 바로 변경하고, 하단 **Settings**에서 챗봇 모드, LLM, `heal_speedup`, `donate_gold_cap`(무과금 안전을 위해 기본값 **`0`** 다이아/일)을 조정할 수 있습니다.

> **백신/SmartScreen 경고**: Frida 프로세스 인젝션은 휴리스틱 경고를 유발할 수 있습니다. 모든 코드는 오픈소스이며 감사 가능합니다. 자세한 내용은 [Wiki FAQ](https://github.com/tremolgraterol/lastz-companion/wiki/FAQ)를 참고하세요.

### 2. 소스에서 실행 (개발자용)
[`install.bat`](install.bat)을 더블클릭하면 Python(`winget` 자동 설치)과 `frida`를 설치합니다:

```bash
pip install frida
cd bot
python -u lastz_agent.py daily        # 일일 루틴
python -u lastz_agent.py watch        # 자율 데몬
python -u dashboard.py                # 시각 패널
```

## 전체 문서 및 Wiki

- [Wiki (한국어 홈 & FAQ)](https://github.com/tremolgraterol/lastz-companion/wiki/Home.ko)
- 기술 문서: [README.md](README.md) (EN) · [README.es.md](README.es.md) (ES) · [`bot/game_api.md`](bot/game_api.md)

## 제작자 & 라이선스

오픈소스 커뮤니티 프로젝트. 라이선스: **MIT**.
