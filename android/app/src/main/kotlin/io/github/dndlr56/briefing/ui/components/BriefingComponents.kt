package io.github.dndlr56.briefing.ui.components

import androidx.compose.animation.core.Animatable
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Bookmark
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.DownloadDone
import androidx.compose.material.icons.filled.Forward10
import androidx.compose.material.icons.filled.GraphicEq
import androidx.compose.material.icons.filled.Pause
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material.icons.outlined.BookmarkBorder
import androidx.compose.material.icons.outlined.Download
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import io.github.dndlr56.briefing.core.formatDisplayDate
import io.github.dndlr56.briefing.data.model.BriefingChannel
import io.github.dndlr56.briefing.data.model.Episode
import io.github.dndlr56.briefing.ui.theme.BriefingThemeTokens
import io.github.dndlr56.briefing.ui.theme.EditorialHeroTitleStyle
import io.github.dndlr56.briefing.ui.theme.EditorialRowTitleStyle
import kotlin.math.abs
import kotlinx.coroutines.launch

@Composable
fun EditorialPill(
    text: String,
    highlighted: Boolean = false,
    success: Boolean = false,
    modifier: Modifier = Modifier
) {
  val colors = BriefingThemeTokens.colors
  val containerColor =
      when {
        success -> colors.successSoft
        highlighted -> colors.accentSoft
        else -> colors.surfaceSubtle
      }
  val contentColor =
      when {
        success -> colors.success
        highlighted -> colors.accent
        else -> colors.inkSecondary
      }
  Surface(
      modifier = modifier,
      shape = RoundedCornerShape(999.dp),
      color = containerColor
  ) {
    Text(
        text = text,
        style = MaterialTheme.typography.labelSmall,
        color = contentColor,
        maxLines = 1,
        overflow = TextOverflow.Ellipsis,
        modifier = Modifier.padding(horizontal = 9.dp, vertical = 4.dp)
    )
  }
}

@Composable
private fun EpisodeMetaLine(
    episode: Episode,
    isHero: Boolean,
    modifier: Modifier = Modifier
) {
  val colors = BriefingThemeTokens.colors
  val leadTag =
      if (episode.channel == BriefingChannel.DEEP_DIVE) {
        episode.domain.label.takeIf { episode.themeId.isNotBlank() } ?: "Deep Dive"
      } else {
        if (isHero) "최신 모닝 브리핑" else "모닝 브리핑"
      }

  val tailParts = buildList {
    if (isHero && episode.channel == BriefingChannel.DEEP_DIVE) add("최신 브리핑")
    episode.wosEditions.take(2).forEach { add(it) }
    val dateStr = formatDisplayDate(episode.dateSlug)
    if (dateStr.isNotBlank()) add(dateStr)
    if (episode.isCompleted) add("청취 완료")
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
      overflow = TextOverflow.Ellipsis,
      modifier = modifier
  )
}

@Composable
fun FeaturedEpisodeHero(
    episode: Episode,
    isCurrentlyPlaying: Boolean,
    onClick: () -> Unit,
    onPlayClick: () -> Unit,
    onToggleBookmark: () -> Unit,
    onToggleDownload: () -> Unit,
    modifier: Modifier = Modifier
) {
  val colors = BriefingThemeTokens.colors
  val borderColor = if (isCurrentlyPlaying) colors.accent else colors.borderStrong

  Surface(
      modifier = modifier
          .fillMaxWidth()
          .clip(RoundedCornerShape(20.dp))
          .clickable(onClick = onClick),
      shape = RoundedCornerShape(20.dp),
      color = colors.surfaceSheet,
      border = BorderStroke(if (isCurrentlyPlaying) 1.5.dp else 1.dp, borderColor),
      shadowElevation = if (colors.isDark) 0.dp else 2.dp
  ) {
    Column(modifier = Modifier.padding(20.dp)) {
      EpisodeMetaLine(episode = episode, isHero = true)

      Spacer(modifier = Modifier.height(10.dp))

      Text(
          text = episode.title,
          style = EditorialHeroTitleStyle,
          color = colors.inkPrimary,
          maxLines = 3,
          overflow = TextOverflow.Ellipsis
      )

      if (episode.subtitle.isNotBlank()) {
        Spacer(modifier = Modifier.height(6.dp))
        Text(
            text = episode.subtitle,
            style = MaterialTheme.typography.bodyMedium,
            color = colors.inkSecondary,
            maxLines = 2,
            overflow = TextOverflow.Ellipsis
        )
      }

      if (episode.summaryPlain.isNotBlank()) {
        Spacer(modifier = Modifier.height(8.dp))
        Text(
            text = episode.summaryPlain,
            style = MaterialTheme.typography.bodySmall,
            color = colors.inkMuted,
            maxLines = 3,
            overflow = TextOverflow.Ellipsis
        )
      }

      if (episode.playbackPositionSec > 0 && !episode.isCompleted && episode.durationSeconds > 0) {
        Spacer(modifier = Modifier.height(14.dp))
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(10.dp)
        ) {
          LinearProgressIndicator(
              progress = { episode.progressFraction },
              modifier = Modifier
                  .weight(1f)
                  .height(4.dp)
                  .clip(RoundedCornerShape(999.dp)),
              color = colors.accent,
              trackColor = colors.surfaceSubtle,
              gapSize = 0.dp,
              drawStopIndicator = {}
          )
          Text(
              text = "${formatDuration(episode.playbackPositionSec)} / ${formatDuration(episode.durationSeconds)}",
              style = MaterialTheme.typography.labelSmall,
              color = colors.inkMuted
          )
        }
      }

      Spacer(modifier = Modifier.height(16.dp))

      EpisodeActionFooter(
          episode = episode,
          isCurrentlyPlaying = isCurrentlyPlaying,
          prominentPlayButton = true,
          onPlayClick = onPlayClick,
          onToggleBookmark = onToggleBookmark,
          onToggleDownload = onToggleDownload
      )
    }
  }
}

@Composable
fun ArchiveEpisodeRow(
    episode: Episode,
    isCurrentlyPlaying: Boolean,
    onClick: () -> Unit,
    onPlayClick: () -> Unit,
    onToggleBookmark: () -> Unit,
    onToggleDownload: () -> Unit,
    modifier: Modifier = Modifier
) {
  val colors = BriefingThemeTokens.colors
  val rowBackground = if (isCurrentlyPlaying) colors.accentSoft.copy(alpha = 0.45f) else Color.Transparent

  Column(
      modifier = modifier
          .fillMaxWidth()
          .background(rowBackground)
          .clickable(onClick = onClick)
          .padding(horizontal = 20.dp, vertical = 16.dp)
  ) {
    EpisodeMetaLine(episode = episode, isHero = false)

    Spacer(modifier = Modifier.height(6.dp))

    Text(
        text = episode.title,
        style = EditorialRowTitleStyle,
        color = colors.inkPrimary,
        maxLines = 2,
        overflow = TextOverflow.Ellipsis
    )

    val previewText = episode.subtitle.ifBlank { episode.summaryPlain }
    if (previewText.isNotBlank()) {
      Spacer(modifier = Modifier.height(6.dp))
      Text(
          text = previewText,
          style = MaterialTheme.typography.bodySmall,
          color = colors.inkMuted,
          maxLines = 2,
          overflow = TextOverflow.Ellipsis
      )
    }

    if (episode.playbackPositionSec > 0 && !episode.isCompleted && episode.durationSeconds > 0) {
      Spacer(modifier = Modifier.height(10.dp))
      Row(
          verticalAlignment = Alignment.CenterVertically,
          horizontalArrangement = Arrangement.spacedBy(8.dp)
      ) {
        LinearProgressIndicator(
            progress = { episode.progressFraction },
            modifier = Modifier
                .weight(1f)
                .height(3.dp)
                .clip(RoundedCornerShape(999.dp)),
            color = colors.accent,
            trackColor = colors.surfaceSubtle,
            gapSize = 0.dp,
            drawStopIndicator = {}
        )
        Text(
            text = "${formatDuration(episode.playbackPositionSec)} / ${formatDuration(episode.durationSeconds)}",
            style = MaterialTheme.typography.labelSmall,
            color = colors.inkMuted
        )
      }
    }

    Spacer(modifier = Modifier.height(10.dp))

    EpisodeActionFooter(
        episode = episode,
        isCurrentlyPlaying = isCurrentlyPlaying,
        prominentPlayButton = false,
        onPlayClick = onPlayClick,
        onToggleBookmark = onToggleBookmark,
        onToggleDownload = onToggleDownload
    )
  }
}

@Composable
private fun EpisodeActionFooter(
    episode: Episode,
    isCurrentlyPlaying: Boolean,
    prominentPlayButton: Boolean,
    onPlayClick: () -> Unit,
    onToggleBookmark: () -> Unit,
    onToggleDownload: () -> Unit
) {
  val colors = BriefingThemeTokens.colors

  Row(
      modifier = Modifier.fillMaxWidth(),
      verticalAlignment = Alignment.CenterVertically,
      horizontalArrangement = Arrangement.SpaceBetween
  ) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp),
        modifier = Modifier.weight(1f)
    ) {
      val pillBg =
          when {
            isCurrentlyPlaying -> colors.accent
            prominentPlayButton -> colors.accent
            else -> colors.accentSoft
          }
      val pillInk =
          when {
            isCurrentlyPlaying || prominentPlayButton -> MaterialTheme.colorScheme.onPrimary
            else -> colors.accent
          }

      Surface(
          shape = RoundedCornerShape(999.dp),
          color = pillBg,
          modifier = Modifier
              .clip(RoundedCornerShape(999.dp))
              .clickable(onClick = onPlayClick)
      ) {
        Row(
            verticalAlignment = Alignment.CenterVertically,
            modifier = Modifier.padding(
                horizontal = if (prominentPlayButton) 14.dp else 11.dp,
                vertical = if (prominentPlayButton) 8.dp else 6.dp
            )
        ) {
          Icon(
              imageVector = if (isCurrentlyPlaying) Icons.Filled.Pause else Icons.Filled.PlayArrow,
              contentDescription = if (isCurrentlyPlaying) "일시정지" else "재생",
              tint = pillInk,
              modifier = Modifier.size(16.dp)
          )
          Spacer(modifier = Modifier.width(4.dp))
          Text(
              text =
                  if (isCurrentlyPlaying) {
                    "재생 중"
                  } else if (episode.playbackPositionSec > 0 && !episode.isCompleted) {
                    "이어듣기 · ${formatDurationMinutes(episode.durationSeconds)}"
                  } else {
                    "듣기 · ${formatDurationMinutes(episode.durationSeconds)}"
                  },
              style = MaterialTheme.typography.labelMedium,
              color = pillInk
          )
        }
      }

      val subMeta =
          buildList {
                if (episode.subSubjectKr.isNotBlank()) add(episode.subSubjectKr)
                if (episode.dialogueCastSummary.isNotBlank()) add(episode.dialogueCastSummary)
                val size = formatFileSize(episode.fileSizeBytes)
                if (size.isNotBlank()) add(size)
              }
              .take(2)
              .joinToString(" · ")
      if (subMeta.isNotBlank()) {
        Text(
            text = subMeta,
            style = MaterialTheme.typography.labelSmall,
            color = colors.inkMuted,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
            modifier = Modifier.weight(1f, fill = false)
        )
      }
    }

    Row(verticalAlignment = Alignment.CenterVertically) {
      IconButton(onClick = onToggleDownload, modifier = Modifier.size(34.dp)) {
        Icon(
            imageVector =
                if (episode.isDownloaded) Icons.Filled.DownloadDone else Icons.Outlined.Download,
            contentDescription = if (episode.isDownloaded) "오프라인 저장됨" else "오프라인 저장",
            tint = if (episode.isDownloaded) colors.success else colors.inkMuted,
            modifier = Modifier.size(19.dp)
        )
      }
      IconButton(onClick = onToggleBookmark, modifier = Modifier.size(34.dp)) {
        Icon(
            imageVector =
                if (episode.isBookmarked) Icons.Filled.Bookmark else Icons.Outlined.BookmarkBorder,
            contentDescription = if (episode.isBookmarked) "북마크 해제" else "북마크",
            tint = if (episode.isBookmarked) colors.accent else colors.inkMuted,
            modifier = Modifier.size(19.dp)
        )
      }
    }
  }
}

@Composable
fun MiniPlayerBar(
    episode: Episode,
    isPlaying: Boolean,
    positionSec: Int,
    onOpenDetail: () -> Unit,
    onTogglePlayPause: () -> Unit,
    onSkipForward: () -> Unit,
    onDismiss: () -> Unit = {},
    modifier: Modifier = Modifier
) {
  val colors = BriefingThemeTokens.colors
  val coroutineScope = rememberCoroutineScope()
  val density = LocalDensity.current
  val horizontalThresholdPx = with(density) { 96.dp.toPx() }
  val verticalThresholdPx = with(density) { 44.dp.toPx() }
  val offsetX = remember(episode.guid) { Animatable(0f) }
  val offsetY = remember(episode.guid) { Animatable(0f) }

  val progress =
      if (episode.durationSeconds > 0) {
        (positionSec.toFloat() / episode.durationSeconds.toFloat()).coerceIn(0f, 1f)
      } else {
        0f
      }

  Surface(
      modifier = modifier
          .fillMaxWidth()
          .padding(horizontal = 12.dp, vertical = 8.dp)
          .graphicsLayer {
            translationX = offsetX.value
            translationY = offsetY.value
            val progressX = (abs(offsetX.value) / horizontalThresholdPx).coerceIn(0f, 1f)
            val progressY = (offsetY.value / verticalThresholdPx).coerceIn(0f, 1f)
            alpha = (1f - maxOf(progressX, progressY) * 0.75f).coerceIn(0.25f, 1f)
          }
          .pointerInput(episode.guid) {
            var dragAxis = 0
            detectDragGestures(
                onDragStart = { dragAxis = 0 },
                onDragEnd = {
                  val shouldDismiss =
                      when (dragAxis) {
                        1 -> abs(offsetX.value) >= horizontalThresholdPx
                        2 -> offsetY.value >= verticalThresholdPx
                        else -> false
                      }
                  if (shouldDismiss) {
                    onDismiss()
                  } else {
                    coroutineScope.launch { offsetX.animateTo(0f) }
                    coroutineScope.launch { offsetY.animateTo(0f) }
                  }
                },
                onDragCancel = {
                  coroutineScope.launch { offsetX.animateTo(0f) }
                  coroutineScope.launch { offsetY.animateTo(0f) }
                },
                onDrag = { change, dragAmount ->
                  if (dragAxis == 0) {
                    dragAxis =
                        when {
                          abs(dragAmount.x) >= abs(dragAmount.y) -> 1
                          dragAmount.y > 0f -> 2
                          else -> 0
                        }
                  }
                  when (dragAxis) {
                    1 -> {
                      change.consume()
                      coroutineScope.launch { offsetX.snapTo(offsetX.value + dragAmount.x) }
                    }
                    2 -> {
                      change.consume()
                      coroutineScope.launch {
                        offsetY.snapTo((offsetY.value + dragAmount.y).coerceAtLeast(0f))
                      }
                    }
                  }
                }
            )
          }
          .clip(RoundedCornerShape(14.dp))
          .clickable(onClick = onOpenDetail),
      shape = RoundedCornerShape(14.dp),
      color = colors.miniPlayerSurface,
      shadowElevation = 6.dp
  ) {
    Column(modifier = Modifier.clip(RoundedCornerShape(14.dp))) {
      Row(
          modifier = Modifier
              .fillMaxWidth()
              .padding(horizontal = 10.dp, vertical = 10.dp),
          verticalAlignment = Alignment.CenterVertically
      ) {
        Box(
            modifier = Modifier
                .size(34.dp)
                .clip(CircleShape)
                .background(colors.miniPlayerTrack),
            contentAlignment = Alignment.Center
        ) {
          Icon(
              imageVector = if (episode.isCompleted) Icons.Filled.CheckCircle else Icons.Filled.GraphicEq,
              contentDescription = null,
              tint = colors.miniPlayerAccent,
              modifier = Modifier.size(18.dp)
          )
        }

        Spacer(modifier = Modifier.width(8.dp))

        Column(modifier = Modifier.weight(1f)) {
          Text(
              text = "${episode.channel.label} · ${formatDuration(positionSec)} / ${formatDuration(episode.durationSeconds)}",
              style = MaterialTheme.typography.labelSmall,
              color = colors.miniPlayerAccent,
              maxLines = 1,
              overflow = TextOverflow.Ellipsis
          )
          Text(
              text = episode.title,
              style = MaterialTheme.typography.titleSmall.copy(fontWeight = FontWeight.SemiBold),
              color = colors.miniPlayerInk,
              maxLines = 1,
              overflow = TextOverflow.Ellipsis
          )
        }

        IconButton(onClick = onSkipForward, modifier = Modifier.size(34.dp)) {
          Icon(
              imageVector = Icons.Filled.Forward10,
              contentDescription = "10초 앞으로",
              tint = colors.miniPlayerInk.copy(alpha = 0.85f),
              modifier = Modifier.size(20.dp)
          )
        }

        IconButton(
            onClick = onTogglePlayPause,
            modifier = Modifier
                .size(36.dp)
                .clip(CircleShape)
                .background(colors.miniPlayerAccent)
        ) {
          Icon(
              imageVector = if (isPlaying) Icons.Filled.Pause else Icons.Filled.PlayArrow,
              contentDescription = if (isPlaying) "일시정지" else "재생",
              tint = colors.miniPlayerOnAccent,
              modifier = Modifier.size(20.dp)
          )
        }

        Spacer(modifier = Modifier.width(2.dp))

        IconButton(onClick = onDismiss, modifier = Modifier.size(32.dp)) {
          Icon(
              imageVector = Icons.Filled.Close,
              contentDescription = "재생바 닫기",
              tint = colors.miniPlayerMuted,
              modifier = Modifier.size(18.dp)
          )
        }
      }

      LinearProgressIndicator(
          progress = { progress },
          modifier = Modifier
              .fillMaxWidth()
              .height(3.dp),
          color = colors.miniPlayerAccent,
          trackColor = colors.miniPlayerTrack,
          gapSize = 0.dp,
          drawStopIndicator = {}
      )
    }
  }
}

@Composable
fun RetentionArchiveFooter(
    subjectText: String,
    modifier: Modifier = Modifier
) {
  val colors = BriefingThemeTokens.colors
  Column(
      modifier = modifier
          .fillMaxWidth()
          .padding(horizontal = 24.dp, vertical = 20.dp),
      horizontalAlignment = Alignment.CenterHorizontally
  ) {
    HorizontalDivider(color = colors.border, thickness = 0.8.dp)
    Spacer(modifier = Modifier.height(14.dp))
    Text(
        text = "서버에는 ${subjectText}만 보관됩니다.\n오래 간직할 브리핑은 다운로드 버튼으로 기기에 저장해 두세요.",
        style = MaterialTheme.typography.bodySmall,
        color = colors.inkMuted,
        textAlign = TextAlign.Center
    )
  }
}
