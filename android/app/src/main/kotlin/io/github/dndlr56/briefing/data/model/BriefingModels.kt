package io.github.dndlr56.briefing.data.model

enum class BriefingChannel(val label: String) {
  MORNING("모닝 브리핑"),
  DEEP_DIVE("Deep Dive")
}

enum class DeepDiveDomain(val id: String, val label: String) {
  ALL("all", "전체"),
  AI_TECH("ai_tech", "AI·기술"),
  SCIENCE_MIND("science_mind", "과학·뇌인지"),
  HEALTH_MEDICINE("health_medicine", "의학·건강"),
  ECON_GEOPOLITICS("econ_geopolitics", "경제·지정학"),
  HUMANITIES_SOCIETY("humanities_society", "인문·사회");

  companion object {
    fun fromId(id: String?): DeepDiveDomain =
        entries.firstOrNull { it.id == id } ?: ALL
  }
}

enum class ThemeMode(val label: String) {
  SYSTEM("시스템"),
  LIGHT("라이트"),
  DARK("다크")
}

enum class AccentPalette(val label: String) {
  COBALT("코발트"),
  FOREST("포레스트"),
  BURGUNDY("버건디"),
  AMBER("앰버"),
  MONO("모노")
}

enum class PaperTone(val label: String) {
  DEFAULT("기본"),
  WARM_PAPER("웜 페이퍼"),
  SEPIA("세피아")
}

enum class HeadlineFontStyle(val label: String) {
  SANS("산세리프"),
  SERIF("명조")
}

enum class ReaderFontScale(val label: String, val multiplier: Float) {
  NORMAL("보통", 1.0f),
  LARGE("크게", 1.15f),
  XLARGE("아주 크게", 1.3f)
}

enum class NotificationInterval(val label: String, val hours: Long) {
  EVERY_6H("6시간", 6L),
  EVERY_12H("12시간", 12L),
  DAILY("매일", 24L)
}

enum class DetailViewTab(val label: String) {
  SUMMARY("요약"),
  TRANSCRIPT("대본")
}

data class TranscriptSegment(
    val index: Int,
    val section: String = "",
    val speaker: String = "",
    val speakerSlot: Int = 1,
    val headline: String = "",
    val category: String = "",
    val text: String,
    val startSec: Float,
    val endSec: Float,
    val isSummaryStory: Boolean = false
)

data class ParsedTranscript(
    val segments: List<TranscriptSegment>,
    val isMeasuredTiming: Boolean,
    val hasFullScript: Boolean
)

data class Episode(
    val guid: String,
    val channel: BriefingChannel,
    val dateSlug: String,
    val title: String,
    val subtitle: String = "",
    val themeId: String = "",
    val themeLabel: String = "",
    val subSubjectKr: String = "",
    val dialogueCastSummary: String = "",
    val publishedIso: String = "",
    val mp3Url: String = "",
    val articleUrl: String = "",
    val transcriptUrl: String = "",
    val fileSizeBytes: Long = 0L,
    val durationSeconds: Int = 0,
    val summaryPlain: String = "",
    val descriptionHtml: String = "",
    val wosEditions: List<String> = emptyList(),
    val sourceUrls: List<String> = emptyList(),
    val playbackPositionSec: Int = 0,
    val isCompleted: Boolean = false,
    val isBookmarked: Boolean = false,
    val isDownloaded: Boolean = false,
    val localMp3Path: String = "",
    val localHtmlPath: String = "",
    val localTranscriptPath: String = "",
    val lastPlayedAt: Long = 0L
) {
  val progressFraction: Float
    get() = if (durationSeconds > 0) {
      (playbackPositionSec.toFloat() / durationSeconds.toFloat()).coerceIn(0f, 1f)
    } else {
      0f
    }

  val domain: DeepDiveDomain
    get() = DeepDiveDomain.fromId(themeId)
}
