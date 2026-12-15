package io.github.dndlr56.briefing

import io.github.dndlr56.briefing.data.EpisodeRepository
import io.github.dndlr56.briefing.data.local.AppSettings
import io.github.dndlr56.briefing.data.model.BriefingChannel
import io.github.dndlr56.briefing.data.model.Episode
import io.github.dndlr56.briefing.data.remote.FeedBundle
import java.io.File
import java.io.IOException
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class EpisodeRepositoryTest {
  @Test
  fun syncAllFeeds_suppressesNotificationOnFirstSync_andDetectsNewEpisodesSubsequently() = runTest {
    val dispatcher = UnconfinedTestDispatcher(testScheduler)
    val remote = FakeRemoteDataSource()
    val store = FakeEpisodeStore()
    val settings = FakeSettingsStore(AppSettings(notificationsEnabled = true))
    val scheduler = FakeNotificationScheduler()
    val repo = EpisodeRepository(remote, store, settings, scheduler, dispatcher)

    val m1 = Episode(guid = "m-1", channel = BriefingChannel.MORNING, dateSlug = "20261214", title = "Morning 1", publishedIso = "2026-12-14T06:40:00+09:00")
    val d1 = Episode(guid = "d-1", channel = BriefingChannel.DEEP_DIVE, dateSlug = "2026-12-14", title = "Deep 1", publishedIso = "2026-12-14T18:30:00+09:00")
    remote.feedResult = { FeedBundle(listOf(m1), listOf(d1)) }

    val first = repo.syncAllFeeds("https://example.com/")
    assertNull(first.newMorningEpisode)
    assertNull(first.newDeepDiveEpisode)
    assertEquals("m-1", settings.current().lastNotifiedMorningGuid)
    assertEquals("20261214", settings.current().lastMorningDateSlug)
    assertEquals(1, scheduler.calls.size)
    assertEquals(2, repo.getAllEpisodes().size)

    val m2 = Episode(guid = "m-2", channel = BriefingChannel.MORNING, dateSlug = "20261215", title = "Morning 2", publishedIso = "2026-12-15T06:40:00+09:00")
    remote.feedResult = { FeedBundle(listOf(m2, m1), listOf(d1)) }

    val second = repo.syncAllFeeds("https://example.com/")
    assertEquals("m-2", second.newMorningEpisode?.guid)
    assertNull(second.newDeepDiveEpisode)
    assertEquals("m-2", settings.current().lastNotifiedMorningGuid)
    assertEquals(2, scheduler.calls.size)
  }

  @Test
  fun loadTranscript_readsLocalTimedTranscriptFirst() = runTest {
    val dispatcher = UnconfinedTestDispatcher(testScheduler)
    val remote = FakeRemoteDataSource()
    val repo = EpisodeRepository(remote, FakeEpisodeStore(), FakeSettingsStore(), FakeNotificationScheduler(), dispatcher)

    val tempFile = File.createTempFile("transcript", ".json").apply {
      deleteOnExit()
      writeText("""{"segments":[{"speaker":"진행자","text":"안녕하세요","start_sec":0,"end_sec":5}]}""")
    }
    val ep =
        Episode(
            guid = "m-1",
            channel = BriefingChannel.MORNING,
            dateSlug = "20261215",
            title = "Morning",
            localTranscriptPath = tempFile.absolutePath
        )

    val result = repo.loadTranscript(ep)
    assertNull(result.errorMessage)
    assertNotNull(result.transcript)
    assertEquals(1, result.transcript?.segments?.size)
    assertEquals("안녕하세요", result.transcript?.segments?.first()?.text)
  }

  @Test
  fun loadTranscript_fallsBackToMorningDescriptionHtmlWhenRemoteFails() = runTest {
    val dispatcher = UnconfinedTestDispatcher(testScheduler)
    val remote = FakeRemoteDataSource().apply {
      rawTextResult = { throw IOException("network error") }
    }
    val repo = EpisodeRepository(remote, FakeEpisodeStore(), FakeSettingsStore(), FakeNotificationScheduler(), dispatcher)

    val ep =
        Episode(
            guid = "m-fallback",
            channel = BriefingChannel.MORNING,
            dateSlug = "20261215",
            title = "Morning",
            transcriptUrl = "https://example.com/tx.json",
            descriptionHtml = "<p><strong>1. 테스트 기사</strong></p><p>요약 본문입니다.</p>",
            durationSeconds = 120
        )

    val result = repo.loadTranscript(ep)
    assertNull(result.errorMessage)
    assertNotNull(result.transcript)
    assertTrue((result.transcript?.segments?.size ?: 0) > 0)
  }

  @Test
  fun loadTranscript_returnsErrorMessageWhenRemoteFailsWithoutFallback() = runTest {
    val dispatcher = UnconfinedTestDispatcher(testScheduler)
    val remote = FakeRemoteDataSource().apply {
      rawTextResult = { throw IOException("timeout") }
    }
    val repo = EpisodeRepository(remote, FakeEpisodeStore(), FakeSettingsStore(), FakeNotificationScheduler(), dispatcher)

    val ep =
        Episode(
            guid = "d-fail",
            channel = BriefingChannel.DEEP_DIVE,
            dateSlug = "2026-12-15",
            title = "Deep",
            transcriptUrl = "https://example.com/missing.json"
        )

    val result = repo.loadTranscript(ep)
    assertNull(result.transcript)
    assertNotNull(result.errorMessage)
  }
}
