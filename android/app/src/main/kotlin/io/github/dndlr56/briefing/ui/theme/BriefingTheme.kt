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
import androidx.compose.ui.graphics.compositeOver
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp
import io.github.dndlr56.briefing.R
import io.github.dndlr56.briefing.data.model.AccentPalette
import io.github.dndlr56.briefing.data.model.HeadlineFontStyle
import io.github.dndlr56.briefing.data.model.PaperTone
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
    val miniPlayerOnAccent: Color,
    val miniPlayerTrack: Color,
    val isDark: Boolean
)

private data class PaperSurfaceSpec(
    val surfacePage: Color,
    val surfaceSheet: Color,
    val surfaceSubtle: Color,
    val inkPrimary: Color,
    val inkSecondary: Color,
    val inkMuted: Color,
    val border: Color,
    val borderStrong: Color,
    val miniPlayerSurface: Color,
    val miniPlayerInk: Color,
    val miniPlayerMuted: Color,
    val miniPlayerTrack: Color
)

private data class AccentColorSpec(
    val accent: Color,
    val accentHover: Color,
    val accentSoft: Color,
    val onAccent: Color,
    val miniPlayerAccent: Color,
    val miniPlayerOnAccent: Color
)

private fun resolvePaperSurfaceSpec(darkTheme: Boolean, paperTone: PaperTone): PaperSurfaceSpec {
  return when (paperTone) {
    PaperTone.DEFAULT ->
        if (darkTheme) {
          PaperSurfaceSpec(
              surfacePage = Color(0xFF0B1018),
              surfaceSheet = Color(0xFF121A26),
              surfaceSubtle = Color(0xFF1A2434),
              inkPrimary = Color(0xFFE6EDF6),
              inkSecondary = Color(0xFFB4C2D4),
              inkMuted = Color(0xFF7C8FA6),
              border = Color(0xFF223044),
              borderStrong = Color(0xFF324662),
              miniPlayerSurface = Color(0xFF1A2639),
              miniPlayerInk = Color(0xFFF1F5F9),
              miniPlayerMuted = Color(0xFF94A3B8),
              miniPlayerTrack = Color(0xFF2B3C56)
          )
        } else {
          PaperSurfaceSpec(
              surfacePage = Color(0xFFF5F7FA),
              surfaceSheet = Color(0xFFFFFFFF),
              surfaceSubtle = Color(0xFFEDF1F6),
              inkPrimary = Color(0xFF0F172A),
              inkSecondary = Color(0xFF334155),
              inkMuted = Color(0xFF64748B),
              border = Color(0xFFD8E0EA),
              borderStrong = Color(0xFFBAC6D6),
              miniPlayerSurface = Color(0xFF0F172A),
              miniPlayerInk = Color(0xFFF8FAFC),
              miniPlayerMuted = Color(0xFF94A3B8),
              miniPlayerTrack = Color(0xFF26354D)
          )
        }
    PaperTone.WARM_PAPER ->
        if (darkTheme) {
          PaperSurfaceSpec(
              surfacePage = Color(0xFF12110F),
              surfaceSheet = Color(0xFF1B1916),
              surfaceSubtle = Color(0xFF25221E),
              inkPrimary = Color(0xFFF2ECE1),
              inkSecondary = Color(0xFFC7BEB0),
              inkMuted = Color(0xFF91877B),
              border = Color(0xFF2F2B25),
              borderStrong = Color(0xFF433D35),
              miniPlayerSurface = Color(0xFF24201B),
              miniPlayerInk = Color(0xFFF5F0E6),
              miniPlayerMuted = Color(0xFFA89F92),
              miniPlayerTrack = Color(0xFF3B352D)
          )
        } else {
          PaperSurfaceSpec(
              surfacePage = Color(0xFFF7F4EC),
              surfaceSheet = Color(0xFFFFFDF8),
              surfaceSubtle = Color(0xFFEFEAE0),
              inkPrimary = Color(0xFF1C1917),
              inkSecondary = Color(0xFF44403C),
              inkMuted = Color(0xFF78716C),
              border = Color(0xFFE4DDD0),
              borderStrong = Color(0xFFCEC4B2),
              miniPlayerSurface = Color(0xFF1F1C18),
              miniPlayerInk = Color(0xFFFAF7F2),
              miniPlayerMuted = Color(0xFFA8A29E),
              miniPlayerTrack = Color(0xFF38322B)
          )
        }
    PaperTone.SEPIA ->
        if (darkTheme) {
          PaperSurfaceSpec(
              surfacePage = Color(0xFF17120D),
              surfaceSheet = Color(0xFF211A13),
              surfaceSubtle = Color(0xFF2C231A),
              inkPrimary = Color(0xFFF3E8D6),
              inkSecondary = Color(0xFFCBBBA3),
              inkMuted = Color(0xFF96836B),
              border = Color(0xFF382C20),
              borderStrong = Color(0xFF4E3E2E),
              miniPlayerSurface = Color(0xFF2B2117),
              miniPlayerInk = Color(0xFFF5EBD9),
              miniPlayerMuted = Color(0xFFB5A087),
              miniPlayerTrack = Color(0xFF453526)
          )
        } else {
          PaperSurfaceSpec(
              surfacePage = Color(0xFFEFE4CE),
              surfaceSheet = Color(0xFFF7F0E1),
              surfaceSubtle = Color(0xFFE7DAC0),
              inkPrimary = Color(0xFF2B2118),
              inkSecondary = Color(0xFF544332),
              inkMuted = Color(0xFF7D6852),
              border = Color(0xFFDAC9AC),
              borderStrong = Color(0xFFC4AE8B),
              miniPlayerSurface = Color(0xFF2B2118),
              miniPlayerInk = Color(0xFFF8F1E3),
              miniPlayerMuted = Color(0xFFBCA992),
              miniPlayerTrack = Color(0xFF453628)
          )
        }
  }
}

private fun resolveAccentColorSpec(darkTheme: Boolean, palette: AccentPalette): AccentColorSpec {
  return when (palette) {
    AccentPalette.COBALT ->
        if (darkTheme) {
          AccentColorSpec(
              accent = Color(0xFF7FB3FF),
              accentHover = Color(0xFFA5C8FF),
              accentSoft = Color(0xFF172742),
              onAccent = Color(0xFF061B38),
              miniPlayerAccent = Color(0xFF7FB3FF),
              miniPlayerOnAccent = Color(0xFF061B38)
          )
        } else {
          AccentColorSpec(
              accent = Color(0xFF1E40AF),
              accentHover = Color(0xFF1E3A8A),
              accentSoft = Color(0xFFEBF2FF),
              onAccent = Color.White,
              miniPlayerAccent = Color(0xFF7FB3FF),
              miniPlayerOnAccent = Color(0xFF061B38)
          )
        }
    AccentPalette.FOREST ->
        if (darkTheme) {
          AccentColorSpec(
              accent = Color(0xFF6EE7B7),
              accentHover = Color(0xFFA7F3D0),
              accentSoft = Color(0xFF132C22),
              onAccent = Color(0xFF052E1C),
              miniPlayerAccent = Color(0xFF6EE7B7),
              miniPlayerOnAccent = Color(0xFF052E1C)
          )
        } else {
          AccentColorSpec(
              accent = Color(0xFF166534),
              accentHover = Color(0xFF14532D),
              accentSoft = Color(0xFFE8F5EC),
              onAccent = Color.White,
              miniPlayerAccent = Color(0xFF6EE7B7),
              miniPlayerOnAccent = Color(0xFF052E1C)
          )
        }
    AccentPalette.BURGUNDY ->
        if (darkTheme) {
          AccentColorSpec(
              accent = Color(0xFFFDA4AF),
              accentHover = Color(0xFFFECDD3),
              accentSoft = Color(0xFF331822),
              onAccent = Color(0xFF380716),
              miniPlayerAccent = Color(0xFFFDA4AF),
              miniPlayerOnAccent = Color(0xFF380716)
          )
        } else {
          AccentColorSpec(
              accent = Color(0xFF9F1239),
              accentHover = Color(0xFF881337),
              accentSoft = Color(0xFFFCECEF),
              onAccent = Color.White,
              miniPlayerAccent = Color(0xFFFDA4AF),
              miniPlayerOnAccent = Color(0xFF380716)
          )
        }
    AccentPalette.AMBER ->
        if (darkTheme) {
          AccentColorSpec(
              accent = Color(0xFFFCD34D),
              accentHover = Color(0xFFFDE68A),
              accentSoft = Color(0xFF312511),
              onAccent = Color(0xFF2E1A03),
              miniPlayerAccent = Color(0xFFFCD34D),
              miniPlayerOnAccent = Color(0xFF2E1A03)
          )
        } else {
          AccentColorSpec(
              accent = Color(0xFFB45309),
              accentHover = Color(0xFF92400E),
              accentSoft = Color(0xFFFEF3E2),
              onAccent = Color.White,
              miniPlayerAccent = Color(0xFFFCD34D),
              miniPlayerOnAccent = Color(0xFF2E1A03)
          )
        }
    AccentPalette.MONO ->
        if (darkTheme) {
          AccentColorSpec(
              accent = Color(0xFFCBD5E1),
              accentHover = Color(0xFFE2E8F0),
              accentSoft = Color(0xFF242D3B),
              onAccent = Color(0xFF0F172A),
              miniPlayerAccent = Color(0xFFE2E8F0),
              miniPlayerOnAccent = Color(0xFF0F172A)
          )
        } else {
          AccentColorSpec(
              accent = Color(0xFF1E293B),
              accentHover = Color(0xFF0F172A),
              accentSoft = Color(0xFFEAEFF5),
              onAccent = Color.White,
              miniPlayerAccent = Color(0xFFE2E8F0),
              miniPlayerOnAccent = Color(0xFF0F172A)
          )
        }
  }
}

fun accentSwatchColor(palette: AccentPalette, darkTheme: Boolean): Color =
    resolveAccentColorSpec(darkTheme, palette).accent

fun accentOnSwatchColor(palette: AccentPalette, darkTheme: Boolean): Color =
    resolveAccentColorSpec(darkTheme, palette).onAccent

fun resolveExtendedColors(
    darkTheme: Boolean,
    accentPalette: AccentPalette = AccentPalette.COBALT,
    paperTone: PaperTone = PaperTone.DEFAULT
): BriefingExtendedColors {
  val surface = resolvePaperSurfaceSpec(darkTheme, paperTone)
  val accentSpec = resolveAccentColorSpec(darkTheme, accentPalette)
  val resolvedSoft =
      if (paperTone == PaperTone.DEFAULT) {
        accentSpec.accentSoft
      } else {
        accentSpec.accent
            .copy(alpha = if (darkTheme) 0.18f else 0.12f)
            .compositeOver(surface.surfaceSheet)
      }
  return BriefingExtendedColors(
      surfacePage = surface.surfacePage,
      surfaceSheet = surface.surfaceSheet,
      surfaceSubtle = surface.surfaceSubtle,
      inkPrimary = surface.inkPrimary,
      inkSecondary = surface.inkSecondary,
      inkMuted = surface.inkMuted,
      accent = accentSpec.accent,
      accentHover = accentSpec.accentHover,
      accentSoft = resolvedSoft,
      border = surface.border,
      borderStrong = surface.borderStrong,
      success = if (darkTheme) Color(0xFF4ADE80) else Color(0xFF15803D),
      successSoft = if (darkTheme) Color(0xFF132A1F) else Color(0xFFDCFCE7),
      warning = if (darkTheme) Color(0xFFFBBF24) else Color(0xFFB45309),
      miniPlayerSurface = surface.miniPlayerSurface,
      miniPlayerInk = surface.miniPlayerInk,
      miniPlayerMuted = surface.miniPlayerMuted,
      miniPlayerAccent = accentSpec.miniPlayerAccent,
      miniPlayerOnAccent = accentSpec.miniPlayerOnAccent,
      miniPlayerTrack = surface.miniPlayerTrack,
      isDark = darkTheme
  )
}

val LightExtendedColors =
    resolveExtendedColors(
        darkTheme = false,
        accentPalette = AccentPalette.COBALT,
        paperTone = PaperTone.DEFAULT
    )

val DarkExtendedColors =
    resolveExtendedColors(
        darkTheme = true,
        accentPalette = AccentPalette.COBALT,
        paperTone = PaperTone.DEFAULT
    )

val LocalBriefingColors = staticCompositionLocalOf { LightExtendedColors }

private fun buildMaterialColorScheme(
    darkTheme: Boolean,
    extended: BriefingExtendedColors,
    onAccent: Color
) =
    if (darkTheme) {
      darkColorScheme(
          primary = extended.accent,
          onPrimary = onAccent,
          primaryContainer = extended.accentSoft,
          onPrimaryContainer = extended.accentHover,
          secondary = extended.inkMuted,
          onSecondary = extended.surfacePage,
          secondaryContainer = extended.surfaceSubtle,
          onSecondaryContainer = extended.inkPrimary,
          background = extended.surfacePage,
          onBackground = extended.inkPrimary,
          surface = extended.surfaceSheet,
          onSurface = extended.inkPrimary,
          surfaceVariant = extended.surfaceSubtle,
          onSurfaceVariant = extended.inkSecondary,
          outline = extended.borderStrong,
          outlineVariant = extended.border
      )
    } else {
      lightColorScheme(
          primary = extended.accent,
          onPrimary = onAccent,
          primaryContainer = extended.accentSoft,
          onPrimaryContainer = extended.accent,
          secondary = extended.inkSecondary,
          onSecondary = Color.White,
          secondaryContainer = extended.surfaceSubtle,
          onSecondaryContainer = extended.inkPrimary,
          background = extended.surfacePage,
          onBackground = extended.inkPrimary,
          surface = extended.surfaceSheet,
          onSurface = extended.inkPrimary,
          surfaceVariant = extended.surfaceSubtle,
          onSurfaceVariant = extended.inkSecondary,
          outline = extended.borderStrong,
          outlineVariant = extended.border
      )
    }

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
    accentPalette: AccentPalette = AccentPalette.COBALT,
    paperTone: PaperTone = PaperTone.DEFAULT,
    headlineFontStyle: HeadlineFontStyle = HeadlineFontStyle.SANS,
    content: @Composable () -> Unit
) {
  val darkTheme =
      when (themeMode) {
        ThemeMode.SYSTEM -> isSystemInDarkTheme()
        ThemeMode.LIGHT -> false
        ThemeMode.DARK -> true
      }
  val extendedColors = resolveExtendedColors(darkTheme, accentPalette, paperTone)
  val onAccent = resolveAccentColorSpec(darkTheme, accentPalette).onAccent
  val colorScheme = buildMaterialColorScheme(darkTheme, extendedColors, onAccent)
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
