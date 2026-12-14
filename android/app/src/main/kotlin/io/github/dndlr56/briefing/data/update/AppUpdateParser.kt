package io.github.dndlr56.briefing.data.update

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

data class AppUpdateRelease(
    val tagName: String,
    val versionName: String,
    val title: String,
    val highlights: List<String>,
    val rawNotes: String,
    val apkUrl: String,
    val apkFileName: String,
    val apkSizeBytes: Long,
    val checksumUrl: String,
    val htmlUrl: String
)

object AppUpdateParser {
  const val DEFAULT_GITHUB_REPO = "dndlr56/nyt-briefing"

  private val json = Json {
    ignoreUnknownKeys = true
    isLenient = true
    coerceInputValues = true
  }

  private val bulletPrefixRegex = Regex("^([-*•]|\\d+[.)])\\s+")
  private val markdownLinkRegex = Regex("\\[([^\\]]+)]\\([^)]+\\)")
  private val boldAsteriskRegex = Regex("\\*\\*(.+?)\\*\\*")
  private val boldUnderscoreRegex = Regex("__(.+?)__")
  private val inlineCodeRegex = Regex("`([^`]+)`")
  private val shaLineRegex = Regex("^([0-9a-fA-F]{64})\\s+\\*?(.+)$")

  fun normalizeVersion(raw: String): String {
    return raw.trim().removePrefix("v").removePrefix("V")
  }

  fun isNewerVersion(installedVersion: String, latestTagOrVersion: String): Boolean {
    val installedParts = parseVersionParts(installedVersion)
    val latestParts = parseVersionParts(latestTagOrVersion)
    if (latestParts.isEmpty()) return false
    val maxLen = maxOf(installedParts.size, latestParts.size)
    for (idx in 0 until maxLen) {
      val inst = installedParts.getOrElse(idx) { 0 }
      val lat = latestParts.getOrElse(idx) { 0 }
      if (lat != inst) {
        return lat > inst
      }
    }
    return false
  }

  fun parseLatestRelease(rawJson: String): AppUpdateRelease? {
    if (rawJson.isBlank()) return null
    val dto = runCatching { json.decodeFromString<GitHubReleaseDto>(rawJson) }.getOrNull() ?: return null
    if (dto.draft || dto.prerelease || dto.tagName.isBlank()) return null

    val apkAssets = dto.assets.filter { it.name.trim().endsWith(".apk", ignoreCase = true) }
    val selectedApk =
        apkAssets.firstOrNull { it.name.trim().startsWith("Briefing", ignoreCase = true) }
            ?: apkAssets.firstOrNull()
            ?: return null
    if (selectedApk.downloadUrl.isBlank()) return null

    val checksumAsset =
        dto.assets.firstOrNull { it.name.trim().equals("SHA256SUMS.txt", ignoreCase = true) }

    val cleanVersion = normalizeVersion(dto.tagName)
    val rawNotes = dto.body.trim()

    return AppUpdateRelease(
        tagName = dto.tagName.trim(),
        versionName = cleanVersion,
        title = dto.name.trim().ifBlank { "Briefing ${dto.tagName.trim()}" },
        highlights = parseReleaseHighlights(rawNotes),
        rawNotes = rawNotes,
        apkUrl = selectedApk.downloadUrl.trim(),
        apkFileName = selectedApk.name.trim(),
        apkSizeBytes = selectedApk.size.coerceAtLeast(0L),
        checksumUrl = checksumAsset?.downloadUrl?.trim().orEmpty(),
        htmlUrl = dto.htmlUrl.trim()
    )
  }

  fun parseReleaseHighlights(rawBody: String): List<String> {
    if (rawBody.isBlank()) return emptyList()
    val results = mutableListOf<String>()
    for (rawLine in rawBody.lineSequence()) {
      val trimmed = rawLine.trim()
      if (trimmed.isEmpty()) continue
      if (trimmed.startsWith("#")) continue
      if (trimmed.startsWith("**Full Changelog**", ignoreCase = true) ||
          trimmed.startsWith("Full Changelog:", ignoreCase = true)) {
        continue
      }

      var line = trimmed.replace(bulletPrefixRegex, "")
      line = line.replace(markdownLinkRegex, "$1")
      line = line.replace(boldAsteriskRegex, "$1")
      line = line.replace(boldUnderscoreRegex, "$1")
      line = line.replace(inlineCodeRegex, "$1")
      line = line.replace(Regex("\\s+"), " ").trim()

      if (line.isNotBlank()) {
        results += line
      }
      if (results.size >= 12) break
    }
    return results
  }

  fun extractSha256ForFile(checksumText: String, fileName: String): String? {
    if (checksumText.isBlank()) return null
    val targetName = fileName.trim().substringAfterLast('/')
    val validEntries =
        checksumText.lineSequence()
            .mapNotNull { line ->
              val match = shaLineRegex.matchEntire(line.trim()) ?: return@mapNotNull null
              val hash = match.groupValues[1].lowercase()
              val entryFile = match.groupValues[2].trim().substringAfterLast('/')
              hash to entryFile
            }
            .toList()

    val exact = validEntries.firstOrNull { (_, entry) -> entry.equals(targetName, ignoreCase = true) }
    if (exact != null) return exact.first
    if (validEntries.size == 1 && targetName.isNotBlank()) {
      return validEntries.first().first
    }
    return null
  }

  private fun parseVersionParts(raw: String): List<Int> {
    val clean = normalizeVersion(raw).substringBefore('-').substringBefore('+')
    if (clean.isBlank()) return emptyList()
    return clean.split('.').map { part ->
      part.takeWhile { it.isDigit() }.toIntOrNull() ?: 0
    }
  }
}

@Serializable
private data class GitHubReleaseDto(
    @SerialName("tag_name") val tagName: String = "",
    val name: String = "",
    val body: String = "",
    @SerialName("html_url") val htmlUrl: String = "",
    val draft: Boolean = false,
    val prerelease: Boolean = false,
    val assets: List<GitHubReleaseAssetDto> = emptyList()
)

@Serializable
private data class GitHubReleaseAssetDto(
    val name: String = "",
    val size: Long = 0L,
    @SerialName("browser_download_url") val downloadUrl: String = ""
)
