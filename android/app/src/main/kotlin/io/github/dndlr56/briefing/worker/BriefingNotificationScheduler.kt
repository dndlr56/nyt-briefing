package io.github.dndlr56.briefing.worker

import android.content.Context
import androidx.work.Constraints
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import io.github.dndlr56.briefing.data.model.NotificationInterval
import java.util.concurrent.TimeUnit

object BriefingNotificationScheduler {
  private const val UNIQUE_WORK_NAME = "briefing_periodic_sync"

  fun syncSchedule(context: Context, enabled: Boolean, interval: NotificationInterval) {
    val workManager = WorkManager.getInstance(context.applicationContext)
    if (!enabled) {
      workManager.cancelUniqueWork(UNIQUE_WORK_NAME)
      return
    }
    val constraints =
        Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()
    val request =
        PeriodicWorkRequestBuilder<BriefingSyncWorker>(interval.hours, TimeUnit.HOURS)
            .setConstraints(constraints)
            .build()
    workManager.enqueueUniquePeriodicWork(
        UNIQUE_WORK_NAME,
        ExistingPeriodicWorkPolicy.UPDATE,
        request
    )
  }
}
