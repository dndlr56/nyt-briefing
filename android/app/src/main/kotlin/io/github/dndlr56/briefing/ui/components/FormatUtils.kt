package io.github.dndlr56.briefing.ui.components

import java.util.Locale

fun formatDuration(seconds: Int): String {
  if (seconds <= 0) return "0:00"
  val hours = seconds / 3600
  val mins = (seconds % 3600) / 60
  val secs = seconds % 60
  return if (hours > 0) {
    String.format(Locale.US, "%d:%02d:%02d", hours, mins, secs)
  } else {
    String.format(Locale.US, "%d:%02d", mins, secs)
  }
}

fun formatDurationMinutes(seconds: Int): String {
  if (seconds <= 0) return "0분"
  val mins = (seconds + 30) / 60
  return "${mins.coerceAtLeast(1)}분"
}

fun formatFileSize(bytes: Long): String {
  if (bytes <= 0L) return ""
  val mb = bytes / (1024.0 * 1024.0)
  return String.format(Locale.US, "%.1f MB", mb)
}

fun formatDisplayDate(dateSlug: String): String {
  val digits = dateSlug.filter { it.isDigit() }
  return if (digits.length == 8) {
    "${digits.substring(0, 4)}.${digits.substring(4, 6)}.${digits.substring(6, 8)}"
  } else {
    dateSlug.replace("-", ".")
  }
}

fun stripHtmlForPreview(html: String): String {
  if (html.isBlank()) return ""
  return html
      .replace(Regex("<br\\s*/?>", RegexOption.IGNORE_CASE), "\n")
      .replace(Regex("</p>|</li>|</h[1-6]>|</div>", RegexOption.IGNORE_CASE), "\n\n")
      .replace(Regex("<li[^>]*>", RegexOption.IGNORE_CASE), "• ")
      .replace(Regex("<[^>]+>"), "")
      .replace("&amp;", "&")
      .replace("&lt;", "<")
      .replace("&gt;", ">")
      .replace("&quot;", "\"")
      .replace("&#39;", "'")
      .replace("&nbsp;", " ")
      .replace(Regex("\n{3,}"), "\n\n")
      .trim()
}
