package io.github.dndlr56.briefing

import io.github.dndlr56.briefing.data.remote.TranscriptParser
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class TranscriptParserTest {
  @Test
  fun parseTimedTranscriptJson_parsesMeasuredSegmentsAndTimingSource() {
    val raw =
        """
        {
          "version": 1,
          "channel": "deep_dive",
          "timing_source": "tts_parts",
          "duration_seconds": 120,
          "segments": [
            {
              "index": 0,
              "section": "오프닝",
              "speaker": "지수 (진행)",
              "speaker_slot": 1,
              "text": "안녕하세요 오늘 주제는 예측입니다.",
              "start_sec": 0.0,
              "end_sec": 45.5
            },
            {
              "index": 1,
              "section": "Chapter 1. 배경",
              "speaker": "현수 (해설)",
              "speaker_slot": 2,
              "text": "네, 확률 예측의 핵심을 짚어보겠습니다.",
              "start_sec": 45.8,
              "end_sec": 120.0
            }
          ]
        }
        """.trimIndent()

    val parsed = TranscriptParser.parseTimedTranscriptJson(raw)
    assertTrue(parsed.isMeasuredTiming)
    assertTrue(parsed.hasFullScript)
    assertEquals(2, parsed.segments.size)
    assertEquals("지수 (진행)", parsed.segments[0].speaker)
    assertEquals(2, parsed.segments[1].speakerSlot)
    assertEquals(0, TranscriptParser.findActiveSegmentIndex(parsed.segments, 20))
    assertEquals(1, TranscriptParser.findActiveSegmentIndex(parsed.segments, 60))
  }

  @Test
  fun parseDeepDiveHtmlTranscript_extractsSectionsAndSpeakers() {
    val html =
        """
        <html><body>
        <details class='transcript' id='sec-transcript'>
          <summary>전체 대화 대본</summary>
          <div class='transcript-body'>
            <h3>오프닝</h3>
            <p class='turn'><strong class='speaker'>지수 (진행)</strong> 첫 번째 인사입니다.</p>
            <p class='turn'><strong class='speaker s2'>현수 (해설)</strong> 두 번째 응답으로 조금 더 길게 설명합니다.</p>
            <h3>Chapter 1. 핵심 분석</h3>
            <p class='turn'><strong class='speaker'>지수 (진행)</strong> 구체적인 수치는 어떻게 되나요?</p>
          </div>
        </details>
        </body></html>
        """.trimIndent()

    val parsed = TranscriptParser.parseDeepDiveHtmlTranscript(html, durationSeconds = 300)
    assertFalse(parsed.isMeasuredTiming)
    assertTrue(parsed.hasFullScript)
    assertEquals(3, parsed.segments.size)
    assertEquals("오프닝", parsed.segments[0].section)
    assertEquals(1, parsed.segments[0].speakerSlot)
    assertEquals(2, parsed.segments[1].speakerSlot)
    assertEquals("Chapter 1. 핵심 분석", parsed.segments[2].section)
    assertEquals(0f, parsed.segments.first().startSec, 0.01f)
    assertEquals(300f, parsed.segments.last().endSec, 0.01f)
  }

  @Test
  fun parseMorningStoriesFromHtml_extractsNumberedStoriesForFollowAlong() {
    val html =
        """
        <p><strong>오늘의 요약</strong></p><hr/>
        <p><strong>1. [테크·AI] 엔비디아 상원 청문회 후폭풍</strong><br/><em>Title</em> (The Guardian)</p>
        <ul><li>수출 통제 관련 조사가 확대되고 있습니다.</li><li>이사회 소환도 예고됐습니다.</li></ul><p><a href="https://example.com/1">원문 기사 보기</a></p>
        <p><strong>2. [경제·투자] TSMC 미국 투자 확대</strong><br/><em>Title 2</em> (CNBC)</p>
        <ul><li>애리조나 팹 패키징 라인이 앞당겨졌습니다.</li></ul><p><a href="https://example.com/2">원문 기사 보기</a></p>
        """.trimIndent()

    val parsed = TranscriptParser.parseMorningStoriesFromHtml(html, durationSeconds = 600)
    assertFalse(parsed.isMeasuredTiming)
    assertFalse(parsed.hasFullScript)
    assertEquals(2, parsed.segments.size)
    assertEquals("기사 1", parsed.segments[0].section)
    assertEquals("테크·AI", parsed.segments[0].category)
    assertEquals("엔비디아 상원 청문회 후폭풍", parsed.segments[0].headline)
    assertTrue(parsed.segments[0].isSummaryStory)
    assertTrue(parsed.segments[0].text.contains("수출 통제"))
    assertEquals(600f, parsed.segments.last().endSec, 0.01f)
  }
}
