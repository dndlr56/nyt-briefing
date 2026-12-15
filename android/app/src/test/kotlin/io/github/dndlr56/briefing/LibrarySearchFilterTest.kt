package io.github.dndlr56.briefing

import io.github.dndlr56.briefing.data.model.BriefingChannel
import io.github.dndlr56.briefing.data.model.Episode
import io.github.dndlr56.briefing.data.model.LibraryTab
import io.github.dndlr56.briefing.ui.MainNavTab
import io.github.dndlr56.briefing.ui.screens.filterLibraryEpisodes
import io.github.dndlr56.briefing.ui.shouldShowTopBarSearch
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class LibrarySearchFilterTest {
  private val bookmarkedOnly =
      Episode(
          guid = "ep-bookmark",
          channel = BriefingChannel.MORNING,
          dateSlug = "20261210",
          title = "AI 반도체 동향",
          subtitle = "NVIDIA export update",
          summaryPlain = "엔비디아 수출 규제 요약",
          subSubjectKr = "반도체·지정학",
          themeLabel = "AI·기술",
          isBookmarked = true
      )

  private val downloadedOnly =
      Episode(
          guid = "ep-download",
          channel = BriefingChannel.DEEP_DIVE,
          dateSlug = "2026-12-09",
          title = "금리 인하 사이클 분석",
          subtitle = "Federal Reserve policy path",
          summaryPlain = "연준 금리 경로와 채권 시장 반응",
          subSubjectKr = "통화정책",
          themeLabel = "경제·지정학",
          isDownloaded = true
      )

  private val historyOnly =
      Episode(
          guid = "ep-history-pos",
          channel = BriefingChannel.MORNING,
          dateSlug = "20261208",
          title = "바이오 신약 임상",
          subtitle = "GLP-1 trial review",
          summaryPlain = "장기 심혈관 보호 효과",
          subSubjectKr = "대사질환",
          themeLabel = "의학·건강",
          playbackPositionSec = 120
      )

  private val historyCompleted =
      Episode(
          guid = "ep-history-done",
          channel = BriefingChannel.DEEP_DIVE,
          dateSlug = "2026-12-07",
          title = "인지과학과 기억",
          subtitle = "Memory consolidation",
          summaryPlain = "수면 중 기억 공고화",
          subSubjectKr = "뇌인지",
          themeLabel = "과학·뇌인지",
          isCompleted = true
      )

  private val unarchived =
      Episode(
          guid = "ep-plain",
          channel = BriefingChannel.MORNING,
          dateSlug = "20261206",
          title = "AI 반도체 일반 피드",
          subtitle = "Not in library",
          summaryPlain = "보관함에 없는 에피소드",
          subSubjectKr = "반도체",
          themeLabel = "AI·기술"
      )

  private val allEpisodes =
      listOf(bookmarkedOnly, downloadedOnly, historyOnly, historyCompleted, unarchived)

  @Test
  fun shouldShowTopBarSearch_onlyForMorningAndDeepDive() {
    assertTrue(shouldShowTopBarSearch(MainNavTab.MORNING))
    assertTrue(shouldShowTopBarSearch(MainNavTab.DEEP_DIVE))
    assertFalse(shouldShowTopBarSearch(MainNavTab.LIBRARY))
    assertFalse(shouldShowTopBarSearch(MainNavTab.SETTINGS))
  }

  @Test
  fun filterLibraryEpisodes_blankOrWhitespaceQueryReturnsSegmentOnly() {
    assertEquals(
        listOf(bookmarkedOnly),
        filterLibraryEpisodes(allEpisodes, LibraryTab.BOOKMARKS, "   ")
    )
    assertEquals(
        listOf(downloadedOnly),
        filterLibraryEpisodes(allEpisodes, LibraryTab.DOWNLOADS, "")
    )
    assertEquals(
        listOf(historyOnly, historyCompleted),
        filterLibraryEpisodes(allEpisodes, LibraryTab.HISTORY, "\t")
    )
  }

  @Test
  fun filterLibraryEpisodes_matchesAllFiveFieldsCaseInsensitivelyWithinSegment() {
    // title match (also confirms unarchived matching episode is excluded)
    assertEquals(
        listOf(bookmarkedOnly),
        filterLibraryEpisodes(allEpisodes, LibraryTab.BOOKMARKS, "ai 반도체")
    )
    // subtitle match (case-insensitive)
    assertEquals(
        listOf(bookmarkedOnly),
        filterLibraryEpisodes(allEpisodes, LibraryTab.BOOKMARKS, "nvidia")
    )
    // summaryPlain match
    assertEquals(
        listOf(downloadedOnly),
        filterLibraryEpisodes(allEpisodes, LibraryTab.DOWNLOADS, "채권 시장")
    )
    // subSubjectKr match
    assertEquals(
        listOf(historyOnly),
        filterLibraryEpisodes(allEpisodes, LibraryTab.HISTORY, "대사질환")
    )
    // themeLabel match
    assertEquals(
        listOf(historyCompleted),
        filterLibraryEpisodes(allEpisodes, LibraryTab.HISTORY, "뇌인지")
    )
  }

  @Test
  fun filterLibraryEpisodes_excludesMatchesOutsideActiveSegmentAndReturnsEmptyWhenNone() {
    assertEquals(
        emptyList<Episode>(),
        filterLibraryEpisodes(allEpisodes, LibraryTab.DOWNLOADS, "엔비디아")
    )
    assertEquals(
        emptyList<Episode>(),
        filterLibraryEpisodes(allEpisodes, LibraryTab.BOOKMARKS, "금리")
    )
    assertEquals(
        emptyList<Episode>(),
        filterLibraryEpisodes(allEpisodes, LibraryTab.HISTORY, "존재하지않는검색어")
    )
  }
}
