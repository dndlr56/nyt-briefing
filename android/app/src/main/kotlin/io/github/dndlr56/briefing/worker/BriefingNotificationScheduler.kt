package io.github.dndlr56.briefing.worker

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import java.time.ZonedDateTime
import java.util.concurrent.TimeUnit

interface NotificationScheduler {
  fun syncSchedule(
      enabled: Boolean,
      lastMorningDateSlug: String = "",
      lastDeepDateSlug: String = ""
  )
}

class AndroidNotificationScheduler(context: Context) : NotificationScheduler {
  private val appContext = context.applicationContext

  override fun syncSchedule(
      enabled: Boolean,
      lastMorningDateSlug: String,
      lastDeepDateSlug: String
  ) {
    BriefingNotificationScheduler.syncSchedule(
        context = appContext,
        enabled = enabled,
        lastMorningDateSlug = lastMorningDateSlug,
        lastDeepDateSlug = lastDeepDateSlug
    )
  }
}

object BriefingNotificationScheduler {
  private const val LEGACY_PERIODIC_WORK_NAME = "briefing_periodic_sync"
  private const val UNIQUE_WORK_NAME = "briefing_window_sync"

  fun syncSchedule(
      context: Context,
      enabled: Boolean,
      lastMorningDateSlug: String = "",
      lastDeepDateSlug: String = "",
      nowKst: ZonedDateTime = ZonedDateTime.now(BriefingScheduleCalculator.KST_ZONE)
  ) {
    val workManager = WorkManager.getInstance(context.applicationContext)
    workManager.cancelUniqueWork(LEGACY_PERIODIC_WORK_NAME)
    if (!enabled) {
      workManager.cancelUniqueWork(UNIQUE_WORK_NAME)
      return
    }
    val delayMillis =
        BriefingScheduleCalculator.computeNextDelayMillis(
            nowKst = nowKst,
            intervalMinutes = BriefingScheduleCalculator.CHECK_INTERVAL_MINUTES,
            lastMorningDateSlug = lastMorningDateSlug,
            lastDeepDateSlug = lastDeepDateSlug
        )
    val constraints =
        Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()
    val request =
        OneTimeWorkRequestBuilder<BriefingSyncWorker>()
            .setInitialDelay(delayMillis, TimeUnit.MILLISECONDS)
            .setConstraints(constraints)
            .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 1L, TimeUnit.MINUTES)
            .build()
    workManager.enqueueUniqueWork(
        UNIQUE_WORK_NAME,
        ExistingWorkPolicy.REPLACE,
        request
    )
  }
}
