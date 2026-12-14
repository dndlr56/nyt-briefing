package io.github.dndlr56.briefing.ui.components

import io.github.dndlr56.briefing.data.model.ReaderFontScale

object EditorialHtmlHelper {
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
      useSerifHeadings: Boolean
  ): String {
    val bg = if (isDark) "#121A26" else "#FFFFFF"
    val subtle = if (isDark) "#1A2434" else "#EDF1F6"
    val inkPrimary = if (isDark) "#E6EDF6" else "#0F172A"
    val inkSecondary = if (isDark) "#B4C2D4" else "#334155"
    val accent = if (isDark) "#7FB3FF" else "#1E40AF"
    val border = if (isDark) "#223044" else "#D8E0EA"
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
            border-bottom: 1px solid ${if (isDark) "rgba(127,179,255,0.35)" else "rgba(30,64,175,0.28)"};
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

  fun buildDeepDiveInjectionJs(isDark: Boolean, fontScale: ReaderFontScale): String {
    val mode = if (isDark) "dark" else "light"
    val pct = (fontScale.multiplier * 100f).toInt()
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
            '.progress-track, header.masthead, .masthead, .audio-deck, .back-link, footer, .toc-rail, .channel-tabs, .masthead-tools { display: none !important; }',
            'body { background: ${if (isDark) "#121A26" else "#FFFFFF"} !important; font-size: $pct% !important; padding: 0 !important; margin: 0 !important; }',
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
