package io.github.dndlr56.briefing.data.remote

import io.github.dndlr56.briefing.data.model.ParsedTranscript
import io.github.dndlr56.briefing.data.model.TranscriptSegment
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

object TranscriptParser {
  private val json = Json {
    ignoreUnknownKeys = true
    isLenient = true
    coerceInputValues = true
  }

  fun parseTimedTranscriptJson(rawJson: String): ParsedTranscript {
    if (rawJson.isBlank()) {
      return ParsedTranscript(emptyList(), isMeasuredTiming = false, hasFullScript = false)
    }
    val dto = json.decodeFromString<TimedTranscriptDto>(rawJson)
    val segments =
        dto.segments.mapIndexedNotNull { idx, item ->
          val text = item.text.trim()
          if (text.isEmpty()) return@mapIndexedNotNull null
          TranscriptSegment(
              index = idx,
              section = item.section.trim(),
              speaker = item.speaker.trim(),
              speakerSlot = item.speakerSlot.coerceIn(1, 3),
              headline = item.headline.trim(),
              category = item.category.trim(),
              text = text,
              startSec = item.startSec.coerceAtLeast(0f),
              endSec = item.endSec.coerceAtLeast(item.startSec),
              isSummaryStory = false
          )
        }
    return ParsedTranscript(
        segments = segments,
        isMeasuredTiming = dto.timingSource == "tts_parts",
        hasFullScript = segments.isNotEmpty()
    )
  }

  fun parseDeepDiveHtmlTranscript(html: String, durationSeconds: Int): ParsedTranscript {
    if (html.isBlank()) {
      return ParsedTranscript(emptyList(), isMeasuredTiming = false, hasFullScript = false)
    }
    val detailsMatch =
        Regex(
                "<details[^>]*class=['\"]transcript['\"][^>]*>(.*?)</details>",
                setOf(RegexOption.IGNORE_CASE, RegexOption.DOT_MATCHES_ALL)
            )
            .find(html)
            ?: return ParsedTranscript(emptyList(), isMeasuredTiming = false, hasFullScript = false)

    val block = detailsMatch.groupValues[1]
    val tokenRegex =
        Regex(
            "<h3[^>]*>(.*?)</h3>|<p\\s+class=['\"]turn['\"][^>]*>\\s*<strong\\s+class=['\"]([^'\"]*)['\"][^>]*>(.*?)</strong>\\s*(.*?)</p>",
            setOf(RegexOption.IGNORE_CASE, RegexOption.DOT_MATCHES_ALL)
        )

    var currentSection = ""
    val rawTurns = mutableListOf<RawSegment>()
    for (match in tokenRegex.findAll(block)) {
      val headingRaw = match.groupValues[1]
      if (headingRaw.isNotEmpty()) {
        currentSection = decodeHtmlEntities(stripTags(headingRaw)).trim()
        continue
      }
      val speakerClass = match.groupValues[2]
      val speakerRaw = match.groupValues[3]
      val textRaw = match.groupValues[4]
      val speaker = decodeHtmlEntities(stripTags(speakerRaw)).trim()
      val text = decodeHtmlEntities(stripTags(textRaw)).replace(Regex("\\s+"), " ").trim()
      if (text.isEmpty()) continue
      val slot =
          when {
            speakerClass.contains("s3") -> 3
            speakerClass.contains("s2") -> 2
            else -> 1
          }
      rawTurns +=
          RawSegment(
              section = currentSection,
              speaker = speaker,
              speakerSlot = slot,
              headline = "",
              category = "",
              text = text,
              isSummaryStory = false
          )
    }

    val timed = distributeEstimatedTimings(rawTurns, durationSeconds)
    return ParsedTranscript(
        segments = timed,
        isMeasuredTiming = false,
        hasFullScript = timed.isNotEmpty()
    )
  }

  fun parseMorningStoriesFromHtml(descriptionHtml: String, durationSeconds: Int): ParsedTranscript {
    if (descriptionHtml.isBlank()) {
      return ParsedTranscript(emptyList(), isMeasuredTiming = false, hasFullScript = false)
    }
    val storyRegex =
        Regex(
            "<p>\\s*<strong>(\\d+)\\.\\s*(?:\\[([^\\]]+)\\]\\s*)?(.*?)</strong>.*?</p>(?:\\s*<ul>(.*?)</ul>)?",
            setOf(RegexOption.IGNORE_CASE, RegexOption.DOT_MATCHES_ALL)
        )

    val rawStories = mutableListOf<RawSegment>()
    for (match in storyRegex.findAll(descriptionHtml)) {
      val num = match.groupValues[1].trim()
      val category = decodeHtmlEntities(stripTags(match.groupValues[2])).trim()
      val headline = decodeHtmlEntities(stripTags(match.groupValues[3])).trim()
      val ulBlock = match.groupValues[4]
      val bullets =
          Regex("<li[^>]*>(.*?)</li>", setOf(RegexOption.IGNORE_CASE, RegexOption.DOT_MATCHES_ALL))
              .findAll(ulBlock)
              .map { "• " + decodeHtmlEntities(stripTags(it.groupValues[1])).replace(Regex("\\s+"), " ").trim() }
              .filter { it.length > 2 }
              .toList()
      val bodyText = bullets.joinToString("\n").ifBlank { headline }
      rawStories +=
          RawSegment(
              section = "기사 $num",
              speaker = "앵커 요약",
              speakerSlot = 1,
              headline = headline,
              category = category,
              text = bodyText,
              isSummaryStory = true
          )
    }

    val timed = distributeEstimatedTimings(rawStories, durationSeconds)
    return ParsedTranscript(
        segments = timed,
        isMeasuredTiming = false,
        hasFullScript = false
    )
  }

  fun findActiveSegmentIndex(segments: List<TranscriptSegment>, positionSec: Int): Int {
    if (segments.isEmpty()) return -1
    val pos = positionSec.toFloat().coerceAtLeast(0f)
    val exact = segments.indexOfFirst { pos >= it.startSec && pos < it.endSec }
    if (exact >= 0) return exact
    if (pos < segments.first().startSec) return 0
    return segments.lastIndex
  }

  private fun distributeEstimatedTimings(
      rawItems: List<RawSegment>,
      durationSeconds: Int
  ): List<TranscriptSegment> {
    if (rawItems.isEmpty()) return emptyList()
    val totalDur = (if (durationSeconds > 0) durationSeconds else rawItems.size * 45).toFloat()
    val weights = rawItems.map { maxOf(20, it.text.length + it.headline.length) }
    val totalWeight = weights.sum().coerceAtLeast(1).toFloat()

    var cursor = 0f
    return rawItems.mapIndexed { idx, item ->
      val dur = totalDur * (weights[idx] / totalWeight)
      val start = cursor
      val end = if (idx == rawItems.lastIndex) totalDur else cursor + dur
      cursor = end
      TranscriptSegment(
          index = idx,
          section = item.section,
          speaker = item.speaker,
          speakerSlot = item.speakerSlot,
          headline = item.headline,
          category = item.category,
          text = item.text,
          startSec = start,
          endSec = end,
          isSummaryStory = item.isSummaryStory
      )
    }
  }

  private fun stripTags(raw: String): String = raw.replace(Regex("<[^>]+>"), " ")

  private fun decodeHtmlEntities(raw: String): String =
      raw.replace("&amp;", "&")
          .replace("&lt;", "<")
          .replace("&gt;", ">")
          .replace("&quot;", "\"")
          .replace("&#39;", "'")
          .replace("&#x27;", "'")
          .replace("&nbsp;", " ")
          .replace(Regex("&#(\\d+);")) { m ->
            m.groupValues[1].toIntOrNull()?.toChar()?.toString() ?: m.value
          }

  private data class RawSegment(
      val section: String,
      val speaker: String,
      val speakerSlot: Int,
      val headline: String,
      val category: String,
      val text: String,
      val isSummaryStory: Boolean
  )
}

@Serializable
private data class TimedTranscriptDto(
    val version: Int = 1,
    val channel: String = "",
    @SerialName("timing_source") val timingSource: String = "estimated",
    @SerialName("duration_seconds") val durationSeconds: Int = 0,
    val segments: List<TimedTranscriptSegmentDto> = emptyList()
)

@Serializable
private data class TimedTranscriptSegmentDto(
    val index: Int = 0,
    val section: String = "",
    val speaker: String = "",
    @SerialName("speaker_slot") val speakerSlot: Int = 1,
    val headline: String = "",
    val category: String = "",
    val text: String = "",
    @SerialName("start_sec") val startSec: Float = 0f,
    @SerialName("end_sec") val endSec: Float = 0f
)
