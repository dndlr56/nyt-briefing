package io.github.dndlr56.briefing.ui.screens

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import io.github.dndlr56.briefing.data.model.Episode
import io.github.dndlr56.briefing.ui.components.ArchiveEpisodeRow
import io.github.dndlr56.briefing.ui.components.FeaturedEpisodeHero
import io.github.dndlr56.briefing.ui.components.RetentionArchiveFooter
import io.github.dndlr56.briefing.ui.theme.BriefingThemeTokens

@Composable
fun MorningFeedScreen(
    episodes: List<Episode>,
    isLoading: Boolean,
    errorMessage: String?,
    activeEpisodeGuid: String?,
    isPlaying: Boolean,
    onRefresh: () -> Unit,
    onOpenEpisode: (Episode) -> Unit,
    onPlayEpisode: (Episode) -> Unit,
    onToggleBookmark: (Episode) -> Unit,
    onToggleDownload: (Episode) -> Unit,
    modifier: Modifier = Modifier
) {
  val colors = BriefingThemeTokens.colors

  when {
    isLoading && episodes.isEmpty() -> {
      Box(modifier = modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
          CircularProgressIndicator(color = colors.accent)
          Spacer(modifier = Modifier.height(12.dp))
          Text(
              text = "모닝 브리핑 피드를 불러오는 중...",
              style = MaterialTheme.typography.bodyMedium,
              color = colors.inkMuted
          )
        }
      }
    }
    errorMessage != null && episodes.isEmpty() -> {
      Box(modifier = modifier.fillMaxSize().padding(24.dp), contentAlignment = Alignment.Center) {
        Surface(
            shape = RoundedCornerShape(16.dp),
            color = colors.surfaceSheet,
            border = BorderStroke(1.dp, colors.border)
        ) {
          Column(
              modifier = Modifier.padding(20.dp),
              horizontalAlignment = Alignment.CenterHorizontally
          ) {
            Text(
                text = "피드를 불러오지 못했습니다",
                style = MaterialTheme.typography.titleMedium,
                color = colors.inkPrimary
            )
            Spacer(modifier = Modifier.height(6.dp))
            Text(
                text = errorMessage,
                style = MaterialTheme.typography.bodySmall,
                color = colors.inkMuted
            )
            Spacer(modifier = Modifier.height(14.dp))
            Button(onClick = onRefresh) { Text("다시 시도") }
          }
        }
      }
    }
    episodes.isEmpty() -> {
      Box(modifier = modifier.fillMaxSize().padding(24.dp), contentAlignment = Alignment.Center) {
        Text(
            text = "표시할 모닝 브리핑이 아직 없습니다.",
            style = MaterialTheme.typography.bodyMedium,
            color = colors.inkMuted
        )
      }
    }
    else -> {
      val latest = episodes.first()
      val archived = episodes.drop(1)

      LazyColumn(
          modifier = modifier.fillMaxSize(),
          contentPadding = PaddingValues(top = 8.dp, bottom = 16.dp),
          verticalArrangement = Arrangement.Top
      ) {
        item(key = latest.guid) {
          Box(modifier = Modifier.padding(horizontal = 16.dp)) {
            FeaturedEpisodeHero(
                episode = latest,
                isCurrentlyPlaying = activeEpisodeGuid == latest.guid && isPlaying,
                onClick = { onOpenEpisode(latest) },
                onPlayClick = { onPlayEpisode(latest) },
                onToggleBookmark = { onToggleBookmark(latest) },
                onToggleDownload = { onToggleDownload(latest) }
            )
          }
        }

        if (archived.isNotEmpty()) {
          item(key = "morning_archive_title") {
            Text(
                text = "지난 브리핑",
                style = MaterialTheme.typography.labelMedium,
                color = colors.inkMuted,
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(start = 20.dp, end = 20.dp, top = 22.dp, bottom = 4.dp)
            )
          }

          itemsIndexed(items = archived, key = { _, ep -> ep.guid }) { index, episode ->
            ArchiveEpisodeRow(
                episode = episode,
                isCurrentlyPlaying = activeEpisodeGuid == episode.guid && isPlaying,
                onClick = { onOpenEpisode(episode) },
                onPlayClick = { onPlayEpisode(episode) },
                onToggleBookmark = { onToggleBookmark(episode) },
                onToggleDownload = { onToggleDownload(episode) }
            )
            if (index < archived.lastIndex) {
              HorizontalDivider(
                  modifier = Modifier.padding(horizontal = 20.dp),
                  color = colors.border,
                  thickness = 0.8.dp
              )
            }
          }
        }

        item(key = "morning_retention_footer") {
          RetentionArchiveFooter(subjectText = "최근 30편의 모닝 브리핑")
        }
      }
    }
  }
}
