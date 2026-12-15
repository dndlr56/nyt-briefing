package io.github.dndlr56.briefing.ui.components

import android.annotation.SuppressLint
import android.graphics.Color
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalInspectionMode
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import io.github.dndlr56.briefing.data.model.AccentPalette
import io.github.dndlr56.briefing.data.model.BriefingChannel
import io.github.dndlr56.briefing.data.model.Episode
import io.github.dndlr56.briefing.data.model.HeadlineFontStyle
import io.github.dndlr56.briefing.data.model.PaperTone
import io.github.dndlr56.briefing.data.model.ReaderFontScale
import io.github.dndlr56.briefing.ui.theme.BriefingThemeTokens
import java.io.File
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

private sealed interface LocalHtmlLoadState {
  data object None : LocalHtmlLoadState
  data object Loading : LocalHtmlLoadState
  data class Loaded(val html: String) : LocalHtmlLoadState
  data object EmptyFile : LocalHtmlLoadState
  data object Missing : LocalHtmlLoadState
}

@SuppressLint("SetJavaScriptEnabled")
@Composable
fun EditorialWebView(
    episode: Episode,
    baseUrl: String,
    isDark: Boolean,
    fontScale: ReaderFontScale,
    headlineFontStyle: HeadlineFontStyle,
    onOpenInBrowser: (String) -> Unit,
    accentPalette: AccentPalette = AccentPalette.COBALT,
    paperTone: PaperTone = PaperTone.DEFAULT,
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

  val currentEpisode by rememberUpdatedState(episode)
  val currentBaseUrl by rememberUpdatedState(baseUrl)
  val currentIsDark by rememberUpdatedState(isDark)
  val currentFontScale by rememberUpdatedState(fontScale)
  val currentHeadlineStyle by rememberUpdatedState(headlineFontStyle)
  val currentAccentPalette by rememberUpdatedState(accentPalette)
  val currentPaperTone by rememberUpdatedState(paperTone)
  val currentOnOpenInBrowser by rememberUpdatedState(onOpenInBrowser)

  var isPageLoading by remember(episode.guid) { mutableStateOf(true) }
  var webErrorMessage by remember(episode.guid) { mutableStateOf<String?>(null) }
  var fallbackBannerMessage by remember(episode.guid) { mutableStateOf<String?>(null) }
  var isUsingFallback by remember(episode.guid) { mutableStateOf(false) }
  var reloadNonce by remember(episode.guid) { mutableIntStateOf(0) }
  var lastLoadedKey by remember { mutableStateOf("") }
  var lastStyleKey by remember { mutableStateOf("") }

  var localHtmlState by remember(episode.guid, episode.localHtmlPath, reloadNonce) {
    mutableStateOf<LocalHtmlLoadState>(
        if (episode.channel == BriefingChannel.DEEP_DIVE && episode.localHtmlPath.isNotBlank()) {
          LocalHtmlLoadState.Loading
        } else {
          LocalHtmlLoadState.None
        }
    )
  }

  LaunchedEffect(episode.guid, episode.channel, episode.localHtmlPath, reloadNonce) {
    val path = episode.localHtmlPath
    if (episode.channel != BriefingChannel.DEEP_DIVE || path.isBlank()) {
      localHtmlState = LocalHtmlLoadState.None
      return@LaunchedEffect
    }
    localHtmlState = LocalHtmlLoadState.Loading
    localHtmlState =
        withContext(Dispatchers.IO) {
          val localFile = File(path)
          if (!localFile.exists()) {
            LocalHtmlLoadState.Missing
          } else {
            val html = runCatching { localFile.readText(Charsets.UTF_8) }.getOrNull()
            if (!html.isNullOrBlank()) {
              LocalHtmlLoadState.Loaded(html)
            } else {
              LocalHtmlLoadState.EmptyFile
            }
          }
        }
  }

  val localHtmlKey =
      when (val s = localHtmlState) {
        LocalHtmlLoadState.None -> "none"
        LocalHtmlLoadState.Loading -> "loading"
        is LocalHtmlLoadState.Loaded -> "loaded:${s.html.hashCode()}"
        LocalHtmlLoadState.EmptyFile -> "empty"
        LocalHtmlLoadState.Missing -> "missing"
      }

  val useSerif = headlineFontStyle == HeadlineFontStyle.SERIF
  val targetKey =
      "${episode.guid}|${episode.localHtmlPath}|$localHtmlKey|${episode.articleUrl}|${episode.descriptionHtml.hashCode()}|$isDark|${fontScale.name}|${headlineFontStyle.name}|${accentPalette.name}|${paperTone.name}|$reloadNonce"
  val styleKey = "$isDark|${fontScale.name}|${headlineFontStyle.name}|${accentPalette.name}|${paperTone.name}"

  fun applyWebFallback(view: WebView?, errorMsg: String, bannerMsg: String) {
    val ep = currentEpisode
    isPageLoading = false
    if (ep.descriptionHtml.isNotBlank()) {
      isUsingFallback = true
      fallbackBannerMessage = bannerMsg
      webErrorMessage = null
      val fallbackHtml =
          EditorialHtmlHelper.buildMorningReaderHtml(
              ep.descriptionHtml,
              currentIsDark,
              currentFontScale,
              currentHeadlineStyle == HeadlineFontStyle.SERIF,
              currentAccentPalette,
              currentPaperTone
          )
      view?.loadDataWithBaseURL(currentBaseUrl, fallbackHtml, "text/html", "utf-8", null)
    } else {
      isUsingFallback = false
      fallbackBannerMessage = null
      webErrorMessage = errorMsg
    }
  }

  Column(modifier = modifier.fillMaxSize()) {
    fallbackBannerMessage?.let { banner ->
      Surface(
          modifier = Modifier.fillMaxWidth(),
          color = colors.surfaceSubtle
      ) {
        Column {
          Row(
              modifier = Modifier
                  .fillMaxWidth()
                  .padding(horizontal = 16.dp, vertical = 6.dp),
              horizontalArrangement = Arrangement.SpaceBetween,
              verticalAlignment = Alignment.CenterVertically
          ) {
            Text(
                text = banner,
                style = MaterialTheme.typography.labelSmall,
                color = colors.inkSecondary,
                modifier = Modifier.weight(1f).padding(end = 8.dp)
            )
            TextButton(
                onClick = {
                  fallbackBannerMessage = null
                  webErrorMessage = null
                  isUsingFallback = false
                  isPageLoading = true
                  reloadNonce++
                }
            ) {
              Text("다시 시도", style = MaterialTheme.typography.labelSmall)
            }
          }
          HorizontalDivider(color = colors.border, thickness = 0.8.dp)
        }
      }
    }

    Box(modifier = Modifier.weight(1f).fillMaxWidth()) {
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
                      if (url.startsWith("#") || url == currentEpisode.articleUrl) {
                        return false
                      }
                      if (url.startsWith("http://", ignoreCase = true) ||
                          url.startsWith("https://", ignoreCase = true)) {
                        currentOnOpenInBrowser(url)
                        return true
                      }
                      return false
                    }

                    override fun onPageFinished(view: WebView?, url: String?) {
                      isPageLoading = false
                      if (currentEpisode.channel == BriefingChannel.DEEP_DIVE &&
                          view != null &&
                          !isUsingFallback) {
                        view.evaluateJavascript(
                            EditorialHtmlHelper.buildDeepDiveInjectionJs(
                                currentIsDark,
                                currentFontScale,
                                currentAccentPalette,
                                currentPaperTone
                            ),
                            null
                        )
                      }
                    }

                    override fun onReceivedError(
                        view: WebView?,
                        request: WebResourceRequest?,
                        error: WebResourceError?
                    ) {
                      if (request?.isForMainFrame != true) return
                      if (currentEpisode.channel != BriefingChannel.DEEP_DIVE) return
                      val message =
                          when (error?.errorCode) {
                            ERROR_TIMEOUT ->
                                "서버 응답이 지연되고 있습니다. 잠시 후 다시 시도해 주세요."
                            ERROR_HOST_LOOKUP, ERROR_CONNECT ->
                                "인터넷 연결이 없어 웹 리포트를 열지 못했습니다. 오프라인 저장 시 연구 노트 전문이 함께 저장됩니다."
                            else ->
                                "웹 리포트를 불러오지 못했습니다. 네트워크 연결을 확인해 주세요."
                          }
                      applyWebFallback(
                          view = view,
                          errorMsg = message,
                          bannerMsg = "오프라인 상태라 앱에 저장된 요약 노트를 표시 중입니다."
                      )
                    }

                    override fun onReceivedHttpError(
                        view: WebView?,
                        request: WebResourceRequest?,
                        errorResponse: WebResourceResponse?
                    ) {
                      if (request?.isForMainFrame != true) return
                      if (currentEpisode.channel != BriefingChannel.DEEP_DIVE) return
                      val statusCode = errorResponse?.statusCode ?: return
                      if (statusCode < 400) return
                      val message =
                          if (statusCode == 404 || statusCode == 410) {
                            "서버에서 원문 페이지를 찾지 못했습니다."
                          } else {
                            "서버 응답 오류로 페이지를 불러오지 못했습니다 (오류 코드 $statusCode)."
                          }
                      applyWebFallback(
                          view = view,
                          errorMsg = message,
                          bannerMsg = "원문 웹페이지를 열 수 없어 저장된 요약 노트를 표시 중입니다."
                      )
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
              webErrorMessage = null
              fallbackBannerMessage = null
              isUsingFallback = false

              if (isDeepDive) {
                when (val htmlState = localHtmlState) {
                  LocalHtmlLoadState.Loading -> {
                    isPageLoading = true
                  }
                  is LocalHtmlLoadState.Loaded -> {
                    isPageLoading = true
                    webView.loadDataWithBaseURL(
                        episode.articleUrl.ifBlank { baseUrl },
                        htmlState.html,
                        "text/html",
                        "utf-8",
                        null
                    )
                  }
                  LocalHtmlLoadState.EmptyFile -> {
                    val fallback =
                        EditorialHtmlHelper.buildMorningReaderHtml(
                            episode.descriptionHtml.ifBlank { "<p>${episode.summaryPlain}</p>" },
                            isDark,
                            fontScale,
                            useSerif,
                            accentPalette,
                            paperTone
                        )
                    isPageLoading = false
                    isUsingFallback = true
                    webView.loadDataWithBaseURL(baseUrl, fallback, "text/html", "utf-8", null)
                  }
                  LocalHtmlLoadState.Missing, LocalHtmlLoadState.None -> {
                    if (episode.articleUrl.isNotBlank() &&
                        (!loadedEpisodeBefore || reloadNonce > 0)) {
                      isPageLoading = true
                      webView.loadUrl(episode.articleUrl)
                    } else if (episode.articleUrl.isNotBlank()) {
                      webView.evaluateJavascript(
                          EditorialHtmlHelper.buildDeepDiveInjectionJs(
                              isDark,
                              fontScale,
                              accentPalette,
                              paperTone
                          ),
                          null
                      )
                    }
                  }
                }
              } else {
                isPageLoading = false
                val html =
                    EditorialHtmlHelper.buildMorningReaderHtml(
                        episode.descriptionHtml.ifBlank { "<p>${episode.summaryPlain}</p>" },
                        isDark,
                        fontScale,
                        useSerif,
                        accentPalette,
                        paperTone
                    )
                webView.loadDataWithBaseURL(baseUrl, html, "text/html", "utf-8", null)
              }
            } else if (lastStyleKey != styleKey) {
              lastStyleKey = styleKey
              if (isDeepDive && !isUsingFallback && webErrorMessage == null) {
                webView.evaluateJavascript(
                    EditorialHtmlHelper.buildDeepDiveInjectionJs(
                        isDark,
                        fontScale,
                        accentPalette,
                        paperTone
                    ),
                    null
                )
              }
            }
          }
      )

      if (webErrorMessage != null) {
        Surface(
            modifier = Modifier.fillMaxSize(),
            color = colors.surfaceSheet
        ) {
          Box(
              modifier = Modifier.fillMaxSize().padding(24.dp),
              contentAlignment = Alignment.Center
          ) {
            Surface(
                shape = RoundedCornerShape(16.dp),
                color = colors.surfaceSheet,
                border = BorderStroke(1.dp, colors.border)
            ) {
              Column(
                  modifier = Modifier.padding(20.dp),
                  horizontalAlignment = Alignment.CenterHorizontally
              ) {
                Text(
                    text = "페이지를 불러오지 못했습니다",
                    style = MaterialTheme.typography.titleMedium,
                    color = colors.inkPrimary
                )
                Spacer(modifier = Modifier.height(6.dp))
                Text(
                    text = webErrorMessage.orEmpty(),
                    style = MaterialTheme.typography.bodySmall,
                    color = colors.inkMuted
                )
                Spacer(modifier = Modifier.height(14.dp))
                Button(
                    onClick = {
                      webErrorMessage = null
                      fallbackBannerMessage = null
                      isUsingFallback = false
                      isPageLoading = true
                      reloadNonce++
                    }
                ) {
                  Text("다시 시도")
                }
              }
            }
          }
        }
      } else if (isPageLoading && episode.channel == BriefingChannel.DEEP_DIVE) {
        CircularProgressIndicator(
            color = colors.accent,
            modifier = Modifier.align(Alignment.Center)
        )
      }
    }
  }
}
