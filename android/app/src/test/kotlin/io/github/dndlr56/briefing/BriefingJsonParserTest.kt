package io.github.dndlr56.briefing

import io.github.dndlr56.briefing.data.model.BriefingChannel
import io.github.dndlr56.briefing.data.model.DeepDiveDomain
import io.github.dndlr56.briefing.data.remote.BriefingJsonParser
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class BriefingJsonParserTest {
  @Test
  fun normalizeBaseUrl_handlesWhitespaceTrailingSlashAndScheme() {
    assertEquals(
        "https://dndlr56.github.io/nyt-briefing/",
        BriefingJsonParser.normalizeBaseUrl("")
    )
    assertEquals(
        "https://dndlr56.github.io/nyt-briefing/",
        BriefingJsonParser.normalizeBaseUrl("   ")
    )
    assertEquals(
        "https://example.github.io/fork/",
        BriefingJsonParser.normalizeBaseUrl("  https://example.github.io/fork ")
    )
    assertEquals(
        "https://example.github.io/fork/",
        BriefingJsonParser.normalizeBaseUrl("example.github.io/fork/")
    )
  }

  @Test
  fun parseMorningEpisodes_parsesFieldsAndResolvesMp3Url() {
    val sampleJson =
        """
        [
          {
            "guid": "global-briefing-20261205-072532",
            "date_slug": "20261205",
            "title": "글로벌 모닝 브리핑 | 2026.12.05",
            "pub_date_rfc2822": "Sat, 05 Dec 2026 07:25:32 +0900",
            "published_iso": "2026-12-05T07:25:32+09:00",
            "mp3_filename": "global_briefing_20261205_072532.mp3",
            "file_size_bytes": 9615213,
            "duration_seconds": 801,
            "summary_plain": "오늘의 핵심 글로벌 이슈 요약",
            "description_html": "<p>상세 요약</p>",
            "extra_unknown_field": "ignored"
          }
        ]
        """.trimIndent()

    val result =
        BriefingJsonParser.parseMorningEpisodes(
            sampleJson,
            "https://dndlr56.github.io/nyt-briefing"
        )

    assertEquals(1, result.size)
    val ep = result.first()
    assertEquals("global-briefing-20261205-072532", ep.guid)
    assertEquals(BriefingChannel.MORNING, ep.channel)
    assertEquals("20261205", ep.dateSlug)
    assertEquals("글로벌 모닝 브리핑 | 2026.12.05", ep.title)
    assertEquals(
        "https://dndlr56.github.io/nyt-briefing/episodes/global_briefing_20261205_072532.mp3",
        ep.mp3Url
    )
    assertEquals(9615213L, ep.fileSizeBytes)
    assertEquals(801, ep.durationSeconds)
    assertEquals("오늘의 핵심 글로벌 이슈 요약", ep.summaryPlain)
  }

  @Test
  fun parseDeepDiveEpisodes_parsesMetadataWosAndUrls() {
    val sampleJson =
        """
        [
          {
            "guid": "deep-dive-2026-12-05-econ_geopolitics-192715",
            "date_slug": "2026-12-05",
            "theme_id": "econ_geopolitics",
            "theme_label": "🌐 경제·금융·지정학",
            "sub_subject_kr": "경제·의사결정·예측과학",
            "title": "[경제·금융·지정학] 예측의 이론과 실제 | 2026.12.05",
            "subtitle_kr": "예측 방법론의 이론적 토대와 실무 적용",
            "dialogue_cast_summary": "2인 대화",
            "published_iso": "2026-12-05T19:27:15+09:00",
            "article_filename": "2026-12-05_econ_geopolitics_forecasting-theory-and-practice.html",
            "mp3_filename": "deep_dive_2026-12-05_econ_geopolitics_192715.mp3",
            "file_size_bytes": 18400000,
            "duration_seconds": 1534,
            "source_urls": ["https://doi.org/10.1016/j.ijforecast.2021.11.001"],
            "wos_editions": ["SSCI"],
            "summary_plain": "예측 과학 리뷰 요약",
            "description_html": "<p>연구 노트</p>"
          }
        ]
        """.trimIndent()

    val result =
        BriefingJsonParser.parseDeepDiveEpisodes(
            sampleJson,
            "https://dndlr56.github.io/nyt-briefing/"
        )

    assertEquals(1, result.size)
    val ep = result.first()
    assertEquals(BriefingChannel.DEEP_DIVE, ep.channel)
    assertEquals(DeepDiveDomain.ECON_GEOPOLITICS, ep.domain)
    assertEquals("경제·의사결정·예측과학", ep.subSubjectKr)
    assertEquals("2인 대화", ep.dialogueCastSummary)
    assertEquals(listOf("SSCI"), ep.wosEditions)
    assertEquals(listOf("https://doi.org/10.1016/j.ijforecast.2021.11.001"), ep.sourceUrls)
    assertEquals(
        "https://dndlr56.github.io/nyt-briefing/deep/episodes/deep_dive_2026-12-05_econ_geopolitics_192715.mp3",
        ep.mp3Url
    )
    assertEquals(
        "https://dndlr56.github.io/nyt-briefing/deep/posts/2026-12-05_econ_geopolitics_forecasting-theory-and-practice.html",
        ep.articleUrl
    )
  }

  @Test
  fun parseEpisodes_toleratesMissingOptionalFieldsAndEmptyInput() {
    assertTrue(BriefingJsonParser.parseMorningEpisodes("").isEmpty())
    assertTrue(BriefingJsonParser.parseDeepDiveEpisodes("[]").isEmpty())

    val minimalJson =
        """
        [
          {
            "guid": "deep-minimal",
            "title": "최소 메타데이터 테스트"
          },
          {
            "guid": "",
            "title": "제목만 있고 GUID 없음"
          }
        ]
        """.trimIndent()

    val parsed = BriefingJsonParser.parseDeepDiveEpisodes(minimalJson)
    assertEquals(1, parsed.size)
    assertEquals("deep-minimal", parsed.first().guid)
    assertEquals("https://dndlr56.github.io/nyt-briefing/deep/", parsed.first().articleUrl)
    assertEquals("", parsed.first().mp3Url)
  }
}
