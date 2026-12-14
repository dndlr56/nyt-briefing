package io.github.dndlr56.briefing.ui.screens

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
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import io.github.dndlr56.briefing.data.model.BriefingChannel
import io.github.dndlr56.briefing.data.model.Episode
import io.github.dndlr56.briefing.ui.components.ArchiveEpisodeRow
import io.github.dndlr56.briefing.ui.theme.BriefingThemeTokens

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SearchScreen(
    allEpisodes: List<Episode>,
    query: String,
    activeEpisodeGuid: String?,
    isPlaying: Boolean,
    onQueryChange: (String) -> Unit,
    onClose: () -> Unit,
    onOpenEpisode: (Episode) -> Unit,
    onPlayEpisode: (Episode) -> Unit,
    onToggleBookmark: (Episode) -> Unit,
    onToggleDownload: (Episode) -> Unit,
    snackbarHostState: SnackbarHostState = remember { SnackbarHostState() },
    modifier: Modifier = Modifier
) {
  val colors = BriefingThemeTokens.colors
  var channelFilter by remember { mutableStateOf<BriefingChannel?>(null) }

  val trimmed = query.trim()
  val matches =
      allEpisodes.filter { ep ->
        val channelOk = channelFilter == null || ep.channel == channelFilter
        if (!channelOk) return@filter false
        if (trimmed.isEmpty()) return@filter true
        ep.title.contains(trimmed, ignoreCase = true) ||
            ep.subtitle.contains(trimmed, ignoreCase = true) ||
            ep.summaryPlain.contains(trimmed, ignoreCase = true) ||
            ep.subSubjectKr.contains(trimmed, ignoreCase = true) ||
            ep.themeLabel.contains(trimmed, ignoreCase = true)
      }

  Scaffold(
      modifier = modifier.fillMaxSize(),
      containerColor = colors.surfacePage,
      snackbarHost = { SnackbarHost(hostState = snackbarHostState) },
      topBar = {
        TopAppBar(
            title = { Text("에피소드 검색", style = MaterialTheme.typography.titleMedium) },
            navigationIcon = {
              IconButton(onClick = onClose) {
                Icon(
                    imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                    contentDescription = "닫기"
                )
              }
            },
            colors =
                TopAppBarDefaults.topAppBarColors(
                    containerColor = colors.surfacePage,
                    titleContentColor = colors.inkPrimary
                )
        )
      }
  ) { innerPadding ->
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(innerPadding)
    ) {
      OutlinedTextField(
          value = query,
          onValueChange = onQueryChange,
          singleLine = true,
          leadingIcon = { Icon(Icons.Filled.Search, contentDescription = null) },
          trailingIcon = {
            if (query.isNotEmpty()) {
              IconButton(onClick = { onQueryChange("") }) {
                Icon(Icons.Filled.Close, contentDescription = "검색어 지우기")
              }
            }
          },
          placeholder = { Text("제목, 키워드, 분야(예: AI, 금리, 의학) 검색") },
          shape = RoundedCornerShape(14.dp),
          modifier = Modifier
              .fillMaxWidth()
              .padding(horizontal = 16.dp, vertical = 6.dp)
      )

      Row(
          modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp),
          horizontalArrangement = Arrangement.spacedBy(8.dp)
      ) {
        val options =
            listOf<Pair<BriefingChannel?, String>>(
                null to "전체 (${allEpisodes.size})",
                BriefingChannel.MORNING to "모닝",
                BriefingChannel.DEEP_DIVE to "Deep Dive"
            )
        options.forEach { (channel, label) ->
          val selected = channelFilter == channel
          FilterChip(
              selected = selected,
              onClick = { channelFilter = channel },
              label = { Text(label, style = MaterialTheme.typography.labelMedium) },
              shape = RoundedCornerShape(999.dp),
              colors =
                  FilterChipDefaults.filterChipColors(
                      containerColor = colors.surfaceSheet,
                      labelColor = colors.inkSecondary,
                      selectedContainerColor = colors.accentSoft,
                      selectedLabelColor = colors.accent
                  ),
              border =
                  FilterChipDefaults.filterChipBorder(
                      enabled = true,
                      selected = selected,
                      borderColor = colors.border,
                      selectedBorderColor = colors.accent
                  )
          )
        }
      }

      if (matches.isEmpty()) {
        Box(modifier = Modifier.fillMaxSize().padding(24.dp), contentAlignment = Alignment.Center) {
          Text(
              text = "일치하는 브리핑이 없습니다.",
              style = MaterialTheme.typography.bodyMedium,
              color = colors.inkMuted
          )
        }
      } else {
        LazyColumn(
            modifier = Modifier.fillMaxSize(),
            contentPadding = PaddingValues(vertical = 6.dp)
        ) {
          itemsIndexed(items = matches, key = { _, ep -> ep.guid }) { index, episode ->
            ArchiveEpisodeRow(
                episode = episode,
                isCurrentlyPlaying = activeEpisodeGuid == episode.guid && isPlaying,
                onClick = { onOpenEpisode(episode) },
                onPlayClick = { onPlayEpisode(episode) },
                onToggleBookmark = { onToggleBookmark(episode) },
                onToggleDownload = { onToggleDownload(episode) }
            )
            if (index < matches.lastIndex) {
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
}
