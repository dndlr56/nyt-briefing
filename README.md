# 🎧 글로벌 모닝 & Deep Dive 오디오 브리핑

[![Android APK](https://img.shields.io/github/v/release/dndlr56/nyt-briefing?label=Android%20APK&logo=android&color=1E40AF)](https://github.com/dndlr56/nyt-briefing/releases/latest)
![Jetpack Compose](https://img.shields.io/badge/Android-Kotlin%20%2B%20Jetpack%20Compose-3DDC84?logo=android&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/GitHub%20Actions-Automated-2088FF?logo=github-actions&logoColor=white)
![Gemini API](https://img.shields.io/badge/Gemini-Helium%20%2B%20Decision%202%20%2B%20Embedding%202-8E75B2?logo=google-gemini&logoColor=white)
![Podcast RSS](https://img.shields.io/badge/Podcast-RSS%202.0-F26522?logo=rss&logoColor=white)

> [!IMPORTANT]
> **📱 전용 Android 앱 `Briefing` 출시!** ([최신 APK 다운로드](https://github.com/dndlr56/nyt-briefing/releases/latest))
>
> 이제 웹이나 외부 팟캐스트 앱뿐만 아니라 전용 Android 앱(`Kotlin + Jetpack Compose`)으로 모닝 브리핑과 Deep Dive를 한곳에서 읽고 들을 수 있습니다.
> - **요약 ↔ 대본 전환 & 오디오 팔로업**: 재생 위치에 맞춰 현재 발화 중인 화자·대본 턴(모닝 과거 회차는 1~N번 기사 순서)을 자동 하이라이트하고, 대사를 탭하면 해당 구간으로 즉시 이동
> - **Media3 백그라운드 재생 & 이어듣기**: 잠금화면/알림바 컨트롤, 배속(`0.8x~2.0x`), 10초 이동, SQLite 기반 청취 위치·완료·북마크 저장
> - **오프라인 저장 & 새 브리핑 알림**: MP3·연구 노트·대본 JSON 로컬 저장 및 WorkManager 주기적 알림 *(Fork 사용자는 설정에서 본인 GitHub Pages 주소로 즉시 전환 가능)*

<div align="center">
  <table>
    <tr>
      <td align="center"><img src="assets/screenshots/morning-feed.png" width="240" alt="Briefing 모닝 브리핑 피드 화면" /></td>
      <td align="center"><img src="assets/screenshots/deep-dive-feed.png" width="240" alt="Briefing Deep Dive 피드 및 미니 플레이어 화면" /></td>
      <td align="center"><img src="assets/screenshots/transcript-follow.png" width="240" alt="Briefing 대화 대본 실시간 팔로업 화면" /></td>
    </tr>
    <tr>
      <td align="center"><sub><b>모닝 브리핑 피드</b></sub></td>
      <td align="center"><sub><b>Deep Dive 피드 · 미니 플레이어</b></sub></td>
      <td align="center"><sub><b>대화 대본 실시간 팔로업</b></sub></td>
    </tr>
  </table>
</div>

글로벌 모닝 뉴스 브리핑과 학술·심층 지식 브리핑(Deep Dive)을 자동 생성해 **전용 Android 앱(`Briefing`)**, **GitHub Pages 웹 리더**, **YouTube Podcasts · AntennaPod RSS**로 발행하고, 선택적으로 **Google Drive(Markdown/Obsidian 호환 아카이브)**와 **Telegram**까지 연동하는 개인 자동화 파이프라인입니다.

> 이 저장소(`nyt-briefing`)는 단일 외신 요약 스크립트로 출발해, 현재는 4개 글로벌 매체 라운드업과 WoS 학술 저널·정책 보고서·장문 에세이 심층 해부, 그리고 **네이티브 Android 앱까지 아우르는 종합 오디오·리서치 브리핑 시스템**으로 확장되었습니다.

---

## 📡 구독 및 열람 주소

| 채널 | 주소 | 설명 |
| :--- | :--- | :--- |
| **Android 전용 앱 (`Briefing`)** | [GitHub Releases 최신 APK](https://github.com/dndlr56/nyt-briefing/releases/latest) | 모닝 + Deep Dive 통합 청취·읽기, 대본 실시간 팔로업, 이어듣기, 오프라인 다운로드, 새 브리핑 알림 |
| **모닝 뉴스 웹 아카이브** | `https://dndlr56.github.io/nyt-briefing/` | 글로벌 모닝 브리핑 오디오 재생, 배속 조절, 기사별 상세 요약 및 원문 링크 아카이브 |
| **통합 팟캐스트 RSS** | `https://dndlr56.github.io/nyt-briefing/feed.xml` | 글로벌 모닝 브리핑 + Deep Dive 통합 피드 (YouTube Podcasts · AntennaPod 등록용) |
| **Deep Dive 전용 RSS** | `https://dndlr56.github.io/nyt-briefing/deep/feed.xml` | 학술 논문·정책 보고서·장문 에세이 심층 브리핑 단독 피드 |
| **Deep Dive 웹 리더** | `https://dndlr56.github.io/nyt-briefing/deep/` | 5대 핵심 분야 탭별 정독용 연구 노트, 전문 대본 검색, 라이트/다크 모드 및 내장 오디오 아카이브 |

---

## 🗺️ 전체 파이프라인 아키텍처

```mermaid
flowchart LR
    subgraph Morning["모닝 브리핑 파이프라인"]
        M1["4개 매체 수집 (Guardian API · BBC · CNBC · NPR)"] --> M2["교차 매체·최근 3회차 URL 중복 제거"]
        M2 --> M3["1차 선별: Decision 2 + Embedding 2 하이브리드 (10~12건)"]
        M3 --> M4["2차 대본·쇼노트: gemini-helium (15~18분)"]
        M4 --> M5["1인 TTS: gemini-3.8-flash-lite-tts (9종 여성 보이스 순환)"]
    end

    subgraph Deep["Deep Dive 파이프라인"]
        D1["학술 DB · RSS 수집 + 오프라인 WoS Core 인덱스"] --> D2["사전 선별: Embedding 2 이력 + Decision 2 2단계 검증 (Top 20)"]
        D2 --> D3["문헌·백업 선별: gemini-helium (thinking=low)"]
        D3 --> D4["전문 추출 + gemini-decision-2 본문 품질 게이트"]
        D4 --> D5["Stage 1 연구 노트: gemini-helium (thinking=medium)"]
        D5 --> D6["Stage 2 대화 대본: gemini-helium (thinking=low)"]
        D6 --> D7["2인 대화 TTS: gemini-3.8-flash-tts"]
    end

    Pool["공통 코어: GeminiClientPool (무료 → 유료 자동 전환, text/decision/embedding/tts 독립 관리)"] -.-> M3
    Pool -.-> M4
    Pool -.-> D2
    Pool -.-> D3
    Pool -.-> D5
    Pool -.-> D6

    M5 --> Pub["GitHub Pages (index.html · feed.xml · metadata.json · transcripts/*.json · deep/)"]
    D7 --> Pub
    Pub --> App["Android 전용 앱 (Briefing APK · 대본 팔로업 · 오프라인)"]
    M5 -.->|선택| TG["Telegram 완료·실패 알림"]
    D7 -.->|선택| Drive["Google Drive (Markdown/Obsidian · PDF · Master_Index)"]
    D7 -.->|선택| TG
```

---

## 1. 🌅 글로벌 모닝 브리핑 (`src/main.py`)

기본 스케줄: 매일 오전 **06:33 KST** (`cron: '33 21 * * *'`, [`.github/workflows/daily_briefing.yml`](.github/workflows/daily_briefing.yml)에서 자유롭게 변경 가능)

- **4개 매체 균형 수집 & 전문 확보** ([`src/guardian_fetcher.py`](src/guardian_fetcher.py), [`src/rss_news_fetcher.py`](src/rss_news_fetcher.py)): **The Guardian**(Open Platform API) + **BBC · CNBC · NPR**(공식 RSS + 본문 전문 추출)에서 최근 24시간 후보를 수집하고(후보 18건 미만 시 36시간으로 자동 확장), 교차 매체 동일 속보 및 최근 3회차 기출 URL 중복을 제거합니다.
- **Decision 2 기반 2-Pass 선별** ([`src/curator.py`](src/curator.py)):
  - **Pass 1**: `gemini-decision-2`로 각 후보의 노이즈 여부(컷 `≥0.72`, 완화 감점 `0.5×noise`), 중요도(`0~4`), 6개 카테고리(`테크·AI`, `경제·투자`, `글로벌 기업`, `인프라·에너지`, `건강·과학`, `글로벌 시사`)를 평가합니다.
  - **Pass 2**: `gemini-embedding-2` 유사도(`≥0.74`)와 제목 키워드로 당일 중복 의심 쌍 및 최근 3회차 기출(`title_en`) 1:1 매칭 쌍을 추출하고, `gemini-decision-2`로 **당일 중복(`≥0.85`) 및 진전 없는 단순 재탕(`≥0.80`)**을 정밀 제거한 뒤 매체 상한(최대 7건) 내 **10~12건**을 최종 확정합니다. (Decisions API 오류 시 `gemini-helium` / `gemini-3.5-flash-lite`(`thinking=medium`)로 자동 폴백)
- **1인 앵커 해설 대본 & 쇼노트** ([`src/script_writer.py`](src/script_writer.py)): `gemini-helium`이 15~18분 분량(공백 포함 약 6,500~7,600자)의 구어체 해설 대본과 기사별 핵심 요약 쇼노트를 한 번에 생성합니다. (무료 티어 503 시 유료 전환 전 무료 `gemini-4-hydrogen` 1회 보조 시도)
- **웹 아카이브 & YouTube 친화 RSS 분리** ([`src/podcast_feed.py`](src/podcast_feed.py)): 루트 웹 아카이브(`index.html`)에는 기사별 상세 요약·원문 링크 전문을 수록하고, RSS `<description>`(`feed.xml`)에는 YouTube Podcasts 설명란에서 잘리지 않도록 인트로·헤드라인 목록·웹 아카이브 링크만 간결하게 제공합니다.
- **TTS 합성 & 자동 폴백** ([`src/audio_generator.py`](src/audio_generator.py)): 기본 `gemini_tts`(`gemini-3.8-flash-lite-tts`, 9종의 공식 여성 보이스 매일 자동 순환 `auto_rotate`, `Vindemiatrix` 제외)를 사용하며, 필요 시 `google_cloud_tts`(Chirp3-HD/Neural2) 또는 `edge_tts`(`ko-KR-HyunsuMultilingualNeural`)로 전환·폴백합니다.

---

## 2. 📘 Deep Dive Knowledge Briefing (`src/deep_dive/main.py`)

기본 스케줄: 매일 오후 **18:17 KST** (`cron: '17 9 * * *'`, [`.github/workflows/deep_dive_briefing.yml`](.github/workflows/deep_dive_briefing.yml)에서 자유롭게 변경 가능)

### 요일별 테마 로테이션 ([`src/deep_dive/themes.py`](src/deep_dive/themes.py))

| 요일 | 테마 ID | 분야 | 핵심 소스 |
| :--- | :--- | :--- | :--- |
| 월 | `ai_tech` | AI·기술·사회 | OpenAlex(FWCI/상위권), Semantic Scholar, arXiv, Nature MI·DeepMind·Epoch AI |
| 화 | `science_mind` | 종합과학·뇌인지 | OpenAlex, Europe PMC, Semantic Scholar, Quanta·Nature·Science Advances·PLOS Biology |
| 수 | `health_medicine` | 의학·건강·장수 | Europe PMC 고인용 OA 리뷰·메타분석, OpenAlex, Nature Medicine·PLOS Medicine·eLife |
| 목 | `econ_geopolitics` | 경제·금융·지정학 | OpenAlex, Semantic Scholar, NBER·BIS·IMF·Brookings·RAND·CSIS·CEPR VoxEU·NY Fed |
| 금 | `humanities_society` | 인문·철학·역사·제도 | OpenAlex·S2(AHCI/SSCI 우선), Stanford Encyclopedia of Philosophy·Works in Progress·Aeon·Just Security |
| 토·일 | `weekend_special` | 주말 스페셜 | 교차분야 랜드마크 리뷰 & 에세이 *(웹 리더 발행 시 내용에 맞는 5대 핵심 탭에 자동 분류)* |

### 6단계 파이프라인 & 모델 구성

| 단계 | 기본 모델 / 엔진 | 추론 수준 (`thinking`) | 역할 ([코드](src/deep_dive/)) |
| :--- | :--- | :--- | :--- |
| **1. 문헌 수집 & 검증** | 학술 API + WoS 인덱스 | — | OpenAlex·S2·Europe PMC·CORE v3·arXiv·Unpaywall·RSS 결합 및 오프라인 WoS(`SCIE`/`SSCI`/`AHCI`/`ESCI`) 검증 ([`sources.py`](src/deep_dive/sources.py), [`wos_index.py`](src/deep_dive/wos_index.py)) |
| **2. 1차 사전 선별** | `gemini-decision-2` + `gemini-embedding-2` | — | 영속 이력(`history_embeddings.json`, 최대 365편)으로 미러 중복(≥0.92) 차단 · 임베딩(≥0.76) 후보 대상 `gemini-decision-2` 1:1 주제 피로도 검증(≥0.65) 후 최대 120건 후보를 정예 **Top 20** 풀로 압축 ([`curator.py`](src/deep_dive/curator.py), [`embedding_store.py`](src/deep_dive/embedding_store.py)) |
| **3. 문헌·백업 선별** | `gemini-helium` | `low` | `single_deep_dive`(1편) vs `multi_synthesis`(2~3편) 모드 판단 및 2~3순위 `backup_picks` 지정 ([`curator.py`](src/deep_dive/curator.py)) |
| **4. 본문 품질 게이트** | `gemini-decision-2` | — | 추출 본문의 도입·중간·결말 발췌를 검사해 페이월·깨진 인코딩·정오표/스텁 문헌 차단 후 백업 문헌으로 자동 전환 ([`curator.py`](src/deep_dive/curator.py)) |
| **5. Stage 1 연구 노트** | `gemini-helium` | `medium` | 원문 충실 구조화 요약 노트, 5대 핵심 탭 분류, 담백한 2인(기본) 대화 캐스팅 설계 ([`writer.py`](src/deep_dive/writer.py)) |
| **6. Stage 2 대본 & TTS** | `gemini-helium` + `gemini-3.8-flash-tts` | `low` | 컨텍스트 캐싱 최적화 묶음 대본(25~45분 자동 조절, 최대 60분) 및 2인 네이티브 멀티스피커 합성 ([`writer.py`](src/deep_dive/writer.py), [`audio_generator.py`](src/audio_generator.py)) |

- **웹 리더 & YouTube 친화 RSS 분리** ([`src/deep_dive/web_publisher.py`](src/deep_dive/web_publisher.py), [`src/podcast_feed.py`](src/podcast_feed.py)): 에디토리얼 스타일의 반응형 웹 리더(`deep/index.html`, 개별 포스트 `deep/posts/*.html`, 라이트/다크 모드, 최대 60개 에피소드 보관)에는 전체 연구 노트와 전문 대화 대본을 수록하고, RSS `<description>`(`deep/feed.xml`·루트 `feed.xml`)에는 YouTube Podcasts 설명란에 맞춘 핵심 요약·챕터 구성·웹 리더 및 원문 링크만 간결히 담아 설명 잘림과 내부 비용 로그 노출을 방지합니다.
- **Google Drive 아카이빙 *(선택)*** ([`src/deep_dive/drive_archiver.py`](src/deep_dive/drive_archiver.py)): `Deep-Dive-Briefing/<5대 핵심 분야>/[YYYY-MM-DD] <제목>/` 폴더에 **Markdown(Obsidian 호환) 요약 노트**, 대화 대본(`.md`), 원문 PDF·`full_text.txt`를 저장하고 `Master_Index` Google Sheet를 자동 업데이트합니다.

> 자세한 소스 매트릭스 및 Google Drive OAuth 설정 방법은 [`docs/DEEP_DIVE_SETUP.md`](docs/DEEP_DIVE_SETUP.md)를 참고하세요.

---

## 3. 🛡️ 핵심 아키텍처 & 안정성 설계

무인 자동화 실행 중 발생할 수 있는 API 할당량 소진, 일시적 서버 장애(503), 추출 실패, 출력 붕괴를 자동으로 복구하도록 설계되어 있습니다.

- **통합 `GeminiClientPool` 무료 → 유료 자동 전환** ([`src/deep_dive/gemini_pool.py`](src/deep_dive/gemini_pool.py)):
  - 모닝·Deep Dive 양쪽 파이프라인에 공통 적용되며, `api_tier=auto` 기본값으로 `GEMINI_FREE_API_KEY`를 먼저 호출하다가 일일 할당량(RPD) 소진 시 실행 중간에 즉시 `GEMINI_API_KEY`(유료)로 무중단 전환합니다.
  - `text` · `decision` · `embedding` · `tts` 모델 그룹의 할당량을 **독립적으로 추적**해 한 그룹이 소진되어도 다른 그룹의 무료 티어를 계속 활용합니다.
  - 1.5초 이내에 떨어지는 **Fast-fail 503**이 연속 발생하면 180초 쿨다운을 걸어 무료 RPD가 무의미하게 소모되는 현상을 방지하고, [`src/usage_tracker.py`](src/usage_tracker.py)로 티어별 토큰·예상 비용을 분리 기록합니다.
- **`gemini-embedding-2` + `gemini-decision-2` 2단계 의미 중복·주제 편중 방지** ([`src/deep_dive/embedding_store.py`](src/deep_dive/embedding_store.py), [`src/curator.py`](src/curator.py)):
  - **모닝 브리핑**: `gemini-embedding-2` 유사도(`≥0.74`) + 제목 키워드로 추린 당일 중복 및 최근 3회차(`title_en`) 1:1 매칭 쌍을 `gemini-decision-2` Pass 2로 정밀 판별해(당일 `≥0.85`, 재탕 `≥0.80`, 매체 상한 7건) 표현이 다른 동일 속보와 진전 없는 단순 재탕을 걸러냅니다.
  - **Deep Dive**: `deep/episodes/history_embeddings.json`(768차원, 최대 365편, 영문 원문 `embed_text` 병행 저장)으로 URL·DOI·제목 일치 및 코사인 유사도 `≥0.92` 미러 문헌을 차단하고, `0.76~0.92` 구간은 `gemini-decision-2` 1:1 주제 검증(`≥0.65`)을 거쳐 실제 중복만 경과일 감쇠 감점과 `[기출 유사]` 주석을 부여하며 오탐은 자동 해제(`cleared_by_decision`)합니다.
  - 모든 임베딩·Decision 검증 단계는 API 오류 시 기존 URL·휴리스틱 경로로 자동 폴백(fail-open)합니다.
- **제로 토큰 Decision·Embedding 감사 리포트** ([`src/audit_report.py`](src/audit_report.py)):
  - 추가 API 토큰 소비 없이 매 회차 후보 점수, 임베딩 유사도, Decision 판정 확률, 탈락 사유를 `.json` + `.md`로 저장해 GitHub Actions 아티팩트로 보존합니다.
- **Stage 1 Structured Output 붕괴 감지 & 재시도** ([`src/deep_dive/writer.py`](src/deep_dive/writer.py)):
  - `find_study_note_corruption_issues()`가 더미 토큰(`"a"`, `"b"` 등), 비정상 단문, 요약 표 라벨 폭주를 감지하면 추론 강도를 한 단계 낮춰 자동 재시도합니다.
- **Gemini TTS 잘림 감지 & 자가 복구** ([`src/audio_generator.py`](src/audio_generator.py)):
  - 합성된 WAV의 실제 길이와 텍스트 글자 수 기반 예상 길이를 비교해 조기 절단이 의심되면 문장 단위로 청크를 자동 재분할·재합성하며, 0초 오디오 방어 및 `gemini_tts → google_cloud_tts → edge_tts` 3단 폴백을 지원합니다.
- **오프라인 WoS Core 인덱스 & 다중 본문 추출** ([`src/deep_dive/wos_index.py`](src/deep_dive/wos_index.py), [`src/deep_dive/sources.py`](src/deep_dive/sources.py)):
  - `data/wos_core_index.json.gz`(`SCIE`/`SSCI`/`AHCI`/`ESCI`)를 외부 API 키 없이 수십 ms 내 로드해 저널 권위와 분야 정합성을 검증하며, `trafilatura` · `curl_cffi` · `pymupdf`/`pypdf` · Unpaywall/CORE v3 OA 미러를 순차 결합해 전문 회수율을 높입니다.

---

## 4. 🚀 GitHub Actions 배포 및 시크릿 설정

### 빠른 시작 (Fork & 배포)
1. 이 저장소를 포크(또는 클론)합니다.
2. 저장소 `Settings → Secrets and variables → Actions`에 아래 시크릿을 등록합니다.
3. `Settings → Pages`에서 배포 소스를 **`Deploy from a branch`** → **`gh-pages`** / **`/ (root)`**로 지정합니다.
4. `Actions` 탭에서 **`NYT Morning Briefing`** 또는 **`Deep Dive Knowledge Briefing`**을 수동 실행(`Run workflow`)해 피드 생성을 확인합니다.

### 필요한 GitHub Secrets

#### 필수
- `GEMINI_API_KEY`: Gemini API 키 (유료 티어 또는 기본 키)
- `GUARDIAN_API_KEY`: The Guardian Open Platform 무료 API 키

#### 선택 (권장 및 확장 기능)
- `GEMINI_FREE_API_KEY`: 무료 티어 Gemini API 키 (`api_tier=auto`일 때 무료 우선 사용 후 한도 초과 시 `GEMINI_API_KEY`로 자동 전환)
- `GOOGLE_CLOUD_TTS_CREDENTIALS_JSON`: Google Cloud TTS 서비스 계정 JSON (폴백 또는 Chirp3-HD 사용 시)
- `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`: 워크플로우 완료(상태 + 페이지 링크)·실패·취소 알림용
- `PODCAST_OWNER_EMAIL`: RSS `<itunes:owner>` 이메일 메타데이터용
- `GOOGLE_DRIVE_CLIENT_ID`, `GOOGLE_DRIVE_CLIENT_SECRET`, `GOOGLE_DRIVE_REFRESH_TOKEN`, `GOOGLE_DRIVE_ROOT_FOLDER_ID`: Deep Dive Google Drive / Sheets 아카이빙용 ([`scripts/get_drive_refresh_token.py`](scripts/get_drive_refresh_token.py)로 발급)
- `SEMANTIC_SCHOLAR_API_KEY`, `CORE_API_KEY`: Deep Dive 학술 DB 전용 한도 및 Green OA 전문 회수 보강용

---

## 5. 🛠️ 로컬 실행, 테스트 및 운영 스크립트

Python 3.12+ 및 `ffmpeg` / `ffprobe`가 필요합니다.

```bash
pip install -r requirements.txt
cp .env.example .env  # API 키 입력

# 글로벌 모닝 브리핑 (로컬 테스트: 텔레그램 미전송)
python src/main.py --dry-run --with-audio --output-dir output

# Deep Dive 브리핑 (특정 테마 또는 URL 직접 지정 가능)
python src/deep_dive/main.py --theme auto --output-dir output/deep_dive

# 전체 단위 테스트 실행
python -m unittest discover -s tests -v
```

### 유틸리티 스크립트 (`scripts/`)

| 스크립트 | 용도 |
| :--- | :--- |
| [`scripts/get_drive_refresh_token.py`](scripts/get_drive_refresh_token.py) | Google Drive / Sheets 아카이빙용 OAuth2 Refresh Token 1회 발급 |
| [`scripts/build_wos_index.py`](scripts/build_wos_index.py) | Web of Science Core Collection CSV를 경량 [`data/wos_core_index.json.gz`](data/wos_core_index.json.gz)로 빌드 |
| [`scripts/rebuild_gh_pages_ui.py`](scripts/rebuild_gh_pages_ui.py) | 기존 `gh-pages` 아카이브 HTML을 최신 에디토리얼 UI로 소급 재렌더링 (MP3·RSS GUID 보존) |

---

## 6. 📱 Android 앱 (`Briefing`) & GitHub Releases 배포

`android/` 경로에 Kotlin + Jetpack Compose 기반 전용 안드로이드 클라이언트 **`Briefing`**(`io.github.dndlr56.briefing`)이 포함되어 있습니다. 별도 백엔드 없이 `gh-pages`의 정적 JSON(`episodes/metadata.json`, `deep/episodes/metadata.json`)과 MP3·대본 파일을 직접 구독합니다.

### 주요 기능
- **모닝 브리핑 & Deep Dive 피드**: 분야별 필터(`AI·기술`, `과학·뇌인지`, `의학·건강`, `경제·지정학`, `인문·사회`), 탭별·보관함 인라인 검색, 라이트/다크·컬러/페이퍼 테마 및 제목 서체(`산세리프` / `명조`) 전환
- **요약 ↔ 대본 전환 & 실시간 오디오 팔로업**: 재생 위치에 맞춰 현재 발화 중인 화자·턴(과거 모닝 회차는 1~N번 기사 순서)을 자동 하이라이트하고, 대사를 탭하면 해당 구간으로 즉시 이동 (`src/transcript_sync.py`가 TTS 파트별 실측 타임스탬프 JSON 발행)
- **Media3 백그라운드 재생 & 이어듣기**: 잠금화면/알림바 컨트롤, 배속(`0.8x~2.0x`), 10초 이동, SQLite 기반 청취 위치·완료·북마크 저장
- **오프라인 저장 & 발행 시간대 알림**: MP3·HTML·대본 JSON 로컬 다운로드 관리, 모닝·Deep Dive 발행 시간대에 맞춘 WorkManager 알림 스케줄 및 알림 딥링크
- **인앱 업데이트 & 첫 실행 안내**: GitHub Releases 최신 버전과 한국어 변경사항을 앱에서 바로 확인해 APK로 업데이트하고, 첫 실행 온보딩(설정에서 다시 보기 가능) 제공
- **Fork 사용자 지원**: 앱 내 `설정 → 브리핑 피드 주소`에서 본인의 GitHub Pages URL로 즉시 전환 가능

### APK 설치 및 자동 Release 배포
1. **설치**: 저장소의 **Releases** 페이지에서 최신 `Briefing-v*.apk`를 내려받아 Android 기기(Android 8.0 / API 26 이상)에 설치합니다.
2. **Release 자동 빌드 설정 ([`.github/workflows/android_release.yml`](.github/workflows/android_release.yml))**:
   - 영구 Release 서명 키(`.jks`)를 `Settings → Secrets and variables → Actions`에 아래 4개 시크릿으로 등록하면, 이후 업데이트 시 북마크·청취 기록을 유지한 채 덮어쓰기 설치가 가능합니다.
     - `ANDROID_KEYSTORE_BASE64`: Base64 인코딩된 `.jks` 파일
     - `ANDROID_KEYSTORE_PASSWORD`: 키스토어 비밀번호
     - `ANDROID_KEY_ALIAS`: 키 별칭 (`briefing`)
     - `ANDROID_KEY_PASSWORD`: 키 비밀번호
   - `v1.0.0` 형태의 태그를 푸시하거나 `Actions → Android Briefing Release APK → Run workflow`를 실행하면 단위 테스트 후 서명된 APK와 `SHA256SUMS.txt`가 GitHub Release에 자동 첨부됩니다.
     ```bash
     git tag v1.0.0
     git push origin v1.0.0
     ```

---

## 📚 상세 레퍼런스

<details>
<summary>🎛️ GitHub Actions 수동 실행 (workflow_dispatch) 옵션</summary>

### `NYT Morning Briefing` ([`.github/workflows/daily_briefing.yml`](.github/workflows/daily_briefing.yml))

| 입력값 | 기본값 | 선택 가능 옵션 |
| :--- | :--- | :--- |
| `mode` | `podcast_only` | `podcast_only`, `podcast_and_telegram_text`, `telegram_text_and_audio`, `telegram_audio_only`, `text_only_test` |
| `api_tier` | `auto` | `auto`(무료 우선 → 유료 우회), `free`(무료 전용 `$0`), `paid`(유료 전용) |
| `tts_provider` | `gemini_tts` | `gemini_tts`, `google_cloud_tts`, `edge_tts` |
| `tts_model` | `gemini-3.8-flash-lite-tts` | `gemini-3.8-flash-lite-tts`, `gemini-3.8-flash-tts` |
| `voice` | `auto_rotate` | `auto_rotate`, `Kore`, `Aoede`, `Erinome`, `Despina`, `Sulafat`, `Zephyr`, `Leda`, `Callirrhoe`, `Gacrux`, `Charon`, `ko-KR-Chirp3-HD-Kore`, `ko-KR-Chirp3-HD-Charon`, `ko-KR-Neural2-C`, `ko-KR-HyunsuMultilingualNeural` |

### `Deep Dive Knowledge Briefing` ([`.github/workflows/deep_dive_briefing.yml`](.github/workflows/deep_dive_briefing.yml))

| 입력값 | 기본값 | 선택 가능 옵션 / 설명 |
| :--- | :--- | :--- |
| `theme` | `auto` | `auto`, `ai_tech`, `science_mind`, `health_medicine`, `econ_geopolitics`, `humanities_society`, `weekend_special` |
| `target_minutes` | `auto` | `auto`(25~45분 자동 조절, 최대 60분), `25`, `30`, `40`, `50`, `60` |
| `api_tier` | `auto` | `auto`, `free`, `paid` |
| `note_model` | `gemini-helium` | `gemini-helium`, `gemini-4-hydrogen`, `gemini-3.5-flash-lite` |
| `script_model` | `gemini-helium` | `gemini-helium`, `gemini-4-hydrogen`, `gemini-3.5-flash-lite` |
| `tts_provider` | `gemini_tts` | `gemini_tts`, `google_cloud_tts`, `edge_tts` |
| `tts_model` | `gemini-3.8-flash-tts` | `gemini-3.8-flash-tts`, `gemini-3.8-flash-lite-tts` |
| `source_url` | `""` | 자동 수집 대신 직접 분석할 논문·기사·PDF URL |
| `search_title` | `""` | OpenAlex·Europe PMC·S2에서 먼저 검색할 논문 제목 |
| `skip_audio` | `false` | `true` 설정 시 오디오 생성 생략 (웹 노트 + Drive 아카이빙만 실행) |

</details>

<details>
<summary>💻 주요 CLI 플래그 요약</summary>

### 글로벌 모닝 브리핑 (`src/main.py`)
- `--dry-run`: 텔레그램 전송 없이 콘솔 출력 및 로컬 저장
- `--hours <int>`: 기사 수집 시간 범위 (기본 `24`)
- `--with-audio` / `--audio-only`: 오디오 생성 포함 또는 오디오만 생성
- `--skip-telegram-text` / `--skip-telegram-audio`: 텔레그램 텍스트 또는 오디오 전송 생략
- `--podcast-dir <path>` / `--podcast-base-url <url>`: `gh-pages` RSS/MP3 발행 디렉터리 및 공개 URL
- `--tts-provider` / `--tts-model` / `--voice` / `--output-dir`: TTS 엔진·모델·보이스·저장 폴더 지정

### Deep Dive Knowledge Briefing (`src/deep_dive/main.py`)
- `--theme`: 테마 슬롯 (`auto` 또는 6개 테마 ID)
- `--target-minutes`: 목표 오디오 길이 (`0`=자동 25~45분, 직접 지정 시 `12~60`)
- `--source-url` / `--search-title` / `--pdf-path`: 특정 URL·논문 제목·로컬 PDF 직접 분석
- `--curator-model` / `--note-model` / `--script-model`: 단계별 Gemini 모델 지정
- `--tts-provider` / `--tts-model` / `--voice` / `--inter-call-sleep`: TTS 설정 및 파트 간 대기 시간
- `--podcast-dir` / `--podcast-base-url` / `--output-dir`: 웹 리더·RSS 및 로컬 산출물 경로
- `--dry-run-fetch` / `--skip-audio` / `--skip-drive` / `--skip-telegram`: 단계별 실행 제어

</details>

<details>
<summary>📁 프로젝트 디렉터리 구조</summary>

```text
nyt-briefing/
├── .github/workflows/
│   ├── android_release.yml         # Android 서명 APK 자동 빌드 & GitHub Release 배포
│   ├── daily_briefing.yml          # 모닝 브리핑 GitHub Actions 워크플로우
│   └── deep_dive_briefing.yml      # Deep Dive GitHub Actions 워크플로우
├── android/                        # Kotlin + Jetpack Compose 안드로이드 앱 (Briefing)
│   ├── CHANGELOG.md                # 인앱 업데이트 팝업에 표시되는 버전별 한국어 릴리스 노트
│   ├── app/build.gradle.kts        # Release 서명 · Media3 · WorkManager · Compose 설정
│   └── app/src/main/kotlin/...     # 피드 · Media3 오디오 · WebView · 대본 팔로업 · SQLite
├── src/
│   ├── main.py                     # 모닝 브리핑 CLI 엔트리포인트
│   ├── guardian_fetcher.py         # The Guardian API 수집 & 본문 추출
│   ├── rss_news_fetcher.py         # BBC · CNBC · NPR RSS 수집 & 본문 추출
│   ├── curator.py                  # Decision 2 + Embedding 2 하이브리드 기사 선별 & 요약
│   ├── audit_report.py             # 제로 토큰 Decision·Embedding 감사 리포트(.json/.md) 생성기
│   ├── script_writer.py            # 1인 앵커 해설 대본 & 쇼노트 생성
│   ├── transcript_sync.py          # TTS 파트 실측 길이 기반 타임스탬프 대본 JSON 빌더
│   ├── audio_generator.py          # 1인·2인 TTS 합성, 잘림 감지 복구 & 폴백
│   ├── podcast_feed.py             # RSS 2.0(YouTube/AntennaPod) · 모닝 웹 아카이브 · 통합 피드
│   ├── telegram_sender.py          # 텔레그램 텍스트/오디오 발송
│   ├── usage_tracker.py            # 무료/유료 티어별 토큰·비용 집계
│   └── deep_dive/
│       ├── main.py                 # Deep Dive CLI 엔트리포인트
│       ├── themes.py               # 요일별 테마 & 학술/정책 소스 매트릭스
│       ├── sources.py              # 다중 학술 DB/RSS 수집 & 전문 추출
│       ├── wos_index.py            # 오프라인 WoS Core 저널 검증기
│       ├── curator.py              # Decision 2 + Embedding 2 사전 선별·품질 게이트 & 큐레이션
│       ├── embedding_store.py      # gemini-embedding-2 장기 이력 저장·백필 및 Decision 2 2단계 피로도 검증
│       ├── writer.py               # Stage 1 연구 노트(품질 가드) & Stage 2 대화 대본
│       ├── gemini_pool.py          # 무료->유료 Failover & 503 쿨다운 클라이언트 풀
│       ├── web_publisher.py        # 웹 리더 HTML & Deep Dive RSS 발행
│       ├── drive_archiver.py       # Google Drive Markdown/PDF & Master_Index 아카이빙
│       ├── notifier.py             # Deep Dive 텔레그램 요약 알림
│       └── models.py               # Pydantic 출력 스키마 & 도메인 모델
├── scripts/
│   ├── build_wos_index.py          # WoS Core CSV -> gzip JSON 인덱스 빌더
│   ├── get_drive_refresh_token.py  # Google Drive OAuth2 토큰 발급기
│   └── rebuild_gh_pages_ui.py      # gh-pages HTML 소급 재렌더링 스크립트
├── data/
│   └── wos_core_index.json.gz      # 오프라인 Web of Science Core 저널 인덱스
├── docs/
│   └── DEEP_DIVE_SETUP.md          # Deep Dive 소스·모델·Drive 아카이빙 상세 가이드
├── assets/
│   ├── cover.jpg                   # 팟캐스트 커버 아트워크
│   └── screenshots/                # README용 Android 앱 프리뷰 스크린샷
├── tests/
│   ├── _fixtures.py                        # 공용 테스트 픽스처 및 경로 헬퍼
│   ├── test_deep_dive_curation_and_writer.py # Deep Dive 큐레이션·노트·대본·TTS·Drive 테스트
│   ├── test_deep_dive_sources.py             # Deep Dive 테마·수집·전문 추출·WoS 테스트
│   ├── test_gemini_pool_and_usage.py         # GeminiClientPool & RunUsageTracker 테스트
│   ├── test_morning_pipeline.py              # 모닝 브리핑 파이프라인 단위 테스트
│   ├── test_publishing.py                    # 웹 퍼블리싱·RSS·Android 계약 테스트
│   └── test_transcript_sync.py               # 타임스탬프 대본 빌더 단위 테스트
├── .env.example                    # 환경변수 템플릿
└── requirements.txt                # Python 의존성 목록
```

</details>
