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
import io.github.dndlr56.briefing.data.model.BriefingChannel
import io.github.dndlr56.briefing.data.model.DeepDiveDomain
import io.github.dndlr56.briefing.data.model.Episode
import io.github.dndlr56.briefing.ui.components.formatDisplayDate

data class NotificationContent(
    val title: String,
    val body: String
)

object BriefingNotificationHelper {
  const val CHANNEL_ID = "briefing_new_episodes"
  const val EXTRA_EPISODE_GUID = "extra_episode_guid"

  private val leadingBracketTagRegex = Regex("""^\[[^\]]+\]\s*""")
  private val trailingDateSuffixRegex = Regex("""\s*\|\s*\d{4}[.\-]\d{2}[.\-]\d{2}$""")

  fun buildNotificationContent(episode: Episode): NotificationContent {
    return when (episode.channel) {
      BriefingChannel.MORNING -> {
        val dateLabel = formatDisplayDate(episode.dateSlug).trim()
        val title = if (dateLabel.isNotBlank()) "새 모닝 브리핑 · $dateLabel" else "새 모닝 브리핑"
        NotificationContent(
            title = title,
            body = "글로벌 외신 오디오 브리핑이 도착했어요."
        )
      }
      BriefingChannel.DEEP_DIVE -> {
        val domainLabel =
            episode.domain.label.takeIf {
              episode.themeId.isNotBlank() && episode.domain != DeepDiveDomain.ALL
            }
        val title = if (domainLabel != null) "새 Deep Dive · $domainLabel" else "새 Deep Dive"
        val cleanTitle =
            episode.title
                .replace(leadingBracketTagRegex, "")
                .replace(trailingDateSuffixRegex, "")
                .trim()
        NotificationContent(
            title = title,
            body = cleanTitle.ifBlank { "새 심층 브리핑이 도착했어요." }
        )
      }
    }
  }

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
          putExtra(EXTRA_EPISODE_GUID, episode.guid)
        }
    val pendingIntent =
        PendingIntent.getActivity(
            context,
            notificationId,
            launchIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

    val content = buildNotificationContent(episode)

    val notification =
        NotificationCompat.Builder(context, CHANNEL_ID)
            .setSmallIcon(R.drawable.ic_launcher_foreground)
            .setContentTitle(content.title)
            .setContentText(content.body)
            .setStyle(NotificationCompat.BigTextStyle().bigText(content.body))
            .setContentIntent(pendingIntent)
            .setAutoCancel(true)
            .build()

    NotificationManagerCompat.from(context).notify(notificationId, notification)
  }
}
