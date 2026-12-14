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
    val database = BriefingDatabase(applicationContext)
    val repository = BriefingRepository()

    return try {
      val bundle = repository.fetchAllFeeds(settings.baseUrl)
      database.upsertFeedEpisodes(BriefingChannel.MORNING, bundle.morningEpisodes)
      database.upsertFeedEpisodes(BriefingChannel.DEEP_DIVE, bundle.deepDiveEpisodes)

      val latestMorning = bundle.morningEpisodes.firstOrNull()
      val latestDeep = bundle.deepDiveEpisodes.firstOrNull()

      if (settings.notificationsEnabled) {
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
      }

      settingsStore.updateLastNotifiedGuids(
          morningGuid = latestMorning?.guid,
          deepGuid = latestDeep?.guid
      )
      Result.success()
    } catch (_: Exception) {
      Result.retry()
    } finally {
      database.close()
    }
  }
}
