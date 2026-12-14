package io.github.dndlr56.briefing.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp
import io.github.dndlr56.briefing.R
import io.github.dndlr56.briefing.data.model.HeadlineFontStyle
import io.github.dndlr56.briefing.data.model.ThemeMode

val EditorialSerifFontFamily =
    FontFamily(
        Font(R.font.gowun_batang_bold, FontWeight.Bold)
    )

val PretendardFontFamily =
    FontFamily(
        Font(R.font.pretendard_regular, FontWeight.Normal),
        Font(R.font.pretendard_medium, FontWeight.Medium),
        Font(R.font.pretendard_semibold, FontWeight.SemiBold),
        Font(R.font.pretendard_bold, FontWeight.Bold)
    )

val LocalHeadlineFontFamily = staticCompositionLocalOf { PretendardFontFamily }

val EditorialHeroTitleStyle: TextStyle
  @Composable
  get() =
      TextStyle(
          fontFamily = LocalHeadlineFontFamily.current,
          fontWeight = FontWeight.Bold,
          fontSize = 21.sp,
          lineHeight = 29.sp,
          letterSpacing = (-0.25).sp
      )

val EditorialRowTitleStyle: TextStyle
  @Composable
  get() =
      TextStyle(
          fontFamily = LocalHeadlineFontFamily.current,
          fontWeight = FontWeight.Bold,
          fontSize = 17.sp,
          lineHeight = 24.sp,
          letterSpacing = (-0.15).sp
      )

@Immutable
data class BriefingExtendedColors(
    val surfacePage: Color,
    val surfaceSheet: Color,
    val surfaceSubtle: Color,
    val inkPrimary: Color,
    val inkSecondary: Color,
    val inkMuted: Color,
    val accent: Color,
    val accentHover: Color,
    val accentSoft: Color,
    val border: Color,
    val borderStrong: Color,
    val success: Color,
    val successSoft: Color,
    val warning: Color,
    val miniPlayerSurface: Color,
    val miniPlayerInk: Color,
    val miniPlayerMuted: Color,
    val miniPlayerAccent: Color,
    val miniPlayerTrack: Color,
    val isDark: Boolean
)

val LightExtendedColors =
    BriefingExtendedColors(
        surfacePage = Color(0xFFF5F7FA),
        surfaceSheet = Color(0xFFFFFFFF),
        surfaceSubtle = Color(0xFFEDF1F6),
        inkPrimary = Color(0xFF0F172A),
        inkSecondary = Color(0xFF334155),
        inkMuted = Color(0xFF64748B),
        accent = Color(0xFF1E40AF),
        accentHover = Color(0xFF1E3A8A),
        accentSoft = Color(0xFFEBF2FF),
        border = Color(0xFFD8E0EA),
        borderStrong = Color(0xFFBAC6D6),
        success = Color(0xFF15803D),
        successSoft = Color(0xFFDCFCE7),
        warning = Color(0xFFB45309),
        miniPlayerSurface = Color(0xFF0F172A),
        miniPlayerInk = Color(0xFFF8FAFC),
        miniPlayerMuted = Color(0xFF94A3B8),
        miniPlayerAccent = Color(0xFF7FB3FF),
        miniPlayerTrack = Color(0xFF26354D),
        isDark = false
    )

val DarkExtendedColors =
    BriefingExtendedColors(
        surfacePage = Color(0xFF0B1018),
        surfaceSheet = Color(0xFF121A26),
        surfaceSubtle = Color(0xFF1A2434),
        inkPrimary = Color(0xFFE6EDF6),
        inkSecondary = Color(0xFFB4C2D4),
        inkMuted = Color(0xFF7C8FA6),
        accent = Color(0xFF7FB3FF),
        accentHover = Color(0xFFA5C8FF),
        accentSoft = Color(0xFF172742),
        border = Color(0xFF223044),
        borderStrong = Color(0xFF324662),
        success = Color(0xFF4ADE80),
        successSoft = Color(0xFF132A1F),
        warning = Color(0xFFFBBF24),
        miniPlayerSurface = Color(0xFF1A2639),
        miniPlayerInk = Color(0xFFF1F5F9),
        miniPlayerMuted = Color(0xFF94A3B8),
        miniPlayerAccent = Color(0xFF7FB3FF),
        miniPlayerTrack = Color(0xFF2B3C56),
        isDark = true
    )

val LocalBriefingColors = staticCompositionLocalOf { LightExtendedColors }

private val BriefingLightColorScheme =
    lightColorScheme(
        primary = LightExtendedColors.accent,
        onPrimary = Color.White,
        primaryContainer = LightExtendedColors.accentSoft,
        onPrimaryContainer = LightExtendedColors.accent,
        secondary = Color(0xFF475569),
        onSecondary = Color.White,
        secondaryContainer = LightExtendedColors.surfaceSubtle,
        onSecondaryContainer = LightExtendedColors.inkPrimary,
        background = LightExtendedColors.surfacePage,
        onBackground = LightExtendedColors.inkPrimary,
        surface = LightExtendedColors.surfaceSheet,
        onSurface = LightExtendedColors.inkPrimary,
        surfaceVariant = LightExtendedColors.surfaceSubtle,
        onSurfaceVariant = LightExtendedColors.inkSecondary,
        outline = LightExtendedColors.borderStrong,
        outlineVariant = LightExtendedColors.border
    )

private val BriefingDarkColorScheme =
    darkColorScheme(
        primary = DarkExtendedColors.accent,
        onPrimary = Color(0xFF061B38),
        primaryContainer = DarkExtendedColors.accentSoft,
        onPrimaryContainer = DarkExtendedColors.accentHover,
        secondary = Color(0xFF94A3B8),
        onSecondary = Color(0xFF0F172A),
        secondaryContainer = DarkExtendedColors.surfaceSubtle,
        onSecondaryContainer = DarkExtendedColors.inkPrimary,
        background = DarkExtendedColors.surfacePage,
        onBackground = DarkExtendedColors.inkPrimary,
        surface = DarkExtendedColors.surfaceSheet,
        onSurface = DarkExtendedColors.inkPrimary,
        surfaceVariant = DarkExtendedColors.surfaceSubtle,
        onSurfaceVariant = DarkExtendedColors.inkSecondary,
        outline = DarkExtendedColors.borderStrong,
        outlineVariant = DarkExtendedColors.border
    )

fun buildBriefingTypography(headlineFontFamily: FontFamily): Typography =
    Typography(
        headlineMedium =
            TextStyle(
                fontFamily = headlineFontFamily,
                fontWeight = FontWeight.Bold,
                fontSize = 23.sp,
                lineHeight = 31.sp,
                letterSpacing = (-0.3).sp
            ),
        titleLarge =
            TextStyle(
                fontFamily = headlineFontFamily,
                fontWeight = FontWeight.Bold,
                fontSize = 20.sp,
                lineHeight = 28.sp,
                letterSpacing = (-0.2).sp
            ),
        titleMedium =
            TextStyle(
                fontFamily = PretendardFontFamily,
                fontWeight = FontWeight.SemiBold,
                fontSize = 16.sp,
                lineHeight = 23.sp
            ),
        titleSmall =
            TextStyle(
                fontFamily = PretendardFontFamily,
                fontWeight = FontWeight.SemiBold,
                fontSize = 14.sp,
                lineHeight = 20.sp
            ),
        bodyLarge =
            TextStyle(
                fontFamily = PretendardFontFamily,
                fontWeight = FontWeight.Normal,
                fontSize = 15.sp,
                lineHeight = 24.sp
            ),
        bodyMedium =
            TextStyle(
                fontFamily = PretendardFontFamily,
                fontWeight = FontWeight.Normal,
                fontSize = 14.sp,
                lineHeight = 22.sp
            ),
        bodySmall =
            TextStyle(
                fontFamily = PretendardFontFamily,
                fontWeight = FontWeight.Normal,
                fontSize = 13.sp,
                lineHeight = 19.sp
            ),
        labelMedium =
            TextStyle(
                fontFamily = PretendardFontFamily,
                fontWeight = FontWeight.SemiBold,
                fontSize = 12.sp,
                lineHeight = 16.sp
            ),
        labelSmall =
            TextStyle(
                fontFamily = PretendardFontFamily,
                fontWeight = FontWeight.Medium,
                fontSize = 11.sp,
                lineHeight = 14.sp
            )
    )

object BriefingThemeTokens {
  val colors: BriefingExtendedColors
    @Composable get() = LocalBriefingColors.current
}

@Composable
fun BriefingTheme(
    themeMode: ThemeMode = ThemeMode.SYSTEM,
    headlineFontStyle: HeadlineFontStyle = HeadlineFontStyle.SANS,
    content: @Composable () -> Unit
) {
  val darkTheme =
      when (themeMode) {
        ThemeMode.SYSTEM -> isSystemInDarkTheme()
        ThemeMode.LIGHT -> false
        ThemeMode.DARK -> true
      }
  val extendedColors = if (darkTheme) DarkExtendedColors else LightExtendedColors
  val colorScheme = if (darkTheme) BriefingDarkColorScheme else BriefingLightColorScheme
  val headlineFamily =
      when (headlineFontStyle) {
        HeadlineFontStyle.SANS -> PretendardFontFamily
        HeadlineFontStyle.SERIF -> EditorialSerifFontFamily
      }

  CompositionLocalProvider(
      LocalBriefingColors provides extendedColors,
      LocalHeadlineFontFamily provides headlineFamily
  ) {
    MaterialTheme(
        colorScheme = colorScheme,
        typography = buildBriefingTypography(headlineFamily),
        content = content
    )
  }
}
