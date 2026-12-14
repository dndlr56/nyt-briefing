package io.github.dndlr56.briefing

import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import io.github.dndlr56.briefing.ui.BriefingApp
import io.github.dndlr56.briefing.worker.BriefingNotificationHelper

class MainActivity : ComponentActivity() {
  private var pendingEpisodeGuid by mutableStateOf<String?>(null)

  override fun onCreate(savedInstanceState: Bundle?) {
    super.onCreate(savedInstanceState)
    enableEdgeToEdge()
    consumeEpisodeGuidFromIntent(intent)
    setContent {
      BriefingApp(
          pendingEpisodeGuid = pendingEpisodeGuid,
          onConsumePendingEpisodeGuid = { pendingEpisodeGuid = null }
      )
    }
  }

  override fun onNewIntent(intent: Intent) {
    super.onNewIntent(intent)
    setIntent(intent)
    consumeEpisodeGuidFromIntent(intent)
  }

  private fun consumeEpisodeGuidFromIntent(intent: Intent?) {
    val guid = intent?.getStringExtra(BriefingNotificationHelper.EXTRA_EPISODE_GUID)?.trim()
    if (!guid.isNullOrBlank()) {
      intent.removeExtra(BriefingNotificationHelper.EXTRA_EPISODE_GUID)
      pendingEpisodeGuid = guid
    }
  }
}
