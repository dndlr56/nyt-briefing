package io.github.dndlr56.briefing

import io.github.dndlr56.briefing.data.model.BriefingChannel
import io.github.dndlr56.briefing.data.model.TranscriptSegment
import io.github.dndlr56.briefing.ui.components.computeTranscriptScrollOffsetPx
import io.github.dndlr56.briefing.ui.components.formatTranscriptSegmentLabel
import io.github.dndlr56.briefing.ui.components.isActiveItemMeaningfullyVisible
import io.github.dndlr56.briefing.ui.components.shouldShowExternalSectionHeader
import io.github.dndlr56.briefing.ui.components.shouldUseTopAnchor
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class TranscriptFollowLogicTest {
  @Test
  fun shouldUseTopAnchor_handlesMorningSummaryAndDialogueTurns() {
    val dialogueTurn =
        TranscriptSegment(
            index = 1,
            section = "Chapter 1",
            speaker = "지수 (진행)",
            text = "핵심 쟁점을 짚어보겠습니다.",
            startSec = 30f,
            endSec = 60f
        )
    val morningStory =
        TranscriptSegment(
            index = 1,
            section = "기사 1",
            speaker = "앵커",
            headline = "엔비디아 상원 청문회 후폭풍",
            category = "테크·AI",
            text = "미 상원에서 수출 통제 관련 추가 청문회가 열렸습니다.",
            startSec = 30f,
            endSec = 110f
        )
    val summaryStory =
        dialogueTurn.copy(section = "기사 1", headline = "", isSummaryStory = true)

    assertFalse(shouldUseTopAnchor(BriefingChannel.DEEP_DIVE, dialogueTurn))
    assertTrue(shouldUseTopAnchor(BriefingChannel.MORNING, dialogueTurn))
    assertTrue(shouldUseTopAnchor(BriefingChannel.DEEP_DIVE, morningStory))
    assertTrue(shouldUseTopAnchor(BriefingChannel.DEEP_DIVE, summaryStory))
  }

  @Test
  fun computeTranscriptScrollOffsetPx_positionsTopOrUpperMiddle() {
    assertEquals(
        0,
        computeTranscriptScrollOffsetPx(
            activeIndex = 0,
            useTopAnchor = false,
            viewportHeightPx = 1000,
            fallbackContextOffsetPx = 240
        )
    )
    assertEquals(
        0,
        computeTranscriptScrollOffsetPx(
            activeIndex = 3,
            useTopAnchor = true,
            viewportHeightPx = 1000,
            fallbackContextOffsetPx = 240
        )
    )
    assertEquals(
        -220,
        computeTranscriptScrollOffsetPx(
            activeIndex = 3,
            useTopAnchor = false,
            viewportHeightPx = 1000,
            fallbackContextOffsetPx = 240
        )
    )
    assertEquals(
        -240,
        computeTranscriptScrollOffsetPx(
            activeIndex = 3,
            useTopAnchor = false,
            viewportHeightPx = 0,
            fallbackContextOffsetPx = 240
        )
    )
  }

  @Test
  fun isActiveItemMeaningfullyVisible_handlesShortAndLongSegments() {
    // Short item fully visible inside 0..1000 viewport
    assertTrue(
        isActiveItemMeaningfullyVisible(
            itemOffset = 200,
            itemSize = 180,
            viewportStartOffset = 0,
            viewportEndOffset = 1000
        )
    )

    // Short item barely peeking at the bottom (40px of 200px = 20%, and 4% of viewport)
    assertFalse(
        isActiveItemMeaningfullyVisible(
            itemOffset = 960,
            itemSize = 200,
            viewportStartOffset = 0,
            viewportEndOffset = 1000
        )
    )

    // Short item barely peeking at the top (30px of 200px = 15%)
    assertFalse(
        isActiveItemMeaningfullyVisible(
            itemOffset = -170,
            itemSize = 200,
            viewportStartOffset = 0,
            viewportEndOffset = 1000
        )
    )

    // Long Morning story taller than viewport (1400px), anchored at top -> fills 100% of viewport
    assertTrue(
        isActiveItemMeaningfullyVisible(
            itemOffset = 0,
            itemSize = 1400,
            viewportStartOffset = 0,
            viewportEndOffset = 1000
        )
    )

    // Long Morning story scrolled partway (420px visible of 1000px viewport = 42% >= 35%)
    assertTrue(
        isActiveItemMeaningfullyVisible(
            itemOffset = -980,
            itemSize = 1400,
            viewportStartOffset = 0,
            viewportEndOffset = 1000
        )
    )

    // Long Morning story barely peeking at bottom (120px visible = 8.5% of item, 12% of viewport)
    assertFalse(
        isActiveItemMeaningfullyVisible(
            itemOffset = 880,
            itemSize = 1400,
            viewportStartOffset = 0,
            viewportEndOffset = 1000
        )
    )
  }

  @Test
  fun shouldShowExternalSectionHeader_onlyShowsForDialogueSections() {
    val deepDiveOpening =
        TranscriptSegment(index = 0, section = "오프닝", speaker = "지수", text = "안녕", startSec = 0f, endSec = 10f)
    val deepDiveSameSection =
        TranscriptSegment(index = 1, section = "오프닝", speaker = "현수", text = "네", startSec = 10f, endSec = 20f)
    val morningStory =
        TranscriptSegment(
            index = 1,
            section = "기사 1",
            speaker = "앵커",
            headline = "제목",
            text = "본문",
            startSec = 10f,
            endSec = 60f
        )
    val morningSummaryStory = morningStory.copy(headline = "", isSummaryStory = true)

    assertTrue(shouldShowExternalSectionHeader(deepDiveOpening, previousSection = ""))
    assertFalse(shouldShowExternalSectionHeader(deepDiveSameSection, previousSection = "오프닝"))
    assertFalse(shouldShowExternalSectionHeader(morningStory, previousSection = "오프닝"))
    assertFalse(shouldShowExternalSectionHeader(morningSummaryStory, previousSection = ""))
  }

  @Test
  fun formatTranscriptSegmentLabel_avoidsDuplicateOpeningLabel() {
    val morningOpening =
        TranscriptSegment(
            index = 0,
            section = "오프닝",
            category = "오프닝",
            headline = "오늘의 글로벌 뉴스 흐름",
            text = "안녕하세요.",
            startSec = 0f,
            endSec = 20f
        )
    val morningStory =
        TranscriptSegment(
            index = 1,
            section = "기사 1",
            category = "테크·AI",
            headline = "엔비디아 상원 청문회 후폭풍",
            text = "본문",
            startSec = 20f,
            endSec = 100f
        )
    val deepDiveTurn =
        TranscriptSegment(
            index = 0,
            section = "Chapter 1",
            speaker = "지수 (진행)",
            text = "대화",
            startSec = 0f,
            endSec = 20f
        )
    val blankSpeakerTurn = deepDiveTurn.copy(speaker = "")

    assertEquals("오프닝", formatTranscriptSegmentLabel(morningOpening))
    assertEquals("기사 1 · 테크·AI", formatTranscriptSegmentLabel(morningStory))
    assertEquals("지수 (진행)", formatTranscriptSegmentLabel(deepDiveTurn))
    assertEquals("화자", formatTranscriptSegmentLabel(blankSpeakerTurn))
  }
}
