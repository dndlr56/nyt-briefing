package io.github.dndlr56.briefing

import io.github.dndlr56.briefing.data.model.BriefingChannel
import io.github.dndlr56.briefing.data.model.Episode
import io.github.dndlr56.briefing.worker.BriefingNotificationHelper
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test

class BriefingNotificationHelperTest {
  @Test
  fun morningNotification_isConciseWithoutDuplicatePrefixOrLongSummary() {
    val episode =
        Episode(
            guid = "global-briefing-20261215-063300",
            channel = BriefingChannel.MORNING,
            dateSlug = "20261215",
            title = "글로벌 모닝 브리핑 | 2026.12.15",
            summaryPlain = "긴 요약 인트로입니다. 주요 소식: 기사1 / 기사2 / 기사3"
        )

    val content = BriefingNotificationHelper.buildNotificationContent(episode)

    assertEquals("새 모닝 브리핑 · 2026.12.15", content.title)
    assertEquals("글로벌 외신 오디오 브리핑이 도착했어요.", content.body)
    assertFalse(content.body.contains("기사1"))
  }

  @Test
  fun deepDiveNotification_showsDomainTitleAndCleanedHeadline() {
    val episode =
        Episode(
            guid = "deep-dive-2026-12-15-ai_tech-181700",
            channel = BriefingChannel.DEEP_DIVE,
            dateSlug = "2026-12-15",
            themeId = "ai_tech",
            title = "[AI·기술·사회] 추론 시점 연산 확장은 언제 지능을 높이는가 | 2026.12.15",
            subtitle = "아주 긴 부제 설명입니다."
        )

    val content = BriefingNotificationHelper.buildNotificationContent(episode)

    assertEquals("새 Deep Dive · AI·기술", content.title)
    assertEquals("추론 시점 연산 확장은 언제 지능을 높이는가", content.body)
  }

  @Test
  fun notificationContent_fallsBackCleanlyWhenOptionalFieldsBlank() {
    val morningNoDate =
        Episode(
            guid = "m-1",
            channel = BriefingChannel.MORNING,
            dateSlug = "",
            title = "글로벌 모닝 브리핑"
        )
    assertEquals("새 모닝 브리핑", BriefingNotificationHelper.buildNotificationContent(morningNoDate).title)

    val deepNoMeta =
        Episode(
            guid = "d-1",
            channel = BriefingChannel.DEEP_DIVE,
            dateSlug = "",
            themeId = "",
            title = "[기타] | 2026.12.15"
        )
    val deepContent = BriefingNotificationHelper.buildNotificationContent(deepNoMeta)
    assertEquals("새 Deep Dive", deepContent.title)
    assertEquals("새 심층 브리핑이 도착했어요.", deepContent.body)
  }
}
