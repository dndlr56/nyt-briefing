package io.github.dndlr56.briefing

import io.github.dndlr56.briefing.data.EpisodeRepository
import io.github.dndlr56.briefing.data.local.AppSettings
import io.github.dndlr56.briefing.data.local.EpisodeStore
import io.github.dndlr56.briefing.data.local.SettingsStoreApi
import io.github.dndlr56.briefing.data.model.AccentPalette
import io.github.dndlr56.briefing.data.model.BriefingChannel
import io.github.dndlr56.briefing.data.model.Episode
import io.github.dndlr56.briefing.data.model.HeadlineFontStyle
import io.github.dndlr56.briefing.data.model.PaperTone
import io.github.dndlr56.briefing.data.model.ReaderFontScale
import io.github.dndlr56.briefing.data.model.ThemeMode
import io.github.dndlr56.briefing.data.offline.OfflineDownloader
import io.github.dndlr56.briefing.data.remote.BriefingRemoteDataSource
import io.github.dndlr56.briefing.data.remote.FeedBundle
import io.github.dndlr56.briefing.data.update.AppUpdateGateway
import io.github.dndlr56.briefing.data.update.AppUpdateRelease
import io.github.dndlr56.briefing.player.PlaybackController
import io.github.dndlr56.briefing.player.PlaybackSnapshot
import io.github.dndlr56.briefing.worker.NotificationScheduler
import android.content.Intent
import java.io.File
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

internal class FakeEpisodeStore(initialEpisodes: List<Episode> = emptyList()) : EpisodeStore {
  private val episodes = linkedMapOf<String, Episode>().apply {
    initialEpisodes.forEach { put(it.guid, it) }
  }

  override suspend fun getAllEpisodes(): List<Episode> =
      episodes.values.sortedWith(compareByDescending<Episode> { it.publishedIso }.thenByDescending { it.dateSlug })

  override suspend fun upsertFeedEpisodes(channel: BriefingChannel, incoming: List<Episode>) {
    for (ep in incoming) {
      val prev = episodes[ep.guid]
      episodes[ep.guid] =
          if (prev != null) {
            ep.copy(
                channel = channel,
                playbackPositionSec = prev.playbackPositionSec,
                isCompleted = prev.isCompleted,
                isBookmarked = prev.isBookmarked,
                isDownloaded = prev.isDownloaded,
                localMp3Path = prev.localMp3Path,
                localHtmlPath = prev.localHtmlPath,
                localTranscriptPath = prev.localTranscriptPath,
                lastPlayedAt = prev.lastPlayedAt
            )
          } else {
            ep.copy(channel = channel)
          }
    }
  }

  override suspend fun updatePlaybackProgress(
      guid: String,
      positionSec: Int,
      isCompleted: Boolean,
      lastPlayedAt: Long
  ) {
    episodes[guid]?.let {
      episodes[guid] =
          it.copy(
              playbackPositionSec = positionSec,
              isCompleted = isCompleted,
              lastPlayedAt = lastPlayedAt
          )
    }
  }

  override suspend fun setBookmarked(guid: String, bookmarked: Boolean) {
    episodes[guid]?.let { episodes[guid] = it.copy(isBookmarked = bookmarked) }
  }

  override suspend fun setOfflineFiles(
      guid: String,
      mp3Path: String,
      htmlPath: String,
      transcriptPath: String
  ) {
    episodes[guid]?.let {
      episodes[guid] =
          it.copy(
              isDownloaded = mp3Path.isNotBlank(),
              localMp3Path = mp3Path,
              localHtmlPath = htmlPath,
              localTranscriptPath = transcriptPath
          )
    }
  }

  override suspend fun clearAllOfflineFiles() {
    episodes.keys.toList().forEach { guid ->
      episodes[guid]?.let {
        episodes[guid] =
            it.copy(
                isDownloaded = false,
                localMp3Path = "",
                localHtmlPath = "",
                localTranscriptPath = ""
            )
      }
    }
  }
}

internal class FakeSettingsStore(initial: AppSettings = AppSettings()) : SettingsStoreApi {
  private val _settings = MutableStateFlow(initial)
  override val settings: StateFlow<AppSettings> = _settings.asStateFlow()

  override fun current(): AppSettings = _settings.value

  override fun setBaseUrl(rawUrl: String): String {
    _settings.update { it.copy(baseUrl = rawUrl) }
    return rawUrl
  }

  override fun setThemeMode(mode: ThemeMode) {
    _settings.update { it.copy(themeMode = mode) }
  }

  override fun setAccentPalette(palette: AccentPalette) {
    _settings.update { it.copy(accentPalette = palette) }
  }

  override fun setPaperTone(tone: PaperTone) {
    _settings.update { it.copy(paperTone = tone) }
  }

  override fun setHeadlineFontStyle(style: HeadlineFontStyle) {
    _settings.update { it.copy(headlineFontStyle = style) }
  }

  override fun setReaderFontScale(scale: ReaderFontScale) {
    _settings.update { it.copy(readerFontScale = scale) }
  }

  override fun setNotificationsEnabled(enabled: Boolean) {
    _settings.update { it.copy(notificationsEnabled = enabled) }
  }

  override fun setPlaybackSpeed(speed: Float) {
    _settings.update { it.copy(playbackSpeed = speed) }
  }

  override fun updateLastNotifiedEpisodes(
      morningGuid: String?,
      morningDateSlug: String?,
      deepGuid: String?,
      deepDateSlug: String?
  ) {
    _settings.update {
      it.copy(
          lastNotifiedMorningGuid = morningGuid?.takeIf(String::isNotBlank) ?: it.lastNotifiedMorningGuid,
          lastMorningDateSlug = morningDateSlug?.takeIf(String::isNotBlank) ?: it.lastMorningDateSlug,
          lastNotifiedDeepGuid = deepGuid?.takeIf(String::isNotBlank) ?: it.lastNotifiedDeepGuid,
          lastDeepDateSlug = deepDateSlug?.takeIf(String::isNotBlank) ?: it.lastDeepDateSlug
      )
    }
  }

  override fun setHasSeenOnboarding(seen: Boolean) {
    _settings.update { it.copy(hasSeenOnboarding = seen) }
  }

  override fun setDismissedUpdateTag(tag: String) {
    _settings.update { it.copy(dismissedUpdateTag = tag) }
  }
}

internal class FakeRemoteDataSource : BriefingRemoteDataSource {
  var feedResult: () -> FeedBundle = { FeedBundle(emptyList(), emptyList()) }
  var rawTextResult: (String) -> String = { "" }

  override suspend fun fetchAllFeeds(baseUrl: String): FeedBundle = feedResult()

  override suspend fun fetchRawText(url: String): String = rawTextResult(url)
}

internal class FakeNotificationScheduler : NotificationScheduler {
  data class SyncCall(
      val enabled: Boolean,
      val lastMorningDateSlug: String,
      val lastDeepDateSlug: String
  )

  val calls = mutableListOf<SyncCall>()

  override fun syncSchedule(
      enabled: Boolean,
      lastMorningDateSlug: String,
      lastDeepDateSlug: String
  ) {
    calls += SyncCall(enabled, lastMorningDateSlug, lastDeepDateSlug)
  }
}

internal class FakeOfflineDownloader : OfflineDownloader {
  private val _progress = MutableStateFlow<Map<String, Float>>(emptyMap())
  override val downloadingProgress: StateFlow<Map<String, Float>> = _progress.asStateFlow()
  var offlineBytes: Long = 0L

  override suspend fun downloadEpisode(episode: Episode): Pair<String, String> = "" to ""

  override suspend fun deleteEpisodeDownload(episode: Episode) = Unit

  override suspend fun clearAllDownloads() {
    offlineBytes = 0L
  }

  override suspend fun computeTotalOfflineBytes(): Long = offlineBytes
}

internal class FakePlaybackController : PlaybackController {
  private val _snapshot = MutableStateFlow(PlaybackSnapshot())
  override val snapshot: StateFlow<PlaybackSnapshot> = _snapshot.asStateFlow()

  override fun playEpisode(episode: Episode, startPositionSec: Int, speed: Float) {
    _snapshot.value =
        PlaybackSnapshot(
            activeGuid = episode.guid,
            isPlaying = true,
            positionSec = startPositionSec,
            durationSec = episode.durationSeconds,
            speed = speed
        )
  }

  override fun togglePlayPause() {
    _snapshot.update { it.copy(isPlaying = !it.isPlaying) }
  }

  override fun seekToSeconds(positionSec: Int) {
    _snapshot.update { it.copy(positionSec = positionSec) }
  }

  override fun skipBySeconds(deltaSec: Int) {
    _snapshot.update { it.copy(positionSec = (it.positionSec + deltaSec).coerceAtLeast(0)) }
  }

  override fun setPlaybackSpeed(speed: Float) {
    _snapshot.update { it.copy(speed = speed) }
  }

  override fun stopAndClear() {
    _snapshot.value = PlaybackSnapshot(speed = _snapshot.value.speed)
  }

  override fun release() = Unit
}

internal class FakeAppUpdateGateway(
    private val versionName: String = "1.1.3"
) : AppUpdateGateway {
  var checkResult: suspend () -> AppUpdateRelease? = { null }
  var canInstall: Boolean = true

  override fun getInstalledVersionName(): String = versionName

  override suspend fun checkForUpdate(repoSlug: String): AppUpdateRelease? = checkResult()

  override suspend fun downloadAndVerifyApk(
      release: AppUpdateRelease,
      onProgress: (Long, Long) -> Unit
  ): File = File("fake.apk")

  override fun canRequestPackageInstalls(): Boolean = canInstall

  override fun buildUnknownSourcesIntent(): Intent = Intent()

  override fun buildInstallApkIntent(apkFile: File): Intent = Intent()
}
