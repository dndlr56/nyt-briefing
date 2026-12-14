package io.github.dndlr56.briefing.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.outlined.OpenInNew
import androidx.compose.material.icons.filled.Bookmark
import androidx.compose.material.icons.filled.DownloadDone
import androidx.compose.material.icons.filled.Forward10
import androidx.compose.material.icons.filled.Pause
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material.icons.filled.Replay10
import androidx.compose.material.icons.outlined.BookmarkBorder
import androidx.compose.material.icons.outlined.Download
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import io.github.dndlr56.briefing.data.model.BriefingChannel
import io.github.dndlr56.briefing.data.model.DetailViewTab
import io.github.dndlr56.briefing.data.model.Episode
import io.github.dndlr56.briefing.data.model.HeadlineFontStyle
import io.github.dndlr56.briefing.data.model.ParsedTranscript
import io.github.dndlr56.briefing.data.model.ReaderFontScale
import io.github.dndlr56.briefing.ui.components.EditorialWebView
import io.github.dndlr56.briefing.ui.components.TranscriptFollowView
import io.github.dndlr56.briefing.ui.components.formatDisplayDate
import io.github.dndlr56.briefing.ui.components.formatDuration
import io.github.dndlr56.briefing.ui.components.formatFileSize
import io.github.dndlr56.briefing.ui.theme.BriefingThemeTokens

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun EpisodeDetailScreen(
    episode: Episode,
    baseUrl: String,
    selectedTab: DetailViewTab,
    transcript: ParsedTranscript?,
    isTranscriptLoading: Boolean,
    isCurrentEpisode: Boolean,
    isPlaying: Boolean,
    isBuffering: Boolean,
    positionSec: Int,
    playbackSpeed: Float,
    downloadProgress: Float?,
    readerFontScale: ReaderFontScale,
    headlineFontStyle: HeadlineFontStyle,
    onSelectTab: (DetailViewTab) -> Unit,
    onBack: () -> Unit,
    onToggleBookmark: () -> Unit,
    onToggleDownload: () -> Unit,
    onOpenInBrowser: (String) -> Unit,
    onTogglePlayPause: () -> Unit,
    onSeekTo: (Int) -> Unit,
    onSkipBack: () -> Unit,
    onSkipForward: () -> Unit,
    onCycleSpeed: () -> Unit,
    modifier: Modifier = Modifier
) {
  val colors = BriefingThemeTokens.colors
  val displayedPosition = if (isCurrentEpisode) positionSec else episode.playbackPositionSec
  val totalSec = episode.durationSeconds.coerceAtLeast(1)

  var isScrubbing by remember(episode.guid) { mutableStateOf(false) }
  var scrubSec by remember(episode.guid) { mutableFloatStateOf(displayedPosition.toFloat()) }
  val sliderValue =
      if (isScrubbing) scrubSec else displayedPosition.toFloat().coerceIn(0f, totalSec.toFloat())

  Scaffold(
      modifier = modifier.fillMaxSize(),
      containerColor = colors.surfaceSheet,
      topBar = {
        TopAppBar(
            title = {
              Text(
                  text = episode.channel.label,
                  style = MaterialTheme.typography.titleMedium,
                  color = colors.inkPrimary,
                  maxLines = 1,
                  overflow = TextOverflow.Ellipsis
              )
            },
            navigationIcon = {
              IconButton(onClick = onBack) {
                Icon(
                    imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                    contentDescription = "뒤로",
                    tint = colors.inkPrimary
                )
              }
            },
            actions = {
              if (downloadProgress != null) {
                CircularProgressIndicator(
                    progress = { downloadProgress },
                    modifier = Modifier.padding(horizontal = 12.dp).size(20.dp),
                    strokeWidth = 2.5.dp,
                    color = colors.accent
                )
              } else {
                IconButton(onClick = onToggleDownload) {
                  Icon(
                      imageVector =
                          if (episode.isDownloaded) Icons.Filled.DownloadDone else Icons.Outlined.Download,
                      contentDescription = "오프라인 저장",
                      tint = if (episode.isDownloaded) colors.success else colors.inkSecondary
                  )
                }
              }
              IconButton(onClick = onToggleBookmark) {
                Icon(
                    imageVector =
                        if (episode.isBookmarked) Icons.Filled.Bookmark else Icons.Outlined.BookmarkBorder,
                    contentDescription = "북마크",
                    tint = if (episode.isBookmarked) colors.accent else colors.inkSecondary
                )
              }
              if (episode.articleUrl.isNotBlank()) {
                IconButton(onClick = { onOpenInBrowser(episode.articleUrl) }) {
                  Icon(
                      imageVector = Icons.AutoMirrored.Outlined.OpenInNew,
                      contentDescription = "브라우저에서 열기",
                      tint = colors.inkSecondary
                  )
                }
              }
            },
            colors =
                TopAppBarDefaults.topAppBarColors(
                    containerColor = colors.surfaceSheet,
                    titleContentColor = colors.inkPrimary
                )
        )
      },
      bottomBar = {
        DockedAudioPlayerBar(
            episode = episode,
            isCurrentEpisode = isCurrentEpisode,
            isPlaying = isPlaying,
            isBuffering = isBuffering,
            sliderValue = sliderValue,
            totalSec = totalSec,
            playbackSpeed = playbackSpeed,
            onSliderChange = {
              isScrubbing = true
              scrubSec = it
            },
            onSliderChangeFinished = {
              isScrubbing = false
              onSeekTo(scrubSec.toInt())
            },
            onTogglePlayPause = onTogglePlayPause,
            onSkipBack = onSkipBack,
            onSkipForward = onSkipForward,
            onCycleSpeed = onCycleSpeed
        )
      }
  ) { innerPadding ->
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(innerPadding)
    ) {
      // Borderless Editorial Header directly on the reading paper canvas
      Column(
          modifier = Modifier
              .fillMaxWidth()
              .padding(horizontal = 20.dp, vertical = 6.dp),
          verticalArrangement = Arrangement.spacedBy(5.dp)
      ) {
        DetailMetaLine(episode = episode)

        Text(
            text = episode.title,
            style = MaterialTheme.typography.titleLarge,
            color = colors.inkPrimary,
            maxLines = 2,
            overflow = TextOverflow.Ellipsis
        )

        if (episode.subtitle.isNotBlank()) {
          Text(
              text = episode.subtitle,
              style = MaterialTheme.typography.bodySmall,
              color = colors.inkSecondary,
              maxLines = 2,
              overflow = TextOverflow.Ellipsis
          )
        }

        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(top = 2.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
          Row(
              horizontalArrangement = Arrangement.spacedBy(12.dp),
              verticalAlignment = Alignment.CenterVertically
          ) {
            if (episode.sourceUrls.isNotEmpty()) {
              Row(
                  modifier = Modifier
                      .clip(RoundedCornerShape(6.dp))
                      .clickable { onOpenInBrowser(episode.sourceUrls.first()) }
                      .padding(vertical = 2.dp),
                  verticalAlignment = Alignment.CenterVertically,
                  horizontalArrangement = Arrangement.spacedBy(4.dp)
              ) {
                Text(
                    text = "원문 출처",
                    style = MaterialTheme.typography.labelMedium,
                    color = colors.accent
                )
                Icon(
                    imageVector = Icons.AutoMirrored.Outlined.OpenInNew,
                    contentDescription = null,
                    tint = colors.accent,
                    modifier = Modifier.size(13.dp)
                )
              }
            }
            if (episode.isDownloaded) {
              Text(
                  text = "오프라인 저장됨",
                  style = MaterialTheme.typography.labelMedium,
                  color = colors.success
              )
            }
          }

          Text(
              text = "글자 ${readerFontScale.label}",
              style = MaterialTheme.typography.labelSmall,
              color = colors.inkMuted
          )
        }

        if (downloadProgress != null) {
          Spacer(modifier = Modifier.height(2.dp))
          LinearProgressIndicator(
              progress = { downloadProgress },
              modifier = Modifier
                  .fillMaxWidth()
                  .height(3.dp)
                  .clip(RoundedCornerShape(999.dp)),
              color = colors.success,
              trackColor = colors.surfaceSubtle,
              gapSize = 0.dp,
              drawStopIndicator = {}
          )
        }

        // Summary vs Transcript (Follow-Along) Switcher
        Spacer(modifier = Modifier.height(4.dp))
        SingleChoiceSegmentedButtonRow(modifier = Modifier.fillMaxWidth()) {
          DetailViewTab.entries.forEachIndexed { index, tab ->
            val label =
                when (tab) {
                  DetailViewTab.SUMMARY ->
                      if (episode.channel == BriefingChannel.DEEP_DIVE) "요약 노트" else "기사 요약"
                  DetailViewTab.TRANSCRIPT ->
                      if (episode.channel == BriefingChannel.DEEP_DIVE) "대화 대본" else "대본 · 팔로업"
                }
            SegmentedButton(
                selected = selectedTab == tab,
                onClick = { onSelectTab(tab) },
                shape = SegmentedButtonDefaults.itemShape(index, DetailViewTab.entries.size),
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
              Text(label, style = MaterialTheme.typography.labelMedium)
            }
          }
        }
      }

      HorizontalDivider(
          modifier = Modifier.padding(horizontal = 20.dp),
          color = colors.border,
          thickness = 0.8.dp
      )

      when (selectedTab) {
        DetailViewTab.SUMMARY -> {
          EditorialWebView(
              episode = episode,
              baseUrl = baseUrl,
              isDark = colors.isDark,
              fontScale = readerFontScale,
              headlineFontStyle = headlineFontStyle,
              onOpenInBrowser = onOpenInBrowser,
              modifier = Modifier
                  .weight(1f)
                  .fillMaxWidth()
          )
        }
        DetailViewTab.TRANSCRIPT -> {
          TranscriptFollowView(
              transcript = transcript,
              isLoading = isTranscriptLoading,
              positionSec = displayedPosition,
              fontScale = readerFontScale,
              onSeekTo = onSeekTo,
              modifier = Modifier
                  .weight(1f)
                  .fillMaxWidth()
          )
        }
      }
    }
  }
}

@Composable
private fun DetailMetaLine(episode: Episode) {
  val colors = BriefingThemeTokens.colors
  val leadTag =
      if (episode.channel == BriefingChannel.DEEP_DIVE) {
        episode.domain.label.takeIf { episode.themeId.isNotBlank() } ?: "Deep Dive"
      } else {
        "모닝 뉴스 라운드업"
      }

  val tailParts = buildList {
    episode.wosEditions.take(2).forEach { add(it) }
    if (episode.dialogueCastSummary.isNotBlank()) add(episode.dialogueCastSummary)
    val dateStr = formatDisplayDate(episode.dateSlug)
    if (dateStr.isNotBlank()) add(dateStr)
  }

  val annotated = buildAnnotatedString {
    withStyle(SpanStyle(color = colors.accent, fontWeight = FontWeight.SemiBold)) {
      append(leadTag)
    }
    if (tailParts.isNotEmpty()) {
      withStyle(SpanStyle(color = colors.inkMuted)) {
        append("  ·  ")
        append(tailParts.joinToString("  ·  "))
      }
    }
  }

  Text(
      text = annotated,
      style = MaterialTheme.typography.labelMedium,
      maxLines = 1,
      overflow = TextOverflow.Ellipsis
  )
}

@Composable
private fun DockedAudioPlayerBar(
    episode: Episode,
    isCurrentEpisode: Boolean,
    isPlaying: Boolean,
    isBuffering: Boolean,
    sliderValue: Float,
    totalSec: Int,
    playbackSpeed: Float,
    onSliderChange: (Float) -> Unit,
    onSliderChangeFinished: () -> Unit,
    onTogglePlayPause: () -> Unit,
    onSkipBack: () -> Unit,
    onSkipForward: () -> Unit,
    onCycleSpeed: () -> Unit
) {
  val colors = BriefingThemeTokens.colors

  Surface(
      modifier = Modifier.fillMaxWidth(),
      shape = RoundedCornerShape(topStart = 20.dp, topEnd = 20.dp),
      color = colors.miniPlayerSurface,
      shadowElevation = 10.dp
  ) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .navigationBarsPadding()
            .padding(horizontal = 18.dp, vertical = 12.dp)
    ) {
      Slider(
          value = sliderValue,
          onValueChange = onSliderChange,
          onValueChangeFinished = onSliderChangeFinished,
          valueRange = 0f..totalSec.toFloat(),
          colors =
              SliderDefaults.colors(
                  thumbColor = colors.miniPlayerAccent,
                  activeTrackColor = colors.miniPlayerAccent,
                  inactiveTrackColor = colors.miniPlayerTrack
              ),
          modifier = Modifier.height(26.dp)
      )

      Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.SpaceBetween
      ) {
        Text(
            text = formatDuration(sliderValue.toInt()),
            style = MaterialTheme.typography.labelSmall,
            color = colors.miniPlayerMuted
        )
        Text(
            text = formatDuration(episode.durationSeconds),
            style = MaterialTheme.typography.labelSmall,
            color = colors.miniPlayerMuted
        )
      }

      Spacer(modifier = Modifier.height(6.dp))

      Row(
          modifier = Modifier.fillMaxWidth(),
          verticalAlignment = Alignment.CenterVertically
      ) {
        Box(
            modifier = Modifier.weight(1f),
            contentAlignment = Alignment.CenterStart
        ) {
          Surface(
              shape = RoundedCornerShape(999.dp),
              color = colors.miniPlayerTrack,
              modifier = Modifier
                  .clip(RoundedCornerShape(999.dp))
                  .clickable(onClick = onCycleSpeed)
          ) {
            Text(
                text = "${playbackSpeed}x",
                style = MaterialTheme.typography.labelMedium.copy(fontWeight = FontWeight.Bold),
                color = colors.miniPlayerAccent,
                modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp)
            )
          }
        }

        Row(
            horizontalArrangement = Arrangement.spacedBy(14.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
          IconButton(onClick = onSkipBack, modifier = Modifier.size(40.dp)) {
            Icon(
                imageVector = Icons.Filled.Replay10,
                contentDescription = "10초 뒤로",
                tint = colors.miniPlayerInk.copy(alpha = 0.9f),
                modifier = Modifier.size(25.dp)
            )
          }

          IconButton(
              onClick = onTogglePlayPause,
              modifier = Modifier
                  .size(48.dp)
                  .clip(CircleShape)
                  .background(colors.miniPlayerAccent)
          ) {
            if (isCurrentEpisode && isBuffering && !isPlaying) {
              CircularProgressIndicator(
                  color = Color(0xFF061B38),
                  strokeWidth = 2.5.dp,
                  modifier = Modifier.size(22.dp)
              )
            } else {
              Icon(
                  imageVector =
                      if (isCurrentEpisode && isPlaying) Icons.Filled.Pause else Icons.Filled.PlayArrow,
                  contentDescription = if (isCurrentEpisode && isPlaying) "일시정지" else "재생",
                  tint = Color(0xFF061B38),
                  modifier = Modifier.size(26.dp)
              )
            }
          }

          IconButton(onClick = onSkipForward, modifier = Modifier.size(40.dp)) {
            Icon(
                imageVector = Icons.Filled.Forward10,
                contentDescription = "10초 앞으로",
                tint = colors.miniPlayerInk.copy(alpha = 0.9f),
                modifier = Modifier.size(25.dp)
            )
          }
        }

        Box(
            modifier = Modifier.weight(1f),
            contentAlignment = Alignment.CenterEnd
        ) {
          val rightLabel =
              when {
                isCurrentEpisode && isBuffering -> "연결 중"
                episode.isDownloaded -> "오프라인"
                else -> formatFileSize(episode.fileSizeBytes)
              }
          Text(
              text = rightLabel,
              style = MaterialTheme.typography.labelSmall,
              color = colors.miniPlayerMuted,
              maxLines = 1,
              overflow = TextOverflow.Ellipsis
          )
        }
      }
    }
  }
}
