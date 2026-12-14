package io.github.dndlr56.briefing

import io.github.dndlr56.briefing.data.model.ReaderFontScale
import io.github.dndlr56.briefing.ui.components.EditorialHtmlHelper
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class EditorialHtmlHelperTest {
  @Test
  fun sanitizeGuidForFilename_replacesUnsafeCharacters() {
    assertEquals(
        "deep-dive-2026-12-05-econ_geopolitics",
        EditorialHtmlHelper.sanitizeGuidForFilename("deep-dive-2026-12-05-econ_geopolitics")
    )
    assertEquals(
        "https___example.com_a_b",
        EditorialHtmlHelper.sanitizeGuidForFilename("https://example.com/a?b")
    )
    assertEquals("episode", EditorialHtmlHelper.sanitizeGuidForFilename("   "))
  }

  @Test
  fun isEpisodeCompleted_handlesNearEndAndThreshold() {
    assertFalse(EditorialHtmlHelper.isEpisodeCompleted(0, 0))
    assertFalse(EditorialHtmlHelper.isEpisodeCompleted(500, 1000))
    assertTrue(EditorialHtmlHelper.isEpisodeCompleted(991, 1000))
    assertTrue(EditorialHtmlHelper.isEpisodeCompleted(970, 1000))
    assertFalse(EditorialHtmlHelper.isEpisodeCompleted(960, 1000))
  }

  @Test
  fun buildMorningReaderHtml_injectsPaletteScaleAndBody() {
    val html =
        EditorialHtmlHelper.buildMorningReaderHtml(
            descriptionHtml = "<p><strong>1. 테스트 헤드라인</strong></p><p>본문 내용</p>",
            isDark = true,
            fontScale = ReaderFontScale.LARGE,
            useSerifHeadings = true
        )
    assertTrue(html.contains("#121A26"))
    assertTrue(html.contains("#7FB3FF"))
    assertTrue(html.contains("Noto Serif KR"))
    assertTrue(html.contains("1. 테스트 헤드라인"))
  }

  @Test
  fun buildDeepDiveInjectionJs_setsModeScaleAndChromeHiding() {
    val js = EditorialHtmlHelper.buildDeepDiveInjectionJs(isDark = false, fontScale = ReaderFontScale.XLARGE)
    assertTrue(js.contains("data-color-mode', 'light'"))
    assertTrue(js.contains("font-size: 130%"))
    assertTrue(js.contains(".audio-deck"))
    assertTrue(js.contains("header.masthead"))
    assertTrue(js.contains("article.paper-sheet > header"))
  }
}
