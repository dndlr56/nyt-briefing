package io.github.dndlr56.briefing.data.remote

import io.github.dndlr56.briefing.core.normalizeBaseUrl
import io.github.dndlr56.briefing.data.model.Episode
import java.io.IOException
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request

data class FeedBundle(
    val morningEpisodes: List<Episode>,
    val deepDiveEpisodes: List<Episode>
)

interface BriefingRemoteDataSource {
  suspend fun fetchAllFeeds(baseUrl: String): FeedBundle

  suspend fun fetchRawText(url: String): String
}

class HttpBriefingRemoteDataSource(
    private val client: OkHttpClient =
        OkHttpClient.Builder()
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(25, TimeUnit.SECONDS)
            .build()
) : BriefingRemoteDataSource {
  override suspend fun fetchAllFeeds(baseUrl: String): FeedBundle = coroutineScope {
    val normalized = normalizeBaseUrl(baseUrl)
    val morningDeferred = async { fetchMorningFeed(normalized) }
    val deepDeferred = async { fetchDeepDiveFeed(normalized) }
    FeedBundle(
        morningEpisodes = morningDeferred.await(),
        deepDiveEpisodes = deepDeferred.await()
    )
  }

  suspend fun fetchMorningFeed(baseUrl: String): List<Episode> {
    val normalized = normalizeBaseUrl(baseUrl)
    val body = fetchText("${normalized}episodes/metadata.json")
    return BriefingJsonParser.parseMorningEpisodes(body, normalized)
  }

  suspend fun fetchDeepDiveFeed(baseUrl: String): List<Episode> {
    val normalized = normalizeBaseUrl(baseUrl)
    val body = fetchText("${normalized}deep/episodes/metadata.json")
    return BriefingJsonParser.parseDeepDiveEpisodes(body, normalized)
  }

  override suspend fun fetchRawText(url: String): String = fetchText(url)

  private suspend fun fetchText(url: String): String =
      withContext(Dispatchers.IO) {
        val request = Request.Builder().url(url).get().build()
        client.newCall(request).execute().use { response ->
          if (!response.isSuccessful) {
            throw HttpStatusException(response.code, url, "HTTP ${response.code} fetching $url")
          }
          response.body?.string() ?: throw IOException("Empty response body from $url")
        }
      }
}
