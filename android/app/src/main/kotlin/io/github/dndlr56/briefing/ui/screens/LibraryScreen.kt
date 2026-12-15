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
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.outlined.BookmarkBorder
import androidx.compose.material.icons.outlined.DownloadForOffline
import androidx.compose.material.icons.outlined.History
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import io.github.dndlr56.briefing.data.model.Episode
import io.github.dndlr56.briefing.data.model.LibraryTab
import io.github.dndlr56.briefing.ui.components.ArchiveEpisodeRow
import io.github.dndlr56.briefing.ui.components.formatFileSize
import io.github.dndlr56.briefing.ui.theme.BriefingThemeTokens

fun filterLibraryEpisodes(
    allEpisodes: List<Episode>,
    tab: LibraryTab,
    query: String
): List<Episode> {
  val tabEpisodes =
      when (tab) {
        LibraryTab.BOOKMARKS -> allEpisodes.filter { it.isBookmarked }
        LibraryTab.DOWNLOADS -> allEpisodes.filter { it.isDownloaded }
        LibraryTab.HISTORY -> allEpisodes.filter { it.playbackPositionSec > 0 || it.isCompleted }
      }
  val trimmed = query.trim()
  if (trimmed.isEmpty()) return tabEpisodes
  return tabEpisodes.filter { ep ->
    ep.title.contains(trimmed, ignoreCase = true) ||
        ep.subtitle.contains(trimmed, ignoreCase = true) ||
        ep.summaryPlain.contains(trimmed, ignoreCase = true) ||
        ep.subSubjectKr.contains(trimmed, ignoreCase = true) ||
        ep.themeLabel.contains(trimmed, ignoreCase = true)
  }
}

@Composable
fun LibraryScreen(
    allEpisodes: List<Episode>,
    selectedTab: LibraryTab,
    searchQuery: String,
    activeEpisodeGuid: String?,
    isPlaying: Boolean,
    onSelectTab: (LibraryTab) -> Unit,
    onSearchQueryChange: (String) -> Unit,
    onOpenEpisode: (Episode) -> Unit,
    onPlayEpisode: (Episode) -> Unit,
    onToggleBookmark: (Episode) -> Unit,
    onToggleDownload: (Episode) -> Unit,
    modifier: Modifier = Modifier
) {
  val colors = BriefingThemeTokens.colors
  val focusManager = LocalFocusManager.current

  val downloadedEpisodes = allEpisodes.filter { it.isDownloaded }
  val totalDownloadedBytes = downloadedEpisodes.sumOf { it.fileSizeBytes }
  val trimmedQuery = searchQuery.trim()
  val filtered = filterLibraryEpisodes(allEpisodes, selectedTab, searchQuery)

  Column(modifier = modifier.fillMaxSize()) {
    SingleChoiceSegmentedButtonRow(
        modifier = Modifier
            .fillMaxWidth()
            .padding(start = 16.dp, end = 16.dp, top = 10.dp, bottom = 6.dp)
    ) {
      LibraryTab.entries.forEachIndexed { index, tab ->
        SegmentedButton(
            selected = selectedTab == tab,
            onClick = { onSelectTab(tab) },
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

    OutlinedTextField(
        value = searchQuery,
        onValueChange = onSearchQueryChange,
        singleLine = true,
        leadingIcon = {
          Icon(
              imageVector = Icons.Filled.Search,
              contentDescription = null,
              tint = colors.inkMuted
          )
        },
        trailingIcon = {
          if (searchQuery.isNotEmpty()) {
            IconButton(onClick = { onSearchQueryChange("") }) {
              Icon(
                  imageVector = Icons.Filled.Close,
                  contentDescription = "검색어 지우기",
                  tint = colors.inkMuted
              )
            }
          }
        },
        placeholder = {
          val placeholderText =
              when (selectedTab) {
                LibraryTab.BOOKMARKS -> "북마크에서 제목·키워드·분야 검색"
                LibraryTab.DOWNLOADS -> "다운로드에서 제목·키워드·분야 검색"
                LibraryTab.HISTORY -> "청취 기록에서 제목·키워드·분야 검색"
              }
          Text(
              text = placeholderText,
              style = MaterialTheme.typography.bodyMedium,
              color = colors.inkMuted,
              maxLines = 1,
              overflow = TextOverflow.Ellipsis
          )
        },
        shape = RoundedCornerShape(14.dp),
        colors =
            OutlinedTextFieldDefaults.colors(
                focusedBorderColor = colors.accent,
                unfocusedBorderColor = colors.border,
                focusedContainerColor = colors.surfaceSheet,
                unfocusedContainerColor = colors.surfaceSheet,
                cursorColor = colors.accent
            ),
        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
        keyboardActions = KeyboardActions(onSearch = { focusManager.clearFocus() }),
        modifier = Modifier
            .fillMaxWidth()
            .padding(start = 16.dp, end = 16.dp, top = 2.dp, bottom = 8.dp)
    )

    if (trimmedQuery.isEmpty() && selectedTab == LibraryTab.BOOKMARKS) {
      Surface(
          modifier = Modifier
              .fillMaxWidth()
              .padding(horizontal = 16.dp, vertical = 4.dp),
          shape = RoundedCornerShape(14.dp),
          color = colors.surfaceSheet,
          border = BorderStroke(1.dp, colors.border)
      ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(14.dp)
        ) {
          Text(
              text = "오래 소장할 브리핑은 오프라인 저장을 함께 사용하세요",
              style = MaterialTheme.typography.titleSmall,
              color = colors.inkPrimary
          )
          Spacer(modifier = Modifier.height(4.dp))
          Text(
              text = "서버에는 모닝 최근 30편 · Deep Dive 최근 60편만 유지됩니다. 정리 후에도 다시 들으려면 다운로드 버튼으로 기기에 저장해 두세요.",
              style = MaterialTheme.typography.bodySmall,
              color = colors.inkMuted
          )
        }
      }
    }

    if (trimmedQuery.isEmpty() && selectedTab == LibraryTab.DOWNLOADS) {
      Surface(
          modifier = Modifier
              .fillMaxWidth()
              .padding(horizontal = 16.dp, vertical = 4.dp),
          shape = RoundedCornerShape(14.dp),
          color = colors.surfaceSheet,
          border = BorderStroke(1.dp, colors.border)
      ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(14.dp)
        ) {
          Row(
              modifier = Modifier.fillMaxWidth(),
              horizontalArrangement = Arrangement.SpaceBetween,
              verticalAlignment = Alignment.CenterVertically
          ) {
            Text(
                text = "오프라인 저장 에피소드 ${downloadedEpisodes.size}개",
                style = MaterialTheme.typography.titleSmall,
                color = colors.inkPrimary,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.weight(1f).padding(end = 12.dp)
            )
            Surface(
                shape = RoundedCornerShape(999.dp),
                color = colors.accentSoft
            ) {
              Text(
                  text = formatFileSize(totalDownloadedBytes).ifBlank { "0.0 MB" },
                  style = MaterialTheme.typography.labelMedium.copy(fontWeight = FontWeight.Bold),
                  color = colors.accent,
                  maxLines = 1,
                  softWrap = false,
                  modifier = Modifier.padding(horizontal = 10.dp, vertical = 4.dp)
              )
            }
          }
          Spacer(modifier = Modifier.height(6.dp))
          Text(
              text = "비행기 모드나 서버 보관 기간 종료 후에도 MP3·노트·대본을 열람할 수 있습니다.",
              style = MaterialTheme.typography.bodySmall,
              color = colors.inkMuted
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
              if (trimmedQuery.isNotEmpty()) {
                Icons.Filled.Search
              } else {
                when (selectedTab) {
                  LibraryTab.BOOKMARKS -> Icons.Outlined.BookmarkBorder
                  LibraryTab.DOWNLOADS -> Icons.Outlined.DownloadForOffline
                  LibraryTab.HISTORY -> Icons.Outlined.History
                }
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
                  if (trimmedQuery.isNotEmpty()) {
                    "일치하는 ${selectedTab.label} 브리핑이 없습니다."
                  } else {
                    when (selectedTab) {
                      LibraryTab.BOOKMARKS -> "북마크한 브리핑이 아직 없습니다."
                      LibraryTab.DOWNLOADS -> "오프라인으로 저장된 브리핑이 없습니다."
                      LibraryTab.HISTORY -> "아직 재생한 브리핑 기록이 없습니다."
                    }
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
