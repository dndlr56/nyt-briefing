package io.github.dndlr56.briefing

import android.content.Context
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import io.github.dndlr56.briefing.data.EpisodeRepository
import io.github.dndlr56.briefing.data.local.BriefingDatabase
import io.github.dndlr56.briefing.data.local.SettingsStore
import io.github.dndlr56.briefing.data.offline.OfflineDownloadManager
import io.github.dndlr56.briefing.data.remote.BriefingRemoteDataSource
import io.github.dndlr56.briefing.data.remote.HttpBriefingRemoteDataSource
import io.github.dndlr56.briefing.data.update.AppUpdateManager
import io.github.dndlr56.briefing.player.BriefingPlayerController
import io.github.dndlr56.briefing.ui.AppUpdateViewModel
import io.github.dndlr56.briefing.ui.BriefingViewModel
import io.github.dndlr56.briefing.worker.AndroidNotificationScheduler
import io.github.dndlr56.briefing.worker.NotificationScheduler
import java.util.concurrent.TimeUnit
import okhttp3.OkHttpClient

class AppContainer(context: Context) {
  private val appContext = context.applicationContext

  private val baseOkHttpClient: OkHttpClient =
      OkHttpClient.Builder()
          .connectTimeout(15, TimeUnit.SECONDS)
          .readTimeout(25, TimeUnit.SECONDS)
          .build()

  private val downloadHttpClient: OkHttpClient =
      baseOkHttpClient.newBuilder()
          .readTimeout(60, TimeUnit.SECONDS)
          .build()

  private val updateHttpClient: OkHttpClient =
      baseOkHttpClient.newBuilder()
          .readTimeout(60, TimeUnit.SECONDS)
          .followRedirects(true)
          .build()

  val settingsStore: SettingsStore = SettingsStore(appContext)
  val database: BriefingDatabase = BriefingDatabase(appContext)
  val notificationScheduler: NotificationScheduler = AndroidNotificationScheduler(appContext)

  val remoteDataSource: BriefingRemoteDataSource =
      HttpBriefingRemoteDataSource(baseOkHttpClient)

  val downloadManager: OfflineDownloadManager =
      OfflineDownloadManager(appContext, database, downloadHttpClient)

  val updateManager: AppUpdateManager =
      AppUpdateManager(appContext, updateHttpClient)

  val episodeRepository: EpisodeRepository =
      EpisodeRepository(
          remoteDataSource = remoteDataSource,
          episodeStore = database,
          settingsStore = settingsStore,
          notificationScheduler = notificationScheduler
      )

  fun briefingViewModelFactory(): ViewModelProvider.Factory =
      object : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T {
          return BriefingViewModel(
              episodeRepository = episodeRepository,
              settingsStore = settingsStore,
              downloadManager = downloadManager,
              notificationScheduler = notificationScheduler,
              playerControllerFactory = { onProgressPersist, onPlaybackError ->
                BriefingPlayerController(
                    context = appContext,
                    onProgressPersist = onProgressPersist,
                    onPlaybackError = onPlaybackError
                )
              }
          ) as T
        }
      }

  fun appUpdateViewModelFactory(): ViewModelProvider.Factory =
      object : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T {
          return AppUpdateViewModel(
              updateManager = updateManager,
              settingsStore = settingsStore
          ) as T
        }
      }
}
