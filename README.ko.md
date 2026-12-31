<p align="center">
  <img src="img/banner.jpeg" width="900" alt="lastz-companion">
</p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.fr.md">Français</a> · <a href="README.id.md">Indonesia</a> · <a href="README.ja.md">日本語</a> · <b>한국어</b> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

**Last Z: Survival Shooter 전용 올인원 코파일럿** — 일일 루틴 자동화 봇, 연맹 관리 도구, 비공개 연구 어드바이저, 완전 분리형 서버 정보(Intel) 모듈, 로컬 LLM 챗봇을 제공합니다. 클릭·매크로·OCR 없이 게임 프로세스 내부 Lua 실시간 인젝션으로 동작합니다.

<sub>비공식 팬 프로젝트입니다. *Last Z: Survival Shooter*는 퍼블리셔의 상표이며, 게임 에셋은 포함되지 않습니다.</sub>

🌐 **언어 전환 지원 문서 사이트**:
[tremolgraterol.github.io/lastz-companion](https://tremolgraterol.github.io/lastz-companion/)

> 온라인 게임 자동화는 이용약관(ToS)에 위배될 수 있습니다.
> 모든 사용 책임은 본인에게 있으며, 이 프로젝트는 **반복적인 일일 클릭을 줄이고 연맹 간부(R4/R5)의 커뮤니티 운영을 돕기 위해** 만들어졌습니다.

[![Release](https://img.shields.io/github/v/release/tremolgraterol/lastz-companion?color=blue)](https://github.com/tremolgraterol/lastz-companion/releases/latest) [![Downloads](https://img.shields.io/github/downloads/tremolgraterol/lastz-companion/total?color=brightgreen)](https://github.com/tremolgraterol/lastz-companion/releases/latest)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)
[![PayPal](https://img.shields.io/badge/PayPal-Support-00457C?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/jagmediaserv)
[![Binance Pay](https://img.shields.io/badge/Binance_Pay-ID%20229027053-F0B90B?style=for-the-badge&logo=binance&logoColor=black)](https://app.binance.com/uni-qr/FNRs2Xz9)

---

## 주요 기능

| | |
|---|---|
| **`daily`** | 일일 전체 루틴: 연맹 기술 기부, 연맹원 지원, 우편(18개 그룹), 일일 퀘스트, 활약도, 연맹 선물, VIP, 배틀패스, PVE, 자원·연료 수령, 레이더 이벤트 |
| **`watch`** | 24시간 상시 데몬: 45초마다 신규 지원 · 완료 레이더 · 우편 · 선물 · **병원 배치 치료(약 2시간 단위)** · **보상 팝업 자동 닫기** · **공식 공지 및 기프트 코드** · **공격 경보**(Windows 알림 + 알람음). 대기열 이벤트 기반 즉시 반응(<1초) + 60초 보조 스캔 |
| **`dashboard`** | 데스크톱 패널(`lastz-companion.exe`, `📌` 항상 위 고정 & **`🎨` 시즌 테마 `❄ S2 Everfrost` / `Classic`**): **Status**(연맹 KPI `#순위/N`, 실시간 **오늘의 VS 대결** 바 + Top 5, 클릭형 **연맹 건강도** + 실시간 로그), **Activity**(실시간 접속 및 오늘/주간/누적 시간), **Reports**(**이전 연맹원** 포함 클릭형 KPI 필터, `Score 0–100`, `Δ전투력`, `Δ처치`, `기여도`, `VS`, 더블클릭 **플레이어 상세 카드** & **CSV 내보내기**), **Tech**(21개 연구 트리용 **5개 클릭형 KPI 카드** & 진행률 바 비공개 어드바이저 — 채팅 미전송), **Intel**(분리형 정찰 + 가입 신청 사전 검증), **Logs**, **About**, **Settings** |
| **`🛰 Intel`** | 공식 [Last Z Radar API v1](https://api.lastzradar.com/) 기반 **100% 분리형 정찰 모듈**(Frida 미사용, 채팅 연동 없음, 독립 SQLite 캐시 `intel_cache.db`, 게임 종료 상태에서도 동작): **S2 위협 등급(`S / A / B / C` + `★ 내 서버`)**, 30일 콜드 캐시 & **`⚡ Competitive`**(일일 할당량 약 82% 절감), 연맹 도시에(HQ 분포, 병종/티어, 4개 부대, Hive 좌표, 실시간 지도) & **3중 출처 가입 신청 사전 검증(`🧾 Applies`, 100% 읽기 전용)** + **`⚡ Cache only (0 req)`** |
| **`chatbot`** | 연맹 채팅 + R4/R5 간부방 모니터링; 로컬 LLM(`LM Studio`, `game_knowledge.md`, `?` 없이도 다국어 질문 감지)으로 게임 질문 응답. **일일 VS 전략 알림** 자동 게시 + 실시간 채팅 리포트(`!duel`, `!vs`, `!report`, `!top`, `!nooutput`, `!loss`, `!inactive`, `!player <이름>`, `!cmds`) |
| **`rank`** | 연맹 랭킹 4개 탭 전체(전투력, 처치, 일/주간 기여도) + 연맹원 목록을 **OCR 없이 정확한 서버 데이터로** 약 30분마다 SQLite(`ranking/lastz.db`)에 기록하며 **주간 자동 백업**(`ranking/backups/`) 지원 |
| **`do`** | **자연어 → 인게임 Lua 실행.** LLM이 문서화된 내부 API(`bot/game_api.md`)를 읽고 코드를 생성·실행 |

<p align="center">
  <img src="img/info.jpeg" width="760" alt="lastz-companion 개요">
</p>

### 데스크톱 대시보드 (`❄ S2 Everfrost` & `Classic` 테마)

<p align="center">
  <img src="img/dashboard-status.png" width="840" alt="lastz-companion 대시보드 — Status">
</p>

| Reports (KPI 필터 · Score · 변동 · VS) | Tech 어드바이저 (21개 트리 · KPI · 진행률 바) |
| :---: | :---: |
| ![Reports](img/dashboard-reports.png) | ![Tech](img/dashboard-tech.png) |
| **Intel (S2 위협 등급 · 경쟁 정찰 · 신청 심사)** | **Activity (실시간 접속 · 플레이 시간)** |
| ![Intel](img/dashboard-intel.png) | ![Activity](img/dashboard-activity.png) |

<sub>모든 스크린샷은 익명화된 데모 데이터를 사용합니다. 상단 바에서 <b>❄ S2 Everfrost</b>와 <b>Classic</b> 테마를 즉시 전환할 수 있으며, 향후 시즌도 <code>img/themes/</code> 폴더에 팩을 추가하기만 하면 됩니다.</sub>

## 빠른 시작

### 1. Windows 설치 프로그램 (권장 — Python 불필요)
1. 최신 Release에서 [`lastz-companion-setup.exe`](https://github.com/tremolgraterol/lastz-companion/releases/latest)(또는 포터블 `lastz-companion.zip`)를 다운로드합니다.
2. 게임(`Survival.exe`)을 실행한 상태에서 **lastz-companion**을 설치 및 실행합니다. 업데이트 시에도 `config.json`과 `ranking/lastz.db`가 유지됩니다.
3. 상단 바에서 언어(**`🌐 EN / ES / Auto`**)와 테마(**`🎨 S2 Everfrost / Classic`**)를 선택하고, **Settings**에서 챗봇, LLM, `heal_speedup`, `donate_gold_cap`(무과금 안전 기본값 **`0`** 다이아/일), **Last Z Radar API Key**(로컬 `config.local.json`에만 저장), **SQLite 백업/복원**을 관리할 수 있습니다.

> **백신/SmartScreen 안내**: 공식 릴리스 바이너리는 **SignPath Authenticode 서명**이 완료되어 있으나, Frida 인젝션 특성상 첫 실행 시 보안 경고가 표시될 수 있습니다. 모든 코드는 오픈소스로 공개되어 있습니다. 자세한 내용은 [Wiki FAQ](https://github.com/tremolgraterol/lastz-companion/wiki/FAQ)를 참고하세요.

### 2. 소스 코드에서 실행 (개발자용)
[`install.bat`](install.bat)를 더블클릭하면 Python(필요 시 `winget` 자동 설치)과 `frida`가 설치됩니다:

```bash
pip install frida
cd bot
python -u lastz_agent.py daily        # 일일 루틴 전체 실행
python -u lastz_agent.py watch        # 24시간 자동 데몬
python -u dashboard.py                # 데스크톱 패널 실행
```

## Score 산출 방식 (0–100) & Intel 요약

- **공정 Score (`0–100`):** `Score = (성과 × 0.85) + (유효 활동 × 0.15)` — 농장 계정을 제외한 백분위 평가(주간 VS 25, 주간 기여 22, `Δ처치` 15, `Δ전투력` 10, 일일 기여 8, 4주 VS 5) + **전쟁 보호**; 성과 없는 잠수(AFK) 접속은 `0`점 처리됩니다.
- **Last Z Radar Intel (`🛰 Intel`):** `https://api.lastzradar.com/`에서 무료 API 키(`일 1,000 req` 무료)를 발급받아 **🛰 Intel → 🔑 Key**에 입력하세요. **`⚡ Competitive`**로 할당량을 약 82% 절약하고, **`🧾 Applies`**로 가입 신청자를 읽기 전용(게임 + Radar + `lastz.db`)으로 사전 검토할 수 있습니다.

## 전체 문서 & Wiki

- [Wiki (한국어 홈 & FAQ)](https://github.com/tremolgraterol/lastz-companion/wiki/Home.ko)
- 전체 기술 레퍼런스: [README.md](README.md) (EN) · [README.es.md](README.es.md) (ES) · [Architecture](docs/ARCHITECTURE.md) · [Intel](docs/INTEL.md) · [Chatbot & Score](docs/CHATBOT_AND_SCORING.md) · [CLI](docs/CLI_AND_AUTOMATION.md) · [`bot/game_api.md`](bot/game_api.md)

## 작성자 & 라이선스

오픈소스 커뮤니티 프로젝트. 라이선스: **GPL-3.0**.
