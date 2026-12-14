package io.github.dndlr56.briefing.worker

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import io.github.dndlr56.briefing.MainActivity
import io.github.dndlr56.briefing.R
import io.github.dndlr56.briefing.data.model.Episode

object BriefingNotificationHelper {
  const val CHANNEL_ID = "briefing_new_episodes"

  fun ensureChannel(context: Context) {
    val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
    if (manager.getNotificationChannel(CHANNEL_ID) != null) return
    val channel =
        NotificationChannel(
                CHANNEL_ID,
                "새 브리핑 알림",
                NotificationManager.IMPORTANCE_DEFAULT
            )
            .apply {
              description = "새 모닝 브리핑이나 Deep Dive 에피소드가 발행되면 알려드립니다."
            }
    manager.createNotificationChannel(channel)
  }

  fun notifyNewEpisode(context: Context, episode: Episode, notificationId: Int) {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
      val granted =
          ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) ==
              PackageManager.PERMISSION_GRANTED
      if (!granted) return
    }
    ensureChannel(context)

    val launchIntent =
        Intent(context, MainActivity::class.java).apply {
          flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
        }
    val pendingIntent =
        PendingIntent.getActivity(
            context,
            notificationId,
            launchIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

    val bodyText =
        episode.subtitle.ifBlank { episode.summaryPlain }.ifBlank { "새 오디오 브리핑이 도착했습니다." }

    val notification =
        NotificationCompat.Builder(context, CHANNEL_ID)
            .setSmallIcon(R.drawable.ic_launcher_foreground)
            .setContentTitle("${episode.channel.label} · ${episode.title}")
            .setContentText(bodyText)
            .setStyle(NotificationCompat.BigTextStyle().bigText(bodyText))
            .setContentIntent(pendingIntent)
            .setAutoCancel(true)
            .build()

    NotificationManagerCompat.from(context).notify(notificationId, notification)
  }
}
