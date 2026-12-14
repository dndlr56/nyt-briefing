package io.github.dndlr56.briefing.ui.components

import io.github.dndlr56.briefing.data.model.AccentPalette
import io.github.dndlr56.briefing.data.model.PaperTone
import io.github.dndlr56.briefing.data.model.ReaderFontScale

data class ReaderCssPalette(
    val surfacePage: String,
    val surfaceSheet: String,
    val surfaceSubtle: String,
    val inkPrimary: String,
    val inkSecondary: String,
    val inkMuted: String,
    val accent: String,
    val accentHover: String,
    val accentSoft: String,
    val border: String,
    val borderStrong: String
)

object EditorialHtmlHelper {
  fun resolveReaderCssPalette(
      isDark: Boolean,
      accentPalette: AccentPalette = AccentPalette.COBALT,
      paperTone: PaperTone = PaperTone.DEFAULT
  ): ReaderCssPalette {
    val surfacePage: String
    val surfaceSheet: String
    val surfaceSubtle: String
    val inkPrimary: String
    val inkSecondary: String
    val inkMuted: String
    val border: String
    val borderStrong: String

    when (paperTone) {
      PaperTone.DEFAULT ->
          if (isDark) {
            surfacePage = "#0B1018"
            surfaceSheet = "#121A26"
            surfaceSubtle = "#1A2434"
            inkPrimary = "#E6EDF6"
            inkSecondary = "#B4C2D4"
            inkMuted = "#7C8FA6"
            border = "#223044"
            borderStrong = "#324662"
          } else {
            surfacePage = "#F5F7FA"
            surfaceSheet = "#FFFFFF"
            surfaceSubtle = "#EDF1F6"
            inkPrimary = "#0F172A"
            inkSecondary = "#334155"
            inkMuted = "#64748B"
            border = "#D8E0EA"
            borderStrong = "#BAC6D6"
          }
      PaperTone.WARM_PAPER ->
          if (isDark) {
            surfacePage = "#12110F"
            surfaceSheet = "#1B1916"
            surfaceSubtle = "#25221E"
            inkPrimary = "#F2ECE1"
            inkSecondary = "#C7BEB0"
            inkMuted = "#91877B"
            border = "#2F2B25"
            borderStrong = "#433D35"
          } else {
            surfacePage = "#F7F4EC"
            surfaceSheet = "#FFFDF8"
            surfaceSubtle = "#EFEAE0"
            inkPrimary = "#1C1917"
            inkSecondary = "#44403C"
            inkMuted = "#78716C"
            border = "#E4DDD0"
            borderStrong = "#CEC4B2"
          }
      PaperTone.SEPIA ->
          if (isDark) {
            surfacePage = "#17120D"
            surfaceSheet = "#211A13"
            surfaceSubtle = "#2C231A"
            inkPrimary = "#F3E8D6"
            inkSecondary = "#CBBBA3"
            inkMuted = "#96836B"
            border = "#382C20"
            borderStrong = "#4E3E2E"
          } else {
            surfacePage = "#EFE4CE"
            surfaceSheet = "#F7F0E1"
            surfaceSubtle = "#E7DAC0"
            inkPrimary = "#2B2118"
            inkSecondary = "#544332"
            inkMuted = "#7D6852"
            border = "#DAC9AC"
            borderStrong = "#C4AE8B"
          }
    }

    val accent: String
    val accentHover: String
    val accentSoft: String
    when (accentPalette) {
      AccentPalette.COBALT ->
          if (isDark) {
            accent = "#7FB3FF"
            accentHover = "#A5C8FF"
            accentSoft = "#172742"
          } else {
            accent = "#1E40AF"
            accentHover = "#1E3A8A"
            accentSoft = "#EBF2FF"
          }
      AccentPalette.FOREST ->
          if (isDark) {
            accent = "#6EE7B7"
            accentHover = "#A7F3D0"
            accentSoft = "#132C22"
          } else {
            accent = "#166534"
            accentHover = "#14532D"
            accentSoft = "#E8F5EC"
          }
      AccentPalette.BURGUNDY ->
          if (isDark) {
            accent = "#FDA4AF"
            accentHover = "#FECDD3"
            accentSoft = "#331822"
          } else {
            accent = "#9F1239"
            accentHover = "#881337"
            accentSoft = "#FCECEF"
          }
      AccentPalette.AMBER ->
          if (isDark) {
            accent = "#FCD34D"
            accentHover = "#FDE68A"
            accentSoft = "#312511"
          } else {
            accent = "#B45309"
            accentHover = "#92400E"
            accentSoft = "#FEF3E2"
          }
      AccentPalette.MONO ->
          if (isDark) {
            accent = "#CBD5E1"
            accentHover = "#E2E8F0"
            accentSoft = "#242D3B"
          } else {
            accent = "#1E293B"
            accentHover = "#0F172A"
            accentSoft = "#EAEFF5"
          }
    }

    return ReaderCssPalette(
        surfacePage = surfacePage,
        surfaceSheet = surfaceSheet,
        surfaceSubtle = surfaceSubtle,
        inkPrimary = inkPrimary,
        inkSecondary = inkSecondary,
        inkMuted = inkMuted,
        accent = accent,
        accentHover = accentHover,
        accentSoft = accentSoft,
        border = border,
        borderStrong = borderStrong
    )
  }

  fun sanitizeGuidForFilename(guid: String): String {
    val sanitized = guid.replace(Regex("[^a-zA-Z0-9._-]"), "_").trim('_')
    return if (sanitized.isBlank()) "episode" else sanitized.take(120)
  }

  fun isEpisodeCompleted(positionSec: Int, durationSec: Int): Boolean {
    if (durationSec <= 0 || positionSec <= 0) return false
    val remaining = durationSec - positionSec
    val ratio = positionSec.toFloat() / durationSec.toFloat()
    return remaining <= 10 || ratio >= 0.97f
  }

  fun buildMorningReaderHtml(
      descriptionHtml: String,
      isDark: Boolean,
      fontScale: ReaderFontScale,
      useSerifHeadings: Boolean,
      accentPalette: AccentPalette = AccentPalette.COBALT,
      paperTone: PaperTone = PaperTone.DEFAULT
  ): String {
    val p = resolveReaderCssPalette(isDark, accentPalette, paperTone)
    val bg = p.surfaceSheet
    val subtle = p.surfaceSubtle
    val inkPrimary = p.inkPrimary
    val inkSecondary = p.inkSecondary
    val accent = p.accent
    val border = p.border
    val basePx = (15.5f * fontScale.multiplier)
    val headingFont =
        if (useSerifHeadings) {
          "'Noto Serif KR', Georgia, serif"
        } else {
          "-apple-system, BlinkMacSystemFont, 'Noto Sans KR', sans-serif"
        }

    return """
      <!doctype html>
      <html lang="ko">
      <head>
        <meta charset="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=3.0" />
        <style>
          :root { color-scheme: ${if (isDark) "dark" else "light"}; }
          * { box-sizing: border-box; }
          body {
            margin: 0;
            padding: 14px 20px 28px 20px;
            background: $bg;
            color: $inkSecondary;
            font-family: -apple-system, BlinkMacSystemFont, 'Noto Sans KR', sans-serif;
            font-size: ${basePx}px;
            line-height: 1.72;
            word-break: keep-all;
            overflow-wrap: break-word;
          }
          h1, h2, h3, strong:first-child {
            font-family: $headingFont;
            color: $inkPrimary;
          }
          p { margin: 0 0 14px 0; }
          p > strong:first-child {
            display: inline-block;
            color: $inkPrimary;
            font-size: 1.04em;
            line-height: 1.45;
          }
          em {
            color: $inkSecondary;
            opacity: 0.85;
            font-style: normal;
            font-size: 0.92em;
          }
          ul, ol {
            margin: 6px 0 16px 0;
            padding-left: 18px;
          }
          li { margin-bottom: 8px; }
          hr {
            border: 0;
            border-top: 1px solid $border;
            margin: 18px 0;
          }
          a {
            color: $accent;
            text-decoration: none;
            border-bottom: 1px solid ${accent}55;
          }
          blockquote {
            margin: 14px 0;
            padding: 12px 14px;
            border-left: 3px solid $accent;
            background: $subtle;
            border-radius: 0 10px 10px 0;
            color: $inkPrimary;
          }
        </style>
      </head>
      <body>
        $descriptionHtml
      </body>
      </html>
    """.trimIndent()
  }

  fun buildDeepDiveInjectionJs(
      isDark: Boolean,
      fontScale: ReaderFontScale,
      accentPalette: AccentPalette = AccentPalette.COBALT,
      paperTone: PaperTone = PaperTone.DEFAULT
  ): String {
    val mode = if (isDark) "dark" else "light"
    val pct = (fontScale.multiplier * 100f).toInt()
    val p = resolveReaderCssPalette(isDark, accentPalette, paperTone)
    return """
      (function() {
        try {
          document.documentElement.setAttribute('data-color-mode', '$mode');
          localStorage.setItem('briefing-color-mode', '$mode');
          var styleId = 'briefing-app-override';
          var existing = document.getElementById(styleId);
          if (!existing) {
            existing = document.createElement('style');
            existing.id = styleId;
            document.head.appendChild(existing);
          }
          existing.textContent = [
            ':root, :root[data-color-mode="dark"], :root[data-color-mode="light"] { --surface-page: ${p.surfacePage} !important; --surface-sheet: ${p.surfaceSheet} !important; --surface-subtle: ${p.surfaceSubtle} !important; --ink-primary: ${p.inkPrimary} !important; --ink-secondary: ${p.inkSecondary} !important; --ink-muted: ${p.inkMuted} !important; --accent: ${p.accent} !important; --accent-hover: ${p.accentHover} !important; --accent-soft: ${p.accentSoft} !important; --border: ${p.border} !important; --border-strong: ${p.borderStrong} !important; }',
            '.progress-track, header.masthead, .masthead, .audio-deck, .back-link, footer, .toc-rail, .channel-tabs, .masthead-tools { display: none !important; }',
            'body { background: ${p.surfaceSheet} !important; color: ${p.inkPrimary} !important; font-size: $pct% !important; padding: 0 !important; margin: 0 !important; }',
            '.reader-shell { max-width: 100% !important; margin: 0 !important; padding: 8px 20px 28px 20px !important; border: 0 !important; box-shadow: none !important; background: transparent !important; }',
            'article.paper-sheet > header { margin-top: 0 !important; padding-top: 0 !important; }',
            'article.paper-sheet > header h1 { margin-top: 4px !important; }',
            'article, main { padding: 0 !important; margin: 0 !important; max-width: 100% !important; }'
          ].join('\n');
        } catch (e) {}
      })();
    """.trimIndent()
  }
}
