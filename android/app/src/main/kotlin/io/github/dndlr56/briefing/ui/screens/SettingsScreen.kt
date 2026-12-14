package io.github.dndlr56.briefing.ui.screens

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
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
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.outlined.Email
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.unit.dp
import io.github.dndlr56.briefing.data.model.AccentPalette
import io.github.dndlr56.briefing.data.model.HeadlineFontStyle
import io.github.dndlr56.briefing.data.model.PaperTone
import io.github.dndlr56.briefing.data.model.ReaderFontScale
import io.github.dndlr56.briefing.data.model.ThemeMode
import io.github.dndlr56.briefing.data.remote.BriefingJsonParser
import io.github.dndlr56.briefing.ui.components.formatFileSize
import io.github.dndlr56.briefing.ui.theme.BriefingThemeTokens
import io.github.dndlr56.briefing.ui.theme.accentOnSwatchColor
import io.github.dndlr56.briefing.ui.theme.accentSwatchColor

const val DEVELOPER_EMAIL = "dndlr56@gmail.com"

@Composable
fun SettingsScreen(
    baseUrl: String,
    themeMode: ThemeMode,
    headlineFontStyle: HeadlineFontStyle,
    readerFontScale: ReaderFontScale,
    notificationsEnabled: Boolean,
    downloadedCount: Int,
    downloadedBytes: Long,
    onSaveBaseUrl: (String) -> Unit,
    onResetBaseUrl: () -> Unit,
    onChangeThemeMode: (ThemeMode) -> Unit,
    onChangeHeadlineFontStyle: (HeadlineFontStyle) -> Unit,
    onChangeFontScale: (ReaderFontScale) -> Unit,
    onToggleNotifications: (Boolean) -> Unit,
    onClearOfflineDownloads: () -> Unit,
    accentPalette: AccentPalette = AccentPalette.COBALT,
    paperTone: PaperTone = PaperTone.DEFAULT,
    onChangeAccentPalette: (AccentPalette) -> Unit = {},
    onChangePaperTone: (PaperTone) -> Unit = {},
    appVersionName: String = "1.0.0",
    availableUpdateTag: String? = null,
    isCheckingUpdate: Boolean = false,
    onCheckForUpdates: () -> Unit = {},
    onReopenOnboarding: () -> Unit = {},
    onContactDeveloper: () -> Unit = {},
    modifier: Modifier = Modifier
) {
  val colors = BriefingThemeTokens.colors
  var urlInput by remember(baseUrl) { mutableStateOf(baseUrl) }

  LazyColumn(
      modifier = modifier.fillMaxSize(),
      contentPadding = PaddingValues(16.dp),
      verticalArrangement = Arrangement.spacedBy(14.dp)
  ) {
    item(key = "source_url") {
      SettingsCard(
          title = "브리핑 피드 주소 (GitHub Pages)",
          subtitle = "저장소를 Fork한 경우 본인의 GitHub Pages URL을 입력하면 해당 피드로 전환됩니다."
      ) {
        OutlinedTextField(
            value = urlInput,
            onValueChange = { urlInput = it },
            singleLine = true,
            label = { Text("Base URL") },
            placeholder = { Text(BriefingJsonParser.DEFAULT_BASE_URL) },
            modifier = Modifier.fillMaxWidth()
        )
        Spacer(modifier = Modifier.height(10.dp))
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(10.dp)
        ) {
          Button(
              onClick = { onSaveBaseUrl(urlInput) },
              modifier = Modifier.weight(1f)
          ) {
            Text("저장 및 동기화")
          }
          OutlinedButton(
              onClick = {
                urlInput = BriefingJsonParser.DEFAULT_BASE_URL
                onResetBaseUrl()
              }
          ) {
            Text("기본값 복원")
          }
        }
      }
    }

    item(key = "theme_and_font") {
      SettingsCard(
          title = "화면 테마 및 서체",
          subtitle = "에디토리얼 라이트·다크 팔레트와 제목·본문 서체를 앱과 리더에 함께 적용합니다."
      ) {
        Text(
            text = "화면 테마",
            style = MaterialTheme.typography.labelMedium,
            color = colors.inkSecondary
        )
        Spacer(modifier = Modifier.height(6.dp))
        SingleChoiceSegmentedButtonRow(modifier = Modifier.fillMaxWidth()) {
          ThemeMode.entries.forEachIndexed { index, mode ->
            SegmentedButton(
                selected = themeMode == mode,
                onClick = { onChangeThemeMode(mode) },
                shape = SegmentedButtonDefaults.itemShape(index, ThemeMode.entries.size),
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
              Text(mode.label, style = MaterialTheme.typography.labelMedium)
            }
          }
        }

        Spacer(modifier = Modifier.height(14.dp))
        Text(
            text = "배경 톤",
            style = MaterialTheme.typography.labelMedium,
            color = colors.inkSecondary
        )
        Spacer(modifier = Modifier.height(6.dp))
        SingleChoiceSegmentedButtonRow(modifier = Modifier.fillMaxWidth()) {
          PaperTone.entries.forEachIndexed { index, tone ->
            SegmentedButton(
                selected = paperTone == tone,
                onClick = { onChangePaperTone(tone) },
                shape = SegmentedButtonDefaults.itemShape(index, PaperTone.entries.size),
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
              Text(
                  text = tone.label,
                  style = MaterialTheme.typography.labelMedium,
                  maxLines = 1,
                  softWrap = false
              )
            }
          }
        }

        Spacer(modifier = Modifier.height(14.dp))
        Text(
            text = "포인트 색상",
            style = MaterialTheme.typography.labelMedium,
            color = colors.inkSecondary
        )
        Spacer(modifier = Modifier.height(8.dp))
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(6.dp)
        ) {
          AccentPalette.entries.forEach { palette ->
            val selected = accentPalette == palette
            val swatchColor = accentSwatchColor(palette, colors.isDark)
            val checkColor = accentOnSwatchColor(palette, colors.isDark)
            Surface(
                modifier = Modifier
                    .weight(1f)
                    .clip(RoundedCornerShape(12.dp))
                    .clickable { onChangeAccentPalette(palette) },
                shape = RoundedCornerShape(12.dp),
                color = if (selected) colors.accentSoft else colors.surfaceSubtle,
                border = BorderStroke(
                    width = if (selected) 1.2.dp else 0.8.dp,
                    color = if (selected) colors.accent else colors.border
                )
            ) {
              Column(
                  modifier = Modifier.padding(vertical = 8.dp, horizontal = 4.dp),
                  horizontalAlignment = Alignment.CenterHorizontally
              ) {
                Box(
                    modifier = Modifier
                        .size(28.dp)
                        .clip(CircleShape)
                        .background(swatchColor),
                    contentAlignment = Alignment.Center
                ) {
                  if (selected) {
                    Icon(
                        imageVector = Icons.Filled.Check,
                        contentDescription = null,
                        tint = checkColor,
                        modifier = Modifier.size(16.dp)
                    )
                  }
                }
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    text = palette.label,
                    style = MaterialTheme.typography.labelSmall,
                    color = if (selected) colors.accent else colors.inkSecondary,
                    maxLines = 1,
                    softWrap = false
                )
              }
            }
          }
        }

        Spacer(modifier = Modifier.height(14.dp))
        Text(
            text = "제목 서체",
            style = MaterialTheme.typography.labelMedium,
            color = colors.inkSecondary
        )
        Spacer(modifier = Modifier.height(6.dp))
        SingleChoiceSegmentedButtonRow(modifier = Modifier.fillMaxWidth()) {
          HeadlineFontStyle.entries.forEachIndexed { index, style ->
            SegmentedButton(
                selected = headlineFontStyle == style,
                onClick = { onChangeHeadlineFontStyle(style) },
                shape = SegmentedButtonDefaults.itemShape(index, HeadlineFontStyle.entries.size),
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
              Text(style.label, style = MaterialTheme.typography.labelMedium)
            }
          }
        }

        Spacer(modifier = Modifier.height(14.dp))
        Text(
            text = "리더 글자 크기",
            style = MaterialTheme.typography.labelMedium,
            color = colors.inkSecondary
        )
        Spacer(modifier = Modifier.height(6.dp))
        SingleChoiceSegmentedButtonRow(modifier = Modifier.fillMaxWidth()) {
          ReaderFontScale.entries.forEachIndexed { index, scale ->
            SegmentedButton(
                selected = readerFontScale == scale,
                onClick = { onChangeFontScale(scale) },
                shape = SegmentedButtonDefaults.itemShape(index, ReaderFontScale.entries.size),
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
              Text(scale.label, style = MaterialTheme.typography.labelMedium)
            }
          }
        }
      }
    }

    item(key = "notifications") {
      SettingsCard(
          title = "새 브리핑 도착 알림",
          subtitle = "발행 시간대에만 집중 확인하고, 오늘 에피소드가 도착하면 다음 발행 시간까지 대기합니다."
      ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
          Text(
              text = "새 브리핑 알림 받기",
              style = MaterialTheme.typography.bodyMedium,
              color = colors.inkPrimary
          )
          Switch(
              checked = notificationsEnabled,
              onCheckedChange = onToggleNotifications
          )
        }

        if (notificationsEnabled) {
          Spacer(modifier = Modifier.height(8.dp))
          Text(
              text = "모닝 06:40–09:00 · Deep Dive 18:30–21:30 (한국 시간, 15분 간격)",
              style = MaterialTheme.typography.bodySmall,
              color = colors.inkMuted
          )
        }
      }
    }

    item(key = "storage") {
      SettingsCard(
          title = "오프라인 저장소 관리",
          subtitle = "서버에는 모닝 최근 30편 · Deep Dive 최근 60편만 유지됩니다. 오프라인 저장(오디오·노트·대본)한 브리핑은 서버 정리나 앱 업데이트 후에도 기기에 보존됩니다."
      ) {
        val sizeStr = formatFileSize(downloadedBytes).ifBlank { "0.0 MB" }
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
          Text(
              text = "저장됨: ${downloadedCount}개 ($sizeStr)",
              style = MaterialTheme.typography.bodyMedium,
              color = colors.inkPrimary,
              modifier = Modifier.weight(1f).padding(end = 12.dp)
          )
          OutlinedButton(
              onClick = onClearOfflineDownloads,
              enabled = downloadedCount > 0 || downloadedBytes > 0L
          ) {
            Text("모두 삭제")
          }
        }
      }
    }

    item(key = "app_info_and_update") {
      val versionSubtitle =
          if (!availableUpdateTag.isNullOrBlank()) {
            "현재 버전 Briefing v$appVersionName · 새 버전 $availableUpdateTag 사용 가능"
          } else {
            "현재 버전 Briefing v$appVersionName"
          }
      SettingsCard(
          title = "앱 정보 및 업데이트",
          subtitle = versionSubtitle
      ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(10.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
          Button(
              onClick = onCheckForUpdates,
              enabled = !isCheckingUpdate,
              modifier = Modifier.weight(1f)
          ) {
            if (isCheckingUpdate) {
              CircularProgressIndicator(
                  modifier = Modifier.size(16.dp),
                  strokeWidth = 2.dp,
                  color = MaterialTheme.colorScheme.onPrimary
              )
              Spacer(modifier = Modifier.width(8.dp))
              Text("확인 중...")
            } else {
              Text(if (!availableUpdateTag.isNullOrBlank()) "업데이트 보기" else "업데이트 확인")
            }
          }
          OutlinedButton(onClick = onReopenOnboarding) {
            Text("사용 안내 보기")
          }
        }
        Spacer(modifier = Modifier.height(12.dp))
        HorizontalDivider(color = colors.border, thickness = 1.dp)
        Spacer(modifier = Modifier.height(10.dp))
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(10.dp))
                .clickable(onClick = onContactDeveloper)
                .padding(vertical = 4.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
          Column(modifier = Modifier.weight(1f).padding(end = 12.dp)) {
            Text(
                text = "개발자 문의",
                style = MaterialTheme.typography.labelMedium,
                color = colors.inkSecondary
            )
            Spacer(modifier = Modifier.height(2.dp))
            Text(
                text = DEVELOPER_EMAIL,
                style = MaterialTheme.typography.bodyMedium,
                color = colors.accent
            )
          }
          Icon(
              imageVector = Icons.Outlined.Email,
              contentDescription = "개발자에게 메일 보내기",
              tint = colors.accent,
              modifier = Modifier.size(18.dp)
          )
        }
      }
    }
  }
}

@Composable
private fun SettingsCard(
    title: String,
    subtitle: String,
    content: @Composable () -> Unit
) {
  val colors = BriefingThemeTokens.colors
  Surface(
      modifier = Modifier.fillMaxWidth(),
      shape = RoundedCornerShape(16.dp),
      color = colors.surfaceSheet,
      border = BorderStroke(1.dp, colors.border)
  ) {
    Column(modifier = Modifier.padding(16.dp)) {
      Text(
          text = title,
          style = MaterialTheme.typography.titleMedium,
          color = colors.inkPrimary
      )
      Spacer(modifier = Modifier.height(4.dp))
      Text(
          text = subtitle,
          style = MaterialTheme.typography.bodySmall,
          color = colors.inkMuted
      )
      Spacer(modifier = Modifier.height(14.dp))
      content()
    }
  }
}
