package io.github.dndlr56.briefing.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.GraphicEq
import androidx.compose.material.icons.filled.MyLocation
import androidx.compose.material.icons.filled.Sync
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import io.github.dndlr56.briefing.data.model.BriefingChannel
import io.github.dndlr56.briefing.data.model.ParsedTranscript
import io.github.dndlr56.briefing.data.model.ReaderFontScale
import io.github.dndlr56.briefing.data.model.TranscriptSegment
import io.github.dndlr56.briefing.data.remote.TranscriptParser
import io.github.dndlr56.briefing.ui.theme.BriefingThemeTokens

internal fun shouldUseTopAnchor(channel: BriefingChannel, segment: TranscriptSegment): Boolean =
    channel == BriefingChannel.MORNING || segment.isSummaryStory || segment.headline.isNotBlank()

internal fun computeTranscriptScrollOffsetPx(
    activeIndex: Int,
    useTopAnchor: Boolean,
    viewportHeightPx: Int,
    fallbackContextOffsetPx: Int
): Int {
  if (activeIndex <= 0 || useTopAnchor) return 0
  val contextOffset =
      if (viewportHeightPx > 0) {
        (viewportHeightPx * 0.22f).toInt()
      } else {
        fallbackContextOffsetPx.coerceAtLeast(0)
      }
  return -contextOffset
}

internal fun isActiveItemMeaningfullyVisible(
    itemOffset: Int,
    itemSize: Int,
    viewportStartOffset: Int,
    viewportEndOffset: Int
): Boolean {
  val viewportHeight = (viewportEndOffset - viewportStartOffset).coerceAtLeast(0)
  if (viewportHeight <= 0 || itemSize <= 0) return true
  val visibleTop = maxOf(itemOffset, viewportStartOffset)
  val visibleBottom = minOf(itemOffset + itemSize, viewportEndOffset)
  val visibleHeight = (visibleBottom - visibleTop).coerceAtLeast(0)
  if (visibleHeight <= 0) return false
  val itemVisibleFraction = visibleHeight.toFloat() / itemSize.toFloat()
  val viewportVisibleFraction = visibleHeight.toFloat() / viewportHeight.toFloat()
  return itemVisibleFraction >= 0.4f || viewportVisibleFraction >= 0.35f
}

internal fun shouldShowExternalSectionHeader(
    segment: TranscriptSegment,
    previousSection: String
): Boolean =
    segment.section.isNotBlank() &&
        segment.section != previousSection &&
        !segment.isSummaryStory &&
        segment.headline.isBlank()

internal fun formatTranscriptSegmentLabel(segment: TranscriptSegment): String {
  if (segment.isSummaryStory || segment.headline.isNotBlank()) {
    val parts = buildList {
      val section = segment.section.trim()
      val category = segment.category.trim()
      if (section.isNotBlank()) add(section)
      if (category.isNotBlank() && category != section) add(category)
    }
    return parts.joinToString(" · ")
  }
  return segment.speaker.ifBlank { "화자" }
}

@Composable
fun TranscriptFollowView(
    transcript: ParsedTranscript?,
    isLoading: Boolean,
    positionSec: Int,
    fontScale: ReaderFontScale,
    onSeekTo: (Int) -> Unit,
    channel: BriefingChannel = BriefingChannel.DEEP_DIVE,
    errorMessage: String? = null,
    onRetry: () -> Unit = {},
    modifier: Modifier = Modifier
) {
  val colors = BriefingThemeTokens.colors

  when {
    isLoading && (transcript == null || transcript.segments.isEmpty()) -> {
      Box(modifier = modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
          CircularProgressIndicator(color = colors.accent)
          Spacer(modifier = Modifier.height(10.dp))
          Text(
              text = "대본을 불러오는 중...",
              style = MaterialTheme.typography.bodySmall,
              color = colors.inkMuted
          )
        }
      }
    }
    errorMessage != null && (transcript == null || transcript.segments.isEmpty()) -> {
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
                text = "대본을 불러오지 못했습니다",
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
            Button(onClick = onRetry) { Text("다시 시도") }
          }
        }
      }
    }
    transcript == null || transcript.segments.isEmpty() -> {
      Box(modifier = modifier.fillMaxSize().padding(24.dp), contentAlignment = Alignment.Center) {
        Text(
            text = "이 에피소드에는 표시할 대본이 아직 없습니다.",
            style = MaterialTheme.typography.bodyMedium,
            color = colors.inkMuted
        )
      }
    }
    else -> {
      val segments = transcript.segments
      val activeIndex = TranscriptParser.findActiveSegmentIndex(segments, positionSec)
      val listState = rememberLazyListState()
      var autoFollow by remember { mutableStateOf(true) }
      var scrollRequestNonce by remember { mutableIntStateOf(0) }
      val fallbackContextOffsetPx = with(LocalDensity.current) { 96.dp.roundToPx() }

      val isActiveVisible by remember(activeIndex) {
        derivedStateOf {
          if (activeIndex < 0) return@derivedStateOf true
          val layoutInfo = listState.layoutInfo
          val activeItem =
              layoutInfo.visibleItemsInfo.firstOrNull { it.index == activeIndex }
                  ?: return@derivedStateOf false
          isActiveItemMeaningfullyVisible(
              itemOffset = activeItem.offset,
              itemSize = activeItem.size,
              viewportStartOffset = layoutInfo.viewportStartOffset,
              viewportEndOffset = layoutInfo.viewportEndOffset
          )
        }
      }

      LaunchedEffect(activeIndex, autoFollow, scrollRequestNonce) {
        if (autoFollow && activeIndex in segments.indices) {
          val layoutInfo = listState.layoutInfo
          val viewportHeightPx =
              (layoutInfo.viewportSize.height -
                      layoutInfo.beforeContentPadding -
                      layoutInfo.afterContentPadding)
                  .coerceAtLeast(0)
          val scrollOffset =
              computeTranscriptScrollOffsetPx(
                  activeIndex = activeIndex,
                  useTopAnchor = shouldUseTopAnchor(channel, segments[activeIndex]),
                  viewportHeightPx = viewportHeightPx,
                  fallbackContextOffsetPx = fallbackContextOffsetPx
              )
          listState.animateScrollToItem(index = activeIndex, scrollOffset = scrollOffset)
        }
      }

      Column(modifier = modifier.fillMaxSize()) {
        // Inline Follow-Along Status Strip
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 20.dp, vertical = 6.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
          val timingLabel =
              when {
                !transcript.hasFullScript -> "기사 순서 팔로업"
                transcript.isMeasuredTiming -> "실측 싱크"
                else -> "예상 싱크"
              }
          Surface(
              shape = RoundedCornerShape(999.dp),
              color = colors.surfaceSubtle
          ) {
            Text(
                text = timingLabel,
                style = MaterialTheme.typography.labelSmall,
                color = colors.inkSecondary,
                modifier = Modifier.padding(horizontal = 9.dp, vertical = 4.dp)
            )
          }

          Row(
              horizontalArrangement = Arrangement.spacedBy(8.dp),
              verticalAlignment = Alignment.CenterVertically
          ) {
            if (!isActiveVisible && activeIndex >= 0) {
              Surface(
                  shape = RoundedCornerShape(999.dp),
                  color = colors.accentSoft,
                  modifier = Modifier
                      .clip(RoundedCornerShape(999.dp))
                      .clickable {
                        autoFollow = true
                        scrollRequestNonce++
                      }
              ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    modifier = Modifier.padding(horizontal = 10.dp, vertical = 5.dp)
                ) {
                  Icon(
                      imageVector = Icons.Filled.MyLocation,
                      contentDescription = null,
                      tint = colors.accent,
                      modifier = Modifier.size(13.dp)
                  )
                  Spacer(modifier = Modifier.width(4.dp))
                  Text(
                      text = "현재 위치로",
                      style = MaterialTheme.typography.labelSmall,
                      color = colors.accent
                  )
                }
              }
            }

            FilterChip(
                selected = autoFollow,
                onClick = { autoFollow = !autoFollow },
                leadingIcon = {
                  Icon(
                      imageVector = Icons.Filled.Sync,
                      contentDescription = null,
                      modifier = Modifier.size(14.dp)
                  )
                },
                label = {
                  Text(
                      text = "자동 따라가기",
                      style = MaterialTheme.typography.labelSmall
                  )
                },
                shape = RoundedCornerShape(999.dp),
                colors =
                    FilterChipDefaults.filterChipColors(
                        containerColor = colors.surfaceSubtle,
                        labelColor = colors.inkSecondary,
                        iconColor = colors.inkMuted,
                        selectedContainerColor = colors.accentSoft,
                        selectedLabelColor = colors.accent,
                        selectedLeadingIconColor = colors.accent
                    ),
                border =
                    FilterChipDefaults.filterChipBorder(
                        enabled = true,
                        selected = autoFollow,
                        borderColor = colors.surfaceSubtle,
                        selectedBorderColor = colors.accent.copy(alpha = 0.45f)
                    )
            )
          }
        }

        if (!transcript.hasFullScript) {
          Surface(
              modifier = Modifier
                  .fillMaxWidth()
                  .padding(horizontal = 20.dp, vertical = 4.dp),
              shape = RoundedCornerShape(10.dp),
              color = colors.surfaceSubtle,
              border = BorderStroke(0.8.dp, colors.border)
          ) {
            Text(
                text = "과거 모닝 회차는 기사 순서(1~${segments.size}번) 팔로업으로 표시됩니다. 신규 회차부터 전문 대본이 제공됩니다.",
                style = MaterialTheme.typography.bodySmall,
                color = colors.inkMuted,
                modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp)
            )
          }
        }

        LazyColumn(
            state = listState,
            modifier = Modifier.fillMaxSize(),
            contentPadding = PaddingValues(horizontal = 16.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp)
        ) {
          itemsIndexed(items = segments, key = { idx, seg -> "${idx}_${seg.startSec}" }) { index, segment ->
            val prevSection = if (index > 0) segments[index - 1].section else ""
            val showSectionHeader = shouldShowExternalSectionHeader(segment, prevSection)

            Column(modifier = Modifier.fillMaxWidth()) {
              if (showSectionHeader) {
                Text(
                    text = segment.section,
                    style = MaterialTheme.typography.labelMedium,
                    color = colors.inkMuted,
                    modifier = Modifier.padding(start = 8.dp, end = 8.dp, top = 12.dp, bottom = 6.dp)
                )
              }

              TranscriptTurnRow(
                  segment = segment,
                  isActive = index == activeIndex,
                  fontScale = fontScale,
                  onClick = { onSeekTo(segment.startSec.toInt()) }
              )
            }
          }
        }
      }
    }
  }
}

@Composable
private fun TranscriptTurnRow(
    segment: TranscriptSegment,
    isActive: Boolean,
    fontScale: ReaderFontScale,
    onClick: () -> Unit
) {
  val colors = BriefingThemeTokens.colors
  val speakerColor =
      when (segment.speakerSlot) {
        2 -> if (colors.isDark) Color(0xFF5EEAD4) else Color(0xFF0F766E)
        3 -> if (colors.isDark) Color(0xFFFBBF24) else Color(0xFFB45309)
        else -> colors.accent
      }

  val containerColor = if (isActive) colors.accentSoft else Color.Transparent
  val bodyFontSize = (15f * fontScale.multiplier).sp
  val bodyLineHeight = (23.5f * fontScale.multiplier).sp

  Row(
      modifier = Modifier
          .fillMaxWidth()
          .height(IntrinsicSize.Min)
          .clip(RoundedCornerShape(14.dp))
          .background(containerColor)
          .clickable(onClick = onClick)
          .padding(horizontal = 12.dp, vertical = 12.dp)
  ) {
    if (isActive) {
      Box(
          modifier = Modifier
              .width(3.5.dp)
              .fillMaxHeight()
              .clip(RoundedCornerShape(999.dp))
              .background(colors.accent)
      )
      Spacer(modifier = Modifier.width(10.dp))
    }

    Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(5.dp)) {
      Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.SpaceBetween,
          verticalAlignment = Alignment.CenterVertically
      ) {
        val label = formatTranscriptSegmentLabel(segment)

        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(6.dp),
            modifier = Modifier.weight(1f)
        ) {
          Text(
              text = label,
              style = MaterialTheme.typography.labelMedium.copy(fontWeight = FontWeight.Bold),
              color = if (isActive) colors.accent else speakerColor
          )
          if (isActive) {
            Surface(
                shape = RoundedCornerShape(999.dp),
                color = colors.accent
            ) {
              Row(
                  verticalAlignment = Alignment.CenterVertically,
                  modifier = Modifier.padding(horizontal = 7.dp, vertical = 2.dp)
              ) {
                Icon(
                    imageVector = Icons.Filled.GraphicEq,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.onPrimary,
                    modifier = Modifier.size(11.dp)
                )
                Spacer(modifier = Modifier.width(3.dp))
                Text(
                    text = "재생 중",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onPrimary
                )
              }
            }
          }
        }

        Text(
            text = formatDuration(segment.startSec.toInt()),
            style = MaterialTheme.typography.labelSmall,
            color = if (isActive) colors.accent else colors.inkMuted
        )
      }

      if (segment.headline.isNotBlank()) {
        Text(
            text = segment.headline,
            style = MaterialTheme.typography.titleSmall.copy(fontWeight = FontWeight.SemiBold),
            color = if (isActive) colors.inkPrimary else colors.inkSecondary
        )
      }

      Text(
          text = segment.text,
          style =
              MaterialTheme.typography.bodyLarge.copy(
                  fontSize = bodyFontSize,
                  lineHeight = bodyLineHeight,
                  fontWeight = if (isActive) FontWeight.Medium else FontWeight.Normal
              ),
          color = if (isActive) colors.inkPrimary else colors.inkSecondary.copy(alpha = 0.82f)
      )
    }
  }
}
