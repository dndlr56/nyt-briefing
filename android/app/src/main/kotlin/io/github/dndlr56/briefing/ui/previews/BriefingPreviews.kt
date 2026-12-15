package io.github.dndlr56.briefing.ui.previews

import androidx.compose.runtime.Composable
import androidx.compose.ui.tooling.preview.Preview
import io.github.dndlr56.briefing.data.model.BriefingChannel
import io.github.dndlr56.briefing.data.model.DeepDiveDomain
import io.github.dndlr56.briefing.data.model.DetailViewTab
import io.github.dndlr56.briefing.data.model.Episode
import io.github.dndlr56.briefing.data.model.HeadlineFontStyle
import io.github.dndlr56.briefing.data.model.ParsedTranscript
import io.github.dndlr56.briefing.data.model.ThemeMode
import io.github.dndlr56.briefing.data.model.TranscriptSegment
import io.github.dndlr56.briefing.data.update.AppUpdateRelease
import io.github.dndlr56.briefing.ui.AppUpdateUiState
import io.github.dndlr56.briefing.ui.BriefingRootScaffold
import io.github.dndlr56.briefing.ui.BriefingUiState
import io.github.dndlr56.briefing.ui.MainNavTab
import io.github.dndlr56.briefing.ui.screens.OnboardingScreen
import io.github.dndlr56.briefing.ui.theme.BriefingTheme

object SampleBriefingData {
  val morningEpisodes =
      listOf(
          Episode(
              guid = "global-briefing-20261205-072532",
              channel = BriefingChannel.MORNING,
              dateSlug = "20261205",
              title = "글로벌 모닝 브리핑 | 2026.12.05",
              publishedIso = "2026-12-05T07:25:32+09:00",
              fileSizeBytes = 9_615_213L,
              durationSeconds = 801,
              summaryPlain =
                  "엔비디아 미 상원 청문회 후폭풍과 오픈AI 매출 부진 소식, TSMC의 미국 내 대규모 투자 확대와 11월 고용 쇼크까지 오늘의 핵심 글로벌 이슈를 짚어드립니다.",
              descriptionHtml =
                  "<p><strong>1. [테크·AI] 젠슨 황 미 상원 청문회 후폭풍</strong></p><p>미 상원 은행위원회가 AI 칩 수출 통제와 관련해 추가 소환 조사를 예고하며 기술주 전반에 경계감이 커졌습니다.</p><p><strong>2. [경제·투자] TSMC 미국 내 첨단 패키징 투자 확대</strong></p><p>애리조나 팹 증설과 함께 현지 패키징 라인 구축 일정이 앞당겨졌습니다.</p>",
              playbackPositionSec = 245,
              isBookmarked = true
          ),
          Episode(
              guid = "global-briefing-20261204-063310",
              channel = BriefingChannel.MORNING,
              dateSlug = "20261204",
              title = "글로벌 모닝 브리핑 | 2026.12.04",
              publishedIso = "2026-12-04T06:33:10+09:00",
              fileSizeBytes = 10_240_000L,
              durationSeconds = 920,
              summaryPlain =
                  "유럽중앙은행의 금리 동결 시사와 글로벌 전력망 병목 해소 투자, 바이오테크 신약 임상 결과까지 주요 외신 라운드업입니다.",
              isCompleted = true,
              isDownloaded = true
          ),
          Episode(
              guid = "global-briefing-20261203-071000",
              channel = BriefingChannel.MORNING,
              dateSlug = "20261203",
              title = "글로벌 모닝 브리핑 | 2026.12.03",
              publishedIso = "2026-12-03T07:10:00+09:00",
              fileSizeBytes = 9_120_000L,
              durationSeconds = 780,
              summaryPlain =
                  "미 연준 베이지북 경기 진단과 글로벌 해운 운임 반등, 유럽 친환경 보조금 개편안을 정리해 드립니다."
          )
      )

  val deepDiveEpisodes =
      listOf(
          Episode(
              guid = "deep-dive-2026-12-05-econ_geopolitics-192715",
              channel = BriefingChannel.DEEP_DIVE,
              dateSlug = "2026-12-05",
              themeId = "econ_geopolitics",
              themeLabel = "🌐 경제·금융·지정학",
              subSubjectKr = "경제·의사결정·예측과학",
              title = "예측의 이론과 실제: 불확실성 하의 의사결정을 위한 백과사전식 리뷰",
              subtitle =
                  "경제·경영·통계·기계학습을 아우르는 예측 방법론의 이론적 토대와 재고·소매·신제품 수요 예측 적용 구조를 집대성한 참고 문헌",
              dialogueCastSummary = "2인 대화",
              publishedIso = "2026-12-05T19:27:15+09:00",
              articleUrl = "https://dndlr56.github.io/nyt-briefing/deep/",
              fileSizeBytes = 18_420_000L,
              durationSeconds = 1534,
              wosEditions = listOf("SSCI"),
              sourceUrls = listOf("https://doi.org/10.1016/j.ijforecast.2021.11.001"),
              summaryPlain =
                  "단순 통계 모형과 딥러닝 예측의 결합이 실제 공급망 의사결정에서 왜 강건한 성과를 내는지, 확률 예측과 재고 안전수준 산정 공식을 중심으로 해부합니다.",
              descriptionHtml =
                  "<h2>핵심 요약</h2><p>이 논문은 예측 과학의 이론(2장)과 실무(3장)를 하나로 연결합니다. 특히 단일 블랙박스 모형보다 통계·머신러닝 앙상블이 구조적 변화에서 높은 안정성을 보임을 실증합니다.</p><h2>1. 확률 예측과 의사결정 비용</h2><p>점 예측만으로는 재고 부족과 과잉 보유의 비대칭 비용을 통제할 수 없으므로 분위수 기반 확률 예측이 필수적입니다.</p>",
              playbackPositionSec = 412,
              isBookmarked = true,
              isDownloaded = true
          ),
          Episode(
              guid = "deep-dive-2026-12-04-ai_tech-181700",
              channel = BriefingChannel.DEEP_DIVE,
              dateSlug = "2026-12-04",
              themeId = "ai_tech",
              themeLabel = "🤖 AI·기술·사회",
              subSubjectKr = "추론 모델·테스트 타임 컴퓨트",
              title = "추론 시점 연산 확장은 언제 지능을 높이고 언제 실패하는가",
              subtitle = "대규모 언어 모델의 검증기 기반 탐색과 자기수정 한계 분석",
              dialogueCastSummary = "2인 대화",
              publishedIso = "2026-12-04T18:17:00+09:00",
              fileSizeBytes = 21_100_000L,
              durationSeconds = 1860,
              wosEditions = listOf("SCIE"),
              summaryPlain =
                  "추론 토큰을 늘릴수록 성능이 선형 상승한다는 통념을 검증하고, 보상 모델 오류 누적과 탐색 다양성 붕괴 조건을 실험적으로 규명합니다."
          ),
          Episode(
              guid = "deep-dive-2026-12-03-health_medicine-181700",
              channel = BriefingChannel.DEEP_DIVE,
              dateSlug = "2026-12-03",
              themeId = "health_medicine",
              themeLabel = "🧬 의학·건강·장수",
              subSubjectKr = "대사질환·장내 미생물",
              title = "GLP-1 계열 약물의 장기 심혈관 보호 기전과 근육량 보존 전략",
              subtitle = "대규모 다기관 임상 추적 데이터와 저항성 운동 병행 효과 메타분석",
              dialogueCastSummary = "2인 대화",
              publishedIso = "2026-12-03T18:17:00+09:00",
              fileSizeBytes = 17_800_000L,
              durationSeconds = 1490,
              wosEditions = listOf("SCIE"),
              summaryPlain =
                  "체중 감량 이상의 항염증·혈관 내피 개선 효과가 어떤 경로로 나타나는지, 제지방 손실 최소화를 위한 단백질·근력 프로토콜과 함께 살펴봅니다."
          )
      )

  val sampleTranscript =
      ParsedTranscript(
          isMeasuredTiming = true,
          hasFullScript = true,
          segments =
              listOf(
                  TranscriptSegment(
                      index = 0,
                      section = "오프닝",
                      speaker = "지수 (진행)",
                      speakerSlot = 1,
                      text =
                          "오늘 살펴볼 문헌은 예측의 이론과 실제라는 대규모 리뷰 논문입니다. 불확실한 미래 앞에서 의사결정을 내리기 위한 핵심 방법론을 짚어봅니다.",
                      startSec = 0f,
                      endSec = 240f
                  ),
                  TranscriptSegment(
                      index = 1,
                      section = "Chapter 1. 확률 예측 패러다임",
                      speaker = "현수 (해설)",
                      speakerSlot = 2,
                      text =
                          "네, 점 예측 하나만으로는 재고 부족과 과잉 보유의 비대칭 비용을 통제하기 어렵습니다. 그래서 분포 전체를 추정하는 확률 예측과 결합 모형이 실무에서 압도적으로 강건한 성과를 냅니다.",
                      startSec = 240f,
                      endSec = 520f
                  ),
                  TranscriptSegment(
                      index = 2,
                      section = "Chapter 1. 확률 예측 패러다임",
                      speaker = "지수 (진행)",
                      speakerSlot = 1,
                      text =
                          "그렇다면 딥러닝이나 최신 기계학습 모형이 항상 전통적인 통계 모형을 앞서는 것도 아니겠네요?",
                      startSec = 520f,
                      endSec = 760f
                  )
              )
      )

  fun baseUiState(
      tab: MainNavTab = MainNavTab.MORNING,
      themeMode: ThemeMode = ThemeMode.LIGHT,
      domain: DeepDiveDomain = DeepDiveDomain.ALL,
      detailGuid: String? = null,
      detailTab: DetailViewTab = DetailViewTab.SUMMARY
  ) =
      BriefingUiState(
          selectedTab = tab,
          selectedDeepDomain = domain,
          morningEpisodes = morningEpisodes,
          deepDiveEpisodes = deepDiveEpisodes,
          themeMode = themeMode,
          headlineFontStyle = HeadlineFontStyle.SANS,
          detailEpisodeGuid = detailGuid,
          detailTab = detailTab,
          detailTranscript = if (detailGuid != null) sampleTranscript else null,
          activeEpisodeGuid = deepDiveEpisodes.first().guid,
          isPlaying = true,
          currentPositionSec = 412,
          playbackSpeed = 1.25f,
          totalOfflineBytes = 28_660_000L
      )
}

@Preview(showSystemUi = true, name = "1. 모닝 피드 (라이트)")
@Composable
fun MorningFeedLightPreview() {
  BriefingTheme(themeMode = ThemeMode.LIGHT) {
    BriefingRootScaffold(
        uiState = SampleBriefingData.baseUiState(tab = MainNavTab.MORNING, themeMode = ThemeMode.LIGHT)
    )
  }
}

@Preview(showSystemUi = true, name = "2. Deep Dive 피드 (라이트)")
@Composable
fun DeepDiveFeedLightPreview() {
  BriefingTheme(themeMode = ThemeMode.LIGHT) {
    BriefingRootScaffold(
        uiState = SampleBriefingData.baseUiState(tab = MainNavTab.DEEP_DIVE, themeMode = ThemeMode.LIGHT)
    )
  }
}

@Preview(showSystemUi = true, name = "3. Deep Dive 피드 (다크)")
@Composable
fun DeepDiveFeedDarkPreview() {
  BriefingTheme(themeMode = ThemeMode.DARK) {
    BriefingRootScaffold(
        uiState = SampleBriefingData.baseUiState(tab = MainNavTab.DEEP_DIVE, themeMode = ThemeMode.DARK)
    )
  }
}

@Preview(showSystemUi = true, name = "4. 에피소드 상세 + 플레이어 (라이트)")
@Composable
fun EpisodeDetailLightPreview() {
  BriefingTheme(themeMode = ThemeMode.LIGHT) {
    BriefingRootScaffold(
        uiState =
            SampleBriefingData.baseUiState(
                tab = MainNavTab.DEEP_DIVE,
                themeMode = ThemeMode.LIGHT,
                detailGuid = SampleBriefingData.deepDiveEpisodes.first().guid
            )
    )
  }
}

@Preview(showSystemUi = true, name = "5. 에피소드 상세 + 플레이어 (다크)")
@Composable
fun EpisodeDetailDarkPreview() {
  BriefingTheme(themeMode = ThemeMode.DARK) {
    BriefingRootScaffold(
        uiState =
            SampleBriefingData.baseUiState(
                tab = MainNavTab.DEEP_DIVE,
                themeMode = ThemeMode.DARK,
                detailGuid = SampleBriefingData.deepDiveEpisodes.first().guid
            )
    )
  }
}

@Preview(showSystemUi = true, name = "6. 대화 대본 팔로업 (라이트)")
@Composable
fun EpisodeDetailTranscriptLightPreview() {
  BriefingTheme(themeMode = ThemeMode.LIGHT) {
    BriefingRootScaffold(
        uiState =
            SampleBriefingData.baseUiState(
                tab = MainNavTab.DEEP_DIVE,
                themeMode = ThemeMode.LIGHT,
                detailGuid = SampleBriefingData.deepDiveEpisodes.first().guid,
                detailTab = DetailViewTab.TRANSCRIPT
            )
    )
  }
}

@Preview(showSystemUi = true, name = "7. 대화 대본 팔로업 (다크)")
@Composable
fun EpisodeDetailTranscriptDarkPreview() {
  BriefingTheme(themeMode = ThemeMode.DARK) {
    BriefingRootScaffold(
        uiState =
            SampleBriefingData.baseUiState(
                tab = MainNavTab.DEEP_DIVE,
                themeMode = ThemeMode.DARK,
                detailGuid = SampleBriefingData.deepDiveEpisodes.first().guid,
                detailTab = DetailViewTab.TRANSCRIPT
            )
    )
  }
}

@Preview(showSystemUi = true, name = "5. 보관함")
@Composable
fun LibraryLightPreview() {
  BriefingTheme(themeMode = ThemeMode.LIGHT) {
    BriefingRootScaffold(
        uiState = SampleBriefingData.baseUiState(tab = MainNavTab.LIBRARY, themeMode = ThemeMode.LIGHT)
    )
  }
}

@Preview(showSystemUi = true, name = "6. 설정")
@Composable
fun SettingsLightPreview() {
  BriefingTheme(themeMode = ThemeMode.LIGHT) {
    BriefingRootScaffold(
        uiState = SampleBriefingData.baseUiState(tab = MainNavTab.SETTINGS, themeMode = ThemeMode.LIGHT)
    )
  }
}

@Preview(showSystemUi = true, name = "8. 온보딩 1/4 (라이트)")
@Composable
fun OnboardingLightPreview() {
  BriefingTheme(themeMode = ThemeMode.LIGHT) {
    OnboardingScreen(
        notificationsEnabled = true,
        onToggleNotifications = {},
        onFinish = {},
        initialPage = 0
    )
  }
}

@Preview(showSystemUi = true, name = "8b. 온보딩 2/4 (대본·플레이어)")
@Composable
fun OnboardingPage2LightPreview() {
  BriefingTheme(themeMode = ThemeMode.LIGHT) {
    OnboardingScreen(
        notificationsEnabled = true,
        onToggleNotifications = {},
        onFinish = {},
        initialPage = 1
    )
  }
}

@Preview(showSystemUi = true, name = "8c. 온보딩 3/4 (오프라인·테마)")
@Composable
fun OnboardingPage3LightPreview() {
  BriefingTheme(themeMode = ThemeMode.LIGHT) {
    OnboardingScreen(
        notificationsEnabled = true,
        onToggleNotifications = {},
        onFinish = {},
        initialPage = 2
    )
  }
}

@Preview(showSystemUi = true, name = "8d. 온보딩 4/4 (알림)")
@Composable
fun OnboardingPage4LightPreview() {
  BriefingTheme(themeMode = ThemeMode.LIGHT) {
    OnboardingScreen(
        notificationsEnabled = true,
        onToggleNotifications = {},
        onFinish = {},
        initialPage = 3
    )
  }
}

@Preview(showSystemUi = true, name = "9. 인앱 업데이트 팝업")
@Composable
fun UpdateDialogLightPreview() {
  val sampleRelease =
      AppUpdateRelease(
          tagName = "v1.1.0",
          versionName = "1.1.0",
          title = "Briefing v1.1.0",
          highlights =
              listOf(
                  "하단 재생바에 X 닫기 버튼과 스와이프 종료 제스처를 추가했어요.",
                  "Deep Dive 상세 화면 상단의 중복 제목을 줄여 본문 읽기 공간을 넓혔어요.",
                  "앱 안에서 새 버전과 변경사항을 보고 바로 업데이트할 수 있어요.",
                  "첫 실행 시 앱 사용 안내 화면을 추가했어요."
              ),
          rawNotes = "",
          apkUrl = "https://example.com/Briefing-v1.1.0.apk",
          apkFileName = "Briefing-v1.1.0.apk",
          apkSizeBytes = 14_800_000L,
          checksumUrl = "",
          htmlUrl = "https://github.com/dndlr56/nyt-briefing/releases/tag/v1.1.0"
      )
  BriefingTheme(themeMode = ThemeMode.LIGHT) {
    BriefingRootScaffold(
        uiState = SampleBriefingData.baseUiState(tab = MainNavTab.MORNING, themeMode = ThemeMode.LIGHT),
        updateUiState =
            AppUpdateUiState(
                appVersionName = "1.0.0",
                availableUpdate = sampleRelease,
                showUpdateDialog = true
            )
    )
  }
}
