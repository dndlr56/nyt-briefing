package io.github.dndlr56.briefing

import io.github.dndlr56.briefing.data.EpisodeRepository
import io.github.dndlr56.briefing.data.model.BriefingChannel
import io.github.dndlr56.briefing.data.model.Episode
import io.github.dndlr56.briefing.data.remote.FeedBundle
import io.github.dndlr56.briefing.ui.BriefingViewModel
import java.io.IOException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class BriefingViewModelTest {
  private val testDispatcher = UnconfinedTestDispatcher()

  @Before
  fun setUp() {
    Dispatchers.setMain(testDispatcher)
  }

  @After
  fun tearDown() {
    Dispatchers.resetMain()
  }

  @Test
  fun init_loadsFromDatabaseAndSyncsFeeds() = runTest {
    val m1 = Episode(guid = "m-1", channel = BriefingChannel.MORNING, dateSlug = "20261215", title = "Morning 1", publishedIso = "2026-12-15T06:40:00+09:00")
    val d1 = Episode(guid = "d-1", channel = BriefingChannel.DEEP_DIVE, dateSlug = "2026-12-15", title = "Deep 1", publishedIso = "2026-12-15T18:30:00+09:00")
    val remote = FakeRemoteDataSource().apply {
      feedResult = { FeedBundle(listOf(m1), listOf(d1)) }
    }
    val store = FakeEpisodeStore()
    val settings = FakeSettingsStore()
    val scheduler = FakeNotificationScheduler()
    val repo = EpisodeRepository(remote, store, settings, scheduler, testDispatcher)

    val vm =
        BriefingViewModel(
            episodeRepository = repo,
            settingsStore = settings,
            downloadManager = FakeOfflineDownloader(),
            notificationScheduler = scheduler,
            playerControllerFactory = { _, _ -> FakePlaybackController() },
            autoRefreshOnInit = true
        )

    val state = vm.uiState.value
    assertFalse(state.isLoading)
    assertNull(state.errorMessage)
    assertEquals(1, state.morningEpisodes.size)
    assertEquals(1, state.deepDiveEpisodes.size)
    assertEquals("m-1", state.morningEpisodes.first().guid)
  }

  @Test
  fun toggleBookmark_updatesUiStateAndPersistsInStore() = runTest {
    val m1 = Episode(guid = "m-1", channel = BriefingChannel.MORNING, dateSlug = "20261215", title = "Morning 1")
    val store = FakeEpisodeStore(listOf(m1))
    val settings = FakeSettingsStore()
    val scheduler = FakeNotificationScheduler()
    val repo = EpisodeRepository(FakeRemoteDataSource(), store, settings, scheduler, testDispatcher)

    val vm =
        BriefingViewModel(
            episodeRepository = repo,
            settingsStore = settings,
            downloadManager = FakeOfflineDownloader(),
            notificationScheduler = scheduler,
            playerControllerFactory = { _, _ -> FakePlaybackController() },
            autoRefreshOnInit = false
        )

    vm.toggleBookmark(vm.uiState.value.morningEpisodes.first())
    assertTrue(vm.uiState.value.morningEpisodes.first().isBookmarked)
    assertTrue(store.getAllEpisodes().first().isBookmarked)
  }

  @Test
  fun openEpisodeDetail_loadsTranscriptIntoUiState() = runTest {
    val m1 =
        Episode(
            guid = "m-1",
            channel = BriefingChannel.MORNING,
            dateSlug = "20261215",
            title = "Morning 1",
            transcriptUrl = "https://example.com/tx.json"
        )
    val remote = FakeRemoteDataSource().apply {
      rawTextResult = { """{"segments":[{"speaker":"진행자","text":"테스트 대본","start_sec":0,"end_sec":10}]}""" }
    }
    val store = FakeEpisodeStore(listOf(m1))
    val settings = FakeSettingsStore()
    val scheduler = FakeNotificationScheduler()
    val repo = EpisodeRepository(remote, store, settings, scheduler, testDispatcher)

    val vm =
        BriefingViewModel(
            episodeRepository = repo,
            settingsStore = settings,
            downloadManager = FakeOfflineDownloader(),
            notificationScheduler = scheduler,
            playerControllerFactory = { _, _ -> FakePlaybackController() },
            autoRefreshOnInit = false
        )

    vm.openEpisodeDetail(m1)
    val state = vm.uiState.value
    assertEquals("m-1", state.detailEpisodeGuid)
    assertFalse(state.isTranscriptLoading)
    assertNotNull(state.detailTranscript)
    assertEquals("테스트 대본", state.detailTranscript?.segments?.first()?.text)
  }

  @Test
  fun manualRefreshFailure_setsErrorMessageAndBannerWhenEpisodesExist() = runTest {
    val m1 = Episode(guid = "m-1", channel = BriefingChannel.MORNING, dateSlug = "20261215", title = "Morning 1")
    val remote = FakeRemoteDataSource().apply {
      feedResult = { throw IOException("network down") }
    }
    val store = FakeEpisodeStore(listOf(m1))
    val settings = FakeSettingsStore()
    val scheduler = FakeNotificationScheduler()
    val repo = EpisodeRepository(remote, store, settings, scheduler, testDispatcher)

    val vm =
        BriefingViewModel(
            episodeRepository = repo,
            settingsStore = settings,
            downloadManager = FakeOfflineDownloader(),
            notificationScheduler = scheduler,
            playerControllerFactory = { _, _ -> FakePlaybackController() },
            autoRefreshOnInit = false
        )

    vm.refreshFeeds(manual = true)
    val state = vm.uiState.value
    assertFalse(state.isLoading)
    assertNotNull(state.errorMessage)
    assertNotNull(state.statusBanner)
  }
}
