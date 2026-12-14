package io.github.dndlr56.briefing.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import io.github.dndlr56.briefing.data.update.AppUpdateRelease
import io.github.dndlr56.briefing.ui.theme.BriefingThemeTokens

@Composable
fun AppUpdateDialog(
    currentVersionName: String,
    release: AppUpdateRelease,
    downloadProgress: Float?,
    downloadedBytes: Long,
    totalBytes: Long,
    needsInstallPermission: Boolean,
    errorMessage: String?,
    onStartUpdate: () -> Unit,
    onOpenInstallPermission: () -> Unit,
    onOpenReleasePage: (String) -> Unit,
    onDismiss: () -> Unit
) {
  val colors = BriefingThemeTokens.colors
  val isDownloading = downloadProgress != null

  Dialog(
      onDismissRequest = {
        if (!isDownloading) {
          onDismiss()
        }
      }
  ) {
    Surface(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(22.dp),
        color = colors.surfaceSheet,
        border = BorderStroke(1.dp, colors.borderStrong),
        shadowElevation = 8.dp
    ) {
      Column(modifier = Modifier.padding(20.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
          Surface(
              shape = RoundedCornerShape(999.dp),
              color = colors.accentSoft
          ) {
            Text(
                text = "새 버전 출시",
                style = MaterialTheme.typography.labelSmall.copy(fontWeight = FontWeight.Bold),
                color = colors.accent,
                modifier = Modifier.padding(horizontal = 10.dp, vertical = 4.dp)
            )
          }

          val sizeLabel = formatFileSize(release.apkSizeBytes)
          if (sizeLabel.isNotBlank()) {
            Surface(
                shape = RoundedCornerShape(999.dp),
                color = colors.surfaceSubtle
            ) {
              Text(
                  text = sizeLabel,
                  style = MaterialTheme.typography.labelSmall,
                  color = colors.inkSecondary,
                  modifier = Modifier.padding(horizontal = 9.dp, vertical = 4.dp)
              )
            }
          }
        }

        Spacer(modifier = Modifier.height(12.dp))

        Text(
            text = "Briefing ${release.tagName} 업데이트",
            style = MaterialTheme.typography.titleLarge,
            color = colors.inkPrimary
        )
        Spacer(modifier = Modifier.height(4.dp))
        Text(
            text = "현재 v$currentVersionName → ${release.tagName}",
            style = MaterialTheme.typography.labelMedium,
            color = colors.inkMuted
        )

        Spacer(modifier = Modifier.height(14.dp))
        HorizontalDivider(color = colors.border, thickness = 0.8.dp)
        Spacer(modifier = Modifier.height(12.dp))

        Text(
            text = "이번 버전에서 바뀐 점",
            style = MaterialTheme.typography.labelLarge.copy(fontWeight = FontWeight.SemiBold),
            color = colors.inkPrimary
        )
        Spacer(modifier = Modifier.height(8.dp))

        val notes =
            release.highlights.ifEmpty {
              listOf("최신 기능 개선과 안정화 업데이트가 포함되어 있습니다.")
            }

        Column(
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(max = 210.dp)
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
          notes.forEach { line ->
            Row(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.Top
            ) {
              Box(
                  modifier = Modifier
                      .padding(top = 7.dp)
                      .size(5.dp)
                      .clip(CircleShape)
                      .background(colors.accent)
              )
              Text(
                  text = line,
                  style = MaterialTheme.typography.bodyMedium.copy(lineHeight = 20.sp),
                  color = colors.inkSecondary
              )
            }
          }
        }

        if (isDownloading) {
          Spacer(modifier = Modifier.height(16.dp))
          LinearProgressIndicator(
              progress = { downloadProgress ?: 0f },
              modifier = Modifier
                  .fillMaxWidth()
                  .height(6.dp)
                  .clip(RoundedCornerShape(999.dp)),
              color = colors.accent,
              trackColor = colors.surfaceSubtle,
              gapSize = 0.dp,
              drawStopIndicator = {}
          )
          Spacer(modifier = Modifier.height(6.dp))
          val pct = ((downloadProgress ?: 0f) * 100f).toInt().coerceIn(0, 100)
          val dlStr = formatFileSize(downloadedBytes).ifBlank { "0.0 MB" }
          val totalStr = formatFileSize(totalBytes)
          val progressLabel =
              if (totalStr.isNotBlank()) "$pct% · $dlStr / $totalStr" else "$pct% · $dlStr"
          Text(
              text = "설치 파일 내려받는 중... ($progressLabel)",
              style = MaterialTheme.typography.labelSmall,
              color = colors.inkMuted
          )
        } else if (needsInstallPermission) {
          Spacer(modifier = Modifier.height(14.dp))
          Surface(
              modifier = Modifier.fillMaxWidth(),
              shape = RoundedCornerShape(12.dp),
              color = colors.accentSoft,
              border = BorderStroke(0.8.dp, colors.accent.copy(alpha = 0.25f))
          ) {
            Text(
                text = "안드로이드 보안 설정에서 '이 출처 허용'을 켠 뒤 돌아오면 바로 설치를 시작할 수 있어요.",
                style = MaterialTheme.typography.bodySmall.copy(lineHeight = 18.sp),
                color = colors.inkPrimary,
                modifier = Modifier.padding(12.dp)
            )
          }
        } else if (!errorMessage.isNullOrBlank()) {
          Spacer(modifier = Modifier.height(14.dp))
          Surface(
              modifier = Modifier.fillMaxWidth(),
              shape = RoundedCornerShape(12.dp),
              color = MaterialTheme.colorScheme.errorContainer
          ) {
            Text(
                text = errorMessage,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onErrorContainer,
                modifier = Modifier.padding(12.dp)
            )
          }
        }

        Spacer(modifier = Modifier.height(18.dp))

        when {
          isDownloading -> {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.End
            ) {
              OutlinedButton(onClick = onDismiss) {
                Text("취소")
              }
            }
          }
          needsInstallPermission -> {
            Column(
                modifier = Modifier.fillMaxWidth(),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
              Button(
                  onClick = onOpenInstallPermission,
                  modifier = Modifier.fillMaxWidth()
              ) {
                Text("설치 권한 허용하기")
              }
              Row(
                  modifier = Modifier.fillMaxWidth(),
                  horizontalArrangement = Arrangement.SpaceBetween
              ) {
                TextButton(onClick = onDismiss) {
                  Text("나중에", color = colors.inkMuted)
                }
                OutlinedButton(onClick = onStartUpdate) {
                  Text("다시 설치 시도")
                }
              }
            }
          }
          !errorMessage.isNullOrBlank() -> {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
              TextButton(onClick = onDismiss) {
                Text("나중에", color = colors.inkMuted)
              }
              Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                if (release.htmlUrl.isNotBlank()) {
                  OutlinedButton(onClick = { onOpenReleasePage(release.htmlUrl) }) {
                    Text("웹에서 받기")
                  }
                }
                Button(onClick = onStartUpdate) {
                  Text("다시 시도")
                }
              }
            }
          }
          else -> {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.End,
                verticalAlignment = Alignment.CenterVertically
            ) {
              TextButton(onClick = onDismiss) {
                Text("나중에", color = colors.inkMuted)
              }
              Spacer(modifier = Modifier.padding(horizontal = 4.dp))
              Button(onClick = onStartUpdate) {
                Text("지금 업데이트")
              }
            }
          }
        }
      }
    }
  }
}
