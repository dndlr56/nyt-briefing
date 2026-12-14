package io.github.dndlr56.briefing.data.remote

import io.github.dndlr56.briefing.data.model.BriefingChannel
import io.github.dndlr56.briefing.data.model.Episode
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

object BriefingJsonParser {
  const val DEFAULT_BASE_URL = "https://dndlr56.github.io/nyt-briefing/"

  private val json = Json {
    ignoreUnknownKeys = true
    isLenient = true
    coerceInputValues = true
  }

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

  fun parseMorningEpisodes(rawJson: String, baseUrl: String = DEFAULT_BASE_URL): List<Episode> {
    if (rawJson.isBlank()) return emptyList()
    val normalizedBase = normalizeBaseUrl(baseUrl)
    val items = json.decodeFromString<List<MorningMetadataDto>>(rawJson)
    return items.mapNotNull { dto ->
      val guid = dto.guid.trim()
      val title = dto.title.trim()
      if (guid.isEmpty() || title.isEmpty()) return@mapNotNull null
      val mp3Url =
          if (dto.mp3Filename.isNotBlank()) {
            "${normalizedBase}episodes/${dto.mp3Filename.trimStart('/')}"
          } else {
            ""
          }
      val transcriptUrl =
          if (dto.transcriptFilename.isNotBlank()) {
            "${normalizedBase}episodes/transcripts/${dto.transcriptFilename.trimStart('/')}"
          } else {
            ""
          }
      Episode(
          guid = guid,
          channel = BriefingChannel.MORNING,
          dateSlug = dto.dateSlug.trim(),
          title = title,
          publishedIso = dto.publishedIso.trim(),
          mp3Url = mp3Url,
          articleUrl = normalizedBase,
          transcriptUrl = transcriptUrl,
          fileSizeBytes = dto.fileSizeBytes,
          durationSeconds = dto.durationSeconds,
          summaryPlain = dto.summaryPlain.trim(),
          descriptionHtml = dto.descriptionHtml
      )
    }
  }

  fun parseDeepDiveEpisodes(rawJson: String, baseUrl: String = DEFAULT_BASE_URL): List<Episode> {
    if (rawJson.isBlank()) return emptyList()
    val normalizedBase = normalizeBaseUrl(baseUrl)
    val items = json.decodeFromString<List<DeepDiveMetadataDto>>(rawJson)
    return items.mapNotNull { dto ->
      val guid = dto.guid.trim()
      val title = dto.title.trim()
      if (guid.isEmpty() || title.isEmpty()) return@mapNotNull null
      val mp3Url =
          if (dto.mp3Filename.isNotBlank()) {
            "${normalizedBase}deep/episodes/${dto.mp3Filename.trimStart('/')}"
          } else {
            ""
          }
      val articleUrl =
          if (dto.articleFilename.isNotBlank()) {
            "${normalizedBase}deep/posts/${dto.articleFilename.trimStart('/')}"
          } else {
            "${normalizedBase}deep/"
          }
      val transcriptUrl =
          if (dto.transcriptFilename.isNotBlank()) {
            "${normalizedBase}deep/episodes/transcripts/${dto.transcriptFilename.trimStart('/')}"
          } else {
            ""
          }
      Episode(
          guid = guid,
          channel = BriefingChannel.DEEP_DIVE,
          dateSlug = dto.dateSlug.trim(),
          title = title,
          subtitle = dto.subtitleKr.trim(),
          themeId = dto.themeId.trim(),
          themeLabel = dto.themeLabel.trim(),
          subSubjectKr = dto.subSubjectKr.trim(),
          dialogueCastSummary = dto.dialogueCastSummary.trim(),
          publishedIso = dto.publishedIso.trim(),
          mp3Url = mp3Url,
          articleUrl = articleUrl,
          transcriptUrl = transcriptUrl,
          fileSizeBytes = dto.fileSizeBytes,
          durationSeconds = dto.durationSeconds,
          summaryPlain = dto.summaryPlain.trim(),
          descriptionHtml = dto.descriptionHtml,
          wosEditions = dto.wosEditions.filter { it.isNotBlank() },
          sourceUrls = dto.sourceUrls.filter { it.isNotBlank() }
      )
    }
  }
}

@Serializable
private data class MorningMetadataDto(
    val guid: String = "",
    @SerialName("date_slug") val dateSlug: String = "",
    val title: String = "",
    @SerialName("pub_date_rfc2822") val pubDateRfc2822: String = "",
    @SerialName("published_iso") val publishedIso: String = "",
    @SerialName("mp3_filename") val mp3Filename: String = "",
    @SerialName("transcript_filename") val transcriptFilename: String = "",
    @SerialName("file_size_bytes") val fileSizeBytes: Long = 0L,
    @SerialName("duration_seconds") val durationSeconds: Int = 0,
    @SerialName("summary_plain") val summaryPlain: String = "",
    @SerialName("description_html") val descriptionHtml: String = ""
)

@Serializable
private data class DeepDiveMetadataDto(
    val guid: String = "",
    @SerialName("date_slug") val dateSlug: String = "",
    @SerialName("theme_id") val themeId: String = "",
    @SerialName("theme_label") val themeLabel: String = "",
    @SerialName("sub_subject_kr") val subSubjectKr: String = "",
    val title: String = "",
    @SerialName("subtitle_kr") val subtitleKr: String = "",
    @SerialName("dialogue_cast_summary") val dialogueCastSummary: String = "",
    @SerialName("pub_date_rfc2822") val pubDateRfc2822: String = "",
    @SerialName("published_iso") val publishedIso: String = "",
    @SerialName("article_filename") val articleFilename: String = "",
    @SerialName("mp3_filename") val mp3Filename: String = "",
    @SerialName("transcript_filename") val transcriptFilename: String = "",
    @SerialName("file_size_bytes") val fileSizeBytes: Long = 0L,
    @SerialName("duration_seconds") val durationSeconds: Int = 0,
    @SerialName("source_urls") val sourceUrls: List<String> = emptyList(),
    @SerialName("wos_editions") val wosEditions: List<String> = emptyList(),
    @SerialName("summary_plain") val summaryPlain: String = "",
    @SerialName("description_html") val descriptionHtml: String = ""
)
