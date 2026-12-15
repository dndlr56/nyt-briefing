package io.github.dndlr56.briefing.data.local

import android.content.Context
import android.content.SharedPreferences
import io.github.dndlr56.briefing.core.DEFAULT_BASE_URL
import io.github.dndlr56.briefing.core.normalizeBaseUrl
import io.github.dndlr56.briefing.data.model.AccentPalette
import io.github.dndlr56.briefing.data.model.HeadlineFontStyle
import io.github.dndlr56.briefing.data.model.PaperTone
import io.github.dndlr56.briefing.data.model.ReaderFontScale
import io.github.dndlr56.briefing.data.model.ThemeMode
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

data class AppSettings(
    val baseUrl: String = DEFAULT_BASE_URL,
    val themeMode: ThemeMode = ThemeMode.SYSTEM,
    val accentPalette: AccentPalette = AccentPalette.COBALT,
    val paperTone: PaperTone = PaperTone.DEFAULT,
    val headlineFontStyle: HeadlineFontStyle = HeadlineFontStyle.SANS,
    val readerFontScale: ReaderFontScale = ReaderFontScale.NORMAL,
    val notificationsEnabled: Boolean = true,
    val playbackSpeed: Float = 1.0f,
    val lastNotifiedMorningGuid: String = "",
    val lastMorningDateSlug: String = "",
    val lastNotifiedDeepGuid: String = "",
    val lastDeepDateSlug: String = "",
    val hasSeenOnboarding: Boolean = false,
    val dismissedUpdateTag: String = ""
)

interface SettingsStoreApi {
  val settings: StateFlow<AppSettings>

  fun current(): AppSettings

  fun setBaseUrl(rawUrl: String): String

  fun setThemeMode(mode: ThemeMode)

  fun setAccentPalette(palette: AccentPalette)

  fun setPaperTone(tone: PaperTone)

  fun setHeadlineFontStyle(style: HeadlineFontStyle)

  fun setReaderFontScale(scale: ReaderFontScale)

  fun setNotificationsEnabled(enabled: Boolean)

  fun setPlaybackSpeed(speed: Float)

  fun updateLastNotifiedEpisodes(
      morningGuid: String? = null,
      morningDateSlug: String? = null,
      deepGuid: String? = null,
      deepDateSlug: String? = null
  )

  fun setHasSeenOnboarding(seen: Boolean)

  fun setDismissedUpdateTag(tag: String)
}

class SettingsStore(context: Context) : SettingsStoreApi {
  private val prefs: SharedPreferences =
      context.applicationContext.getSharedPreferences("briefing_settings", Context.MODE_PRIVATE)

  private val _settings = MutableStateFlow(readFromPrefs())
  override val settings: StateFlow<AppSettings> = _settings.asStateFlow()

  private fun readFromPrefs(): AppSettings {
    val baseUrl =
        normalizeBaseUrl(
            prefs.getString(KEY_BASE_URL, DEFAULT_BASE_URL)
                ?: DEFAULT_BASE_URL
        )
    val themeMode =
        enumValueOrDefault(prefs.getString(KEY_THEME_MODE, null), ThemeMode.SYSTEM)
    val accentPalette =
        enumValueOrDefault(prefs.getString(KEY_ACCENT_PALETTE, null), AccentPalette.COBALT)
    val paperTone =
        enumValueOrDefault(prefs.getString(KEY_PAPER_TONE, null), PaperTone.DEFAULT)
    val headlineFont =
        enumValueOrDefault(prefs.getString(KEY_HEADLINE_FONT, null), HeadlineFontStyle.SANS)
    val readerScale =
        enumValueOrDefault(prefs.getString(KEY_FONT_SCALE, null), ReaderFontScale.NORMAL)
    val notificationsEnabled = prefs.getBoolean(KEY_NOTIFICATIONS_ENABLED, true)
    val playbackSpeed = prefs.getFloat(KEY_PLAYBACK_SPEED, 1.0f).coerceIn(0.8f, 2.0f)
    val lastMorning = prefs.getString(KEY_LAST_MORNING_GUID, "").orEmpty()
    val lastMorningDateSlug = prefs.getString(KEY_LAST_MORNING_DATE_SLUG, "").orEmpty()
    val lastDeep = prefs.getString(KEY_LAST_DEEP_GUID, "").orEmpty()
    val lastDeepDateSlug = prefs.getString(KEY_LAST_DEEP_DATE_SLUG, "").orEmpty()
    val hasSeenOnboarding = prefs.getBoolean(KEY_HAS_SEEN_ONBOARDING, false)
    val dismissedUpdateTag = prefs.getString(KEY_DISMISSED_UPDATE_TAG, "").orEmpty()
    return AppSettings(
        baseUrl = baseUrl,
        themeMode = themeMode,
        accentPalette = accentPalette,
        paperTone = paperTone,
        headlineFontStyle = headlineFont,
        readerFontScale = readerScale,
        notificationsEnabled = notificationsEnabled,
        playbackSpeed = playbackSpeed,
        lastNotifiedMorningGuid = lastMorning,
        lastMorningDateSlug = lastMorningDateSlug,
        lastNotifiedDeepGuid = lastDeep,
        lastDeepDateSlug = lastDeepDateSlug,
        hasSeenOnboarding = hasSeenOnboarding,
        dismissedUpdateTag = dismissedUpdateTag
    )
  }

  override fun setBaseUrl(rawUrl: String): String {
    val normalized = normalizeBaseUrl(rawUrl)
    prefs.edit().putString(KEY_BASE_URL, normalized).apply()
    _settings.value = readFromPrefs()
    return normalized
  }

  override fun setThemeMode(mode: ThemeMode) {
    prefs.edit().putString(KEY_THEME_MODE, mode.name).apply()
    _settings.value = readFromPrefs()
  }

  override fun setAccentPalette(palette: AccentPalette) {
    prefs.edit().putString(KEY_ACCENT_PALETTE, palette.name).apply()
    _settings.value = readFromPrefs()
  }

  override fun setPaperTone(tone: PaperTone) {
    prefs.edit().putString(KEY_PAPER_TONE, tone.name).apply()
    _settings.value = readFromPrefs()
  }

  override fun setHeadlineFontStyle(style: HeadlineFontStyle) {
    prefs.edit().putString(KEY_HEADLINE_FONT, style.name).apply()
    _settings.value = readFromPrefs()
  }

  override fun setReaderFontScale(scale: ReaderFontScale) {
    prefs.edit().putString(KEY_FONT_SCALE, scale.name).apply()
    _settings.value = readFromPrefs()
  }

  override fun setNotificationsEnabled(enabled: Boolean) {
    prefs.edit().putBoolean(KEY_NOTIFICATIONS_ENABLED, enabled).apply()
    _settings.value = readFromPrefs()
  }

  override fun setPlaybackSpeed(speed: Float) {
    prefs.edit().putFloat(KEY_PLAYBACK_SPEED, speed).apply()
    _settings.value = readFromPrefs()
  }

  override fun updateLastNotifiedEpisodes(
      morningGuid: String?,
      morningDateSlug: String?,
      deepGuid: String?,
      deepDateSlug: String?
  ) {
    val editor = prefs.edit()
    if (!morningGuid.isNullOrBlank()) {
      editor.putString(KEY_LAST_MORNING_GUID, morningGuid)
    }
    if (!morningDateSlug.isNullOrBlank()) {
      editor.putString(KEY_LAST_MORNING_DATE_SLUG, morningDateSlug)
    }
    if (!deepGuid.isNullOrBlank()) {
      editor.putString(KEY_LAST_DEEP_GUID, deepGuid)
    }
    if (!deepDateSlug.isNullOrBlank()) {
      editor.putString(KEY_LAST_DEEP_DATE_SLUG, deepDateSlug)
    }
    editor.apply()
    _settings.value = readFromPrefs()
  }

  override fun setHasSeenOnboarding(seen: Boolean) {
    prefs.edit().putBoolean(KEY_HAS_SEEN_ONBOARDING, seen).apply()
    _settings.value = readFromPrefs()
  }

  override fun setDismissedUpdateTag(tag: String) {
    prefs.edit().putString(KEY_DISMISSED_UPDATE_TAG, tag).apply()
    _settings.value = readFromPrefs()
  }

  override fun current(): AppSettings = readFromPrefs()

  private inline fun <reified T : Enum<T>> enumValueOrDefault(raw: String?, default: T): T {
    if (raw.isNullOrBlank()) return default
    return enumValues<T>().firstOrNull { it.name == raw } ?: default
  }

  companion object {
    private const val KEY_BASE_URL = "base_url"
    private const val KEY_THEME_MODE = "theme_mode"
    private const val KEY_ACCENT_PALETTE = "accent_palette"
    private const val KEY_PAPER_TONE = "paper_tone"
    private const val KEY_HEADLINE_FONT = "headline_font_style"
    private const val KEY_FONT_SCALE = "reader_font_scale"
    private const val KEY_NOTIFICATIONS_ENABLED = "notifications_enabled"
    private const val KEY_PLAYBACK_SPEED = "playback_speed"
    private const val KEY_LAST_MORNING_GUID = "last_morning_guid"
    private const val KEY_LAST_MORNING_DATE_SLUG = "last_morning_date_slug"
    private const val KEY_LAST_DEEP_GUID = "last_deep_guid"
    private const val KEY_LAST_DEEP_DATE_SLUG = "last_deep_date_slug"
    private const val KEY_HAS_SEEN_ONBOARDING = "has_seen_onboarding"
    private const val KEY_DISMISSED_UPDATE_TAG = "dismissed_update_tag"
  }
}
