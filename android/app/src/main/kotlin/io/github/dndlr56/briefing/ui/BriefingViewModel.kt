package io.github.dndlr56.briefing.ui

import android.app.Application
import android.content.Intent
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import io.github.dndlr56.briefing.data.local.BriefingDatabase
import io.github.dndlr56.briefing.data.local.SettingsStore
import io.github.dndlr56.briefing.data.model.AccentPalette
import io.github.dndlr56.briefing.data.model.BriefingChannel
import io.github.dndlr56.briefing.data.model.DeepDiveDomain
import io.github.dndlr56.briefing.data.model.DetailViewTab
import io.github.dndlr56.briefing.data.model.Episode
import io.github.dndlr56.briefing.data.model.HeadlineFontStyle
import io.github.dndlr56.briefing.data.model.LibraryTab
import io.github.dndlr56.briefing.data.model.PaperTone
import io.github.dndlr56.briefing.data.model.ParsedTranscript
import io.github.dndlr56.briefing.data.model.ReaderFontScale
import io.github.dndlr56.briefing.data.model.ThemeMode
import io.github.dndlr56.briefing.data.offline.OfflineDownloadManager
import io.github.dndlr56.briefing.data.remote.BriefingJsonParser
import io.github.dndlr56.briefing.data.remote.BriefingRepository
import io.github.dndlr56.briefing.data.remote.ErrorContext
import io.github.dndlr56.briefing.data.remote.ErrorMessageMapper
import io.github.dndlr56.briefing.data.remote.TranscriptParser
import io.github.dndlr56.briefing.data.update.AppUpdateManager
import io.github.dndlr56.briefing.data.update.AppUpdateRelease
import io.github.dndlr56.briefing.player.BriefingPlayerController
import io.github.dndlr56.briefing.worker.BriefingNotificationScheduler
import java.io.File
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

enum class MainNavTab(val label: String) {
  MORNING("모닝"),
  DEEP_DIVE("Deep Dive"),
  LIBRARY("보관함"),
  SETTINGS("설정")
}

data class BriefingUiState(
    val selectedTab: MainNavTab = MainNavTab.MORNING,
    val selectedDeepDomain: DeepDiveDomain = DeepDiveDomain.ALL,
    val selectedLibraryTab: LibraryTab = LibraryTab.BOOKMARKS,
    val librarySearchQuery: String = "",
    val morningEpisodes: List<Episode> = emptyList(),
    val deepDiveEpisodes: List<Episode> = emptyList(),
    val isLoading: Boolean = false,
    val errorMessage: String? = null,
    val statusBanner: String? = null,
    val baseUrl: String = BriefingJsonParser.DEFAULT_BASE_URL,
    val themeMode: ThemeMode = ThemeMode.SYSTEM,
    val accentPalette: AccentPalette = AccentPalette.COBALT,
    val paperTone: PaperTone = PaperTone.DEFAULT,
    val headlineFontStyle: HeadlineFontStyle = HeadlineFontStyle.SANS,
    val readerFontScale: ReaderFontScale = ReaderFontScale.NORMAL,
    val notificationsEnabled: Boolean = true,
    val searchOpen: Boolean = false,
    val searchQuery: String = "",
    val detailEpisodeGuid: String? = null,
    val detailTab: DetailViewTab = DetailViewTab.SUMMARY,
    val detailTranscript: ParsedTranscript? = null,
    val isTranscriptLoading: Boolean = false,
    val transcriptErrorMessage: String? = null,
    val activeEpisodeGuid: String? = null,
    val isPlaying: Boolean = false,
    val isBuffering: Boolean = false,
    val currentPositionSec: Int = 0,
    val playbackSpeed: Float = 1.0f,
    val downloadProgressByGuid: Map<String, Float> = emptyMap(),
    val totalOfflineBytes: Long = 0L,
    val appVersionName: String = "1.0.0",
    val showOnboarding: Boolean = false,
    val availableUpdate: AppUpdateRelease? = null,
    val showUpdateDialog: Boolean = false,
    val isCheckingUpdate: Boolean = false,
    val updateDownloadProgress: Float? = null,
    val updateDownloadedBytes: Long = 0L,
    val updateTotalBytes: Long = 0L,
    val downloadedUpdateApkPath: String? = null,
    val updateNeedsInstallPermission: Boolean = false,
    val updateErrorMessage: String? = null
) {
  val allEpisodes: List<Episode>
    get() = (morningEpisodes + deepDiveEpisodes).sortedByDescending { it.publishedIso }

  val detailEpisode: Episode?
    get() = detailEpisodeGuid?.let { guid -> allEpisodes.firstOrNull { it.guid == guid } }

  val activeEpisode: Episode?
    get() = activeEpisodeGuid?.let { guid -> allEpisodes.firstOrNull { it.guid == guid } }
}

class BriefingViewModel(application: Application) : AndroidViewModel(application) {
  private val appContext = application.applicationContext
  private val settingsStore = SettingsStore(appContext)
  private val database = BriefingDatabase(appContext)
  private val repository = BriefingRepository()
  private val downloadManager = OfflineDownloadManager(appContext, database)
  private val updateManager = AppUpdateManager(appContext)

  private val playerController =
      BriefingPlayerController(
          context = appContext,
          onProgressPersist = { guid, positionSec, isCompleted ->
            database.updatePlaybackProgress(
                guid = guid,
                positionSec = positionSec,
                isCompleted = isCompleted,
                lastPlayedAt = System.currentTimeMillis()
            )
            _uiState.update { state ->
              state.updateEpisode(guid) {
                it.copy(
                    playbackPositionSec = positionSec,
                    isCompleted = isCompleted || it.isCompleted,
                    lastPlayedAt = System.currentTimeMillis()
                )
              }
            }
          },
          onPlaybackError = { message -> showBanner(message) }
      )

  private val speedSteps = listOf(0.8f, 1.0f, 1.25f, 1.5f, 2.0f)
  private var transcriptLoadJob: Job? = null
  private var updateCheckJob: Job? = null
  private var updateDownloadJob: Job? = null
  private var pendingOpenEpisodeGuid: String? = null

  private val _uiState =
      MutableStateFlow(
          BriefingUiState(
              appVersionName = updateManager.getInstalledVersionName(),
              showOnboarding = !settingsStore.current().hasSeenOnboarding
          ).applySettings(settingsStore.current())
      )
  val uiState: StateFlow<BriefingUiState> = _uiState.asStateFlow()

  init {
    val initialSettings = settingsStore.current()
    BriefingNotificationScheduler.syncSchedule(
        context = appContext,
        enabled = initialSettings.notificationsEnabled,
        lastMorningDateSlug = initialSettings.lastMorningDateSlug,
        lastDeepDateSlug = initialSettings.lastDeepDateSlug
    )

    viewModelScope.launch {
      settingsStore.settings.collect { settings ->
        _uiState.update { it.applySettings(settings) }
      }
    }

    viewModelScope.launch {
      playerController.snapshot.collect { snap ->
        _uiState.update { state ->
          state.copy(
              activeEpisodeGuid = snap.activeGuid,
              isPlaying = snap.isPlaying,
              isBuffering = snap.isBuffering,
              currentPositionSec =
                  if (snap.activeGuid != null) snap.positionSec else 0
          )
        }
      }
    }

    viewModelScope.launch {
      downloadManager.downloadingProgress.collect { progressMap ->
        _uiState.update { it.copy(downloadProgressByGuid = progressMap) }
      }
    }

    viewModelScope.launch {
      reloadFromDatabase()
      refreshFeeds()
    }

    checkForUpdates(manual = false)
  }

  private suspend fun reloadFromDatabase() {
    val all = database.getAllEpisodes()
    val offlineBytes = downloadManager.computeTotalOfflineBytes()
    _uiState.update { state ->
      state.copy(
          morningEpisodes = all.filter { it.channel == BriefingChannel.MORNING },
          deepDiveEpisodes = all.filter { it.channel == BriefingChannel.DEEP_DIVE },
          totalOfflineBytes = offlineBytes
      )
    }
    val pending = pendingOpenEpisodeGuid
    if (pending != null) {
      val matched = all.firstOrNull { it.guid == pending }
      if (matched != null) {
        pendingOpenEpisodeGuid = null
        openEpisodeFromDeepLink(matched)
      }
    }
  }

  fun refreshFeeds(manual: Boolean = false) {
    val currentUrl = settingsStore.current().baseUrl
    viewModelScope.launch {
      _uiState.update { it.copy(isLoading = true, errorMessage = null) }
      try {
        val bundle = repository.fetchAllFeeds(currentUrl)
        database.upsertFeedEpisodes(BriefingChannel.MORNING, bundle.morningEpisodes)
        database.upsertFeedEpisodes(BriefingChannel.DEEP_DIVE, bundle.deepDiveEpisodes)

        val latestMorning = bundle.morningEpisodes.firstOrNull()
        val latestDeep = bundle.deepDiveEpisodes.firstOrNull()
        settingsStore.updateLastNotifiedEpisodes(
            morningGuid = latestMorning?.guid,
            morningDateSlug = latestMorning?.dateSlug,
            deepGuid = latestDeep?.guid,
            deepDateSlug = latestDeep?.dateSlug
        )
        val updatedSettings = settingsStore.current()
        BriefingNotificationScheduler.syncSchedule(
            context = appContext,
            enabled = updatedSettings.notificationsEnabled,
            lastMorningDateSlug = updatedSettings.lastMorningDateSlug,
            lastDeepDateSlug = updatedSettings.lastDeepDateSlug
        )

        reloadFromDatabase()
        _uiState.update { it.copy(isLoading = false, errorMessage = null) }
      } catch (e: CancellationException) {
        throw e
      } catch (e: Exception) {
        val friendly = ErrorMessageMapper.toUserMessage(e, ErrorContext.FEED_SYNC)
        _uiState.update {
          it.copy(
              isLoading = false,
              errorMessage = friendly
          )
        }
        if (manual && _uiState.value.allEpisodes.isNotEmpty()) {
          showBanner(friendly)
        }
      }
    }
  }

  fun selectTab(tab: MainNavTab) {
    pendingOpenEpisodeGuid = null
    _uiState.update { it.copy(selectedTab = tab, detailEpisodeGuid = null, searchOpen = false) }
  }

  fun selectDeepDomain(domain: DeepDiveDomain) {
    _uiState.update { it.copy(selectedDeepDomain = domain) }
  }

  fun selectLibraryTab(tab: LibraryTab) {
    _uiState.update { it.copy(selectedLibraryTab = tab) }
  }

  fun updateLibrarySearchQuery(query: String) {
    _uiState.update { it.copy(librarySearchQuery = query) }
  }

  fun openSearch() {
    _uiState.update { it.copy(searchOpen = true) }
  }

  fun closeSearch() {
    _uiState.update { it.copy(searchOpen = false) }
  }

  fun updateSearchQuery(query: String) {
    _uiState.update { it.copy(searchQuery = query) }
  }

  fun openEpisodeByGuid(guid: String) {
    val cleanGuid = guid.trim()
    if (cleanGuid.isEmpty()) return
    val matched = _uiState.value.allEpisodes.firstOrNull { it.guid == cleanGuid }
    if (matched != null) {
      pendingOpenEpisodeGuid = null
      openEpisodeFromDeepLink(matched)
    } else {
      pendingOpenEpisodeGuid = cleanGuid
      viewModelScope.launch { reloadFromDatabase() }
    }
  }

  private fun openEpisodeFromDeepLink(episode: Episode) {
    val targetTab =
        if (episode.channel == BriefingChannel.DEEP_DIVE) {
          MainNavTab.DEEP_DIVE
        } else {
          MainNavTab.MORNING
        }
    _uiState.update { it.copy(selectedTab = targetTab) }
    openEpisodeDetail(episode)
  }

  fun openEpisodeDetail(episode: Episode) {
    pendingOpenEpisodeGuid = null
    _uiState.update {
      it.copy(
          detailEpisodeGuid = episode.guid,
          detailTab = DetailViewTab.SUMMARY,
          detailTranscript = null,
          isTranscriptLoading = true,
          transcriptErrorMessage = null,
          searchOpen = false
      )
    }
    loadTranscriptForEpisode(episode)
  }

  fun selectDetailTab(tab: DetailViewTab) {
    _uiState.update { it.copy(detailTab = tab) }
  }

  fun closeEpisodeDetail() {
    transcriptLoadJob?.cancel()
    _uiState.update {
      it.copy(
          detailEpisodeGuid = null,
          detailTranscript = null,
          isTranscriptLoading = false,
          transcriptErrorMessage = null
      )
    }
  }

  fun retryLoadTranscript() {
    val episode = _uiState.value.detailEpisode ?: return
    _uiState.update {
      it.copy(
          detailTranscript = null,
          isTranscriptLoading = true,
          transcriptErrorMessage = null
      )
    }
    loadTranscriptForEpisode(episode)
  }

  private fun loadTranscriptForEpisode(episode: Episode) {
    transcriptLoadJob?.cancel()
    transcriptLoadJob =
        viewModelScope.launch {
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
                  val rawJson = repository.fetchRawText(episode.transcriptUrl)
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
                      repository.fetchRawText(episode.articleUrl)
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

          if (_uiState.value.detailEpisodeGuid == episode.guid) {
            _uiState.update {
              it.copy(
                  detailTranscript = parsed,
                  isTranscriptLoading = false,
                  transcriptErrorMessage = errorMsg
              )
            }
          }
        }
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

  fun togglePlayEpisode(episode: Episode) {
    val state = _uiState.value
    if (state.activeEpisodeGuid == episode.guid) {
      playerController.togglePlayPause()
    } else {
      playerController.playEpisode(
          episode = episode,
          startPositionSec = episode.playbackPositionSec,
          speed = state.playbackSpeed
      )
    }
  }

  fun toggleActivePlayPause() {
    val state = _uiState.value
    if (state.activeEpisodeGuid != null) {
      playerController.togglePlayPause()
    }
  }

  fun dismissMiniPlayer() {
    playerController.stopAndClear()
    _uiState.update {
      it.copy(
          activeEpisodeGuid = null,
          isPlaying = false,
          isBuffering = false,
          currentPositionSec = 0
      )
    }
  }

  fun seekActiveTo(positionSec: Int) {
    val state = _uiState.value
    val targetGuid = state.detailEpisodeGuid ?: state.activeEpisodeGuid ?: return
    val episode = state.allEpisodes.firstOrNull { it.guid == targetGuid } ?: return
    val clamped = positionSec.coerceIn(0, episode.durationSeconds.coerceAtLeast(0))

    if (state.activeEpisodeGuid == targetGuid) {
      playerController.seekToSeconds(clamped)
    } else {
      playerController.playEpisode(
          episode = episode,
          startPositionSec = clamped,
          speed = state.playbackSpeed
      )
    }
  }

  fun skipActiveBy(deltaSec: Int) {
    val state = _uiState.value
    val targetGuid = state.detailEpisodeGuid ?: state.activeEpisodeGuid ?: return
    if (state.activeEpisodeGuid == targetGuid) {
      playerController.skipBySeconds(deltaSec)
    } else {
      val episode = state.allEpisodes.firstOrNull { it.guid == targetGuid } ?: return
      val nextPos = (episode.playbackPositionSec + deltaSec).coerceIn(0, episode.durationSeconds.coerceAtLeast(0))
      playerController.playEpisode(
          episode = episode,
          startPositionSec = nextPos,
          speed = state.playbackSpeed
      )
    }
  }

  fun cyclePlaybackSpeed() {
    val currentSpeed = _uiState.value.playbackSpeed
    val idx = speedSteps.indexOfFirst { it == currentSpeed }
    val next = speedSteps[(idx + 1) % speedSteps.size]
    settingsStore.setPlaybackSpeed(next)
    playerController.setPlaybackSpeed(next)
  }

  fun toggleBookmark(episode: Episode) {
    val nextBookmarked = !episode.isBookmarked
    _uiState.update { state ->
      state.updateEpisode(episode.guid) { it.copy(isBookmarked = nextBookmarked) }
    }
    viewModelScope.launch {
      database.setBookmarked(episode.guid, nextBookmarked)
    }
  }

  fun toggleDownload(episode: Episode) {
    if (_uiState.value.downloadProgressByGuid.containsKey(episode.guid)) return
    viewModelScope.launch {
      if (episode.isDownloaded) {
        downloadManager.deleteEpisodeDownload(episode)
        reloadFromDatabase()
        showBanner("오프라인 저장 파일을 삭제했습니다.")
      } else {
        try {
          downloadManager.downloadEpisode(episode)
          reloadFromDatabase()
          showBanner("오프라인 저장이 완료되었습니다.")
        } catch (e: CancellationException) {
          throw e
        } catch (e: Exception) {
          showBanner(ErrorMessageMapper.toUserMessage(e, ErrorContext.EPISODE_DOWNLOAD))
        }
      }
    }
  }

  fun clearOfflineDownloads() {
    viewModelScope.launch {
      downloadManager.clearAllDownloads()
      reloadFromDatabase()
      showBanner("모든 오프라인 저장 파일을 정리했습니다.")
    }
  }

  fun saveBaseUrl(rawUrl: String) {
    settingsStore.setBaseUrl(rawUrl)
    refreshFeeds(manual = true)
    showBanner("피드 주소를 저장하고 동기화합니다.")
  }

  fun resetBaseUrl() {
    settingsStore.setBaseUrl(BriefingJsonParser.DEFAULT_BASE_URL)
    refreshFeeds(manual = true)
    showBanner("기본 피드 주소로 복원했습니다.")
  }

  fun changeThemeMode(mode: ThemeMode) {
    settingsStore.setThemeMode(mode)
  }

  fun changeAccentPalette(palette: AccentPalette) {
    settingsStore.setAccentPalette(palette)
  }

  fun changePaperTone(tone: PaperTone) {
    settingsStore.setPaperTone(tone)
  }

  fun changeHeadlineFontStyle(style: HeadlineFontStyle) {
    settingsStore.setHeadlineFontStyle(style)
  }

  fun changeFontScale(scale: ReaderFontScale) {
    settingsStore.setReaderFontScale(scale)
  }

  fun toggleNotifications(enabled: Boolean) {
    settingsStore.setNotificationsEnabled(enabled)
    val current = settingsStore.current()
    BriefingNotificationScheduler.syncSchedule(
        context = appContext,
        enabled = enabled,
        lastMorningDateSlug = current.lastMorningDateSlug,
        lastDeepDateSlug = current.lastDeepDateSlug
    )
  }

  fun showStatusBanner(message: String) {
    showBanner(message)
  }

  fun clearStatusBanner() {
    _uiState.update { it.copy(statusBanner = null) }
  }

  fun completeOnboarding() {
    settingsStore.setHasSeenOnboarding(true)
    _uiState.update { it.copy(showOnboarding = false) }
  }

  fun reopenOnboarding() {
    _uiState.update { it.copy(showOnboarding = true) }
  }

  fun checkForUpdates(manual: Boolean) {
    if (updateCheckJob?.isActive == true) return
    updateCheckJob =
        viewModelScope.launch {
          _uiState.update { it.copy(isCheckingUpdate = true) }
          try {
            val release = updateManager.checkForUpdate()
            if (release != null) {
              val dismissedTag = settingsStore.current().dismissedUpdateTag
              val shouldPopup = manual || release.tagName != dismissedTag
              _uiState.update {
                it.copy(
                    isCheckingUpdate = false,
                    availableUpdate = release,
                    showUpdateDialog = shouldPopup || it.showUpdateDialog,
                    updateErrorMessage = null
                )
              }
            } else {
              _uiState.update {
                it.copy(
                    isCheckingUpdate = false,
                    availableUpdate = null,
                    showUpdateDialog = false
                )
              }
              if (manual) {
                showBanner("이미 최신 버전입니다 (v${updateManager.getInstalledVersionName()})")
              }
            }
          } catch (e: CancellationException) {
            throw e
          } catch (e: Exception) {
            _uiState.update { it.copy(isCheckingUpdate = false) }
            if (manual) {
              showBanner("업데이트 확인 실패: ${ErrorMessageMapper.toUserMessage(e, ErrorContext.APP_UPDATE)}")
            }
          }
        }
  }

  fun dismissUpdateDialog(rememberDismissal: Boolean) {
    updateDownloadJob?.cancel()
    updateDownloadJob = null
    val currentTag = _uiState.value.availableUpdate?.tagName
    if (rememberDismissal && !currentTag.isNullOrBlank()) {
      settingsStore.setDismissedUpdateTag(currentTag)
    }
    _uiState.update {
      it.copy(
          showUpdateDialog = false,
          updateDownloadProgress = null,
          updateDownloadedBytes = 0L,
          updateTotalBytes = 0L,
          updateNeedsInstallPermission = false,
          updateErrorMessage = null
      )
    }
  }

  fun startUpdateDownload(onReadyToInstall: (File) -> Unit) {
    val release = _uiState.value.availableUpdate ?: return
    if (updateDownloadJob?.isActive == true) return

    val existingPath = _uiState.value.downloadedUpdateApkPath
    if (!existingPath.isNullOrBlank()) {
      val existingFile = File(existingPath)
      if (existingFile.exists() && existingFile.length() > 0L) {
        if (updateManager.canRequestPackageInstalls()) {
          _uiState.update {
            it.copy(updateNeedsInstallPermission = false, updateErrorMessage = null)
          }
          onReadyToInstall(existingFile)
        } else {
          _uiState.update {
            it.copy(updateNeedsInstallPermission = true, updateErrorMessage = null)
          }
        }
        return
      }
    }

    updateDownloadJob =
        viewModelScope.launch {
          _uiState.update {
            it.copy(
                updateDownloadProgress = 0f,
                updateDownloadedBytes = 0L,
                updateTotalBytes = release.apkSizeBytes,
                updateNeedsInstallPermission = false,
                updateErrorMessage = null
            )
          }
          try {
            val apkFile =
                updateManager.downloadAndVerifyApk(release) { downloaded, total ->
                  val progress =
                      if (total > 0L) {
                        (downloaded.toFloat() / total.toFloat()).coerceIn(0f, 1f)
                      } else {
                        0f
                      }
                  _uiState.update {
                    it.copy(
                        updateDownloadProgress = progress,
                        updateDownloadedBytes = downloaded,
                        updateTotalBytes = total
                    )
                  }
                }
            val canInstall = updateManager.canRequestPackageInstalls()
            _uiState.update {
              it.copy(
                  updateDownloadProgress = null,
                  downloadedUpdateApkPath = apkFile.absolutePath,
                  updateNeedsInstallPermission = !canInstall,
                  updateErrorMessage = null
              )
            }
            if (canInstall) {
              onReadyToInstall(apkFile)
            }
          } catch (e: CancellationException) {
            throw e
          } catch (e: Exception) {
            _uiState.update {
              it.copy(
                  updateDownloadProgress = null,
                  updateErrorMessage = ErrorMessageMapper.toUserMessage(e, ErrorContext.APP_UPDATE)
              )
            }
          }
        }
  }

  fun onInstallPermissionReturned(onReadyToInstall: (File) -> Unit) {
    val path = _uiState.value.downloadedUpdateApkPath ?: return
    val file = File(path)
    if (file.exists() && updateManager.canRequestPackageInstalls()) {
      _uiState.update { it.copy(updateNeedsInstallPermission = false, updateErrorMessage = null) }
      onReadyToInstall(file)
    }
  }

  fun buildUnknownSourcesIntent(): Intent = updateManager.buildUnknownSourcesIntent()

  fun buildInstallApkIntent(file: File): Intent = updateManager.buildInstallApkIntent(file)

  private fun showBanner(message: String) {
    _uiState.update { it.copy(statusBanner = message) }
  }

  private fun BriefingUiState.applySettings(settings: io.github.dndlr56.briefing.data.local.AppSettings): BriefingUiState {
    return copy(
        baseUrl = settings.baseUrl,
        themeMode = settings.themeMode,
        accentPalette = settings.accentPalette,
        paperTone = settings.paperTone,
        headlineFontStyle = settings.headlineFontStyle,
        readerFontScale = settings.readerFontScale,
        notificationsEnabled = settings.notificationsEnabled,
        playbackSpeed = settings.playbackSpeed
    )
  }

  private fun BriefingUiState.updateEpisode(
      guid: String,
      transform: (Episode) -> Episode
  ): BriefingUiState {
    return copy(
        morningEpisodes = morningEpisodes.map { if (it.guid == guid) transform(it) else it },
        deepDiveEpisodes = deepDiveEpisodes.map { if (it.guid == guid) transform(it) else it }
    )
  }

  override fun onCleared() {
    playerController.release()
    database.close()
    super.onCleared()
  }
}
