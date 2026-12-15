package io.github.dndlr56.briefing.ui

import android.Manifest
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AutoStories
import androidx.compose.material.icons.filled.Bookmarks
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.WbSunny
import androidx.compose.material.icons.outlined.AutoStories
import androidx.compose.material.icons.outlined.Bookmarks
import androidx.compose.material.icons.outlined.Settings
import androidx.compose.material.icons.outlined.WbSunny
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.lifecycle.viewmodel.compose.viewModel
import io.github.dndlr56.briefing.BriefingApplication
import io.github.dndlr56.briefing.data.model.AccentPalette
import io.github.dndlr56.briefing.data.model.DeepDiveDomain
import io.github.dndlr56.briefing.data.model.DetailViewTab
import io.github.dndlr56.briefing.data.model.Episode
import io.github.dndlr56.briefing.data.model.HeadlineFontStyle
import io.github.dndlr56.briefing.data.model.LibraryTab
import io.github.dndlr56.briefing.data.model.PaperTone
import io.github.dndlr56.briefing.data.model.ReaderFontScale
import io.github.dndlr56.briefing.data.model.ThemeMode
import io.github.dndlr56.briefing.ui.components.AppUpdateDialog
import io.github.dndlr56.briefing.ui.components.MiniPlayerBar
import io.github.dndlr56.briefing.ui.screens.DeepDiveFeedScreen
import io.github.dndlr56.briefing.ui.screens.DEVELOPER_EMAIL
import io.github.dndlr56.briefing.ui.screens.EpisodeDetailScreen
import io.github.dndlr56.briefing.ui.screens.LibraryScreen
import io.github.dndlr56.briefing.ui.screens.MorningFeedScreen
import io.github.dndlr56.briefing.ui.screens.OnboardingScreen
import io.github.dndlr56.briefing.ui.screens.SearchScreen
import io.github.dndlr56.briefing.ui.screens.SettingsScreen
import io.github.dndlr56.briefing.ui.theme.BriefingTheme
import io.github.dndlr56.briefing.ui.theme.BriefingThemeTokens

@Composable
fun BriefingApp(
    pendingEpisodeGuid: String? = null,
    onConsumePendingEpisodeGuid: () -> Unit = {}
) {
  val context = LocalContext.current
  val container = remember(context) { (context.applicationContext as BriefingApplication).container }
  val viewModel: BriefingViewModel =
      viewModel(factory = remember(container) { container.briefingViewModelFactory() })
  val updateViewModel: AppUpdateViewModel =
      viewModel(factory = remember(container) { container.appUpdateViewModelFactory() })

  val uiState by viewModel.uiState.collectAsState()
  val updateUiState by updateViewModel.uiState.collectAsState()

  LaunchedEffect(pendingEpisodeGuid) {
    if (!pendingEpisodeGuid.isNullOrBlank()) {
      viewModel.openEpisodeByGuid(pendingEpisodeGuid)
      onConsumePendingEpisodeGuid()
    }
  }

  val notificationPermissionLauncher =
      rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (!granted) {
          viewModel.toggleNotifications(false)
        }
      }

  val installPermissionLauncher =
      rememberLauncherForActivityResult(ActivityResultContracts.StartActivityForResult()) {
        updateViewModel.onInstallPermissionReturned { apkFile ->
          runCatching { context.startActivity(updateViewModel.buildInstallApkIntent(apkFile)) }
        }
      }

  BackHandler(enabled = uiState.detailEpisode != null || uiState.searchOpen) {
    when {
      uiState.detailEpisode != null -> viewModel.closeEpisodeDetail()
      uiState.searchOpen -> viewModel.closeSearch()
    }
  }

  BriefingTheme(
      themeMode = uiState.themeMode,
      accentPalette = uiState.accentPalette,
      paperTone = uiState.paperTone,
      headlineFontStyle = uiState.headlineFontStyle
  ) {
    BriefingRootScaffold(
        uiState = uiState,
        updateUiState = updateUiState,
        onSelectTab = viewModel::selectTab,
        onSelectDeepDomain = viewModel::selectDeepDomain,
        onSelectLibraryTab = viewModel::selectLibraryTab,
        onLibrarySearchQueryChange = viewModel::updateLibrarySearchQuery,
        onRefresh = { viewModel.refreshFeeds(manual = true) },
        onOpenSearch = viewModel::openSearch,
        onCloseSearch = viewModel::closeSearch,
        onSearchQueryChange = viewModel::updateSearchQuery,
        onOpenEpisode = viewModel::openEpisodeDetail,
        onSelectDetailTab = viewModel::selectDetailTab,
        onRetryTranscript = viewModel::retryLoadTranscript,
        onCloseEpisode = viewModel::closeEpisodeDetail,
        onPlayEpisode = viewModel::togglePlayEpisode,
        onToggleActivePlayPause = viewModel::toggleActivePlayPause,
        onSeekTo = viewModel::seekActiveTo,
        onSkipBack = { viewModel.skipActiveBy(-10) },
        onSkipForward = { viewModel.skipActiveBy(10) },
        onCycleSpeed = viewModel::cyclePlaybackSpeed,
        onDismissMiniPlayer = viewModel::dismissMiniPlayer,
        onToggleBookmark = viewModel::toggleBookmark,
        onToggleDownload = viewModel::toggleDownload,
        onSaveBaseUrl = viewModel::saveBaseUrl,
        onResetBaseUrl = viewModel::resetBaseUrl,
        onChangeThemeMode = viewModel::changeThemeMode,
        onChangeAccentPalette = viewModel::changeAccentPalette,
        onChangePaperTone = viewModel::changePaperTone,
        onChangeHeadlineFontStyle = viewModel::changeHeadlineFontStyle,
        onChangeFontScale = viewModel::changeFontScale,
        onToggleNotifications = { enabled ->
          if (enabled && Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            val granted =
                ContextCompat.checkSelfPermission(
                    context,
                    Manifest.permission.POST_NOTIFICATIONS
                ) == PackageManager.PERMISSION_GRANTED
            viewModel.toggleNotifications(true)
            if (!granted) {
              notificationPermissionLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
            }
          } else {
            viewModel.toggleNotifications(enabled)
          }
        },
        onClearOfflineDownloads = viewModel::clearOfflineDownloads,
        onFinishOnboarding = viewModel::completeOnboarding,
        onReopenOnboarding = viewModel::reopenOnboarding,
        onContactDeveloper = {
          val mailIntent =
              Intent(Intent.ACTION_SENDTO, Uri.parse("mailto:$DEVELOPER_EMAIL")).apply {
                putExtra(Intent.EXTRA_SUBJECT, "[Briefing v${updateUiState.appVersionName}] 문의")
              }
          val opened = runCatching { context.startActivity(mailIntent) }.isSuccess
          if (!opened) {
            val clipboard = context.getSystemService(Context.CLIPBOARD_SERVICE) as? ClipboardManager
            clipboard?.setPrimaryClip(ClipData.newPlainText("Developer Email", DEVELOPER_EMAIL))
            viewModel.showStatusBanner("메일 앱이 없어 주소를 복사했습니다: $DEVELOPER_EMAIL")
          }
        },
        onCheckForUpdates = {
          updateViewModel.checkForUpdates(manual = true, onBanner = viewModel::showStatusBanner)
        },
        onStartUpdateDownload = {
          updateViewModel.startUpdateDownload { apkFile ->
            runCatching { context.startActivity(updateViewModel.buildInstallApkIntent(apkFile)) }
          }
        },
        onOpenInstallPermission = {
          runCatching { installPermissionLauncher.launch(updateViewModel.buildUnknownSourcesIntent()) }
        },
        onDismissUpdateDialog = { updateViewModel.dismissUpdateDialog(rememberDismissal = true) },
        onBannerShown = viewModel::clearStatusBanner,
        onOpenInBrowser = { url ->
          runCatching {
            context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
          }
        }
    )
  }
}

internal fun shouldShowTopBarSearch(tab: MainNavTab): Boolean =
    tab == MainNavTab.MORNING || tab == MainNavTab.DEEP_DIVE

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun BriefingRootScaffold(
    uiState: BriefingUiState,
    updateUiState: AppUpdateUiState = AppUpdateUiState(),
    onSelectTab: (MainNavTab) -> Unit = {},
    onSelectDeepDomain: (DeepDiveDomain) -> Unit = {},
    onSelectLibraryTab: (LibraryTab) -> Unit = {},
    onLibrarySearchQueryChange: (String) -> Unit = {},
    onRefresh: () -> Unit = {},
    onOpenSearch: () -> Unit = {},
    onCloseSearch: () -> Unit = {},
    onSearchQueryChange: (String) -> Unit = {},
    onOpenEpisode: (Episode) -> Unit = {},
    onSelectDetailTab: (DetailViewTab) -> Unit = {},
    onRetryTranscript: () -> Unit = {},
    onCloseEpisode: () -> Unit = {},
    onPlayEpisode: (Episode) -> Unit = {},
    onToggleActivePlayPause: () -> Unit = {},
    onSeekTo: (Int) -> Unit = {},
    onSkipBack: () -> Unit = {},
    onSkipForward: () -> Unit = {},
    onCycleSpeed: () -> Unit = {},
    onDismissMiniPlayer: () -> Unit = {},
    onToggleBookmark: (Episode) -> Unit = {},
    onToggleDownload: (Episode) -> Unit = {},
    onSaveBaseUrl: (String) -> Unit = {},
    onResetBaseUrl: () -> Unit = {},
    onChangeThemeMode: (ThemeMode) -> Unit = {},
    onChangeAccentPalette: (AccentPalette) -> Unit = {},
    onChangePaperTone: (PaperTone) -> Unit = {},
    onChangeHeadlineFontStyle: (HeadlineFontStyle) -> Unit = {},
    onChangeFontScale: (ReaderFontScale) -> Unit = {},
    onToggleNotifications: (Boolean) -> Unit = {},
    onClearOfflineDownloads: () -> Unit = {},
    onFinishOnboarding: () -> Unit = {},
    onReopenOnboarding: () -> Unit = {},
    onContactDeveloper: () -> Unit = {},
    onCheckForUpdates: () -> Unit = {},
    onStartUpdateDownload: () -> Unit = {},
    onOpenInstallPermission: () -> Unit = {},
    onDismissUpdateDialog: () -> Unit = {},
    onBannerShown: () -> Unit = {},
    onOpenInBrowser: (String) -> Unit = {}
) {
  val colors = BriefingThemeTokens.colors
  val snackbarHostState = remember { SnackbarHostState() }
  val detailEp = uiState.detailEpisode

  LaunchedEffect(uiState.statusBanner) {
    val msg = uiState.statusBanner
    if (!msg.isNullOrBlank()) {
      snackbarHostState.showSnackbar(msg)
      onBannerShown()
    }
  }

  when {
    uiState.showOnboarding -> {
      OnboardingScreen(
          notificationsEnabled = uiState.notificationsEnabled,
          onToggleNotifications = onToggleNotifications,
          onFinish = onFinishOnboarding
      )
    }
    detailEp != null -> {
      EpisodeDetailScreen(
          episode = detailEp,
          baseUrl = uiState.baseUrl,
          selectedTab = uiState.detailTab,
          transcript = uiState.detailTranscript,
          isTranscriptLoading = uiState.isTranscriptLoading,
          isCurrentEpisode = uiState.activeEpisodeGuid == detailEp.guid,
          isPlaying = uiState.isPlaying,
          isBuffering = uiState.isBuffering,
          positionSec = uiState.currentPositionSec,
          playbackSpeed = uiState.playbackSpeed,
          downloadProgress = uiState.downloadProgressByGuid[detailEp.guid],
          readerFontScale = uiState.readerFontScale,
          headlineFontStyle = uiState.headlineFontStyle,
          onSelectTab = onSelectDetailTab,
          onBack = onCloseEpisode,
          onToggleBookmark = { onToggleBookmark(detailEp) },
          onToggleDownload = { onToggleDownload(detailEp) },
          onOpenInBrowser = onOpenInBrowser,
          onTogglePlayPause = { onPlayEpisode(detailEp) },
          onSeekTo = onSeekTo,
          onSkipBack = onSkipBack,
          onSkipForward = onSkipForward,
          onCycleSpeed = onCycleSpeed,
          transcriptErrorMessage = uiState.transcriptErrorMessage,
          onRetryTranscript = onRetryTranscript,
          accentPalette = uiState.accentPalette,
          paperTone = uiState.paperTone,
          snackbarHostState = snackbarHostState
      )
    }
    uiState.searchOpen -> {
      SearchScreen(
          allEpisodes = uiState.allEpisodes,
          query = uiState.searchQuery,
          activeEpisodeGuid = uiState.activeEpisodeGuid,
          isPlaying = uiState.isPlaying,
          onQueryChange = onSearchQueryChange,
          onClose = onCloseSearch,
          onOpenEpisode = onOpenEpisode,
          onPlayEpisode = onPlayEpisode,
          onToggleBookmark = onToggleBookmark,
          onToggleDownload = onToggleDownload,
          snackbarHostState = snackbarHostState
      )
    }
    else -> {
      val topBarTitle =
          when (uiState.selectedTab) {
            MainNavTab.MORNING -> "모닝 브리핑"
            MainNavTab.DEEP_DIVE -> "Deep Dive"
            MainNavTab.LIBRARY -> "보관함"
            MainNavTab.SETTINGS -> "설정"
          }
      val topBarSubtitle =
          when (uiState.selectedTab) {
            MainNavTab.MORNING ->
                if (uiState.morningEpisodes.isNotEmpty()) {
                  "글로벌 외신 오디오 · ${uiState.morningEpisodes.size}편"
                } else {
                  "글로벌 외신 오디오"
                }
            MainNavTab.DEEP_DIVE ->
                if (uiState.deepDiveEpisodes.isNotEmpty()) {
                  "학술·심층 지식 · ${uiState.deepDiveEpisodes.size}편"
                } else {
                  "학술·심층 지식"
                }
            MainNavTab.LIBRARY -> "북마크 · 오프라인 저장"
            MainNavTab.SETTINGS -> "피드 · 서체 · 알림"
          }

      Scaffold(
          modifier = Modifier.fillMaxSize(),
          containerColor = colors.surfacePage,
          snackbarHost = { SnackbarHost(hostState = snackbarHostState) },
          topBar = {
            TopAppBar(
                title = {
                  Column {
                    Text(
                        text = topBarTitle,
                        style = MaterialTheme.typography.headlineMedium,
                        color = colors.inkPrimary
                    )
                    Text(
                        text = topBarSubtitle,
                        style = MaterialTheme.typography.labelSmall,
                        color = colors.inkMuted
                    )
                  }
                },
                actions = {
                  if (uiState.selectedTab == MainNavTab.MORNING ||
                      uiState.selectedTab == MainNavTab.DEEP_DIVE) {
                    IconButton(onClick = onRefresh, enabled = !uiState.isLoading) {
                      Icon(
                          imageVector = Icons.Filled.Refresh,
                          contentDescription = "새로고침",
                          tint = colors.inkSecondary
                      )
                    }
                  }
                  if (shouldShowTopBarSearch(uiState.selectedTab)) {
                    IconButton(onClick = onOpenSearch) {
                      Icon(
                          imageVector = Icons.Filled.Search,
                          contentDescription = "검색",
                          tint = colors.inkPrimary
                      )
                    }
                  }
                },
                colors =
                    TopAppBarDefaults.topAppBarColors(
                        containerColor = colors.surfacePage,
                        titleContentColor = colors.inkPrimary
                    )
            )
          },
          bottomBar = {
            Column {
              uiState.activeEpisode?.let { activeEp ->
                MiniPlayerBar(
                    episode = activeEp,
                    isPlaying = uiState.isPlaying,
                    positionSec = uiState.currentPositionSec,
                    onOpenDetail = { onOpenEpisode(activeEp) },
                    onTogglePlayPause = onToggleActivePlayPause,
                    onSkipForward = onSkipForward,
                    onDismiss = onDismissMiniPlayer
                )
              }
              HorizontalDivider(color = colors.border, thickness = 1.dp)
              NavigationBar(
                  containerColor = colors.surfaceSheet,
                  tonalElevation = 0.dp
              ) {
                MainNavTab.entries.forEach { tab ->
                  val selected = uiState.selectedTab == tab
                  val icon =
                      when (tab) {
                        MainNavTab.MORNING ->
                            if (selected) Icons.Filled.WbSunny else Icons.Outlined.WbSunny
                        MainNavTab.DEEP_DIVE ->
                            if (selected) Icons.Filled.AutoStories else Icons.Outlined.AutoStories
                        MainNavTab.LIBRARY ->
                            if (selected) Icons.Filled.Bookmarks else Icons.Outlined.Bookmarks
                        MainNavTab.SETTINGS ->
                            if (selected) Icons.Filled.Settings else Icons.Outlined.Settings
                      }
                  NavigationBarItem(
                      selected = selected,
                      onClick = { onSelectTab(tab) },
                      icon = { Icon(imageVector = icon, contentDescription = tab.label) },
                      label = { Text(tab.label, style = MaterialTheme.typography.labelSmall) },
                      colors =
                          NavigationBarItemDefaults.colors(
                              selectedIconColor = colors.accent,
                              selectedTextColor = colors.accent,
                              indicatorColor = colors.accentSoft,
                              unselectedIconColor = colors.inkMuted,
                              unselectedTextColor = colors.inkMuted
                          )
                  )
                }
              }
            }
          }
      ) { innerPadding ->
        val contentModifier = Modifier.padding(innerPadding)
        when (uiState.selectedTab) {
          MainNavTab.MORNING -> {
            MorningFeedScreen(
                episodes = uiState.morningEpisodes,
                isLoading = uiState.isLoading,
                errorMessage = uiState.errorMessage,
                activeEpisodeGuid = uiState.activeEpisodeGuid,
                isPlaying = uiState.isPlaying,
                onRefresh = onRefresh,
                onOpenEpisode = onOpenEpisode,
                onPlayEpisode = onPlayEpisode,
                onToggleBookmark = onToggleBookmark,
                onToggleDownload = onToggleDownload,
                modifier = contentModifier
            )
          }
          MainNavTab.DEEP_DIVE -> {
            DeepDiveFeedScreen(
                episodes = uiState.deepDiveEpisodes,
                selectedDomain = uiState.selectedDeepDomain,
                isLoading = uiState.isLoading,
                errorMessage = uiState.errorMessage,
                activeEpisodeGuid = uiState.activeEpisodeGuid,
                isPlaying = uiState.isPlaying,
                onSelectDomain = onSelectDeepDomain,
                onRefresh = onRefresh,
                onOpenEpisode = onOpenEpisode,
                onPlayEpisode = onPlayEpisode,
                onToggleBookmark = onToggleBookmark,
                onToggleDownload = onToggleDownload,
                modifier = contentModifier
            )
          }
          MainNavTab.LIBRARY -> {
            LibraryScreen(
                allEpisodes = uiState.allEpisodes,
                selectedTab = uiState.selectedLibraryTab,
                searchQuery = uiState.librarySearchQuery,
                activeEpisodeGuid = uiState.activeEpisodeGuid,
                isPlaying = uiState.isPlaying,
                onSelectTab = onSelectLibraryTab,
                onSearchQueryChange = onLibrarySearchQueryChange,
                onOpenEpisode = onOpenEpisode,
                onPlayEpisode = onPlayEpisode,
                onToggleBookmark = onToggleBookmark,
                onToggleDownload = onToggleDownload,
                modifier = contentModifier
            )
          }
          MainNavTab.SETTINGS -> {
            SettingsScreen(
                baseUrl = uiState.baseUrl,
                themeMode = uiState.themeMode,
                headlineFontStyle = uiState.headlineFontStyle,
                readerFontScale = uiState.readerFontScale,
                notificationsEnabled = uiState.notificationsEnabled,
                downloadedCount = uiState.allEpisodes.count { it.isDownloaded },
                downloadedBytes = uiState.totalOfflineBytes,
                onSaveBaseUrl = onSaveBaseUrl,
                onResetBaseUrl = onResetBaseUrl,
                onChangeThemeMode = onChangeThemeMode,
                onChangeHeadlineFontStyle = onChangeHeadlineFontStyle,
                onChangeFontScale = onChangeFontScale,
                onToggleNotifications = onToggleNotifications,
                onClearOfflineDownloads = onClearOfflineDownloads,
                accentPalette = uiState.accentPalette,
                paperTone = uiState.paperTone,
                onChangeAccentPalette = onChangeAccentPalette,
                onChangePaperTone = onChangePaperTone,
                appVersionName = updateUiState.appVersionName,
                availableUpdateTag = updateUiState.availableUpdate?.tagName,
                isCheckingUpdate = updateUiState.isCheckingUpdate,
                onCheckForUpdates = onCheckForUpdates,
                onReopenOnboarding = onReopenOnboarding,
                onContactDeveloper = onContactDeveloper,
                modifier = contentModifier
            )
          }
        }
      }
    }
  }

  val updateRelease = updateUiState.availableUpdate
  if (!uiState.showOnboarding && updateUiState.showUpdateDialog && updateRelease != null) {
    AppUpdateDialog(
        currentVersionName = updateUiState.appVersionName,
        release = updateRelease,
        downloadProgress = updateUiState.downloadProgress,
        downloadedBytes = updateUiState.downloadedBytes,
        totalBytes = updateUiState.totalBytes,
        needsInstallPermission = updateUiState.needsInstallPermission,
        errorMessage = updateUiState.errorMessage,
        onStartUpdate = onStartUpdateDownload,
        onOpenInstallPermission = onOpenInstallPermission,
        onOpenReleasePage = onOpenInBrowser,
        onDismiss = onDismissUpdateDialog
    )
  }
}
