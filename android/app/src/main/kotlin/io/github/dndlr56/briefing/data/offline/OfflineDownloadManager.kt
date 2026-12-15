package io.github.dndlr56.briefing.data.offline

import android.content.Context
import io.github.dndlr56.briefing.core.sanitizeGuidForFilename
import io.github.dndlr56.briefing.data.local.EpisodeStore
import io.github.dndlr56.briefing.data.model.BriefingChannel
import io.github.dndlr56.briefing.data.model.Episode
import io.github.dndlr56.briefing.data.remote.HttpStatusException
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request

interface OfflineDownloader {
  val downloadingProgress: StateFlow<Map<String, Float>>

  suspend fun downloadEpisode(episode: Episode): Pair<String, String>

  suspend fun deleteEpisodeDownload(episode: Episode)

  suspend fun clearAllDownloads()

  suspend fun computeTotalOfflineBytes(): Long
}

class OfflineDownloadManager(
    context: Context,
    private val database: EpisodeStore,
    private val client: OkHttpClient =
        OkHttpClient.Builder()
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(60, TimeUnit.SECONDS)
            .build()
) : OfflineDownloader {
  private val offlineDir = File(context.applicationContext.filesDir, "offline").apply { mkdirs() }

  private val _downloadingProgress = MutableStateFlow<Map<String, Float>>(emptyMap())
  override val downloadingProgress: StateFlow<Map<String, Float>> = _downloadingProgress.asStateFlow()

  override suspend fun downloadEpisode(episode: Episode): Pair<String, String> =
      withContext(Dispatchers.IO) {
        if (episode.mp3Url.isBlank()) {
          throw IOException("오디오 URL이 비어 있습니다.")
        }
        val safeName = sanitizeGuidForFilename(episode.guid)
        val mp3File = File(offlineDir, "$safeName.mp3")
        val tmpMp3File = File(offlineDir, "$safeName.mp3.tmp")
        val htmlFile = File(offlineDir, "$safeName.html")
        val txFile = File(offlineDir, "$safeName.transcript.json")

        updateProgress(episode.guid, 0.02f)
        try {
          val mp3Request = Request.Builder().url(episode.mp3Url).get().build()
          client.newCall(mp3Request).execute().use { response ->
            if (!response.isSuccessful) {
              throw HttpStatusException(response.code, episode.mp3Url, "MP3 다운로드 실패 (HTTP ${response.code})")
            }
            val body = response.body ?: throw IOException("MP3 응답이 비어 있습니다.")
            val contentLength = body.contentLength().coerceAtLeast(episode.fileSizeBytes)
            body.byteStream().use { input ->
              FileOutputStream(tmpMp3File).use { output ->
                val buffer = ByteArray(16 * 1024)
                var totalRead = 0L
                while (true) {
                  val read = input.read(buffer)
                  if (read == -1) break
                  output.write(buffer, 0, read)
                  totalRead += read
                  if (contentLength > 0L) {
                    val fraction = (totalRead.toFloat() / contentLength.toFloat()).coerceIn(0.02f, 0.95f)
                    updateProgress(episode.guid, fraction)
                  }
                }
              }
            }
          }
          if (mp3File.exists()) mp3File.delete()
          if (!tmpMp3File.renameTo(mp3File)) {
            tmpMp3File.copyTo(mp3File, overwrite = true)
            tmpMp3File.delete()
          }

          val htmlContent =
              if (episode.channel == BriefingChannel.DEEP_DIVE && episode.articleUrl.isNotBlank()) {
                runCatching { fetchHtml(episode.articleUrl) }.getOrNull() ?: episode.descriptionHtml
              } else {
                episode.descriptionHtml
              }
          if (htmlContent.isNotBlank()) {
            htmlFile.writeText(htmlContent, Charsets.UTF_8)
          }

          val savedHtmlPath = if (htmlFile.exists()) htmlFile.absolutePath else ""
          if (episode.transcriptUrl.isNotBlank()) {
            val txJson = runCatching { fetchText(episode.transcriptUrl) }.getOrNull().orEmpty()
            if (txJson.isNotBlank()) {
              txFile.writeText(txJson, Charsets.UTF_8)
            }
          }
          val savedTxPath = if (txFile.exists()) txFile.absolutePath else ""
          database.setOfflineFiles(
              guid = episode.guid,
              mp3Path = mp3File.absolutePath,
              htmlPath = savedHtmlPath,
              transcriptPath = savedTxPath
          )
          updateProgress(episode.guid, 1f)
          mp3File.absolutePath to savedHtmlPath
        } catch (e: Exception) {
          tmpMp3File.delete()
          throw e
        } finally {
          clearProgress(episode.guid)
        }
      }

  override suspend fun deleteEpisodeDownload(episode: Episode) =
      withContext(Dispatchers.IO) {
        val safeName = sanitizeGuidForFilename(episode.guid)
        File(offlineDir, "$safeName.mp3").delete()
        File(offlineDir, "$safeName.mp3.tmp").delete()
        File(offlineDir, "$safeName.html").delete()
        File(offlineDir, "$safeName.transcript.json").delete()
        if (episode.localMp3Path.isNotBlank()) File(episode.localMp3Path).delete()
        if (episode.localHtmlPath.isNotBlank()) File(episode.localHtmlPath).delete()
        if (episode.localTranscriptPath.isNotBlank()) File(episode.localTranscriptPath).delete()
        database.setOfflineFiles(episode.guid, "", "", "")
      }

  override suspend fun clearAllDownloads() =
      withContext(Dispatchers.IO) {
        offlineDir.listFiles()?.forEach { it.delete() }
        database.clearAllOfflineFiles()
      }

  override suspend fun computeTotalOfflineBytes(): Long =
      withContext(Dispatchers.IO) {
        offlineDir.listFiles()?.filter { it.isFile && !it.name.endsWith(".tmp") }?.sumOf { it.length() }
            ?: 0L
      }

  private fun fetchHtml(url: String): String = fetchText(url)

  private fun fetchText(url: String): String {
    val request = Request.Builder().url(url).get().build()
    client.newCall(request).execute().use { response ->
      if (!response.isSuccessful) {
        throw HttpStatusException(response.code, url, "다운로드 실패 (HTTP ${response.code})")
      }
      return response.body?.string().orEmpty()
    }
  }

  private fun updateProgress(guid: String, progress: Float) {
    _downloadingProgress.update { it + (guid to progress) }
  }

  private fun clearProgress(guid: String) {
    _downloadingProgress.update { it - guid }
  }
}
