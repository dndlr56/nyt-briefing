package io.github.dndlr56.briefing.worker

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import io.github.dndlr56.briefing.BriefingApplication

class BriefingSyncWorker(
    appContext: Context,
    params: WorkerParameters
) : CoroutineWorker(appContext, params) {

  override suspend fun doWork(): Result {
    val container = (applicationContext as BriefingApplication).container
    val settingsStore = container.settingsStore
    val settings = settingsStore.current()
    if (!settings.notificationsEnabled) {
      container.notificationScheduler.syncSchedule(enabled = false)
      return Result.success()
    }

    return try {
      val syncResult = container.episodeRepository.syncAllFeeds(settings.baseUrl)
      syncResult.newMorningEpisode?.let {
        BriefingNotificationHelper.notifyNewEpisode(applicationContext, it, 1001)
      }
      syncResult.newDeepDiveEpisode?.let {
        BriefingNotificationHelper.notifyNewEpisode(applicationContext, it, 1002)
      }
      Result.success()
    } catch (_: Exception) {
      if (runAttemptCount < 2) {
        Result.retry()
      } else {
        container.notificationScheduler.syncSchedule(
            enabled = settings.notificationsEnabled,
            lastMorningDateSlug = settings.lastMorningDateSlug,
            lastDeepDateSlug = settings.lastDeepDateSlug
        )
        Result.success()
      }
    }
  }
}
