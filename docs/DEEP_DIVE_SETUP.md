# 📘 Deep Dive Knowledge Briefing 설정 및 아키텍처 가이드

기존 글로벌 모닝 브리핑(`feed.xml`)과 독립된 시간대·소스 풀로 동작하며, 최종 발행 시 루트 통합 RSS에도 함께 반영되는 **학술 논문·에세이·보고서·판례 심층 브리핑 파이프라인**입니다.

---

## 1. 구독 및 열람 주소 (배포 후)
- **전용 웹 리더 (정독용 아카이브)**: `https://dndlr56.github.io/nyt-briefing/deep/`
- **AntennaPod 독립 팟캐스트 RSS**: `https://dndlr56.github.io/nyt-briefing/deep/feed.xml`
- **통합 팟캐스트 RSS (모닝 + Deep Dive)**: `https://dndlr56.github.io/nyt-briefing/feed.xml`

---

## 2. 요일별 자동 테마 로테이션 (매일 오후 17:17 KST, 월~일)
매일 **17:17 KST**(`cron: '17 8 * * *'`)에 실행됩니다. Gemini 무료 티어 일일 할당량(RPD) 리셋(17:00 KST) 직후이자 자정까지 충분한 여유를 둔 시간대에 배치해, 모닝 브리핑(06:33 KST)과 실행 시간·할당량 부담을 분리하고 지연 시 날짜 밀림을 방지합니다.

최신 단신보다 **학계·실무에서 검증된 고퀄리티 원전**을 우선하기 위해 다중 품질 지표(**OpenAlex FWCI·분야별 상위 1~10%·철회 논문 차단**, **Semantic Scholar 실질 인용(`influentialCitationCount`)**, **Europe PMC 고인용 OA 리뷰**, **CORE v3 기관 리포지토리 전문 백업**)와 **오프라인 Web of Science Core Collection 인덱스(`SCIE`/`SSCI`/`AHCI`/`ESCI`)**를 결합합니다.

| 요일 | 테마 ID | 분야 | 고퀄리티 1차 소스 및 탐색 기간 |
| :--- | :--- | :--- | :--- |
| 월 | `ai_tech` | AI·기술·사회 | OpenAlex FWCI/상위권(**2년**), Semantic Scholar 실질인용(**2년**), arXiv 관련도순(**6~9개월**), Nature MI·DeepMind·Epoch AI |
| 화 | `science_mind` | 종합과학·뇌인지 | OpenAlex FWCI 리뷰(**4년**), Europe PMC 고인용 OA(**4년**), Semantic Scholar 인지심리(**4년**), Quanta·Nature·Science Advances·PLOS Biology |
| 수 | `health_medicine` | 의학·건강·장수 | Europe PMC 고인용 리뷰·메타분석(**4년**), OpenAlex FWCI 리뷰(**4년**), Nature Medicine·PLOS Medicine·eLife |
| 목 | `econ_geopolitics` | 경제·금융·지정학 | OpenAlex 행동재무·거시·지정학(**3~4년**), Semantic Scholar 경제(**4년**), NBER·BIS·IMF·Brookings·RAND·CSIS·CEPR VoxEU·NY Fed, arXiv(`q-fin`/`econ`) |
| 금 | `humanities_society` | 인문·철학·역사·제도 | OpenAlex·Semantic Scholar 철학·윤리·문화진화·역사·헌정·법제도 고인용 OA 리뷰(최근 5년, AHCI·SSCI 우선), Stanford Encyclopedia of Philosophy, Works in Progress, Aeon Essays, Just Security |
| 토·일 | `weekend_special` | 주말 무제한 스페셜 | OpenAlex 교차분야 랜드마크 리뷰(**5년**), Semantic Scholar 명작(**5년**), Aeon·Quanta·Works in Progress·Our World in Data·Just Security·Brookings *(웹 리더 발행 시 내용에 맞는 위 5개 핵심 탭 중 하나에 자동 배정)* |

> **아카이브 탭 정책**: 웹 리더(`deep/index.html`)에는 별도의 '주말 무제한 스페셜' 탭을 두지 않고 **전체 + 5대 핵심 분야 탭**만 노출합니다. 주말 슬롯이나 수동 지정(`source_url`/`search_title`) 문헌은 Stage 1에서 원문 성격에 가장 맞는 핵심 탭으로 자동 분류됩니다.
>
> **선택 API 키 (미등록해도 정상 동작)**: `SEMANTIC_SCHOLAR_API_KEY`(무료 1 RPS 전용 한도) 및 `CORE_API_KEY`([core.ac.uk](https://core.ac.uk/services/api) 무료 키 — 출판사 PDF가 막힐 때 대학 리포지토리 Green OA 전문 자동 회수)를 GitHub Secrets에 추가하면 탐색·전문 회수 안정성이 더욱 높아집니다.

---

## 3. 단계별 모델·추론 수준 & 다중 화자 대화형 TTS
> `gemini-helium`은 `minimal`, `low`, `medium`, `high`, `xhigh` 5단계를 지원합니다. 무료 티어 503·할당량 초과 시 유료 전환 전에 무료 `gemini-4-hydrogen`을 1회 보조 시도합니다(`gemini-4-hydrogen`은 `minimal` 미지원 — 코드 내 `sanitize_thinking_level()` 및 `free_fallback_generation_config`가 자동으로 `low`로 보정).

| 단계 | 기본 모델 | 기본 `thinking_level` | 설계 의도 |
| :--- | :--- | :--- | :--- |
| **1차 사전 선별** | `gemini-decision-2` | — | 최대 120건 후보(WoS·FWCI·실질 인용 메타데이터 포함)를 테마 적합도·심층성·제외 기준으로 평가해 정예 **Top 20** 풀로 압축 |
| **문헌·백업 선별** | `gemini-helium` | `low` | 정예 Top 20(Decision 2 비활성 시 35건)에서 1편 심층 vs 2~3편 종합 모드 판단 및 2~3순위 `backup_picks` 지정 |
| **본문 품질 게이트** | `gemini-decision-2` | — | 추출된 본문의 도입·중간·결말 발췌를 검사해 페이월·깨진 인코딩·정오표/스텁 문헌 차단 후 백업 문헌으로 자동 전환 |
| **Stage 1: 연구 노트·분류·캐스팅** | `gemini-helium` | `medium` | 원문 충실 번역·구조화 요약 노트, 5대 탭 분류, 담백한 2인(기본) 대화 캐스팅 설계 (`find_study_note_corruption_issues()`로 출력 붕괴 감지 시 추론 강도 하향 재시도) |
| **Stage 2: 묶음 대화 대본** | `gemini-helium` | `low` | 고정 원문 프리픽스(컨텍스트 캐싱 극대화) + 2~3회 묶음 생성으로 호출·토큰 절감 (분량에 따라 25~45분 자동 조절, 최대 60분) |
| **Stage 2: 다중 화자 TTS** | `gemini-3.8-flash-tts` | — | 2인 네이티브 멀티스피커 합성 + 조기 잘림 감지 시 문장 단위 자동 분할·재합성 및 0초 오디오 가드 (3인 예외 시 Cloud Chirp3-HD 병렬 자동 우회) |

> **무료 → 유료 자동 전환(`api_tier=auto`) & 할당량 보호**:
> - 모든 Gemini 호출은 `GEMINI_FREE_API_KEY`로 먼저 시도하며, 일일 할당량(RPD) 소진 시 실행 중간에 즉시 `GEMINI_API_KEY`(유료 프로젝트)로 전환해 끝까지 완주합니다.
> - `text` · `decision` · `tts` 모델 그룹은 할당량을 **독립적으로 관리**합니다.
> - 무료 티어에서 1.5초 이내 Fast-fail 503 오류가 연속 발생하면 180초 쿨다운에 진입해 무료 RPD 낭비를 차단합니다.

GitHub Actions에서 **`Actions → Deep Dive Knowledge Briefing → Run workflow`**로 수동 실행하면 텔레그램 알림과 `output/deep_dive/run_summary_*.json`에 단계별 실제 토큰·무료/유료 비용이 분리 기록됩니다.
- 특정 논문이나 PDF 링크를 직접 요약하려면 `source_url` 또는 `search_title` 입력칸을 사용하면 됩니다.

---

## 4. Google Drive 3단 아카이빙 설정 (선택 — 최초 1회)
시크릿을 등록하지 않아도 웹 리더·RSS·텔레그램은 정상 작동합니다. Google Drive 자동 백업을 켜려면:

1. Google Cloud Console에서 프로젝트 선택 → **Google Drive API** 및 **Google Sheets API** 사용 설정
2. **OAuth 동의 화면** 구성 (테스트 사용자에 본인 Gmail 추가)
3. **사용자 인증 정보 → OAuth 2.0 클라이언트 ID (데스크톱 앱)** 생성
4. 로컬 PC에서 1회 실행:
   ```bash
   python scripts/get_drive_refresh_token.py --client-id "<ID>" --client-secret "<SECRET>"
   ```
5. 출력된 값들을 GitHub 저장소 `Settings → Secrets and variables → Actions`에 등록:
   - `GOOGLE_DRIVE_CLIENT_ID`
   - `GOOGLE_DRIVE_CLIENT_SECRET`
   - `GOOGLE_DRIVE_REFRESH_TOKEN`
   - *(선택)* `GOOGLE_DRIVE_ROOT_FOLDER_ID` (미입력 시 드라이브 루트에 `Deep-Dive-Briefing` 폴더 자동 생성)

완료되면 매일 실행 시 Google Drive에 아래 구조로 자동 저장됩니다:
```text
Deep-Dive-Briefing/
├── Master_Index (Google Sheet)
└── <5대 핵심 분야>/
    └── [YYYY-MM-DD] <제목>/
        ├── [YYYY-MM-DD] <제목>.md (Markdown/Obsidian 호환 구조화 연구 노트)
        ├── [YYYY-MM-DD] <제목>_대본.md (대화형 오디오 대본 전문)
        ├── <원문>.pdf (PDF 확보 시 — NotebookLM 등 활용 가능)
        └── full_text.txt
```
