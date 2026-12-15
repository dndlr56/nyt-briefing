package io.github.dndlr56.briefing.core

const val DEFAULT_BASE_URL = "https://dndlr56.github.io/nyt-briefing/"

fun normalizeBaseUrl(raw: String): String {
  val trimmed = raw.trim()
  if (trimmed.isEmpty()) return DEFAULT_BASE_URL
  val withScheme =
      if (trimmed.startsWith("http://", ignoreCase = true) ||
          trimmed.startsWith("https://", ignoreCase = true)) {
        trimmed
      } else {
        "https://$trimmed"
      }
  return if (withScheme.endsWith("/")) withScheme else "$withScheme/"
}

fun sanitizeGuidForFilename(guid: String): String {
  val sanitized = guid.replace(Regex("[^a-zA-Z0-9._-]"), "_").trim('_')
  return if (sanitized.isBlank()) "episode" else sanitized.take(120)
}

fun isEpisodeCompleted(positionSec: Int, durationSec: Int): Boolean {
  if (durationSec <= 0 || positionSec <= 0) return false
  val remaining = durationSec - positionSec
  val ratio = positionSec.toFloat() / durationSec.toFloat()
  return remaining <= 10 || ratio >= 0.97f
}

fun formatDisplayDate(dateSlug: String): String {
  val digits = dateSlug.filter { it.isDigit() }
  return if (digits.length == 8) {
    "${digits.substring(0, 4)}.${digits.substring(4, 6)}.${digits.substring(6, 8)}"
  } else {
    dateSlug.replace("-", ".")
  }
}
