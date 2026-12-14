package io.github.dndlr56.briefing.ui.screens

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.BookmarkBorder
import androidx.compose.material.icons.outlined.DownloadForOffline
import androidx.compose.material.icons.outlined.History
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import io.github.dndlr56.briefing.data.model.Episode
import io.github.dndlr56.briefing.ui.components.ArchiveEpisodeRow
import io.github.dndlr56.briefing.ui.components.formatFileSize
import io.github.dndlr56.briefing.ui.theme.BriefingThemeTokens

enum class LibraryTab(val label: String) {
  BOOKMARKS("북마크"),
  DOWNLOADS("다운로드"),
  HISTORY("청취 기록")
}

@Composable
fun LibraryScreen(
    allEpisodes: List<Episode>,
    activeEpisodeGuid: String?,
    isPlaying: Boolean,
    onOpenEpisode: (Episode) -> Unit,
    onPlayEpisode: (Episode) -> Unit,
    onToggleBookmark: (Episode) -> Unit,
    onToggleDownload: (Episode) -> Unit,
    modifier: Modifier = Modifier
) {
  val colors = BriefingThemeTokens.colors
  var selectedTab by remember { mutableStateOf(LibraryTab.BOOKMARKS) }

  val downloadedEpisodes = allEpisodes.filter { it.isDownloaded }
  val totalDownloadedBytes = downloadedEpisodes.sumOf { it.fileSizeBytes }

  val filtered =
      when (selectedTab) {
        LibraryTab.BOOKMARKS -> allEpisodes.filter { it.isBookmarked }
        LibraryTab.DOWNLOADS -> downloadedEpisodes
        LibraryTab.HISTORY -> allEpisodes.filter { it.playbackPositionSec > 0 || it.isCompleted }
      }

  Column(modifier = modifier.fillMaxSize()) {
    SingleChoiceSegmentedButtonRow(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp, vertical = 10.dp)
    ) {
      LibraryTab.entries.forEachIndexed { index, tab ->
        SegmentedButton(
            selected = selectedTab == tab,
            onClick = { selectedTab = tab },
            shape = SegmentedButtonDefaults.itemShape(index = index, count = LibraryTab.entries.size),
            colors =
                SegmentedButtonDefaults.colors(
                    activeContainerColor = colors.accentSoft,
                    activeContentColor = colors.accent,
                    inactiveContainerColor = colors.surfaceSheet,
                    inactiveContentColor = colors.inkSecondary,
                    activeBorderColor = colors.accent,
                    inactiveBorderColor = colors.border
                )
        ) {
          Text(tab.label, style = MaterialTheme.typography.labelMedium)
        }
      }
    }

    if (selectedTab == LibraryTab.DOWNLOADS) {
      Surface(
          modifier = Modifier
              .fillMaxWidth()
              .padding(horizontal = 16.dp, vertical = 4.dp),
          shape = RoundedCornerShape(14.dp),
          color = colors.surfaceSheet,
          border = BorderStroke(1.dp, colors.border)
      ) {
        Row(
            modifier = Modifier.padding(14.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
          Column {
            Text(
                text = "오프라인 저장 에피소드 ${downloadedEpisodes.size}개",
                style = MaterialTheme.typography.titleSmall,
                color = colors.inkPrimary
            )
            Text(
                text = "비행기 모드에서도 MP3와 연구 노트를 열람할 수 있습니다.",
                style = MaterialTheme.typography.bodySmall,
                color = colors.inkMuted
            )
          }
          Text(
              text = formatFileSize(totalDownloadedBytes).ifBlank { "0.0 MB" },
              style = MaterialTheme.typography.titleSmall,
              color = colors.accent
          )
        }
      }
    }

    if (filtered.isEmpty()) {
      Box(
          modifier = Modifier
              .fillMaxSize()
              .padding(24.dp),
          contentAlignment = Alignment.Center
      ) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
          val icon =
              when (selectedTab) {
                LibraryTab.BOOKMARKS -> Icons.Outlined.BookmarkBorder
                LibraryTab.DOWNLOADS -> Icons.Outlined.DownloadForOffline
                LibraryTab.HISTORY -> Icons.Outlined.History
              }
          Icon(
              imageVector = icon,
              contentDescription = null,
              tint = colors.inkMuted,
              modifier = Modifier.size(40.dp)
          )
          Spacer(modifier = Modifier.height(10.dp))
          Text(
              text =
                  when (selectedTab) {
                    LibraryTab.BOOKMARKS -> "북마크한 브리핑이 아직 없습니다."
                    LibraryTab.DOWNLOADS -> "오프라인으로 저장된 브리핑이 없습니다."
                    LibraryTab.HISTORY -> "아직 재생한 브리핑 기록이 없습니다."
                  },
              style = MaterialTheme.typography.bodyMedium,
              color = colors.inkMuted
          )
        }
      }
    } else {
      LazyColumn(
          modifier = Modifier.fillMaxSize(),
          contentPadding = PaddingValues(vertical = 4.dp)
      ) {
        itemsIndexed(items = filtered, key = { _, ep -> ep.guid }) { index, episode ->
          ArchiveEpisodeRow(
              episode = episode,
              isCurrentlyPlaying = activeEpisodeGuid == episode.guid && isPlaying,
              onClick = { onOpenEpisode(episode) },
              onPlayClick = { onPlayEpisode(episode) },
              onToggleBookmark = { onToggleBookmark(episode) },
              onToggleDownload = { onToggleDownload(episode) }
          )
          if (index < filtered.lastIndex) {
            HorizontalDivider(
                modifier = Modifier.padding(horizontal = 20.dp),
                color = colors.border,
                thickness = 0.8.dp
            )
          }
        }
      }
    }
  }
}
