package io.github.dndlr56.briefing.ui.components

import android.annotation.SuppressLint
import android.graphics.Color
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalInspectionMode
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import io.github.dndlr56.briefing.data.model.BriefingChannel
import io.github.dndlr56.briefing.data.model.Episode
import io.github.dndlr56.briefing.data.model.HeadlineFontStyle
import io.github.dndlr56.briefing.data.model.ReaderFontScale
import io.github.dndlr56.briefing.ui.theme.BriefingThemeTokens
import java.io.File

@SuppressLint("SetJavaScriptEnabled")
@Composable
fun EditorialWebView(
    episode: Episode,
    baseUrl: String,
    isDark: Boolean,
    fontScale: ReaderFontScale,
    headlineFontStyle: HeadlineFontStyle,
    onOpenInBrowser: (String) -> Unit,
    modifier: Modifier = Modifier
) {
  val colors = BriefingThemeTokens.colors
  if (LocalInspectionMode.current) {
    val bodyFontSize = (15f * fontScale.multiplier).sp
    val bodyLineHeight = (24f * fontScale.multiplier).sp
    val previewText =
        stripHtmlForPreview(episode.descriptionHtml).ifBlank { episode.summaryPlain }
    Text(
        text = previewText.ifBlank { "본문 내용을 불러올 수 없습니다." },
        style =
            MaterialTheme.typography.bodyLarge.copy(
                fontSize = bodyFontSize,
                lineHeight = bodyLineHeight
            ),
        color = colors.inkSecondary,
        modifier = modifier
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 20.dp, vertical = 14.dp)
    )
    return
  }

  var isPageLoading by remember(episode.guid) { mutableStateOf(true) }
  var lastLoadedKey by remember { mutableStateOf("") }
  var lastStyleKey by remember { mutableStateOf("") }

  val useSerif = headlineFontStyle == HeadlineFontStyle.SERIF
  val targetKey =
      "${episode.guid}|${episode.localHtmlPath}|${episode.articleUrl}|${episode.descriptionHtml.hashCode()}|$isDark|${fontScale.name}|${headlineFontStyle.name}"
  val styleKey = "$isDark|${fontScale.name}|${headlineFontStyle.name}"

  Box(modifier = modifier) {
    AndroidView(
        modifier = Modifier.fillMaxSize(),
        factory = { context ->
          WebView(context).apply {
            setBackgroundColor(Color.TRANSPARENT)
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            settings.useWideViewPort = true
            settings.loadWithOverviewMode = true
            settings.cacheMode = WebSettings.LOAD_DEFAULT
            webViewClient =
                object : WebViewClient() {
                  override fun shouldOverrideUrlLoading(
                      view: WebView?,
                      request: WebResourceRequest?
                  ): Boolean {
                    val uri = request?.url ?: return false
                    val url = uri.toString()
                    if (url.startsWith("#") || url == episode.articleUrl) {
                      return false
                    }
                    if (url.startsWith("http://", ignoreCase = true) ||
                        url.startsWith("https://", ignoreCase = true)) {
                      onOpenInBrowser(url)
                      return true
                    }
                    return false
                  }

                  override fun onPageFinished(view: WebView?, url: String?) {
                    isPageLoading = false
                    if (episode.channel == BriefingChannel.DEEP_DIVE && view != null) {
                      view.evaluateJavascript(
                          EditorialHtmlHelper.buildDeepDiveInjectionJs(isDark, fontScale),
                          null
                      )
                    }
                  }
                }
          }
        },
        update = { webView ->
          val isDeepDive = episode.channel == BriefingChannel.DEEP_DIVE
          if (lastLoadedKey != targetKey) {
            val loadedEpisodeBefore = lastLoadedKey.substringBefore('|') == episode.guid
            lastLoadedKey = targetKey
            lastStyleKey = styleKey

            if (isDeepDive) {
              val localFile =
                  episode.localHtmlPath.takeIf { it.isNotBlank() }?.let { File(it) }
              if (localFile != null && localFile.exists()) {
                val html = runCatching { localFile.readText(Charsets.UTF_8) }.getOrNull()
                if (!html.isNullOrBlank()) {
                  isPageLoading = true
                  webView.loadDataWithBaseURL(
                      episode.articleUrl.ifBlank { baseUrl },
                      html,
                      "text/html",
                      "utf-8",
                      null
                  )
                } else {
                  val fallback =
                      EditorialHtmlHelper.buildMorningReaderHtml(
                          episode.descriptionHtml.ifBlank { "<p>${episode.summaryPlain}</p>" },
                          isDark,
                          fontScale,
                          useSerif
                      )
                  isPageLoading = false
                  webView.loadDataWithBaseURL(baseUrl, fallback, "text/html", "utf-8", null)
                }
              } else if (episode.articleUrl.isNotBlank() && !loadedEpisodeBefore) {
                isPageLoading = true
                webView.loadUrl(episode.articleUrl)
              } else if (episode.articleUrl.isNotBlank()) {
                webView.evaluateJavascript(
                    EditorialHtmlHelper.buildDeepDiveInjectionJs(isDark, fontScale),
                    null
                )
              }
            } else {
              isPageLoading = false
              val html =
                  EditorialHtmlHelper.buildMorningReaderHtml(
                      episode.descriptionHtml.ifBlank { "<p>${episode.summaryPlain}</p>" },
                      isDark,
                      fontScale,
                      useSerif
                  )
              webView.loadDataWithBaseURL(baseUrl, html, "text/html", "utf-8", null)
            }
          } else if (lastStyleKey != styleKey) {
            lastStyleKey = styleKey
            if (isDeepDive) {
              webView.evaluateJavascript(
                  EditorialHtmlHelper.buildDeepDiveInjectionJs(isDark, fontScale),
                  null
              )
            }
          }
        }
    )

    if (isPageLoading && episode.channel == BriefingChannel.DEEP_DIVE) {
      CircularProgressIndicator(
          color = colors.accent,
          modifier = Modifier.align(Alignment.Center)
      )
    }
  }
}
