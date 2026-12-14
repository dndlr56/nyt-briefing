package io.github.dndlr56.briefing.ui.screens

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AutoStories
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.DarkMode
import androidx.compose.material.icons.filled.DownloadDone
import androidx.compose.material.icons.filled.GraphicEq
import androidx.compose.material.icons.filled.LightMode
import androidx.compose.material.icons.filled.NotificationsActive
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material.icons.filled.WbSunny
import androidx.compose.material3.Button
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import io.github.dndlr56.briefing.ui.theme.BriefingThemeTokens
import io.github.dndlr56.briefing.ui.theme.EditorialSerifFontFamily
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.sin
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

private data class OnboardingPageSpec(
    val badge: String,
    val title: String,
    val description: String,
    val isNotificationPage: Boolean = false
)

private val onboardingPages =
    listOf(
        OnboardingPageSpec(
            badge = "MORNING & DEEP DIVE",
            title = "아침 외신과 저녁 심층 지식을\n한곳에서",
            description =
                "출근길 글로벌 매체 15분 요약부터 학술 논문·정책 보고서를 2인 대화로 풀어낸 Deep Dive까지 광고 없이 즐겨보세요."
        ),
        OnboardingPageSpec(
            badge = "LIVE FOLLOW-ALONG",
            title = "들으면서 따라 읽는\n실시간 대본",
            description =
                "지금 흘러나오는 문장이 자동으로 하이라이트되고 탭 한 번으로 이동해요. 하단 재생바는 X 버튼이나 스와이프로 간편히 닫을 수 있어요."
        ),
        OnboardingPageSpec(
            badge = "OFFLINE & PERSONALIZED",
            title = "오프라인 저장부터\n나만의 읽기 스타일로",
            description =
                "오래된 브리핑은 서버에서 순차 정리됩니다. 계속 두고 싶은 에피소드는 MP3·노트·대본을 오프라인 저장해 두고, 다크 모드·서체·글자 크기·배속도 편하게 맞춰보세요."
        ),
        OnboardingPageSpec(
            badge = "DAILY NOTIFICATIONS",
            title = "새 브리핑이 올라오면\n바로 알려드릴까요?",
            description =
                "매일 새로운 모닝 브리핑과 Deep Dive가 발행되었을 때 조용히 알려드립니다. 알림 설정은 언제든 바꿀 수 있어요.",
            isNotificationPage = true
        )
    )

@Composable
fun OnboardingScreen(
    notificationsEnabled: Boolean,
    onToggleNotifications: (Boolean) -> Unit,
    onFinish: () -> Unit,
    initialPage: Int = 0,
    modifier: Modifier = Modifier
) {
  val colors = BriefingThemeTokens.colors
  val pagerState =
      rememberPagerState(
          initialPage = initialPage.coerceIn(0, onboardingPages.lastIndex),
          pageCount = { onboardingPages.size }
      )
  val coroutineScope = rememberCoroutineScope()
  val isLastPage = pagerState.currentPage == onboardingPages.lastIndex

  Surface(
      modifier = modifier.fillMaxSize(),
      color = colors.surfacePage
  ) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .statusBarsPadding()
            .navigationBarsPadding()
    ) {
      Row(
          modifier = Modifier
              .fillMaxWidth()
              .padding(horizontal = 20.dp, vertical = 10.dp),
          horizontalArrangement = Arrangement.SpaceBetween,
          verticalAlignment = Alignment.CenterVertically
      ) {
        Surface(
            shape = RoundedCornerShape(999.dp),
            color = colors.surfaceSubtle
        ) {
          Text(
              text = "${pagerState.currentPage + 1} / ${onboardingPages.size}",
              style = MaterialTheme.typography.labelMedium,
              color = colors.inkSecondary,
              modifier = Modifier.padding(horizontal = 11.dp, vertical = 5.dp)
          )
        }

        TextButton(onClick = onFinish) {
          Text(
              text = "건너뛰기",
              style = MaterialTheme.typography.labelLarge,
              color = colors.inkMuted
          )
        }
      }

      HorizontalPager(
          state = pagerState,
          modifier = Modifier
              .weight(1f)
              .fillMaxWidth()
      ) { pageIndex ->
        val pageOffset =
            (pagerState.currentPage - pageIndex) + pagerState.currentPageOffsetFraction
        val page = onboardingPages[pageIndex]
        OnboardingPageLayout(
            pageIndex = pageIndex,
            pageOffset = pageOffset,
            page = page,
            notificationsEnabled = notificationsEnabled,
            onToggleNotifications = onToggleNotifications
        )
      }

      Row(
          modifier = Modifier
              .fillMaxWidth()
              .padding(horizontal = 20.dp, vertical = 14.dp),
          horizontalArrangement = Arrangement.SpaceBetween,
          verticalAlignment = Alignment.CenterVertically
      ) {
        Row(
            horizontalArrangement = Arrangement.spacedBy(6.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
          repeat(onboardingPages.size) { index ->
            val selected = index == pagerState.currentPage
            val width by animateDpAsState(
                targetValue = if (selected) 24.dp else 7.dp,
                label = "onboarding_dot_width"
            )
            val dotColor by animateColorAsState(
                targetValue = if (selected) colors.accent else colors.borderStrong,
                label = "onboarding_dot_color"
            )
            Box(
                modifier = Modifier
                    .height(7.dp)
                    .width(width)
                    .clip(CircleShape)
                    .background(dotColor)
            )
          }
        }

        Row(
            horizontalArrangement = Arrangement.spacedBy(10.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
          if (pagerState.currentPage > 0) {
            OutlinedButton(
                onClick = {
                  coroutineScope.launch {
                    pagerState.animateScrollToPage((pagerState.currentPage - 1).coerceAtLeast(0))
                  }
                }
            ) {
              Text("이전")
            }
          }

          Button(
              onClick = {
                if (isLastPage) {
                  onFinish()
                } else {
                  coroutineScope.launch {
                    pagerState.animateScrollToPage(pagerState.currentPage + 1)
                  }
                }
              }
          ) {
            Text(if (isLastPage) "브리핑 시작하기" else "다음")
          }
        }
      }
    }
  }
}

@Composable
private fun OnboardingPageLayout(
    pageIndex: Int,
    pageOffset: Float,
    page: OnboardingPageSpec,
    notificationsEnabled: Boolean,
    onToggleNotifications: (Boolean) -> Unit
) {
  val colors = BriefingThemeTokens.colors
  val absOffset = abs(pageOffset).coerceIn(0f, 1f)

  Column(
      modifier = Modifier
          .fillMaxSize()
          .verticalScroll(rememberScrollState())
          .padding(horizontal = 22.dp, vertical = 10.dp),
      verticalArrangement = Arrangement.Center
  ) {
    // Visual Hero Stage with ambient glow and swipe parallax
    Box(
        modifier = Modifier
            .fillMaxWidth()
            .height(280.dp)
            .graphicsLayer {
              translationX = pageOffset * 48f
              val scale = 1f - absOffset * 0.06f
              scaleX = scale
              scaleY = scale
              alpha = 1f - absOffset * 0.38f
            },
        contentAlignment = Alignment.Center
    ) {
      val glowColor = colors.accent.copy(alpha = if (colors.isDark) 0.22f else 0.12f)
      Canvas(modifier = Modifier.fillMaxSize()) {
        drawCircle(
            brush =
                Brush.radialGradient(
                    colors = listOf(glowColor, Color.Transparent),
                    center = center,
                    radius = size.minDimension * 0.54f
                ),
            radius = size.minDimension * 0.54f,
            center = center
        )
      }

      when (pageIndex) {
        0 -> MorningAndDeepDiveVisual()
        1 -> LiveTranscriptVisual()
        2 -> OfflineAndThemeVisual()
        else -> NotificationArrivalVisual()
      }
    }

    Spacer(modifier = Modifier.height(14.dp))

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(bottom = 8.dp)
    ) {
      Surface(
          shape = RoundedCornerShape(999.dp),
          color = colors.accentSoft
      ) {
        Text(
            text = page.badge,
            style = MaterialTheme.typography.labelSmall.copy(fontWeight = FontWeight.Bold),
            color = colors.accent,
            modifier = Modifier.padding(horizontal = 10.dp, vertical = 5.dp)
        )
      }

      Spacer(modifier = Modifier.height(12.dp))

      Text(
          text = page.title,
          style = MaterialTheme.typography.headlineMedium.copy(lineHeight = 32.sp),
          color = colors.inkPrimary
      )

      Spacer(modifier = Modifier.height(10.dp))

      Text(
          text = page.description,
          style = MaterialTheme.typography.bodyLarge.copy(lineHeight = 24.sp),
          color = colors.inkSecondary
      )

      if (page.isNotificationPage) {
        Spacer(modifier = Modifier.height(16.dp))
        Surface(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(16.dp),
            color = colors.surfaceSheet,
            border = BorderStroke(1.dp, colors.borderStrong)
        ) {
          Row(
              modifier = Modifier
                  .fillMaxWidth()
                  .padding(horizontal = 16.dp, vertical = 12.dp),
              horizontalArrangement = Arrangement.SpaceBetween,
              verticalAlignment = Alignment.CenterVertically
          ) {
            Column(modifier = Modifier.weight(1f).padding(end = 12.dp)) {
              Text(
                  text = "새 브리핑 도착 알림 받기",
                  style = MaterialTheme.typography.titleSmall,
                  color = colors.inkPrimary
              )
              Spacer(modifier = Modifier.height(2.dp))
              Text(
                  text = "켜 두면 바로 알림 권한을 확인합니다.",
                  style = MaterialTheme.typography.bodySmall,
                  color = colors.inkMuted
              )
            }
            Switch(
                checked = notificationsEnabled,
                onCheckedChange = onToggleNotifications
            )
          }
        }
      }
    }
  }
}

@Composable
private fun MorningAndDeepDiveVisual() {
  val colors = BriefingThemeTokens.colors
  val transition = rememberInfiniteTransition(label = "page0_motion")
  val phase by transition.animateFloat(
      initialValue = 0f,
      targetValue = (2.0 * PI).toFloat(),
      animationSpec = infiniteRepeatable(tween(4200, easing = LinearEasing), RepeatMode.Restart),
      label = "bob_phase"
  )
  val bar1 by transition.animateFloat(
      initialValue = 0.45f,
      targetValue = 0.95f,
      animationSpec = infiniteRepeatable(tween(540, easing = FastOutSlowInEasing), RepeatMode.Reverse),
      label = "eq1"
  )
  val bar2 by transition.animateFloat(
      initialValue = 0.90f,
      targetValue = 0.35f,
      animationSpec = infiniteRepeatable(tween(680, easing = FastOutSlowInEasing), RepeatMode.Reverse),
      label = "eq2"
  )
  val bar3 by transition.animateFloat(
      initialValue = 0.60f,
      targetValue = 1.0f,
      animationSpec = infiniteRepeatable(tween(490, easing = FastOutSlowInEasing), RepeatMode.Reverse),
      label = "eq3"
  )
  val bar4 by transition.animateFloat(
      initialValue = 0.38f,
      targetValue = 0.88f,
      animationSpec = infiniteRepeatable(tween(620, easing = FastOutSlowInEasing), RepeatMode.Reverse),
      label = "eq4"
  )
  val bar5 by transition.animateFloat(
      initialValue = 0.78f,
      targetValue = 0.42f,
      animationSpec = infiniteRepeatable(tween(580, easing = FastOutSlowInEasing), RepeatMode.Reverse),
      label = "eq5"
  )
  val deepProgress by transition.animateFloat(
      initialValue = 0.38f,
      targetValue = 0.86f,
      animationSpec = infiniteRepeatable(tween(3400, easing = FastOutSlowInEasing), RepeatMode.Reverse),
      label = "deep_progress"
  )

  val bobA = sin(phase) * 5f
  val bobB = cos(phase) * 5f

  Box(
      modifier = Modifier
          .fillMaxWidth()
          .height(264.dp),
      contentAlignment = Alignment.Center
  ) {
    // Upper-left Morning Briefing card
    Surface(
        modifier = Modifier
            .align(Alignment.TopStart)
            .padding(start = 6.dp, top = 12.dp)
            .width(248.dp)
            .graphicsLayer {
              translationY = bobA
              rotationZ = -2.2f
            },
        shape = RoundedCornerShape(18.dp),
        color = colors.surfaceSheet,
        border = BorderStroke(1.dp, colors.borderStrong),
        shadowElevation = if (colors.isDark) 2.dp else 6.dp
    ) {
      Column(modifier = Modifier.padding(14.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
          Row(
              verticalAlignment = Alignment.CenterVertically,
              horizontalArrangement = Arrangement.spacedBy(6.dp)
          ) {
            Box(
                modifier = Modifier
                    .size(24.dp)
                    .clip(CircleShape)
                    .background(colors.warning.copy(alpha = 0.16f)),
                contentAlignment = Alignment.Center
            ) {
              Icon(
                  imageVector = Icons.Filled.WbSunny,
                  contentDescription = null,
                  tint = colors.warning,
                  modifier = Modifier.size(14.dp)
              )
            }
            Text(
                text = "모닝 브리핑 · 06:33",
                style = MaterialTheme.typography.labelSmall.copy(fontWeight = FontWeight.SemiBold),
                color = colors.warning
            )
          }
          Text(
              text = "15분",
              style = MaterialTheme.typography.labelSmall,
              color = colors.inkMuted
          )
        }

        Spacer(modifier = Modifier.height(8.dp))
        Text(
            text = "글로벌 외신 4사 라운드업",
            style = MaterialTheme.typography.titleSmall,
            color = colors.inkPrimary,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis
        )
        Spacer(modifier = Modifier.height(10.dp))

        // Animated audio equalizer bars
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .height(24.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
          val levels =
              listOf(
                  bar1, bar2, bar3, bar4, bar5, bar2, bar1, bar3,
                  bar4, bar5, bar2, bar3, bar1, bar4, bar2, bar3
              )
          levels.forEachIndexed { idx, level ->
            Box(
                modifier = Modifier
                    .width(5.dp)
                    .height((6f + level * 17f).dp)
                    .clip(RoundedCornerShape(999.dp))
                    .background(
                        if (idx < 10) colors.accent else colors.accent.copy(alpha = 0.28f)
                    )
            )
          }
        }
      }
    }

    // Lower-right Deep Dive card
    Surface(
        modifier = Modifier
            .align(Alignment.BottomEnd)
            .padding(end = 6.dp, bottom = 10.dp)
            .width(256.dp)
            .graphicsLayer {
              translationY = bobB
              rotationZ = 1.8f
            },
        shape = RoundedCornerShape(18.dp),
        color = colors.surfaceSheet,
        border = BorderStroke(1.3.dp, colors.accent.copy(alpha = 0.65f)),
        shadowElevation = if (colors.isDark) 4.dp else 10.dp
    ) {
      Column(modifier = Modifier.padding(14.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
          Row(
              verticalAlignment = Alignment.CenterVertically,
              horizontalArrangement = Arrangement.spacedBy(6.dp)
          ) {
            Box(
                modifier = Modifier
                    .size(24.dp)
                    .clip(CircleShape)
                    .background(colors.accentSoft),
                contentAlignment = Alignment.Center
            ) {
              Icon(
                  imageVector = Icons.Filled.AutoStories,
                  contentDescription = null,
                  tint = colors.accent,
                  modifier = Modifier.size(14.dp)
              )
            }
            Text(
                text = "Deep Dive · SSCI · 2인 대화",
                style = MaterialTheme.typography.labelSmall.copy(fontWeight = FontWeight.SemiBold),
                color = colors.accent
            )
          }
        }

        Spacer(modifier = Modifier.height(8.dp))
        Text(
            text = "예측의 이론과 실제: 불확실성 하의 의사결정",
            style = MaterialTheme.typography.titleSmall,
            color = colors.inkPrimary,
            maxLines = 2,
            overflow = TextOverflow.Ellipsis
        )
        Spacer(modifier = Modifier.height(10.dp))

        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(10.dp)
        ) {
          Box(
              modifier = Modifier
                  .size(26.dp)
                  .clip(CircleShape)
                  .background(colors.accent),
              contentAlignment = Alignment.Center
          ) {
            Icon(
                imageVector = Icons.Filled.PlayArrow,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.onPrimary,
                modifier = Modifier.size(16.dp)
            )
          }
          Box(
              modifier = Modifier
                  .weight(1f)
                  .height(5.dp)
                  .clip(RoundedCornerShape(999.dp))
                  .background(colors.surfaceSubtle)
          ) {
            Box(
                modifier = Modifier
                    .fillMaxHeight()
                    .fillMaxWidth(deepProgress)
                    .clip(RoundedCornerShape(999.dp))
                    .background(colors.accent)
            )
          }
          Text(
              text = "25분",
              style = MaterialTheme.typography.labelSmall,
              color = colors.inkMuted
          )
        }
      }
    }
  }
}

@Composable
private fun LiveTranscriptVisual() {
  val colors = BriefingThemeTokens.colors
  var activeTurn by remember { mutableIntStateOf(1) }

  LaunchedEffect(Unit) {
    while (true) {
      delay(2100L)
      activeTurn = (activeTurn + 1) % 3
    }
  }

  val transition = rememberInfiniteTransition(label = "page1_motion")
  val pillPulse by transition.animateFloat(
      initialValue = 0.94f,
      targetValue = 1.04f,
      animationSpec = infiniteRepeatable(tween(900, easing = FastOutSlowInEasing), RepeatMode.Reverse),
      label = "pill_pulse"
  )
  val miniProgress by transition.animateFloat(
      initialValue = 0.42f,
      targetValue = 0.78f,
      animationSpec = infiniteRepeatable(tween(4200, easing = LinearEasing), RepeatMode.Reverse),
      label = "mini_prog"
  )
  val swipeHintX by transition.animateFloat(
      initialValue = 0f,
      targetValue = 8f,
      animationSpec = infiniteRepeatable(tween(1400, easing = FastOutSlowInEasing), RepeatMode.Reverse),
      label = "swipe_hint"
  )

  val turns =
      listOf(
          Triple("지수 (진행)", "0:00", "오늘 살펴볼 문헌은 불확실성 하의 의사결정 리뷰입니다."),
          Triple("현수 (해설)", "4:00", "점 예측보다 분포 전체를 추정하는 확률 예측이 실무에서 강건하죠."),
          Triple("지수 (진행)", "8:40", "그렇다면 통계와 머신러닝 결합이 핵심이겠군요?")
      )

  Column(
      modifier = Modifier
          .fillMaxWidth()
          .padding(horizontal = 4.dp),
      verticalArrangement = Arrangement.spacedBy(10.dp)
  ) {
    Surface(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(18.dp),
        color = colors.surfaceSheet,
        border = BorderStroke(1.dp, colors.borderStrong),
        shadowElevation = if (colors.isDark) 2.dp else 5.dp
    ) {
      Column(
          modifier = Modifier.padding(12.dp),
          verticalArrangement = Arrangement.spacedBy(6.dp)
      ) {
        turns.forEachIndexed { idx, (speaker, time, line) ->
          val isActive = idx == activeTurn
          val bg by animateColorAsState(
              targetValue = if (isActive) colors.accentSoft else Color.Transparent,
              animationSpec = tween(400),
              label = "turn_bg_$idx"
          )

          Row(
              modifier = Modifier
                  .fillMaxWidth()
                  .height(IntrinsicSize.Min)
                  .clip(RoundedCornerShape(12.dp))
                  .background(bg)
                  .padding(horizontal = 10.dp, vertical = 8.dp)
          ) {
            if (isActive) {
              Box(
                  modifier = Modifier
                      .width(3.dp)
                      .fillMaxHeight()
                      .clip(RoundedCornerShape(999.dp))
                      .background(colors.accent)
              )
              Spacer(modifier = Modifier.width(8.dp))
            }
            Column(modifier = Modifier.weight(1f)) {
              Row(
                  modifier = Modifier.fillMaxWidth(),
                  horizontalArrangement = Arrangement.SpaceBetween,
                  verticalAlignment = Alignment.CenterVertically
              ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                  Text(
                      text = speaker,
                      style = MaterialTheme.typography.labelSmall.copy(fontWeight = FontWeight.Bold),
                      color = if (isActive) colors.accent else colors.inkMuted
                  )
                  if (isActive) {
                    Surface(
                        shape = RoundedCornerShape(999.dp),
                        color = colors.accent,
                        modifier = Modifier.graphicsLayer {
                          scaleX = pillPulse
                          scaleY = pillPulse
                        }
                    ) {
                      Row(
                          verticalAlignment = Alignment.CenterVertically,
                          modifier = Modifier.padding(horizontal = 6.dp, vertical = 1.5.dp)
                      ) {
                        Icon(
                            imageVector = Icons.Filled.GraphicEq,
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.onPrimary,
                            modifier = Modifier.size(10.dp)
                        )
                        Spacer(modifier = Modifier.width(3.dp))
                        Text(
                            text = "재생 중",
                            style = MaterialTheme.typography.labelSmall.copy(fontSize = 10.sp),
                            color = MaterialTheme.colorScheme.onPrimary
                        )
                      }
                    }
                  }
                }
                Text(
                    text = time,
                    style = MaterialTheme.typography.labelSmall,
                    color = if (isActive) colors.accent else colors.inkMuted
                )
              }
              Spacer(modifier = Modifier.height(2.dp))
              Text(
                  text = line,
                  style = MaterialTheme.typography.bodySmall.copy(
                      fontWeight = if (isActive) FontWeight.Medium else FontWeight.Normal
                  ),
                  color = if (isActive) colors.inkPrimary else colors.inkMuted,
                  maxLines = 1,
                  overflow = TextOverflow.Ellipsis
              )
            }
          }
        }
      }
    }

    // Floating dark MiniPlayer preview showcasing X close button & gentle swipe nudge
    Surface(
        modifier = Modifier
            .fillMaxWidth()
            .graphicsLayer { translationX = swipeHintX },
        shape = RoundedCornerShape(14.dp),
        color = colors.miniPlayerSurface,
        shadowElevation = 6.dp
    ) {
      Column {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 12.dp, vertical = 9.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
          Box(
              modifier = Modifier
                  .size(28.dp)
                  .clip(CircleShape)
                  .background(colors.miniPlayerTrack),
              contentAlignment = Alignment.Center
          ) {
            Icon(
                imageVector = Icons.Filled.GraphicEq,
                contentDescription = null,
                tint = colors.miniPlayerAccent,
                modifier = Modifier.size(15.dp)
            )
          }
          Spacer(modifier = Modifier.width(8.dp))
          Column(modifier = Modifier.weight(1f)) {
            Text(
                text = "Deep Dive · 4:00 / 25:34",
                style = MaterialTheme.typography.labelSmall,
                color = colors.miniPlayerAccent
            )
            Text(
                text = "예측의 이론과 실제 · 스와이프 또는 X로 닫기",
                style = MaterialTheme.typography.labelMedium,
                color = colors.miniPlayerInk,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
          }
          Box(
              modifier = Modifier
                  .size(26.dp)
                  .clip(CircleShape)
                  .background(colors.miniPlayerAccent),
              contentAlignment = Alignment.Center
          ) {
            Icon(
                imageVector = Icons.Filled.PlayArrow,
                contentDescription = null,
                tint = colors.miniPlayerOnAccent,
                modifier = Modifier.size(16.dp)
            )
          }
          Spacer(modifier = Modifier.width(6.dp))
          Icon(
              imageVector = Icons.Filled.Close,
              contentDescription = null,
              tint = colors.miniPlayerMuted,
              modifier = Modifier.size(16.dp)
          )
        }
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(2.5.dp)
                .background(colors.miniPlayerTrack)
        ) {
          Box(
              modifier = Modifier
                  .fillMaxHeight()
                  .fillMaxWidth(miniProgress)
                  .background(colors.miniPlayerAccent)
          )
        }
      }
    }
  }
}

@Composable
private fun OfflineAndThemeVisual() {
  val colors = BriefingThemeTokens.colors
  val transition = rememberInfiniteTransition(label = "page2_motion")
  val ringSweep by transition.animateFloat(
      initialValue = 250f,
      targetValue = 360f,
      animationSpec = infiniteRepeatable(tween(2400, easing = FastOutSlowInEasing), RepeatMode.Reverse),
      label = "ring_sweep"
  )
  val floatPhase by transition.animateFloat(
      initialValue = 0f,
      targetValue = (2.0 * PI).toFloat(),
      animationSpec = infiniteRepeatable(tween(4000, easing = LinearEasing), RepeatMode.Restart),
      label = "p2_float"
  )
  val badgeScale by transition.animateFloat(
      initialValue = 0.96f,
      targetValue = 1.05f,
      animationSpec = infiniteRepeatable(tween(1300, easing = FastOutSlowInEasing), RepeatMode.Reverse),
      label = "badge_scale"
  )

  Column(
      modifier = Modifier
          .fillMaxWidth()
          .padding(horizontal = 8.dp),
      verticalArrangement = Arrangement.spacedBy(12.dp),
      horizontalAlignment = Alignment.CenterHorizontally
  ) {
    // Offline Download Card
    Surface(
        modifier = Modifier
            .fillMaxWidth()
            .graphicsLayer { translationY = sin(floatPhase) * 4f },
        shape = RoundedCornerShape(18.dp),
        color = colors.surfaceSheet,
        border = BorderStroke(1.dp, colors.borderStrong),
        shadowElevation = if (colors.isDark) 2.dp else 6.dp
    ) {
      Row(
          modifier = Modifier
              .fillMaxWidth()
              .padding(16.dp),
          verticalAlignment = Alignment.CenterVertically,
          horizontalArrangement = Arrangement.spacedBy(14.dp)
      ) {
        Box(
            modifier = Modifier
                .size(54.dp)
                .graphicsLayer {
                  scaleX = badgeScale
                  scaleY = badgeScale
                },
            contentAlignment = Alignment.Center
        ) {
          val trackColor = colors.surfaceSubtle
          val ringColor = colors.success
          Canvas(modifier = Modifier.fillMaxSize()) {
            val strokePx = 4.dp.toPx()
            drawArc(
                color = trackColor,
                startAngle = 0f,
                sweepAngle = 360f,
                useCenter = false,
                style = Stroke(width = strokePx, cap = StrokeCap.Round)
            )
            drawArc(
                color = ringColor,
                startAngle = -90f,
                sweepAngle = ringSweep,
                useCenter = false,
                style = Stroke(width = strokePx, cap = StrokeCap.Round)
            )
          }
          Box(
              modifier = Modifier
                  .size(40.dp)
                  .clip(CircleShape)
                  .background(colors.successSoft),
              contentAlignment = Alignment.Center
          ) {
            Icon(
                imageVector = Icons.Filled.DownloadDone,
                contentDescription = null,
                tint = colors.success,
                modifier = Modifier.size(21.dp)
            )
          }
        }

        Column(modifier = Modifier.weight(1f)) {
          Text(
              text = "오프라인 저장 완료",
              style = MaterialTheme.typography.titleSmall,
              color = colors.inkPrimary
          )
          Spacer(modifier = Modifier.height(2.dp))
          Text(
              text = "MP3 · 연구 노트 · 대본 JSON",
              style = MaterialTheme.typography.bodySmall,
              color = colors.inkMuted
          )
          Spacer(modifier = Modifier.height(6.dp))
          Surface(
              shape = RoundedCornerShape(999.dp),
              color = colors.successSoft
          ) {
            Text(
                text = "비행기 · 지하철 재생 준비됨",
                style = MaterialTheme.typography.labelSmall.copy(fontWeight = FontWeight.SemiBold),
                color = colors.success,
                modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp)
            )
          }
        }
      }
    }

    // Personalization Chips Row (Theme + Typography + Speed)
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .graphicsLayer { translationY = cos(floatPhase) * 4f },
        horizontalArrangement = Arrangement.spacedBy(10.dp)
    ) {
      Surface(
          modifier = Modifier.weight(1f),
          shape = RoundedCornerShape(16.dp),
          color = colors.surfaceSheet,
          border = BorderStroke(1.dp, colors.border)
      ) {
        Column(modifier = Modifier.padding(12.dp)) {
          Text(
              text = "테마 전환",
              style = MaterialTheme.typography.labelSmall,
              color = colors.inkMuted
          )
          Spacer(modifier = Modifier.height(8.dp))
          Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            Surface(
                shape = RoundedCornerShape(999.dp),
                color = colors.accentSoft
            ) {
              Row(
                  verticalAlignment = Alignment.CenterVertically,
                  modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp)
              ) {
                Icon(
                    imageVector = Icons.Filled.LightMode,
                    contentDescription = null,
                    tint = colors.accent,
                    modifier = Modifier.size(12.dp)
                )
                Spacer(modifier = Modifier.width(3.dp))
                Text(
                    text = "라이트",
                    style = MaterialTheme.typography.labelSmall,
                    color = colors.accent
                )
              }
            }
            Surface(
                shape = RoundedCornerShape(999.dp),
                color = colors.miniPlayerSurface
            ) {
              Row(
                  verticalAlignment = Alignment.CenterVertically,
                  modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp)
              ) {
                Icon(
                    imageVector = Icons.Filled.DarkMode,
                    contentDescription = null,
                    tint = colors.miniPlayerAccent,
                    modifier = Modifier.size(12.dp)
                )
                Spacer(modifier = Modifier.width(3.dp))
                Text(
                    text = "다크",
                    style = MaterialTheme.typography.labelSmall,
                    color = colors.miniPlayerInk
                )
              }
            }
          }
        }
      }

      Surface(
          modifier = Modifier.weight(1f),
          shape = RoundedCornerShape(16.dp),
          color = colors.surfaceSheet,
          border = BorderStroke(1.dp, colors.border)
      ) {
        Column(modifier = Modifier.padding(12.dp)) {
          Text(
              text = "서체 · 배속",
              style = MaterialTheme.typography.labelSmall,
              color = colors.inkMuted
          )
          Spacer(modifier = Modifier.height(8.dp))
          Row(
              horizontalArrangement = Arrangement.spacedBy(6.dp),
              verticalAlignment = Alignment.CenterVertically
          ) {
            Surface(
                shape = RoundedCornerShape(8.dp),
                color = colors.surfaceSubtle
            ) {
              Text(
                  text = "가",
                  style = MaterialTheme.typography.titleSmall.copy(fontFamily = EditorialSerifFontFamily),
                  color = colors.inkPrimary,
                  modifier = Modifier.padding(horizontal = 8.dp, vertical = 2.dp)
              )
            }
            Surface(
                shape = RoundedCornerShape(8.dp),
                color = colors.surfaceSubtle
            ) {
              Text(
                  text = "가",
                  style = MaterialTheme.typography.titleSmall.copy(fontFamily = FontFamily.SansSerif),
                  color = colors.inkSecondary,
                  modifier = Modifier.padding(horizontal = 8.dp, vertical = 2.dp)
              )
            }
            Surface(
                shape = RoundedCornerShape(999.dp),
                color = colors.accentSoft
            ) {
              Text(
                  text = "1.25x",
                  style = MaterialTheme.typography.labelSmall.copy(fontWeight = FontWeight.Bold),
                  color = colors.accent,
                  modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp)
              )
            }
          }
        }
      }
    }
  }
}

@Composable
private fun NotificationArrivalVisual() {
  val colors = BriefingThemeTokens.colors
  val transition = rememberInfiniteTransition(label = "page3_motion")
  val pulseProgress by transition.animateFloat(
      initialValue = 0f,
      targetValue = 1f,
      animationSpec = infiniteRepeatable(tween(2400, easing = LinearEasing), RepeatMode.Restart),
      label = "radar_pulse"
  )
  val cardBob by transition.animateFloat(
      initialValue = 0f,
      targetValue = (2.0 * PI).toFloat(),
      animationSpec = infiniteRepeatable(tween(3600, easing = LinearEasing), RepeatMode.Restart),
      label = "notif_bob"
  )

  // Two staggered phases guaranteed non-zero at frame 0
  val ring1 = (pulseProgress + 0.25f) % 1f
  val ring2 = (pulseProgress + 0.68f) % 1f

  Column(
      modifier = Modifier
          .fillMaxWidth()
          .padding(horizontal = 6.dp),
      horizontalAlignment = Alignment.CenterHorizontally,
      verticalArrangement = Arrangement.spacedBy(12.dp)
  ) {
    // Bell emblem with expanding radar rings
    Box(
        modifier = Modifier.size(104.dp),
        contentAlignment = Alignment.Center
    ) {
      val ringColor = colors.accent
      Canvas(modifier = Modifier.fillMaxSize()) {
        val maxR = size.minDimension / 2f
        val minR = 26.dp.toPx()
        listOf(ring1, ring2).forEach { r ->
          val radius = minR + (maxR - minR) * r
          val alpha = (1f - r).coerceIn(0f, 1f) * 0.42f
          drawCircle(
              color = ringColor.copy(alpha = alpha),
              radius = radius,
              style = Stroke(width = 2.dp.toPx())
          )
        }
      }
      Surface(
          modifier = Modifier.size(54.dp),
          shape = CircleShape,
          color = colors.accentSoft,
          border = BorderStroke(1.2.dp, colors.accent.copy(alpha = 0.35f))
      ) {
        Box(contentAlignment = Alignment.Center) {
          Icon(
              imageVector = Icons.Filled.NotificationsActive,
              contentDescription = null,
              tint = colors.accent,
              modifier = Modifier.size(26.dp)
          )
        }
      }
    }

    // Stacked notification cards
    Box(
        modifier = Modifier
            .fillMaxWidth()
            .height(132.dp)
            .graphicsLayer { translationY = sin(cardBob) * 3.5f },
        contentAlignment = Alignment.TopCenter
    ) {
      // Back peeking card (anchored cleanly below front card so text is never sliced)
      Surface(
          modifier = Modifier
              .fillMaxWidth(0.90f)
              .offset(y = 54.dp),
          shape = RoundedCornerShape(16.dp),
          color = colors.surfaceSubtle,
          border = BorderStroke(1.dp, colors.border)
      ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(start = 14.dp, end = 14.dp, top = 30.dp, bottom = 11.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
          Text(
              text = "Deep Dive · 새 심층 브리핑 발행",
              style = MaterialTheme.typography.labelMedium,
              color = colors.inkSecondary
          )
          Text(
              text = "18:17",
              style = MaterialTheme.typography.labelSmall,
              color = colors.inkMuted
          )
        }
      }

      // Front notification card
      Surface(
          modifier = Modifier.fillMaxWidth(),
          shape = RoundedCornerShape(16.dp),
          color = colors.surfaceSheet,
          border = BorderStroke(1.2.dp, colors.accent.copy(alpha = 0.45f)),
          shadowElevation = if (colors.isDark) 4.dp else 8.dp
      ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 14.dp, vertical = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp)
        ) {
          Box(
              modifier = Modifier
                  .size(36.dp)
                  .clip(RoundedCornerShape(10.dp))
                  .background(colors.accentSoft),
              contentAlignment = Alignment.Center
          ) {
            Icon(
                imageVector = Icons.Filled.WbSunny,
                contentDescription = null,
                tint = colors.accent,
                modifier = Modifier.size(18.dp)
            )
          }
          Column(modifier = Modifier.weight(1f)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
              Text(
                  text = "Briefing",
                  style = MaterialTheme.typography.labelSmall.copy(fontWeight = FontWeight.Bold),
                  color = colors.accent
              )
              Text(
                  text = "방금 전",
                  style = MaterialTheme.typography.labelSmall,
                  color = colors.inkMuted
              )
            }
            Spacer(modifier = Modifier.height(2.dp))
            Text(
                text = "오늘의 글로벌 모닝 브리핑 도착",
                style = MaterialTheme.typography.titleSmall,
                color = colors.inkPrimary
            )
            Text(
                text = "핵심 외신 10건 요약 · 오디오 15분",
                style = MaterialTheme.typography.bodySmall,
                color = colors.inkMuted
            )
          }
        }
      }
    }
  }
}
