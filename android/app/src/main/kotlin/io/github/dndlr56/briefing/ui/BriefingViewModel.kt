package io.github.dndlr56.briefing.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import io.github.dndlr56.briefing.core.DEFAULT_BASE_URL
import io.github.dndlr56.briefing.data.EpisodeRepository
import io.github.dndlr56.briefing.data.local.AppSettings
import io.github.dndlr56.briefing.data.local.SettingsStoreApi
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
import io.github.dndlr56.briefing.data.offline.OfflineDownloader
import io.github.dndlr56.briefing.data.remote.ErrorContext
import io.github.dndlr56.briefing.data.remote.ErrorMessageMapper
import io.github.dndlr56.briefing.player.PlaybackController
import io.github.dndlr56.briefing.worker.NotificationScheduler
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
    val baseUrl: String = DEFAULT_BASE_URL,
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
    val showOnboarding: Boolean = false
) {
  val allEpisodes: List<Episode>
    get() = (morningEpisodes + deepDiveEpisodes).sortedByDescending { it.publishedIso }

  val detailEpisode: Episode?
    get() = detailEpisodeGuid?.let { guid -> allEpisodes.firstOrNull { it.guid == guid } }

  val activeEpisode: Episode?
    get() = activeEpisodeGuid?.let { guid -> allEpisodes.firstOrNull { it.guid == guid } }
}

class BriefingViewModel(
    private val episodeRepository: EpisodeRepository,
    private val settingsStore: SettingsStoreApi,
    private val downloadManager: OfflineDownloader,
    private val notificationScheduler: NotificationScheduler,
    playerControllerFactory: (
        onProgressPersist: suspend (guid: String, positionSec: Int, isCompleted: Boolean) -> Unit,
        onPlaybackError: (String) -> Unit
    ) -> PlaybackController,
    autoRefreshOnInit: Boolean = true
) : ViewModel() {
  private val speedSteps = listOf(0.8f, 1.0f, 1.25f, 1.5f, 2.0f)
  private var transcriptLoadJob: Job? = null
  private var pendingOpenEpisodeGuid: String? = null

  private val _uiState =
      MutableStateFlow(
          BriefingUiState(
              showOnboarding = !settingsStore.current().hasSeenOnboarding
          ).applySettings(settingsStore.current())
      )
  val uiState: StateFlow<BriefingUiState> = _uiState.asStateFlow()

  private val playerController: PlaybackController =
      playerControllerFactory(
          { guid, positionSec, isCompleted ->
            val now = System.currentTimeMillis()
            episodeRepository.updatePlaybackProgress(
                guid = guid,
                positionSec = positionSec,
                isCompleted = isCompleted,
                lastPlayedAt = now
            )
            _uiState.update { state ->
              state.updateEpisode(guid) {
                it.copy(
                    playbackPositionSec = positionSec,
                    isCompleted = isCompleted || it.isCompleted,
                    lastPlayedAt = now
                )
              }
            }
          },
          { message -> showBanner(message) }
      )

  init {
    val initialSettings = settingsStore.current()
    notificationScheduler.syncSchedule(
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
      if (autoRefreshOnInit) {
        refreshFeeds()
      }
    }
  }

  private suspend fun reloadFromDatabase() {
    val all = episodeRepository.getAllEpisodes()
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
        episodeRepository.syncAllFeeds(currentUrl)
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
          val result = episodeRepository.loadTranscript(episode)
          if (_uiState.value.detailEpisodeGuid == episode.guid) {
            _uiState.update {
              it.copy(
                  detailTranscript = result.transcript,
                  isTranscriptLoading = false,
                  transcriptErrorMessage = result.errorMessage
              )
            }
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
      val nextPos =
          (episode.playbackPositionSec + deltaSec).coerceIn(
              0,
              episode.durationSeconds.coerceAtLeast(0)
          )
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
      episodeRepository.setBookmarked(episode.guid, nextBookmarked)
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
    settingsStore.setBaseUrl(DEFAULT_BASE_URL)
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
    notificationScheduler.syncSchedule(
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

  private fun showBanner(message: String) {
    _uiState.update { it.copy(statusBanner = message) }
  }

  private fun BriefingUiState.applySettings(settings: AppSettings): BriefingUiState {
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
    super.onCleared()
  }
}
