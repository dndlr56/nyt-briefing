package io.github.dndlr56.briefing.worker

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import io.github.dndlr56.briefing.data.local.BriefingDatabase
import io.github.dndlr56.briefing.data.local.SettingsStore
import io.github.dndlr56.briefing.data.model.BriefingChannel
import io.github.dndlr56.briefing.data.remote.BriefingRepository

class BriefingSyncWorker(
    appContext: Context,
    params: WorkerParameters
) : CoroutineWorker(appContext, params) {

  override suspend fun doWork(): Result {
    val settingsStore = SettingsStore(applicationContext)
    val settings = settingsStore.current()
    if (!settings.notificationsEnabled) {
      BriefingNotificationScheduler.syncSchedule(
          context = applicationContext,
          enabled = false
      )
      return Result.success()
    }

    val database = BriefingDatabase(applicationContext)
    val repository = BriefingRepository()

    return try {
      val bundle = repository.fetchAllFeeds(settings.baseUrl)
      database.upsertFeedEpisodes(BriefingChannel.MORNING, bundle.morningEpisodes)
      database.upsertFeedEpisodes(BriefingChannel.DEEP_DIVE, bundle.deepDiveEpisodes)

      val latestMorning = bundle.morningEpisodes.firstOrNull()
      val latestDeep = bundle.deepDiveEpisodes.firstOrNull()

      if (latestMorning != null &&
          settings.lastNotifiedMorningGuid.isNotBlank() &&
          latestMorning.guid != settings.lastNotifiedMorningGuid) {
        BriefingNotificationHelper.notifyNewEpisode(applicationContext, latestMorning, 1001)
      }
      if (latestDeep != null &&
          settings.lastNotifiedDeepGuid.isNotBlank() &&
          latestDeep.guid != settings.lastNotifiedDeepGuid) {
        BriefingNotificationHelper.notifyNewEpisode(applicationContext, latestDeep, 1002)
      }

      settingsStore.updateLastNotifiedEpisodes(
          morningGuid = latestMorning?.guid,
          morningDateSlug = latestMorning?.dateSlug,
          deepGuid = latestDeep?.guid,
          deepDateSlug = latestDeep?.dateSlug
      )
      val updated = settingsStore.current()
      BriefingNotificationScheduler.syncSchedule(
          context = applicationContext,
          enabled = updated.notificationsEnabled,
          lastMorningDateSlug = updated.lastMorningDateSlug,
          lastDeepDateSlug = updated.lastDeepDateSlug
      )
      Result.success()
    } catch (_: Exception) {
      if (runAttemptCount < 2) {
        Result.retry()
      } else {
        BriefingNotificationScheduler.syncSchedule(
            context = applicationContext,
            enabled = settings.notificationsEnabled,
            lastMorningDateSlug = settings.lastMorningDateSlug,
            lastDeepDateSlug = settings.lastDeepDateSlug
        )
        Result.success()
      }
    } finally {
      database.close()
    }
  }
}
