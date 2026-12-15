package io.github.dndlr56.briefing

import io.github.dndlr56.briefing.core.DEFAULT_BASE_URL
import io.github.dndlr56.briefing.core.formatDisplayDate
import io.github.dndlr56.briefing.core.isEpisodeCompleted
import io.github.dndlr56.briefing.core.normalizeBaseUrl
import io.github.dndlr56.briefing.core.sanitizeGuidForFilename
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class BriefingCoreUtilsTest {
  @Test
  fun sanitizeGuidForFilename_replacesUnsafeCharacters() {
    assertEquals(
        "deep-dive-2026-12-05-econ_geopolitics",
        sanitizeGuidForFilename("deep-dive-2026-12-05-econ_geopolitics")
    )
    assertEquals(
        "https___example.com_a_b",
        sanitizeGuidForFilename("https://example.com/a?b")
    )
    assertEquals("episode", sanitizeGuidForFilename("   "))
  }

  @Test
  fun isEpisodeCompleted_handlesNearEndAndThreshold() {
    assertFalse(isEpisodeCompleted(0, 0))
    assertFalse(isEpisodeCompleted(500, 1000))
    assertTrue(isEpisodeCompleted(991, 1000))
    assertTrue(isEpisodeCompleted(970, 1000))
    assertFalse(isEpisodeCompleted(960, 1000))
  }

  @Test
  fun formatDisplayDate_formatsEightDigitsAndHyphens() {
    assertEquals("2026.12.15", formatDisplayDate("20261215"))
    assertEquals("2026.12.15", formatDisplayDate("2026-12-15"))
    assertEquals("", formatDisplayDate(""))
  }

  @Test
  fun normalizeBaseUrl_handlesBlankSchemeAndTrailingSlash() {
    assertEquals(DEFAULT_BASE_URL, normalizeBaseUrl(""))
    assertEquals(DEFAULT_BASE_URL, normalizeBaseUrl("   "))
    assertEquals("https://example.com/feed/", normalizeBaseUrl("example.com/feed"))
    assertEquals("http://localhost:8080/", normalizeBaseUrl("http://localhost:8080"))
  }
}
