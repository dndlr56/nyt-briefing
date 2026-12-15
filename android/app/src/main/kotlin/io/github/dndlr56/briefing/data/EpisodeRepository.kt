package io.github.dndlr56.briefing.data

import io.github.dndlr56.briefing.data.local.EpisodeStore
import io.github.dndlr56.briefing.data.local.SettingsStoreApi
import io.github.dndlr56.briefing.data.model.BriefingChannel
import io.github.dndlr56.briefing.data.model.Episode
import io.github.dndlr56.briefing.data.model.ParsedTranscript
import io.github.dndlr56.briefing.data.remote.BriefingRemoteDataSource
import io.github.dndlr56.briefing.data.remote.ErrorContext
import io.github.dndlr56.briefing.data.remote.ErrorMessageMapper
import io.github.dndlr56.briefing.data.remote.FeedBundle
import io.github.dndlr56.briefing.data.remote.TranscriptParser
import io.github.dndlr56.briefing.worker.NotificationScheduler
import java.io.File
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

data class FeedSyncResult(
    val bundle: FeedBundle,
    val newMorningEpisode: Episode?,
    val newDeepDiveEpisode: Episode?
)

data class TranscriptLoadResult(
    val transcript: ParsedTranscript?,
    val errorMessage: String?
)

class EpisodeRepository(
    private val remoteDataSource: BriefingRemoteDataSource,
    private val episodeStore: EpisodeStore,
    private val settingsStore: SettingsStoreApi,
    private val notificationScheduler: NotificationScheduler,
    private val ioDispatcher: CoroutineDispatcher = Dispatchers.IO
) {
  suspend fun getAllEpisodes(): List<Episode> = episodeStore.getAllEpisodes()

  suspend fun setBookmarked(guid: String, bookmarked: Boolean) =
      episodeStore.setBookmarked(guid, bookmarked)

  suspend fun updatePlaybackProgress(
      guid: String,
      positionSec: Int,
      isCompleted: Boolean,
      lastPlayedAt: Long
  ) = episodeStore.updatePlaybackProgress(guid, positionSec, isCompleted, lastPlayedAt)

  suspend fun syncAllFeeds(baseUrl: String): FeedSyncResult =
      withContext(ioDispatcher) {
        val bundle = remoteDataSource.fetchAllFeeds(baseUrl)
        episodeStore.upsertFeedEpisodes(BriefingChannel.MORNING, bundle.morningEpisodes)
        episodeStore.upsertFeedEpisodes(BriefingChannel.DEEP_DIVE, bundle.deepDiveEpisodes)

        val prevSettings = settingsStore.current()
        val latestMorning = bundle.morningEpisodes.firstOrNull()
        val latestDeep = bundle.deepDiveEpisodes.firstOrNull()

        val newMorningEpisode =
            latestMorning?.takeIf {
              prevSettings.lastNotifiedMorningGuid.isNotBlank() &&
                  it.guid != prevSettings.lastNotifiedMorningGuid
            }
        val newDeepDiveEpisode =
            latestDeep?.takeIf {
              prevSettings.lastNotifiedDeepGuid.isNotBlank() &&
                  it.guid != prevSettings.lastNotifiedDeepGuid
            }

        settingsStore.updateLastNotifiedEpisodes(
            morningGuid = latestMorning?.guid,
            morningDateSlug = latestMorning?.dateSlug,
            deepGuid = latestDeep?.guid,
            deepDateSlug = latestDeep?.dateSlug
        )
        val updated = settingsStore.current()
        notificationScheduler.syncSchedule(
            enabled = updated.notificationsEnabled,
            lastMorningDateSlug = updated.lastMorningDateSlug,
            lastDeepDateSlug = updated.lastDeepDateSlug
        )

        FeedSyncResult(
            bundle = bundle,
            newMorningEpisode = newMorningEpisode,
            newDeepDiveEpisode = newDeepDiveEpisode
        )
      }

  suspend fun loadTranscript(episode: Episode): TranscriptLoadResult =
      withContext(ioDispatcher) {
        var parsed: ParsedTranscript? = null
        var errorMsg: String? = null

        try {
          val localTxFile =
              episode.localTranscriptPath.takeIf { it.isNotBlank() }?.let { File(it) }
          when {
            localTxFile != null && localTxFile.exists() -> {
              parsed =
                  TranscriptParser.parseTimedTranscriptJson(
                      localTxFile.readText(Charsets.UTF_8)
                  )
            }
            episode.transcriptUrl.isNotBlank() -> {
              try {
                val rawJson = remoteDataSource.fetchRawText(episode.transcriptUrl)
                parsed = TranscriptParser.parseTimedTranscriptJson(rawJson)
              } catch (e: CancellationException) {
                throw e
              } catch (e: Exception) {
                val fallback = loadFallbackTranscript(episode)
                if (fallback != null && fallback.segments.isNotEmpty()) {
                  parsed = fallback
                } else {
                  errorMsg = ErrorMessageMapper.toUserMessage(e, ErrorContext.TRANSCRIPT_LOAD)
                }
              }
            }
            episode.channel == BriefingChannel.DEEP_DIVE -> {
              val localHtmlFile =
                  episode.localHtmlPath.takeIf { it.isNotBlank() }?.let { File(it) }
              val html =
                  if (localHtmlFile != null && localHtmlFile.exists()) {
                    localHtmlFile.readText(Charsets.UTF_8)
                  } else if (episode.articleUrl.isNotBlank()) {
                    remoteDataSource.fetchRawText(episode.articleUrl)
                  } else {
                    ""
                  }
              parsed =
                  TranscriptParser.parseDeepDiveHtmlTranscript(html, episode.durationSeconds)
            }
            else -> {
              parsed =
                  TranscriptParser.parseMorningStoriesFromHtml(
                      episode.descriptionHtml,
                      episode.durationSeconds
                  )
            }
          }
        } catch (e: CancellationException) {
          throw e
        } catch (e: Exception) {
          val fallback = loadFallbackTranscript(episode)
          if (fallback != null && fallback.segments.isNotEmpty()) {
            parsed = fallback
          } else {
            errorMsg = ErrorMessageMapper.toUserMessage(e, ErrorContext.TRANSCRIPT_LOAD)
          }
        }

        TranscriptLoadResult(transcript = parsed, errorMessage = errorMsg)
      }

  private fun loadFallbackTranscript(episode: Episode): ParsedTranscript? {
    return if (episode.channel == BriefingChannel.MORNING) {
      TranscriptParser.parseMorningStoriesFromHtml(
          episode.descriptionHtml,
          episode.durationSeconds
      )
    } else {
      val localHtmlFile =
          episode.localHtmlPath.takeIf { it.isNotBlank() }?.let { File(it) }
      if (localHtmlFile != null && localHtmlFile.exists()) {
        val html = runCatching { localHtmlFile.readText(Charsets.UTF_8) }.getOrNull().orEmpty()
        TranscriptParser.parseDeepDiveHtmlTranscript(html, episode.durationSeconds)
      } else {
        null
      }
    }
  }
}
