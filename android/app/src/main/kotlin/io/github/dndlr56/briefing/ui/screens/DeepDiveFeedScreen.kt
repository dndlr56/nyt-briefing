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
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import io.github.dndlr56.briefing.data.model.DeepDiveDomain
import io.github.dndlr56.briefing.data.model.Episode
import io.github.dndlr56.briefing.ui.components.ArchiveEpisodeRow
import io.github.dndlr56.briefing.ui.components.FeaturedEpisodeHero
import io.github.dndlr56.briefing.ui.components.RetentionArchiveFooter
import io.github.dndlr56.briefing.ui.theme.BriefingThemeTokens

@Composable
fun DeepDiveFeedScreen(
    episodes: List<Episode>,
    selectedDomain: DeepDiveDomain,
    isLoading: Boolean,
    errorMessage: String?,
    activeEpisodeGuid: String?,
    isPlaying: Boolean,
    onSelectDomain: (DeepDiveDomain) -> Unit,
    onRefresh: () -> Unit,
    onOpenEpisode: (Episode) -> Unit,
    onPlayEpisode: (Episode) -> Unit,
    onToggleBookmark: (Episode) -> Unit,
    onToggleDownload: (Episode) -> Unit,
    modifier: Modifier = Modifier
) {
  val colors = BriefingThemeTokens.colors
  val filtered =
      if (selectedDomain == DeepDiveDomain.ALL) {
        episodes
      } else {
        episodes.filter { it.themeId == selectedDomain.id }
      }

  Column(modifier = modifier.fillMaxSize()) {
    LazyRow(
        contentPadding = PaddingValues(horizontal = 16.dp, vertical = 6.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp)
    ) {
      items(DeepDiveDomain.entries) { domain ->
        val selected = domain == selectedDomain
        FilterChip(
            selected = selected,
            onClick = { onSelectDomain(domain) },
            label = {
              Text(
                  text = domain.label,
                  style = MaterialTheme.typography.labelMedium
              )
            },
            shape = RoundedCornerShape(999.dp),
            colors =
                FilterChipDefaults.filterChipColors(
                    containerColor = colors.surfaceSubtle,
                    labelColor = colors.inkSecondary,
                    selectedContainerColor = colors.accentSoft,
                    selectedLabelColor = colors.accent
                ),
            border =
                FilterChipDefaults.filterChipBorder(
                    enabled = true,
                    selected = selected,
                    borderColor = colors.surfaceSubtle,
                    selectedBorderColor = colors.accent.copy(alpha = 0.45f)
                )
        )
      }
    }

    when {
      isLoading && episodes.isEmpty() -> {
        Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
          Column(horizontalAlignment = Alignment.CenterHorizontally) {
            CircularProgressIndicator(color = colors.accent)
            Spacer(modifier = Modifier.height(12.dp))
            Text(
                text = "Deep Dive 연구 노트를 불러오는 중...",
                style = MaterialTheme.typography.bodyMedium,
                color = colors.inkMuted
            )
          }
        }
      }
      errorMessage != null && episodes.isEmpty() -> {
        Box(modifier = Modifier.fillMaxSize().padding(24.dp), contentAlignment = Alignment.Center) {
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
                  text = "Deep Dive 피드를 불러오지 못했습니다",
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
      filtered.isEmpty() -> {
        Box(modifier = Modifier.fillMaxSize().padding(24.dp), contentAlignment = Alignment.Center) {
          Text(
              text = "${selectedDomain.label} 분야의 브리핑이 아직 없습니다.",
              style = MaterialTheme.typography.bodyMedium,
              color = colors.inkMuted
          )
        }
      }
      else -> {
        val showHero = selectedDomain == DeepDiveDomain.ALL
        val heroEpisode = if (showHero) filtered.first() else null
        val listEpisodes = if (showHero) filtered.drop(1) else filtered

        LazyColumn(
            modifier = Modifier.fillMaxSize(),
            contentPadding = PaddingValues(top = 4.dp, bottom = 16.dp)
        ) {
          if (heroEpisode != null) {
            item(key = heroEpisode.guid) {
              Box(modifier = Modifier.padding(horizontal = 16.dp)) {
                FeaturedEpisodeHero(
                    episode = heroEpisode,
                    isCurrentlyPlaying = activeEpisodeGuid == heroEpisode.guid && isPlaying,
                    onClick = { onOpenEpisode(heroEpisode) },
                    onPlayClick = { onPlayEpisode(heroEpisode) },
                    onToggleBookmark = { onToggleBookmark(heroEpisode) },
                    onToggleDownload = { onToggleDownload(heroEpisode) }
                )
              }
            }
          }

          if (listEpisodes.isNotEmpty()) {
            if (heroEpisode != null) {
              item(key = "deep_archive_title") {
                Text(
                    text = "아카이브",
                    style = MaterialTheme.typography.labelMedium,
                    color = colors.inkMuted,
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(start = 20.dp, end = 20.dp, top = 22.dp, bottom = 4.dp)
                )
              }
            }

            itemsIndexed(items = listEpisodes, key = { _, ep -> ep.guid }) { index, episode ->
              ArchiveEpisodeRow(
                  episode = episode,
                  isCurrentlyPlaying = activeEpisodeGuid == episode.guid && isPlaying,
                  onClick = { onOpenEpisode(episode) },
                  onPlayClick = { onPlayEpisode(episode) },
                  onToggleBookmark = { onToggleBookmark(episode) },
                  onToggleDownload = { onToggleDownload(episode) }
              )
              if (index < listEpisodes.lastIndex) {
                HorizontalDivider(
                    modifier = Modifier.padding(horizontal = 20.dp),
                    color = colors.border,
                    thickness = 0.8.dp
                )
              }
            }
          }

          item(key = "deep_retention_footer") {
            RetentionArchiveFooter(subjectText = "최근 60편의 Deep Dive")
          }
        }
      }
    }
  }
}
