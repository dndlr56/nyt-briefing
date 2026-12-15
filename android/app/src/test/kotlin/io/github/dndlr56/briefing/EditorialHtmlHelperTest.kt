package io.github.dndlr56.briefing

import io.github.dndlr56.briefing.data.model.AccentPalette
import io.github.dndlr56.briefing.data.model.PaperTone
import io.github.dndlr56.briefing.data.model.ReaderFontScale
import io.github.dndlr56.briefing.ui.components.EditorialHtmlHelper
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class EditorialHtmlHelperTest {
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

  @Test
  fun resolveReaderCssPalette_defaultsMatchOriginalCobaltPalette() {
    val lightDefault = EditorialHtmlHelper.resolveReaderCssPalette(isDark = false)
    assertEquals("#FFFFFF", lightDefault.surfaceSheet)
    assertEquals("#1E40AF", lightDefault.accent)

    val darkDefault = EditorialHtmlHelper.resolveReaderCssPalette(isDark = true)
    assertEquals("#121A26", darkDefault.surfaceSheet)
    assertEquals("#7FB3FF", darkDefault.accent)
  }

  @Test
  fun readerHtmlAndDeepDiveJs_applyCustomAccentAndPaperTone() {
    val sepiaForestHtml =
        EditorialHtmlHelper.buildMorningReaderHtml(
            descriptionHtml = "<p>테스트</p>",
            isDark = false,
            fontScale = ReaderFontScale.NORMAL,
            useSerifHeadings = false,
            accentPalette = AccentPalette.FOREST,
            paperTone = PaperTone.SEPIA
        )
    assertTrue(sepiaForestHtml.contains("#F7F0E1"))
    assertTrue(sepiaForestHtml.contains("#166534"))

    val warmDarkAmberHtml =
        EditorialHtmlHelper.buildMorningReaderHtml(
            descriptionHtml = "<p>테스트</p>",
            isDark = true,
            fontScale = ReaderFontScale.NORMAL,
            useSerifHeadings = false,
            accentPalette = AccentPalette.AMBER,
            paperTone = PaperTone.WARM_PAPER
        )
    assertTrue(warmDarkAmberHtml.contains("#1B1916"))
    assertTrue(warmDarkAmberHtml.contains("#FCD34D"))

    val deepJs =
        EditorialHtmlHelper.buildDeepDiveInjectionJs(
            isDark = false,
            fontScale = ReaderFontScale.NORMAL,
            accentPalette = AccentPalette.BURGUNDY,
            paperTone = PaperTone.SEPIA
        )
    assertTrue(deepJs.contains("--accent: #9F1239"))
    assertTrue(deepJs.contains("--surface-sheet: #F7F0E1"))
    assertTrue(deepJs.contains("--surface-page: #EFE4CE"))
  }
}
