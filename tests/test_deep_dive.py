"""Deep Dive Knowledge Briefing 단위 및 통합 테스트."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from deep_dive.drive_archiver import is_drive_configured
from deep_dive.models import (
    ChapterBlueprint,
    CurationDecision,
    CuratedPick,
    DeepDiveScript,
    DeepDiveStudyNote,
    DialogueCast,
    DialogueTurn,
    FetchedDocument,
    KeyQuote,
    SourceCandidate,
    SpeakerProfile,
    SummarySection,
    SummaryTableRow,
)
from deep_dive.notifier import build_deep_dive_telegram_message
from deep_dive.sources import _looks_paywalled, fetch_rss_candidates
from deep_dive.themes import resolve_theme_slot
from deep_dive.web_publisher import load_covered_urls_from_pages, publish_deep_dive


KST = timezone(timedelta(hours=9))


def _sample_cast() -> DialogueCast:
    return DialogueCast(
        format_type="host_and_expert",
        format_reason_kr="실험 근거와 인지 메커니즘을 문답식으로 명쾌하게 정리하기 위해 2인 구성을 선택했습니다.",
        speakers=[
            SpeakerProfile(
                speaker_id="S1",
                name_kr="지수",
                role_title_kr="사회자",
                perspective_kr="핵심 질문을 던지고 논의 흐름을 정리합니다.",
            ),
            SpeakerProfile(
                speaker_id="S2",
                name_kr="현수",
                role_title_kr="인지심리 패널",
                perspective_kr="원문의 실험 결과와 메커니즘을 충실히 해설합니다.",
            ),
        ],
    )


def _sample_note() -> DeepDiveStudyNote:
    return DeepDiveStudyNote(
        primary_theme_id="science_mind",
        episode_title_kr="메타인지와 인출 연습이 장기 기억을 강화하는 메커니즘",
        subtitle_kr="반복 읽기보다 능동적 인출이 지연 기억 유지에 효과적인 이유를 정리한 리뷰",
        tldr_bullets=[
            "인출 연습은 단순 재독 대비 1주 후 기억 유지율을 유의미하게 높인다.",
            "텍스트의 친숙함을 이해로 오인하는 착각이 비효율적 학습 전략 선택으로 이어진다.",
            "간격 복습과 결합할 때 장기 기억 공고화 효과가 가장 크게 나타났다.",
        ],
        overview_and_purpose_kr="이 리뷰는 수동적 반복 읽기와 능동적 인출 연습의 장기 기억 효과를 비교한 실험 연구들을 종합한다.",
        methodology_and_evidence_kr="다기관 무작위 대조 실험과 뇌영상 메타분석 결과를 종합해 지연 회상률과 전전두엽-해마 연결성을 비교했다.",
        body_sections=[
            SummarySection(
                heading_kr="단순 반복 읽기의 한계와 유창성 착각",
                content_kr="학습자는 본문을 여러 번 읽을 때 느껴지는 친숙함을 실제 이해로 오인하는 경향이 있다. 그러나 일주일 뒤 지연 시험에서는 단순 재독 집단의 회상률이 급격히 하락했다.",
            ),
            SummarySection(
                heading_kr="능동적 인출이 기억 흔적을 재구성하는 과정",
                content_kr="기억에서 정보를 스스로 꺼내는 과정 자체가 단서와 목표 정보 사이의 연결 경로를 강화한다. 특히 오답 직후 즉각적인 피드백이 제공될 때 오류 고착이 방지된다.",
            ),
            SummarySection(
                heading_kr="간격 복습과 난이도 조절의 상호작용",
                content_kr="인출 연습을 시간 간격을 두고 분산 배치할수록 단기 성취는 낮아 보여도 장기 유지율은 일관되게 상승했다.",
            ),
        ],
        summary_table=[
            SummaryTableRow(item="핵심 메커니즘", detail_kr="단순 재노출 대비 능동 인출 경로 강화"),
            SummaryTableRow(item="학습 당시 체감", detail_kr="재독은 수월하지만 인출은 인지적 부하가 큼"),
            SummaryTableRow(item="지연 회상 성과", detail_kr="7일 이상 지연 검사에서 인출 연습이 일관된 우위"),
        ],
        author_stated_limitations_kr=[
            "저자들은 분석 대상 실험 상당수가 단어·단문 과제여서 복합적 실전 문제 해결에 대한 장기 추적 연구가 더 필요하다고 밝혔다.",
        ],
        author_conclusions_kr=[
            "교육 현장에서는 단순 복습보다 저부담 형성 평가와 즉각 피드백을 결합하는 설계가 권장된다.",
            "학습자는 즉각적인 유창성보다 지연 인출 성공 여부를 기준으로 이해도를 점검해야 한다.",
        ],
        key_quotes=[
            KeyQuote(
                quote_original="Testing is not merely a neutral assessment of learning; it is a powerful engine of learning itself.",
                translation_kr="시험은 학습 결과를 단순히 측정하는 중립적 도구가 아니라, 학습 자체를 일으키는 강력한 엔진이다.",
                source_label="Sample Cognitive Science Review (2026)",
            ),
            KeyQuote(
                quote_original="Fluency during study often misleads learners into overestimating long-term retention.",
                translation_kr="공부할 때의 매끄러운 유창감은 학습자가 장기 기억 유지력을 과대평가하게 만든다.",
                source_label="Sample Cognitive Science Review (2026)",
            ),
        ],
        dialogue_cast=_sample_cast(),
        chapters=[
            ChapterBlueprint(chapter_number=1, title_kr="왜 열심히 읽어도 기억이 안 날까", focus_kr="유창성 착각과 수동 학습의 한계", key_points=["친숙함과 이해의 차이", "지연 시험 결과"]),
            ChapterBlueprint(chapter_number=2, title_kr="인출 연습의 신경 메커니즘", focus_kr="해마와 전전두엽의 재활성화", key_points=["인출 경로 강화", "피드백 효과"]),
            ChapterBlueprint(chapter_number=3, title_kr="실험 근거와 저자가 밝힌 한계", focus_kr="메타분석 결과와 연구 한계", key_points=["지연 회상 효과", "복합 과제 검증 필요"]),
            ChapterBlueprint(chapter_number=4, title_kr="원문의 결론과 교육적 제언", focus_kr="저자들이 제시한 실천 원칙", key_points=["형성 평가 활용", "간격 복습 결합"]),
        ],
    )


class DeepDivePipelineTests(unittest.TestCase):
    def test_weekday_theme_resolution(self) -> None:
        # 2026-11-23 is Monday
        expected = [
            (23, "ai_tech"),
            (24, "science_mind"),
            (25, "health_medicine"),
            (26, "econ_geopolitics"),
            (27, "humanities_society"),
            (28, "weekend_special"),
            (29, "weekend_special"),
        ]
        for day, expected_id in expected:
            dt = datetime(2026, 11, day, 8, 0, tzinfo=KST)
            slot = resolve_theme_slot("auto", now_kst=dt)
            self.assertEqual(slot.theme_id, expected_id)

        self.assertEqual(resolve_theme_slot("humanities_society").theme_id, "humanities_society")
        # 구형 'law_cases' 별칭 하위 호환 검증
        self.assertEqual(resolve_theme_slot("law_cases").theme_id, "humanities_society")
        with self.assertRaises(ValueError):
            resolve_theme_slot("unknown_theme")

    def test_paywall_detection(self) -> None:
        self.assertTrue(_looks_paywalled("Short snippet. Subscribe to continue reading."))
        long_text = "Academic full text paragraph. " * 200
        self.assertFalse(_looks_paywalled(long_text))

    def test_rss_parsing(self) -> None:
        sample_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
        <rss version="2.0"><channel><title>Test</title>
          <item>
            <title>Deep Learning &amp; Reasoning</title>
            <link>https://example.org/paper/1</link>
            <pubDate>Thu, 19 Nov 2026 08:00:00 GMT</pubDate>
            <description><![CDATA[<p>A comprehensive review of reasoning.</p>]]></description>
          </item>
        </channel></rss>"""

        class _FakeResp:
            content = sample_xml
            def raise_for_status(self) -> None:
                return None

        from deep_dive.themes import RssFeedSpec
        spec = RssFeedSpec(name="Test Journal", url="https://example.org/rss")
        with patch("deep_dive.sources.requests.get", return_value=_FakeResp()):
            items = fetch_rss_candidates(spec, theme_id="ai_tech")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].title, "Deep Learning & Reasoning")
        self.assertEqual(items[0].url, "https://example.org/paper/1")

    def test_web_publisher_and_notifier(self) -> None:
        theme = resolve_theme_slot("science_mind")
        note = _sample_note()
        decision = CurationDecision(
            mode="single_deep_dive",
            unifying_angle_kr="능동 인출의 기억 공고화 메커니즘",
            sub_subject_kr="학습·메타인지",
            picks=[CuratedPick(candidate_index=1, why_selected_kr="대표 메타분석 리뷰")],
        )
        doc = FetchedDocument(
            candidate=SourceCandidate(
                title="Retrieval Practice Review",
                url="https://pmc.ncbi.nlm.nih.gov/articles/PMC999999/",
                source_name="Trends in Cognitive Sciences (PMC OA)",
                theme_id="science_mind",
                published="2026-11",
                authors="Roediger H, Karpicke J",
            ),
            full_text="Full text body " * 300,
            text_source="pmc_xml",
        )
        script = DeepDiveScript(
            episode_title="[종합과학·뇌인지] 메타인지와 인출 연습 | 2026.11.24",
            cast=note.dialogue_cast,
            opening_turns=[
                DialogueTurn(speaker_id="S1", text="안녕하세요, 오늘의 딥다이브 브리핑을 시작합니다."),
                DialogueTurn(speaker_id="S2", text="반갑습니다. 오늘은 인출 연습 리뷰 논문을 자세히 살펴보겠습니다."),
            ],
            chapters=[
                (
                    "왜 읽어도 기억이 안 날까",
                    [
                        DialogueTurn(speaker_id="S1", text="반복해서 읽으면 공부가 잘 된 느낌인데 왜 시험에서는 막힐까요?"),
                        DialogueTurn(speaker_id="S2", text="원문에서는 이를 유창성 착각으로 설명합니다. 친숙함과 실제 인출 능력은 다릅니다."),
                    ],
                )
            ],
            closing_turns=[
                DialogueTurn(speaker_id="S1", text="오늘 내용 잘 정리됐습니다. 청취해 주셔서 감사합니다."),
                DialogueTurn(speaker_id="S2", text="다음 에피소드에서 다시 뵙겠습니다."),
            ],
        )

        dialogue_items = script.to_dialogue_items()
        self.assertEqual(len(dialogue_items), 6)
        self.assertTrue(dialogue_items[1][3])  # Opening 마지막 턴
        self.assertTrue(dialogue_items[3][3])  # Chapter 1 마지막 턴
        self.assertTrue(dialogue_items[5][3])  # Closing 마지막 턴

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            fake_mp3 = tmp_dir / "sample.mp3"
            fake_mp3.write_bytes(b"ID3" + b"\x00" * 128)
            deep_dir = tmp_dir / "deep"

            # 먼저 과거 weekend_special로 발행된 동일 원문이 있었다고 가정
            weekend_slot = resolve_theme_slot("weekend_special")
            old_pub = publish_deep_dive(
                deep_dir=deep_dir,
                base_url="https://dndlr56.github.io/nyt-briefing/deep",
                date_slug="2026-11-24",
                theme=weekend_slot,
                decision=decision,
                note=note,
                docs=[doc],
                script=None,
                mp3_path=None,
                duration_seconds=0,
            )
            self.assertTrue(old_pub.article_path.exists())

            # 같은 원문을 핵심 테마(science_mind) + 오디오로 재발행하면 기존 weekend_special 항목이 교체되어야 함
            pub = publish_deep_dive(
                deep_dir=deep_dir,
                base_url="https://dndlr56.github.io/nyt-briefing/deep",
                date_slug="2026-11-24",
                theme=theme,
                decision=decision,
                note=note,
                docs=[doc],
                script=script,
                mp3_path=fake_mp3,
                duration_seconds=1840,
            )

            self.assertTrue(pub.feed_path.exists())
            self.assertTrue(pub.article_path.exists())
            self.assertFalse(old_pub.article_path.exists())
            self.assertTrue((deep_dir / "index.html").exists())

            article_html = pub.article_path.read_text(encoding="utf-8")
            self.assertIn("Retrieval Practice", article_html)
            self.assertIn("지수 (사회자)", article_html)
            self.assertIn("현수 (인지심리 패널)", article_html)
            self.assertIn("2인 대화", article_html)

            index_html = (deep_dir / "index.html").read_text(encoding="utf-8")
            self.assertNotIn("data-theme='weekend_special'", index_html)
            self.assertIn("data-theme='science_mind'", index_html)
            self.assertIn("data-theme='health_medicine'", index_html)
            self.assertIn("<enclosure ", pub.feed_path.read_text(encoding="utf-8"))

            import json
            metadata = json.loads((deep_dir / "episodes" / "metadata.json").read_text(encoding="utf-8"))
            self.assertEqual(len(metadata), 1)
            self.assertEqual(metadata[0]["theme_id"], "science_mind")

            covered = load_covered_urls_from_pages(deep_dir)
            self.assertIn("https://pmc.ncbi.nlm.nih.gov/articles/PMC999999", covered)

            tg_msg = build_deep_dive_telegram_message(
                date_slug="2026-11-24",
                theme=theme,
                decision=decision,
                note=note,
                docs=[doc],
                published=pub,
                duration_seconds=1840,
            )
            self.assertIn("Deep Dive 브리핑", tg_msg)
            self.assertIn("2인 대화", tg_msg)
            self.assertIn(pub.article_url, tg_msg)

    def test_doc_lens_headings_and_markdown_only_drive_archiving(self) -> None:
        from unittest import mock
        from deep_dive.drive_archiver import archive_to_google_drive, render_study_note_markdown
        from deep_dive.models import resolve_section_headings

        law_headings = resolve_section_headings("law_and_cases")
        self.assertIn("쟁점", law_headings["sec1"])
        self.assertIn("법리", law_headings["sec2"])

        law_note = _sample_note().model_copy(
            update={"primary_theme_id": "humanities_society", "doc_lens": "law_and_cases", "tags": ["판례", "민법"]}
        )
        # 구형 'law_cases'가 들어와도 validator가 자동으로 'humanities_society'로 정규화하는지 검증
        legacy_note = DeepDiveStudyNote.model_validate(
            {**_sample_note().model_dump(), "primary_theme_id": "law_cases"}
        )
        self.assertEqual(legacy_note.primary_theme_id, "humanities_society")

        law_theme = resolve_theme_slot("humanities_society")
        decision = CurationDecision(
            mode="single_deep_dive",
            unifying_angle_kr="대법원 판시 법리 분석",
            sub_subject_kr="민사판례",
            picks=[CuratedPick(candidate_index=1, why_selected_kr="전원합의체")],
        )
        doc = FetchedDocument(
            candidate=SourceCandidate(
                title="대법원 2026다99999 판결",
                url="https://example.kr/scourt/99999",
                source_name="대한민국 대법원",
                theme_id="humanities_society",
            ),
            full_text="판결문 전문 " * 100,
            text_source="html",
        )
        md = render_study_note_markdown(
            date_slug="2026-11-27",
            theme=law_theme,
            decision=decision,
            note=law_note,
            docs=[doc],
        )
        self.assertIn('doc_lens: "law_and_cases"', md)
        self.assertIn('type: "legal"', md)
        self.assertIn("## 1. 사안의 배경 및 핵심 쟁점", md)
        self.assertIn("## 2. 관련 법리 및 판단 기준", md)

        # Drive 업로드 시 임시 Google Doc이나 요약 PDF를 만들지 않고 .md + _대본.md + full_text.txt만 업로드하는지 검증
        uploaded_mimes: list[tuple[str, str]] = []

        def _fake_upload(headers: dict, metadata: dict, content_bytes: bytes, content_mime: str) -> str:
            uploaded_mimes.append((str(metadata.get("name")), content_mime))
            return f"file_{len(uploaded_mimes)}"

        with (
            mock.patch("deep_dive.drive_archiver._get_auth_headers", return_value={"Authorization": "Bearer x"}),
            mock.patch("deep_dive.drive_archiver._find_or_create_folder", side_effect=["root1", "cat1", "day1"]),
            mock.patch("deep_dive.drive_archiver._upload_multipart_file", side_effect=_fake_upload),
            mock.patch("deep_dive.drive_archiver._find_or_create_master_sheet", return_value="sheet1"),
            mock.patch("deep_dive.drive_archiver._append_master_sheet_row") as mock_append,
        ):
            res = archive_to_google_drive(
                date_slug="2026-11-27",
                theme=law_theme,
                decision=decision,
                note=law_note,
                docs=[doc],
                script_markdown="# 대본 전문",
            )

        self.assertEqual(len(uploaded_mimes), 3)  # 요약.md, _대본.md, full_text.txt (요약 PDF 없음!)
        self.assertTrue(uploaded_mimes[0][0].endswith(".md"))
        self.assertTrue(uploaded_mimes[1][0].endswith("_대본.md"))
        self.assertEqual(uploaded_mimes[2][0], "full_text.txt")
        self.assertFalse(any(m == "application/pdf" for _, m in uploaded_mimes))
        self.assertFalse(any("google-apps.document" in m for _, m in uploaded_mimes))
        self.assertEqual(res.doc_url, "https://drive.google.com/file/d/file_1/view")
        mock_append.assert_called_once()

    def test_drive_configured_default_false(self) -> None:
        with patch.dict("os.environ", {}, clear=True):
            self.assertFalse(is_drive_configured())

    def test_lookback_filtering(self) -> None:
        from deep_dive.sources import _filter_by_lookback

        now = datetime(2026, 11, 20, 0, 0, tzinfo=timezone.utc)
        fresh = SourceCandidate(
            title="Fresh Paper",
            url="https://example.org/fresh",
            source_name="arXiv",
            theme_id="ai_tech",
            published="2026-11-15",
        )
        old = SourceCandidate(
            title="Old Paper",
            url="https://example.org/old",
            source_name="arXiv",
            theme_id="ai_tech",
            published="2026-09-01",
        )
        filtered = _filter_by_lookback([fresh, old], lookback_days=14, now_utc=now)
        self.assertEqual([c.title for c in filtered], ["Fresh Paper"])

        # 기간 내 결과가 없으면 안전 폴백으로 빈 리스트를 반환하지 않음
        fallback = _filter_by_lookback([old], lookback_days=14, now_utc=now)
        self.assertEqual([c.title for c in fallback], ["Old Paper"])

    def test_thinking_level_sanitization(self) -> None:
        from deep_dive.writer import sanitize_thinking_level

        # gemini-4-hydrogen은 minimal 미지원 -> low로 자동 보정
        self.assertEqual(sanitize_thinking_level("gemini-4-hydrogen", "minimal"), "low")
        self.assertEqual(sanitize_thinking_level("gemini-4-hydrogen", "high"), "high")
        self.assertEqual(sanitize_thinking_level("gemini-4-hydrogen", "xhigh"), "xhigh")
        # flash-lite는 minimal 허용, xhigh는 high로 보정
        self.assertEqual(sanitize_thinking_level("gemini-3.5-flash-lite", "minimal"), "minimal")
        self.assertEqual(sanitize_thinking_level("gemini-3.5-flash-lite", "xhigh"), "high")

    def test_openalex_candidate_parsing(self) -> None:
        from deep_dive.sources import fetch_openalex_candidates
        from deep_dive.themes import OpenAlexQuerySpec

        payload = {
            "results": [
                {
                    "display_name": "Metacognition and Retrieval Practice",
                    "publication_date": "2024-05-10",
                    "cited_by_count": 312,
                    "fwci": 8.45,
                    "is_retracted": False,
                    "doi": "https://doi.org/10.1016/j.tics.2024.01.001",
                    "citation_normalized_percentile": {
                        "value": 0.996,
                        "is_in_top_1_percent": True,
                        "is_in_top_10_percent": True,
                    },
                    "ids": {"pmcid": "https://pmc.ncbi.nlm.nih.gov/articles/PMC1234567/"},
                    "primary_location": {
                        "landing_page_url": "https://example.org/meta",
                        "source": {"display_name": "Trends in Cognitive Sciences"},
                    },
                    "best_oa_location": {
                        "pdf_url": "https://example.org/meta.pdf",
                        "landing_page_url": "https://example.org/meta",
                    },
                    "authorships": [{"author": {"display_name": "Jane Doe"}}],
                    "abstract_inverted_index": {"Retrieval": [0], "strengthens": [1], "memory.": [2]},
                }
            ]
        }

        class _FakeJsonResp:
            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict:
                return payload

        spec = OpenAlexQuerySpec(
            name="Test OA",
            search="metacognition",
            lookback_years=3,
            min_citations=50,
            prefer_top_10_percent=False,
        )
        with patch("deep_dive.sources.requests.get", return_value=_FakeJsonResp()):
            items = fetch_openalex_candidates(spec, theme_id="science_mind")

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].cited_by_count, 312)
        self.assertEqual(items[0].fwci, 8.45)
        self.assertEqual(items[0].top_percentile_label, "Top 1%")
        self.assertEqual(items[0].doi, "10.1016/j.tics.2024.01.001")
        self.assertEqual(items[0].pmc_id, "PMC1234567")
        self.assertEqual(items[0].abstract, "Retrieval strengthens memory.")

    def test_europe_pmc_and_semantic_scholar_and_core_fallback(self) -> None:
        from deep_dive.sources import (
            _fetch_core_fulltext_fallback,
            fetch_europe_pmc_candidates,
            fetch_semantic_scholar_candidates,
        )
        from deep_dive.themes import EuropePmcQuerySpec, SemanticScholarQuerySpec

        class _FakeResp:
            def __init__(self, data: dict) -> None:
                self._data = data

            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict:
                return self._data

        epmc_payload = {
            "resultList": {
                "result": [
                    {
                        "title": "Sleep Architecture and Memory Consolidation",
                        "pmcid": "PMC7654321",
                        "doi": "10.1038/s41591-024-0001",
                        "journalTitle": "Nature Medicine",
                        "firstPublicationDate": "2024-08-01",
                        "authorString": "Smith A, Lee B",
                        "abstractText": "<p>Comprehensive meta-analysis on slow-wave sleep.</p>",
                        "citedByCount": 185,
                    }
                ]
            }
        }
        epmc_spec = EuropePmcQuerySpec(name="EPMC", query="TITLE:sleep AND OPEN_ACCESS:y")
        with patch("deep_dive.sources.requests.get", return_value=_FakeResp(epmc_payload)):
            epmc_items = fetch_europe_pmc_candidates(epmc_spec, theme_id="health_medicine")
        self.assertEqual(len(epmc_items), 1)
        self.assertEqual(epmc_items[0].pmc_id, "PMC7654321")
        self.assertEqual(epmc_items[0].cited_by_count, 185)

        s2_payload = {
            "data": [
                {
                    "title": "Reasoning Limits in Frontier Models",
                    "url": "https://www.semanticscholar.org/paper/abc",
                    "publicationDate": "2025-02-15",
                    "venue": "NeurIPS",
                    "authors": [{"name": "Alice Kim"}],
                    "abstract": "Detailed empirical study.",
                    "citationCount": 210,
                    "influentialCitationCount": 47,
                    "openAccessPdf": {"url": "https://arxiv.org/pdf/2502.00001.pdf"},
                    "externalIds": {"DOI": "10.48550/arXiv.2502.00001", "ArXiv": "2502.00001"},
                    "tldr": {"text": "Frontier models struggle on compositional generalization."},
                }
            ]
        }
        s2_spec = SemanticScholarQuerySpec(name="S2", query="reasoning frontier models")
        with patch("deep_dive.sources.requests.get", return_value=_FakeResp(s2_payload)):
            s2_items = fetch_semantic_scholar_candidates(s2_spec, theme_id="ai_tech")
        self.assertEqual(len(s2_items), 1)
        self.assertEqual(s2_items[0].influential_citations, 47)
        self.assertIn("[TL;DR]", s2_items[0].abstract)

        core_payload = {
            "results": [
                {
                    "fullText": "Full institutional repository text body. " * 120,
                    "downloadUrl": "",
                }
            ]
        }
        cand = SourceCandidate(
            title="Behavioral Finance Study",
            url="https://example.org/paywalled",
            source_name="Journal of Finance",
            theme_id="econ_geopolitics",
            doi="10.1111/jofi.12345",
        )
        with patch.dict("os.environ", {"CORE_API_KEY": "test-core-key"}), patch(
            "deep_dive.sources.requests.get", return_value=_FakeResp(core_payload)
        ):
            recovered_text, _ = _fetch_core_fulltext_fallback(cand)
        self.assertGreater(len(recovered_text), 2400)

    def test_humanities_society_theme_and_hangul_threshold(self) -> None:
        from deep_dive.sources import _meets_min_length

        fri_slot = resolve_theme_slot("humanities_society")
        self.assertIn("인문", fri_slot.label_kr)
        self.assertEqual(fri_slot.theme_id, "humanities_society")
        self.assertIn("AHCI", fri_slot.preferred_wos_editions)
        self.assertIn("SSCI", fri_slot.preferred_wos_editions)
        self.assertGreaterEqual(len(fri_slot.openalex_queries), 3)
        self.assertGreaterEqual(len(fri_slot.semantic_scholar_queries), 2)
        self.assertTrue(any("worksinprogress.co" in r.url for r in fri_slot.rss_feeds))

        korean_article = "대한민국 대법원 전원합의체 판결의 법리적 의의와 헌법적 쟁점을 상세히 검토한다. " * 30
        self.assertTrue(_meets_min_length(korean_article, min_chars=2400))
        self.assertFalse(_meets_min_length("짧은 한국어 단신입니다.", min_chars=2400))

    def test_dialogue_wav_concat_distinct_paths(self) -> None:
        from audio_generator import _concat_dialogue_parts_to_mp3, _write_silence_wav

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            sample_wav = tmp_dir / "sample.wav"
            _write_silence_wav(sample_wav, 0.1)
            wav_bytes = sample_wav.read_bytes()
            out_mp3 = tmp_dir / "out.mp3"

            invoked_cmds: list[list[str]] = []

            class _OkProc:
                returncode = 0
                stderr = ""

            def _fake_run(cmd: list[str], **kwargs: object) -> _OkProc:
                invoked_cmds.append(list(cmd))
                out_path = Path(cmd[-1])
                out_path.write_bytes(b"FAKE_OUT")
                return _OkProc()

            with patch("audio_generator.subprocess.run", side_effect=_fake_run):
                _concat_dialogue_parts_to_mp3(
                    turn_audios=[(wav_bytes, False), (wav_bytes, True)],
                    output_mp3=out_mp3,
                    input_suffix=".wav",
                )

            # 앞선 2회 정규화 호출에서 입력 경로(-i)와 출력 경로(마지막 인자)가 달라야 함
            self.assertEqual(len(invoked_cmds), 3)
            for norm_cmd in invoked_cmds[:2]:
                in_path = norm_cmd[norm_cmd.index("-i") + 1]
                out_path = norm_cmd[-1]
                self.assertNotEqual(in_path, out_path)

    def test_gemini_client_pool_free_to_paid_failover(self) -> None:
        from types import SimpleNamespace
        from deep_dive.gemini_pool import GeminiClientPool
        from usage_tracker import RunUsageTracker

        pool = GeminiClientPool(
            free_api_key="free-key",
            paid_api_key="paid-key",
            mode="auto",
        )
        tracker = RunUsageTracker(api_tier="free")

        class _FakeInteractions:
            def __init__(self, fail_quota: bool) -> None:
                self.fail_quota = fail_quota
                self.calls = 0

            def create(self, **kwargs: object) -> object:
                self.calls += 1
                if self.fail_quota:
                    raise RuntimeError("429 RESOURCE_EXHAUSTED: GenerateRequestsPerDay free_tier limit reached")
                return SimpleNamespace(
                    output_text="ok",
                    usage={
                        "total_input_tokens": 1000,
                        "total_cached_tokens": 0,
                        "total_output_tokens": 500,
                        "total_thought_tokens": 0,
                        "total_tokens": 1500,
                    },
                )

        fake_free = SimpleNamespace(interactions=_FakeInteractions(fail_quota=True))
        fake_paid = SimpleNamespace(interactions=_FakeInteractions(fail_quota=False))
        pool._free_client = fake_free  # type: ignore[assignment]
        pool._paid_client = fake_paid  # type: ignore[assignment]

        # 1) 텍스트 호출이 무료 일일 한도 초과 시 즉시 유료 프로젝트로 전환
        _, tier1 = pool.create_interaction(
            model="gemini-4-hydrogen",
            stage="Stage 1",
            usage_tracker=tracker,
            input="hello",
        )
        self.assertEqual(tier1, "paid")
        self.assertEqual(pool.active_tier_for("gemini-4-hydrogen"), "paid")
        # TTS 그룹은 별도 할당량이므로 여전히 무료 티어 우선 유지
        self.assertEqual(pool.active_tier_for("gemini-3.8-flash-lite-tts"), "free")
        self.assertEqual(len(pool.failover_events), 1)
        self.assertGreater(tracker.actual_paid_usd(), 0.0)

        # 2) TTS는 무료 키로 성공 기록 시 mixed tier 리포트 검증
        fake_free.interactions.fail_quota = False
        _, tier2 = pool.create_interaction(
            model="gemini-3.8-flash-lite-tts",
            stage="TTS Part 1",
            usage_tracker=tracker,
            input="hello",
        )
        self.assertEqual(tier2, "free")
        self.assertTrue(tracker.is_mixed_tier)
        self.assertIn("free->paid", tracker.format_console_summary())

    def test_writer_batching_and_gemini_tts_grouping(self) -> None:
        from audio_generator import _group_dialogue_turns_for_gemini
        from deep_dive.writer import _build_section_batches, resolve_adaptive_target_minutes

        batches_20m = _build_section_batches(chapter_count=5, target_minutes=20)
        self.assertEqual(len(batches_20m), 2)
        self.assertEqual(batches_20m[0][0], "opening")
        self.assertEqual(batches_20m[-1][-1], "closing")
        self.assertEqual(sum(len(b) for b in batches_20m), 7)

        batches_30m = _build_section_batches(chapter_count=5, target_minutes=30)
        self.assertEqual(len(batches_30m), 3)
        self.assertEqual(sum(len(b) for b in batches_30m), 7)

        batches_50m = _build_section_batches(chapter_count=6, target_minutes=50)
        self.assertEqual(len(batches_50m), 3)
        self.assertEqual(sum(len(b) for b in batches_50m), 8)

        short_doc = FetchedDocument(
            candidate=SourceCandidate(title="Short", url="https://example.org/1", source_name="S", theme_id="ai_tech"),
            full_text="word " * 2000,
            text_source="html",
        )
        long_doc = FetchedDocument(
            candidate=SourceCandidate(title="Long", url="https://example.org/2", source_name="S", theme_id="health_medicine"),
            full_text="word " * 15000,
            text_source="pdf",
        )
        self.assertEqual(resolve_adaptive_target_minutes([short_doc], 0), 25)
        self.assertEqual(resolve_adaptive_target_minutes([short_doc, short_doc], 0), 35)
        self.assertEqual(resolve_adaptive_target_minutes([long_doc], 0), 45)
        self.assertEqual(resolve_adaptive_target_minutes([short_doc], 50), 50)

        # 9,600자 (40턴 x 240자) -> 5~6개 파트로 묶여 무료 티어 10 RPD 이하 유지
        sample_items = [
            (f"Chapter {(i // 8) + 1}", "S1" if i % 2 == 0 else "S2", "가" * 240, (i + 1) % 8 == 0)
            for i in range(40)
        ]
        grouped = _group_dialogue_turns_for_gemini(sample_items)
        self.assertLessEqual(len(grouped), 7)
        self.assertGreaterEqual(len(grouped), 4)
        self.assertEqual(sum(len(turns) for turns, _ in grouped), 40)

    def test_unified_root_feed_merges_news_and_deep_dive(self) -> None:
        import json
        from podcast_feed import rebuild_unified_root_feed

        with tempfile.TemporaryDirectory() as tmp:
            pages_dir = Path(tmp)
            (pages_dir / "episodes").mkdir(parents=True)
            (pages_dir / "deep" / "episodes").mkdir(parents=True)

            news_meta = [
                {
                    "guid": "global-briefing-2026-11-20-070000",
                    "title": "[모닝 브리핑] 글로벌 뉴스 | 2026.11.20",
                    "pub_date_rfc2822": "Fri, 20 Nov 2026 07:00:00 +0900",
                    "published_iso": "2026-11-20T07:00:00+09:00",
                    "mp3_filename": "global_briefing_2026-11-20_070000.mp3",
                    "file_size_bytes": 123456,
                    "duration_seconds": 600,
                    "summary_plain": "뉴스 요약",
                    "description_html": "<p>뉴스</p>",
                }
            ]
            deep_meta = [
                {
                    "guid": "deep-dive-2026-11-20-health_medicine-073000",
                    "title": "[의학·건강·장수] 랜싯 치매 보고서 | 2026.11.20",
                    "pub_date_rfc2822": "Fri, 20 Nov 2026 07:30:00 +0900",
                    "published_iso": "2026-11-20T07:30:00+09:00",
                    "article_filename": "2026-11-20_health_medicine_lancet.html",
                    "mp3_filename": "deep_dive_2026-11-20_health_medicine_073000.mp3",
                    "file_size_bytes": 654321,
                    "duration_seconds": 1500,
                    "summary_plain": "심층 요약",
                    "description_html": "<p>딥다이브</p>",
                }
            ]
            (pages_dir / "episodes" / "metadata.json").write_text(
                json.dumps(news_meta, ensure_ascii=False), encoding="utf-8"
            )
            (pages_dir / "deep" / "episodes" / "metadata.json").write_text(
                json.dumps(deep_meta, ensure_ascii=False), encoding="utf-8"
            )

            feed_path = rebuild_unified_root_feed(
                pages_dir=pages_dir,
                base_url="https://dndlr56.github.io/nyt-briefing",
            )
            xml_text = feed_path.read_text(encoding="utf-8")
            self.assertIn("https://dndlr56.github.io/nyt-briefing/episodes/global_briefing_2026-11-20_070000.mp3", xml_text)
            self.assertIn("https://dndlr56.github.io/nyt-briefing/deep/episodes/deep_dive_2026-11-20_health_medicine_073000.mp3", xml_text)
            self.assertIn("https://dndlr56.github.io/nyt-briefing/deep/posts/2026-11-20_health_medicine_lancet.html", xml_text)
            # 최신순: 07:30 Deep Dive가 07:00 뉴스보다 앞에 위치
            self.assertLess(
                xml_text.index("deep-dive-2026-11-20-health_medicine-073000"),
                xml_text.index("global-briefing-2026-11-20-070000"),
            )

    def test_openalex_mirror_priority_rss_fallback_and_curator_backups(self) -> None:
        from unittest import mock
        from deep_dive.curator import DEFAULT_CURATOR_MODEL
        from deep_dive.models import BackupPick, CuratedPick, CurationDecision
        from deep_dive.sources import _collect_openalex_oa_urls, fetch_rss_candidates
        from deep_dive.themes import RssFeedSpec

        # 1) Curator 기본 모델이 gemini-4-hydrogen인지 및 backup_picks 스키마 검증
        self.assertEqual(DEFAULT_CURATOR_MODEL, "gemini-4-hydrogen")
        decision = CurationDecision(
            mode="single_deep_dive",
            unifying_angle_kr="1순위 핵심 주제",
            sub_subject_kr="인지심리",
            picks=[CuratedPick(candidate_index=1, why_selected_kr="1순위")],
            backup_picks=[
                BackupPick(
                    candidate_index=2,
                    sub_subject_kr="거시경제·정책",
                    unifying_angle_kr="2순위 핵심 주제",
                    why_selected_kr="오픈 리포지토리 백업",
                )
            ],
        )
        self.assertEqual(len(decision.backup_picks), 1)
        self.assertEqual(decision.backup_picks[0].sub_subject_kr, "거시경제·정책")

        # 2) OpenAlex OA PDF 미러 우선순위: cell.com보다 PMC/OSF 오픈 리포지토리 우선 + PMC ID 발견
        work = {
            "ids": {},
            "best_oa_location": {
                "pdf_url": "https://www.cell.com/article/S1364661322002364/pdf",
                "landing_page_url": "https://doi.org/10.1016/j.tics.2022.09.001",
            },
            "locations": [
                {
                    "pdf_url": "https://www.cell.com/article/S1364661322002364/pdf",
                    "landing_page_url": "https://www.cell.com/article/S1364661322002364",
                },
                {
                    "pdf_url": "https://europepmc.org/articles/PMC9876543?pdf=render",
                    "landing_page_url": "https://europepmc.org/articles/PMC9876543",
                },
                {
                    "pdf_url": "https://osf.io/preprints/psyarxiv/abcde/download",
                    "landing_page_url": "https://osf.io/preprints/psyarxiv/abcde",
                },
            ],
            "primary_location": {
                "pdf_url": "https://www.cell.com/article/S1364661322002364/pdf",
                "landing_page_url": "https://doi.org/10.1016/j.tics.2022.09.001",
            },
        }
        primary_pdf, alt_pdfs, landing, pmc_id = _collect_openalex_oa_urls(work)
        self.assertIn("europepmc.org", primary_pdf)
        self.assertEqual(pmc_id, "PMC9876543")
        self.assertTrue(any("osf.io" in u for u in alt_pdfs))
        self.assertTrue(any("cell.com" in u for u in alt_pdfs))
        self.assertEqual(landing, "https://doi.org/10.1016/j.tics.2022.09.001")

        # 3) Brookings처럼 정의되지 않은 HTML 엔티티(&nbsp;, &mdash;)가 섞인 RSS 피드 폴백 파싱 검증
        malformed_rss = (
            b'<?xml version="1.0" encoding="UTF-8"?>'
            b"<rss version='2.0'><channel><title>Brookings</title>"
            b"<item>"
            b"<title>Global Policy &mdash; Deep Analysis</title>"
            b"<link>https://www.brookings.edu/articles/global-policy-deep-analysis/</link>"
            b"<pubDate>Fri, 20 Nov 2026 09:00:00 +0000</pubDate>"
            b"<description>Macroeconomic&nbsp;shift and industrial policy.</description>"
            b"</item>"
            b"</channel></rss>"
        )
        fake_resp = mock.MagicMock()
        fake_resp.content = malformed_rss
        fake_resp.raise_for_status.return_value = None

        spec = RssFeedSpec(
            name="Brookings Institution",
            url="https://www.brookings.edu/feed/",
            source_kind="report",
            sub_topic_hint="거시정책",
            lookback_days=3650,
            max_items=5,
        )
        with mock.patch("deep_dive.sources.requests.get", return_value=fake_resp):
            cands = fetch_rss_candidates(spec, theme_id="econ_geopolitics")
        self.assertEqual(len(cands), 1)
        self.assertIn("Global Policy", cands[0].title)
        self.assertEqual(
            cands[0].url, "https://www.brookings.edu/articles/global-policy-deep-analysis/"
        )

    def test_markdown_archiving_and_youtube_safe_rss_links(self) -> None:
        from deep_dive.drive_archiver import render_study_note_markdown
        from deep_dive.models import (
            ChapterBlueprint,
            CuratedPick,
            CurationDecision,
            DeepDiveStudyNote,
            DialogueCast,
            SpeakerProfile,
            FetchedDocument,
            KeyQuote,
            SourceCandidate,
            SummarySection,
            SummaryTableRow,
        )
        from deep_dive.themes import THEME_SLOTS
        from deep_dive.web_publisher import _ascii_post_slug, publish_deep_dive

        en_doc = FetchedDocument(
            candidate=SourceCandidate(
                title="Computational ethics: bridging cognitive science and AI",
                url="https://doi.org/10.1016/j.tics.2022.02.009",
                source_name="Trends in Cognitive Sciences",
                theme_id="ai_tech",
                published="2022-05-01",
            ),
            full_text="Full text body " * 200,
            text_source="pdf",
        )
        ko_doc = FetchedDocument(
            candidate=SourceCandidate(
                title="대법원 2026다12345 전원합의체 판결",
                url="https://example.kr/case/12345",
                source_name="대한민국 대법원",
                theme_id="humanities_society",
            ),
            full_text="판결문 전문 " * 200,
            text_source="html",
        )
        # 1) 순수 ASCII 슬러그 검증 (한글 파일명 금지)
        en_slug = _ascii_post_slug("2026-11-21", "ai_tech", [en_doc])
        ko_slug = _ascii_post_slug("2026-11-21", "humanities_society", [ko_doc])
        self.assertTrue(en_slug.isascii())
        self.assertTrue(ko_slug.isascii())
        self.assertIn("computational-ethics", en_slug)

        # 2) 공개 RSS/웹 리더에 Google Drive 링크 미노출 + YouTube 친화 순수 ASCII URL 포함
        note = DeepDiveStudyNote(
            episode_title_kr="계산 윤리학: 인지과학과 알고리즘의 언어로 여는 AI 윤리",
            subtitle_kr="도덕적 의사결정의 계산 모델",
            primary_theme_id="ai_tech",
            tldr_bullets=["핵심 1", "핵심 2", "핵심 3"],
            overview_and_purpose_kr="개요 설명",
            methodology_and_evidence_kr="방법론 설명",
            body_sections=[
                SummarySection(heading_kr=f"핵심 장 {i}", content_kr=f"내용 설명 {i}")
                for i in range(1, 4)
            ],
            summary_table=[
                SummaryTableRow(item="지표", detail_kr="수치 95%"),
                SummaryTableRow(item="표본", detail_kr="1,000명"),
                SummaryTableRow(item="결론", detail_kr="유의미한 개선"),
            ],
            key_quotes=[
                KeyQuote(
                    quote_original="Ethics can be formalized.",
                    translation_kr="윤리는 형식화될 수 있다.",
                    source_label="Awad et al.",
                ),
                KeyQuote(
                    quote_original="Moral algorithms need human norms.",
                    translation_kr="도덕 알고리즘은 인간 규범을 필요로 한다.",
                    source_label="Awad et al.",
                ),
            ],
            author_stated_limitations_kr=["한계 1", "한계 2"],
            author_conclusions_kr=["결론 1", "결론 2"],
            dialogue_cast=DialogueCast(
                format_type="host_and_expert",
                format_reason_kr="기본 2인 구성",
                speakers=[
                    SpeakerProfile(
                        speaker_id="S1", name_kr="지수", role_title_kr="사회자", gender="female", perspective_kr="진행"
                    ),
                    SpeakerProfile(
                        speaker_id="S2", name_kr="현수", role_title_kr="패널", gender="male", perspective_kr="해설"
                    ),
                ],
            ),
            chapters=[
                ChapterBlueprint(
                    chapter_number=i, title_kr=f"챕터 {i}", focus_kr=f"개요 {i}", key_points=["포인트 1", "포인트 2"]
                )
                for i in range(1, 5)
            ],
        )
        decision = CurationDecision(
            mode="single_deep_dive",
            unifying_angle_kr="계산 윤리학의 구조",
            sub_subject_kr="AI 윤리·인지과학",
            picks=[CuratedPick(candidate_index=1, why_selected_kr="대표 리뷰")],
        )
        with tempfile.TemporaryDirectory() as tmp:
            deep_dir = Path(tmp) / "deep"
            dummy_mp3 = Path(tmp) / "ep.mp3"
            dummy_mp3.write_bytes(b"ID3" + b"\x00" * 128)
            published = publish_deep_dive(
                deep_dir=deep_dir,
                base_url="https://dndlr56.github.io/nyt-briefing/deep",
                date_slug="2026-11-21",
                theme=THEME_SLOTS["ai_tech"],
                decision=decision,
                note=note,
                docs=[en_doc],
                mp3_path=dummy_mp3,
                duration_seconds=1200,
                drive_doc_url="https://drive.google.com/file/d/secret/view",
            )
            self.assertTrue(published.article_url.isascii())
            feed_xml = published.feed_path.read_text(encoding="utf-8")
            article_html = published.article_path.read_text(encoding="utf-8")
            self.assertNotIn("Google Drive", feed_xml)
            self.assertNotIn("drive.google.com", feed_xml)
            self.assertNotIn("Google Drive", article_html)
            self.assertIn(published.article_url, feed_xml)
            self.assertIn("https://dndlr56.github.io/nyt-briefing/deep/", feed_xml)

        # 3) 마크다운 요약 노트 렌더링 검증 (YAML frontmatter + 표 + 인용)
        md = render_study_note_markdown(
            date_slug="2026-11-21",
            theme=THEME_SLOTS["ai_tech"],
            decision=decision,
            note=note,
            docs=[en_doc],
            web_article_url="https://dndlr56.github.io/nyt-briefing/deep/posts/2026-11-21_ai_tech_computational-ethics.html",
        )
        self.assertTrue(md.startswith("---\n"))
        self.assertIn('theme_id: "ai_tech"', md)
        self.assertIn("| 지표 | 수치 95% |", md)
        self.assertIn("Ethics can be formalized.", md)

        from deep_dive.drive_archiver import _escape_md_tildes
        escaped = _escape_md_tildes("약 10~20% 및 2024~2026년 참고 https://example.com/~user/paper")
        self.assertEqual(escaped, "약 10∼20% 및 2024∼2026년 참고 https://example.com/~user/paper")

    def test_curl_cffi_fallback_and_unpaywall_lookup(self) -> None:
        from unittest import mock
        from deep_dive.sources import (
            _download_pdf,
            _extract_html_article_and_pdf_link,
            _fetch_unpaywall_oa_urls,
        )

        # 1) requests가 403으로 실패할 때 _download_pdf가 curl_cffi 폴백으로 PDF 바이트를 회수하는지 검증
        with mock.patch("deep_dive.sources.requests.get", side_effect=RuntimeError("403 Forbidden")):
            with mock.patch(
                "deep_dive.sources._fetch_via_curl_cffi",
                return_value=(200, {"content-type": "application/pdf"}, b"%PDF-1.4 mock content"),
            ):
                pdf_bytes = _download_pdf("https://ora.ox.ac.uk/mock.pdf")
        self.assertIsNotNone(pdf_bytes)
        assert pdf_bytes is not None
        self.assertTrue(pdf_bytes.startswith(b"%PDF"))

        # 2) requests가 403으로 실패할 때 _extract_html_article_and_pdf_link가 curl_cffi 폴백으로 본문을 추출하는지 검증
        long_para = " ".join(["Cognitive science benefits from diverse linguistic samples."] * 15)
        mock_html = f"<html><body><article><h1>Title</h1><p>{long_para}</p></article></body></html>".encode("utf-8")
        with mock.patch("deep_dive.sources.requests.get", side_effect=RuntimeError("403 Forbidden")):
            with mock.patch(
                "deep_dive.sources._fetch_via_curl_cffi",
                return_value=(200, {"content-type": "text/html; charset=utf-8"}, mock_html),
            ):
                text, _ = _extract_html_article_and_pdf_link("https://dl.acm.org/doi/10.1145/3634685")
        self.assertIn("diverse linguistic samples", text)

        # 3) Unpaywall API 응답에서 오픈 리포지토리 PDF 우선순위 정렬 및 PMC ID 추출 검증
        fake_upw = mock.MagicMock()
        fake_upw.status_code = 200
        fake_upw.raise_for_status.return_value = None
        fake_upw.json.return_value = {
            "best_oa_location": {
                "url_for_pdf": "https://www.cell.com/article/S1364/pdf",
                "url": "https://www.cell.com/article/S1364",
            },
            "oa_locations": [
                {
                    "url_for_pdf": "https://www.cell.com/article/S1364/pdf",
                },
                {
                    "url_for_pdf": "https://europepmc.org/articles/PMC1122334?pdf=render",
                    "url_for_landing_page": "https://europepmc.org/articles/PMC1122334",
                },
            ],
        }
        with mock.patch("deep_dive.sources.requests.get", return_value=fake_upw):
            pdfs, pmc = _fetch_unpaywall_oa_urls("https://doi.org/10.1016/j.tics.2022.09.001")
        self.assertEqual(pmc, "PMC1122334")
        self.assertIn("europepmc.org", pdfs[0])
        self.assertIn("cell.com", pdfs[1])

    def test_morning_briefing_dedup_and_503_single_call_failover(self) -> None:
        import json
        from types import SimpleNamespace
        from unittest import mock
        from deep_dive.gemini_pool import GeminiClientPool
        from main import _load_recent_covered_urls

        # 1) 모닝 뉴스 브리핑 최근 에피소드 URL 추출 검증
        with tempfile.TemporaryDirectory() as tmp:
            pdir = Path(tmp)
            (pdir / "episodes").mkdir(parents=True, exist_ok=True)
            (pdir / "episodes" / "metadata.json").write_text(
                json.dumps(
                    [
                        {
                            "title": "Ep 1",
                            "description_html": '<a href="https://www.theguardian.com/technology/2026/nov/21/anthropic-riemann/">원문</a>',
                        }
                    ]
                ),
                encoding="utf-8",
            )
            covered = _load_recent_covered_urls(pdir, max_episodes=3)
            self.assertIn("https://www.theguardian.com/technology/2026/nov/21/anthropic-riemann", covered)

        # 2) Deep Dive 즉시(fast-fail) 503 시 2회 시도(초기 1회 + 1회 재시도) 후 유료 1회 우회,
        #    3분 쿨다운 내 후속 호출은 1회 프로브 후 즉시 우회, 무료 회복 시 쿨다운 해제
        pool = GeminiClientPool(free_api_key="free", paid_api_key="paid", mode="auto")

        class _Fake503:
            def __init__(self, fail_always: bool) -> None:
                self.fail_always = fail_always
                self.calls = 0

            def create(self, **kwargs: object) -> object:
                self.calls += 1
                if self.fail_always:
                    raise RuntimeError("503 UNAVAILABLE: overloaded")
                return SimpleNamespace(output_text="ok", usage=None)

        free_fake = _Fake503(fail_always=True)
        paid_fake = _Fake503(fail_always=False)
        pool._free_client = SimpleNamespace(interactions=free_fake)  # type: ignore[assignment]
        pool._paid_client = SimpleNamespace(interactions=paid_fake)  # type: ignore[assignment]

        with mock.patch("deep_dive.gemini_pool.time.sleep") as sleep_mock:
            _, tier_used = pool.create_interaction(
                model="gemini-4-hydrogen", stage="문헌 선별", input="hi"
            )
            self.assertEqual(tier_used, "paid")
            self.assertEqual(free_fake.calls, 2)  # fast-fail 2회(초기 1회 + 10초 재시도 1회)
            self.assertEqual(sleep_mock.call_count, 1)
            self.assertEqual(pool.active_tier_for("gemini-4-hydrogen"), "free")
            self.assertEqual(pool.last_tier_for("gemini-4-hydrogen"), "paid")
            self.assertIn("503 UNAVAILABLE: overloaded", pool.failover_events[-1])

            # 쿨다운 내 후속 호출은 1회 무료 프로브만 시도하고 대기 없이 즉시 유료 우회
            sleep_mock.reset_mock()
            _, tier_used_2 = pool.create_interaction(
                model="gemini-4-hydrogen", stage="원문 번역·구조화 요약", input="hi2"
            )
            self.assertEqual(tier_used_2, "paid")
            self.assertEqual(free_fake.calls, 3)  # +1회 프로브만 추가
            self.assertEqual(sleep_mock.call_count, 0)

            # 무료 티어가 회복되면 1회 프로브에서 즉시 무료 성공 및 쿨다운 해제
            free_fake.fail_always = False
            _, tier_used_3 = pool.create_interaction(
                model="gemini-4-hydrogen", stage="대본 Part 1/3", input="hi3"
            )
            self.assertEqual(tier_used_3, "free")
            self.assertEqual(pool.last_tier_for("gemini-4-hydrogen"), "free")
            self.assertNotIn("text", pool._group_fast_503_until)

        # 3) 지연(slow, >=1.5s) 503은 일시 과부하로 판단해 10s->25s 2회 백오프(총 3회 시도) 허용
        slow_pool = GeminiClientPool(free_api_key="free", paid_api_key="paid", mode="auto")
        slow_attempts = {"n": 0}
        clock = {"t": 100.0}

        def _fake_monotonic() -> float:
            return clock["t"]

        class _SlowTransient503:
            def create(self, **kwargs: object) -> object:
                slow_attempts["n"] += 1
                clock["t"] += 5.0  # 5초 처리 후 503 -> fast-fail 아님
                if slow_attempts["n"] < 3:
                    raise RuntimeError("503 UNAVAILABLE: transient spike")
                return SimpleNamespace(output_text="ok-free-3rd", usage=None)

        slow_pool._free_client = SimpleNamespace(interactions=_SlowTransient503())  # type: ignore[assignment]
        slow_pool._paid_client = SimpleNamespace(interactions=_Fake503(fail_always=False))  # type: ignore[assignment]

        with (
            mock.patch("deep_dive.gemini_pool.time.monotonic", side_effect=_fake_monotonic),
            mock.patch("deep_dive.gemini_pool.time.sleep") as slow_sleep,
        ):
            res_slow, tier_slow = slow_pool.create_interaction(
                model="gemini-4-hydrogen", stage="기사 선별", input="hi"
            )
        self.assertEqual(tier_slow, "free")
        self.assertEqual(res_slow.output_text, "ok-free-3rd")
        self.assertEqual(slow_attempts["n"], 3)
        self.assertEqual([c.args[0] for c in slow_sleep.call_args_list], [10, 25])

        # 4) FAILOVER-ONCE 유료 호출에서 일시 오류 발생 시 무료로 회귀하지 않고 유료에서 재시도 성공
        retry_pool = GeminiClientPool(free_api_key="free", paid_api_key="paid", mode="auto")
        call_trace: list[tuple[str, str]] = []

        class _FreeFailAll:
            def create(self, **kwargs: object) -> object:
                call_trace.append(("free", str(kwargs.get("model", ""))))
                raise RuntimeError("503 UNAVAILABLE: overloaded")

        class _PaidFailOnce:
            def __init__(self) -> None:
                self.calls = 0

            def create(self, **kwargs: object) -> object:
                self.calls += 1
                call_trace.append(("paid", str(kwargs.get("model", ""))))
                if self.calls == 1:
                    raise RuntimeError("503 UNAVAILABLE: transient paid blip")
                return SimpleNamespace(output_text="ok-paid-retry", usage=None)

        paid_fail_once = _PaidFailOnce()
        retry_pool._free_client = SimpleNamespace(interactions=_FreeFailAll())  # type: ignore[assignment]
        retry_pool._paid_client = SimpleNamespace(interactions=paid_fail_once)  # type: ignore[assignment]

        with mock.patch("deep_dive.gemini_pool.time.sleep"):
            res_paid, tier_paid = retry_pool.create_interaction(
                model="gemini-4-hydrogen",
                stage="기사 선별",
                free_fallback_model="gemini-3.5-flash-lite",
                max_retries=2,
                input="hi",
            )
        self.assertEqual(tier_paid, "paid")
        self.assertEqual(res_paid.output_text, "ok-paid-retry")
        self.assertEqual(paid_fail_once.calls, 2)
        self.assertEqual(
            call_trace,
            [
                ("free", "gemini-4-hydrogen"),
                ("free", "gemini-4-hydrogen"),
                ("free", "gemini-3.5-flash-lite"),
                ("paid", "gemini-4-hydrogen"),
                ("paid", "gemini-4-hydrogen"),
            ],
        )
        self.assertEqual(retry_pool.active_tier_for("gemini-4-hydrogen"), "free")

    def test_multi_outlet_rss_and_conservative_cross_dedup(self) -> None:
        from datetime import datetime, timezone
        from email.utils import format_datetime
        from unittest import mock
        from guardian_fetcher import ArticleCandidate
        from main import _deduplicate_cross_outlet_candidates
        from rss_news_fetcher import fetch_html_article_body, fetch_multi_outlet_candidates

        now = datetime.now(timezone.utc)
        cands = [
            ArticleCandidate(
                article_id="g:1",
                section="Economy",
                title="Federal Reserve cuts interest rates by quarter point amid cooling inflation",
                trail_text="",
                url="https://guardian.example/fed",
                published_at=now,
                wordcount=900,
                source="The Guardian",
            ),
            # 명백한 동시간대 동일 속보 (BBC) -> 제거되어야 함
            ArticleCandidate(
                article_id="bbc:1",
                section="Business",
                title="Federal Reserve cuts interest rates by quarter point as inflation cools",
                trail_text="",
                url="https://bbc.example/fed",
                published_at=now,
                wordcount=600,
                source="BBC",
            ),
            # 다른 각도/별개 기사 (CNBC) -> 보존되어야 함
            ArticleCandidate(
                article_id="cnbc:1",
                section="Finance",
                title="Nvidia shares surge after quarterly data center revenue beats Wall Street estimates",
                trail_text="",
                url="https://cnbc.example/nvda",
                published_at=now,
                wordcount=700,
                source="CNBC",
            ),
        ]
        deduped = _deduplicate_cross_outlet_candidates(cands)
        self.assertEqual([c.article_id for c in deduped], ["g:1", "cnbc:1"])

        # RSS 파싱 및 HTML 본문 추출 검증
        pub_rfc = format_datetime(now)
        rss_xml = (
            f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>'
            f"<item><title>AI chip demand surges</title>"
            f"<link>https://www.cnbc.com/2026/11/22/ai-chip.html</link>"
            f"<description>Chipmakers report record orders.</description>"
            f"<pubDate>{pub_rfc}</pubDate></item>"
            f"</channel></rss>"
        ).encode("utf-8")
        fake_rss = mock.MagicMock()
        fake_rss.content = rss_xml
        fake_rss.raise_for_status.return_value = None

        with mock.patch("rss_news_fetcher.requests.get", return_value=fake_rss):
            fetched = fetch_multi_outlet_candidates(hours=24, max_per_outlet={"BBC": 2, "CNBC": 2, "NPR": 2})
        self.assertTrue(any(c.title == "AI chip demand surges" for c in fetched))

        fake_html = mock.MagicMock()
        fake_html.text = (
            "<html><body><article><p>"
            + ("Semiconductor supply chains are shifting rapidly across Asia and the US. " * 3)
            + "</p></article></body></html>"
        )
        fake_html.encoding = "utf-8"
        fake_html.raise_for_status.return_value = None
        with mock.patch("rss_news_fetcher.requests.get", return_value=fake_html):
            body = fetch_html_article_body("https://www.cnbc.com/2026/11/22/ai-chip.html")
        self.assertIn("Semiconductor supply chains", body)

    def test_explicit_context_cache_and_safe_fallback(self) -> None:
        from types import SimpleNamespace
        from deep_dive.gemini_pool import GeminiClientPool

        pool = GeminiClientPool(free_api_key="free", paid_api_key="paid", mode="auto")

        # 1) 캐시 생성이 실패(무료 티어 제한 등)해도 예외 없이 (None, None) 반환
        class _FailCaches:
            def create(self, **kwargs: object) -> object:
                raise RuntimeError("403 PERMISSION_DENIED: caching disabled on free tier")

            def delete(self, **kwargs: object) -> None:
                pass

        pool._free_client = SimpleNamespace(caches=_FailCaches(), interactions=None)  # type: ignore[assignment]
        c_name, c_tier = pool.create_context_cache(
            model="gemini-4-hydrogen", system_instruction="sys", contents="doc"
        )
        self.assertIsNone(c_name)
        self.assertIsNone(c_tier)

        # 2) 캐시 호출이 400/404 오류를 내면 자동으로 fallback_input + fallback_system_instruction으로 재시도 성공
        seen_calls: list[dict[str, object]] = []

        class _CacheFallbackInteractions:
            def create(self, **kwargs: object) -> object:
                seen_calls.append(dict(kwargs))
                if "cached_content" in kwargs:
                    raise RuntimeError("400 INVALID_ARGUMENT: cached_content expired")
                return SimpleNamespace(output_text="ok", usage=None)

        pool._free_client = SimpleNamespace(
            caches=_FailCaches(), interactions=_CacheFallbackInteractions()
        )  # type: ignore[assignment]

        res, tier = pool.create_interaction(
            model="gemini-4-hydrogen",
            stage="대본 Part 1/3",
            input="short_part_prompt",
            system_instruction="sys_inst",
            cached_content="cachedContents/abc123",
            cached_tier="free",
            fallback_input="full_doc_plus_part_prompt",
            fallback_system_instruction="sys_inst",
        )
        self.assertEqual(tier, "free")
        self.assertEqual(res.output_text, "ok")
        self.assertEqual(len(seen_calls), 2)
        self.assertIn("cached_content", seen_calls[0])
        self.assertNotIn("system_instruction", seen_calls[0])
        self.assertNotIn("cached_content", seen_calls[1])
        self.assertEqual(seen_calls[1]["input"], "full_doc_plus_part_prompt")
        self.assertEqual(seen_calls[1]["system_instruction"], "sys_inst")

    def test_morning_briefing_pool_free_alt_and_accurate_tier_tracking(self) -> None:
        import os
        from types import SimpleNamespace
        from unittest import mock
        from deep_dive.gemini_pool import GeminiClientPool
        from usage_tracker import RunUsageTracker

        # 1) free_fallback_model 지정 시 503 3회 백오프 후 유료 대신 경량 무료 모델($0) 우선 성공
        pool = GeminiClientPool(free_api_key="free", paid_api_key="paid", mode="auto")
        tracker = RunUsageTracker(api_tier="free")

        class _FreeAltInteractions:
            def __init__(self, fail_alt: bool = False) -> None:
                self.fail_alt = fail_alt
                self.models_called: list[str] = []

            def create(self, **kwargs: object) -> object:
                model_name = str(kwargs.get("model", ""))
                self.models_called.append(model_name)
                if model_name == "gemini-4-hydrogen" or self.fail_alt:
                    raise RuntimeError("503 UNAVAILABLE: high demand")
                return SimpleNamespace(
                    output_text="ok-alt",
                    usage={
                        "total_input_tokens": 5000,
                        "total_cached_tokens": 0,
                        "total_output_tokens": 500,
                        "total_thought_tokens": 0,
                        "total_tokens": 5500,
                    },
                )

        class _PaidOkInteractions:
            def __init__(self) -> None:
                self.models_called: list[str] = []

            def create(self, **kwargs: object) -> object:
                self.models_called.append(str(kwargs.get("model", "")))
                return SimpleNamespace(
                    output_text="ok-paid",
                    usage={
                        "total_input_tokens": 10000,
                        "total_cached_tokens": 0,
                        "total_output_tokens": 4000,
                        "total_thought_tokens": 0,
                        "total_tokens": 14000,
                    },
                )

        free_alt = _FreeAltInteractions(fail_alt=False)
        paid_ok = _PaidOkInteractions()
        pool._free_client = SimpleNamespace(interactions=free_alt)  # type: ignore[assignment]
        pool._paid_client = SimpleNamespace(interactions=paid_ok)  # type: ignore[assignment]

        with mock.patch("deep_dive.gemini_pool.time.sleep"):
            _, tier1 = pool.create_interaction(
                model="gemini-4-hydrogen",
                stage="기사 선별",
                usage_tracker=tracker,
                free_fallback_model="gemini-3.5-flash-lite",
                input="headlines",
            )
        self.assertEqual(tier1, "free")
        self.assertEqual(paid_ok.models_called, [])
        self.assertEqual(free_alt.models_called[-1], "gemini-3.5-flash-lite")
        self.assertEqual(tracker.calls[-1].model, "gemini-3.5-flash-lite")
        self.assertEqual(tracker.actual_paid_usd(), 0.0)

        # 2) Stage 2가 503 지속으로 유료 1회 우회되고 TTS는 무료로 실행되면 정확한 혼합 티어 집계
        with mock.patch.dict(os.environ, {"GEMINI_API_TIER": "auto", "GEMINI_FREE_API_KEY": "free"}, clear=False):
            with mock.patch("deep_dive.gemini_pool.time.sleep"):
                _, tier2 = pool.create_interaction(
                    model="gemini-4-hydrogen",
                    stage="요약+오디오 대본",
                    usage_tracker=tracker,
                    input="articles",
                )
            self.assertEqual(tier2, "paid")
            self.assertTrue(tracker.fallback_to_paid)
            self.assertEqual(paid_ok.models_called, ["gemini-4-hydrogen"])
            # TTS 호출은 여전히 무료로 성공
            _, tier_tts = pool.create_interaction(
                model="gemini-3.8-flash-lite-tts",
                stage="TTS Part 1/1",
                usage_tracker=tracker,
                input="tts text",
            )
            self.assertEqual(tier_tts, "free")
            tracker.set_tts(
                provider="gemini_tts",
                voice="Kore",
                chars=6000,
                model="gemini-3.8-flash-lite-tts",
                tier=pool.active_tier_for("gemini-3.8-flash-lite-tts"),
            )
            self.assertTrue(tracker.is_mixed_tier)
            self.assertGreater(tracker.actual_paid_usd(), 0.0)
            self.assertIn("무료 티어 $0", tracker._tts_cost_label())
            self.assertNotIn("무료 한도 초과", tracker._tts_cost_label())
            html_report = tracker.format_show_notes_html()
            self.assertIn("무료 2회($0) + 유료 우회 1회", html_report)
            self.assertIn("무료 티어 $0", html_report)
            self.assertEqual(tracker.api_tier, "free")

        # 3) free_fallback_model도 실패하면 원래 모델로 유료 1회 우회
        pool2 = GeminiClientPool(free_api_key="free", paid_api_key="paid", mode="auto")
        tracker2 = RunUsageTracker(api_tier="free")
        paid_ok2 = _PaidOkInteractions()
        pool2._free_client = SimpleNamespace(interactions=_FreeAltInteractions(fail_alt=True))  # type: ignore[assignment]
        pool2._paid_client = SimpleNamespace(interactions=paid_ok2)  # type: ignore[assignment]
        with mock.patch("deep_dive.gemini_pool.time.sleep"):
            _, tier_fb = pool2.create_interaction(
                model="gemini-4-hydrogen",
                stage="기사 선별",
                usage_tracker=tracker2,
                free_fallback_model="gemini-3.5-flash-lite",
                input="headlines",
            )
        self.assertEqual(tier_fb, "paid")
        self.assertEqual(paid_ok2.models_called, ["gemini-4-hydrogen"])
        self.assertEqual(tracker2.calls[0].tier, "paid")
        self.assertGreater(tracker2.actual_paid_usd(), 0.0)

    def test_wos_index_lookup_scoring_balanced_pool_and_badges(self) -> None:
        from deep_dive.drive_archiver import render_study_note_markdown
        from deep_dive.sources import (
            build_curator_pool,
            fetch_openalex_candidates,
            fetch_semantic_scholar_candidates,
        )
        from deep_dive.themes import OpenAlexQuerySpec, SemanticScholarQuerySpec
        from deep_dive.web_publisher import (
            _render_archive_index_html,
            render_study_note_body_html,
        )
        from deep_dive.wos_index import compute_wos_rank_score, get_wos_index

        # 1) 컴파일된 WoS Core Collection 경량 인덱스 로드 및 ISSN/저널명 조회 검증
        wos = get_wos_index()
        self.assertTrue(wos.is_loaded)
        self.assertGreater(wos.issn_count, 35000)

        nature_match = wos.lookup(issns=["0028-0836"])
        self.assertIsNotNone(nature_match)
        assert nature_match is not None
        self.assertIn("SCIE", nature_match.editions)
        self.assertTrue(nature_match.is_core)

        nm_match = wos.lookup(issns=["10788956"])  # 하이픈 없는 ISSN도 정규화 매칭
        self.assertIsNotNone(nm_match)
        assert nm_match is not None
        self.assertIn("SCIE", nm_match.editions)

        self.assertIsNone(wos.lookup(issns=["9999-9999"], journal_title="Nonexistent Predatory Journal"))

        # 2) 테마 정합성 점수 검증: AHCI/SSCI 철학 > ESCI > 비등재 저널, 비저널(학회/에세이) 중립 보호, 의학 잡음 감점
        fri = resolve_theme_slot("humanities_society")
        s_ahci_phil = compute_wos_rank_score(
            ["AHCI"], ["Philosophy", "Ethics"], "journal",
            fri.preferred_wos_editions, fri.preferred_wos_categories, fri.excluded_wos_categories,
        )
        s_scie_surg = compute_wos_rank_score(
            ["SCIE"], ["Surgery"], "journal",
            fri.preferred_wos_editions, fri.preferred_wos_categories, fri.excluded_wos_categories,
        )
        s_esci = compute_wos_rank_score(
            ["ESCI"], ["Philosophy"], "journal",
            fri.preferred_wos_editions, fri.preferred_wos_categories, fri.excluded_wos_categories,
        )
        s_unlisted_journal = compute_wos_rank_score(
            [], [], "journal",
            fri.preferred_wos_editions, fri.preferred_wos_categories, fri.excluded_wos_categories,
        )
        s_conference = compute_wos_rank_score(
            [], [], "conference",
            fri.preferred_wos_editions, fri.preferred_wos_categories, fri.excluded_wos_categories,
        )
        self.assertGreater(s_ahci_phil, s_esci)
        self.assertGreater(s_ahci_phil, s_scie_surg)
        self.assertGreater(s_conference, s_unlisted_journal)
        self.assertLess(s_unlisted_journal, 0)

        # 3) OpenAlex에서 WoS SCIE 저널이 단순 고인용 비등재 OA 저널보다 상위로 정렬되는지 검증
        oa_payload = {
            "results": [
                {
                    "display_name": "High-Citation Unlisted OA Paper",
                    "publication_date": "2025-01-10",
                    "cited_by_count": 500,
                    "fwci": 12.0,
                    "is_retracted": False,
                    "primary_location": {
                        "landing_page_url": "https://example.org/unlisted",
                        "source": {
                            "display_name": "Random Unlisted Mega Journal",
                            "type": "journal",
                            "issn_l": "9999-8888",
                        },
                    },
                    "best_oa_location": {"landing_page_url": "https://example.org/unlisted"},
                },
                {
                    "display_name": "Nature Medicine Clinical Longevity Review",
                    "publication_date": "2025-02-10",
                    "cited_by_count": 120,
                    "fwci": 6.5,
                    "is_retracted": False,
                    "primary_location": {
                        "landing_page_url": "https://example.org/nm",
                        "source": {
                            "display_name": "Nature Medicine",
                            "type": "journal",
                            "issn_l": "1078-8956",
                            "issn": ["1078-8956", "1546-170X"],
                        },
                    },
                    "best_oa_location": {"landing_page_url": "https://example.org/nm"},
                },
            ]
        }

        class _FakeResp:
            def __init__(self, data: dict) -> None:
                self._data = data

            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict:
                return self._data

        oa_spec = OpenAlexQuerySpec(name="Health OA", search="longevity", prefer_top_10_percent=False)
        with patch("deep_dive.sources.requests.get", return_value=_FakeResp(oa_payload)):
            oa_items = fetch_openalex_candidates(oa_spec, theme_id="health_medicine")
        self.assertEqual(len(oa_items), 2)
        self.assertEqual(oa_items[0].title, "Nature Medicine Clinical Longevity Review")
        self.assertIn("SCIE", oa_items[0].wos_editions)
        self.assertEqual(oa_items[1].wos_editions, [])

        # 4) Semantic Scholar publicationVenue: 컨퍼런스(NeurIPS)는 미등재 저널 페널티 없이 보호
        s2_payload = {
            "data": [
                {
                    "title": "Frontier Reasoning at Scale",
                    "url": "https://www.semanticscholar.org/paper/conf1",
                    "publicationDate": "2025-12-01",
                    "venue": "NeurIPS",
                    "publicationVenue": {"name": "NeurIPS", "type": "conference"},
                    "citationCount": 250,
                    "influentialCitationCount": 42,
                    "openAccessPdf": {"url": "https://arxiv.org/pdf/2512.00001.pdf"},
                    "externalIds": {"ArXiv": "2512.00001"},
                },
                {
                    "title": "Unlisted Journal AI Survey",
                    "url": "https://www.semanticscholar.org/paper/j1",
                    "publicationDate": "2025-11-01",
                    "venue": "Unknown AI Journal",
                    "publicationVenue": {"name": "Unknown AI Journal", "type": "journal", "issn": "9999-7777"},
                    "citationCount": 300,
                    "influentialCitationCount": 50,
                    "openAccessPdf": {"url": "https://example.org/j1.pdf"},
                    "externalIds": {},
                },
            ]
        }
        s2_spec = SemanticScholarQuerySpec(name="S2 AI", query="reasoning")
        with patch("deep_dive.sources.requests.get", return_value=_FakeResp(s2_payload)):
            s2_items = fetch_semantic_scholar_candidates(s2_spec, theme_id="ai_tech")
        self.assertEqual(s2_items[0].title, "Frontier Reasoning at Scale")
        self.assertEqual(s2_items[0].venue_type, "conference")

        # 5) 35건 균형 풀 빌더: 저널 후보가 40건 넘어도 RSS 에세이/보고서·프리프린트가 절단되지 않아야 함
        many_journals = [
            SourceCandidate(
                title=f"Journal Paper {i}",
                url=f"https://example.org/j/{i}",
                source_name="Nature",
                theme_id="humanities_society",
                venue_type="journal",
                wos_editions=["SSCI"],
                wos_categories=["Philosophy"],
                cited_by_count=100 - i,
            )
            for i in range(40)
        ]
        rss_essays = [
            SourceCandidate(
                title=f"Aeon Essay {i}",
                url=f"https://aeon.co/essays/{i}",
                source_name="Aeon Essays",
                theme_id="humanities_society",
                source_kind="essay",
                venue_type="essay",
            )
            for i in range(5)
        ]
        pool = build_curator_pool(many_journals + rss_essays, theme=fri, max_pool=35)
        self.assertEqual(len(pool), 35)
        self.assertEqual(sum(1 for c in pool if c.venue_type == "essay"), 5)

        # 6) 웹 리더 · Drive 마크다운 · 텔레그램에 WoS 배지 출력 + 아카이브 구형 'law_cases' 정규화 검증
        wos_doc = FetchedDocument(
            candidate=SourceCandidate(
                title="Philosophy of Institutions",
                url="https://example.org/phil",
                source_name="Ethics (OpenAlex OA)",
                theme_id="humanities_society",
                published="2025-05-01",
                venue_type="journal",
                wos_editions=["SSCI", "AHCI"],
                wos_categories=["Ethics", "Philosophy"],
            ),
            full_text="Full text " * 200,
            text_source="pdf",
        )
        note = _sample_note().model_copy(update={"primary_theme_id": "humanities_society"})
        decision = CurationDecision(
            mode="single_deep_dive",
            unifying_angle_kr="제도 철학",
            sub_subject_kr="철학·제도",
            picks=[CuratedPick(candidate_index=1, why_selected_kr="AHCI·SSCI 핵심 리뷰")],
        )
        body_html = render_study_note_body_html(note, [wos_doc], fri, decision)
        self.assertIn("SSCI · AHCI", body_html)
        self.assertIn("class='wos-badge'", body_html)

        md = render_study_note_markdown("2026-11-27", fri, decision, note, [wos_doc])
        self.assertIn('wos_index: "SSCI · AHCI"', md)
        self.assertIn("[SSCI · AHCI] **Philosophy of Institutions**", md)

        tg_msg = build_deep_dive_telegram_message("2026-11-27", fri, decision, note, [wos_doc])
        self.assertIn("[SSCI · AHCI]", tg_msg)

        archive_html = _render_archive_index_html(
            episodes=[
                {
                    "theme_id": "law_cases",
                    "theme_label": "🏛️ 인문·철학·역사·제도",
                    "title": "과거 에피소드",
                    "subtitle_kr": "부제",
                    "article_filename": "old.html",
                    "date_slug": "2026-11-20",
                    "wos_editions": ["AHCI"],
                }
            ],
            base_url="https://dndlr56.github.io/nyt-briefing/deep",
        )
        self.assertIn("data-theme='humanities_society'", archive_html)
        self.assertNotIn("data-theme='law_cases'", archive_html)
        self.assertIn("<span class='meta-chip wos'>AHCI</span>", archive_html)

    def test_pymupdf_trafilatura_journal_if_and_rss_notice_filter(self) -> None:
        import pymupdf
        from deep_dive.sources import (
            _extract_html_article_and_pdf_link,
            _fetch_openalex_source_metrics,
            extract_text_from_pdf_bytes,
            fetch_rss_candidates,
        )
        from deep_dive.themes import RssFeedSpec, THEME_SLOTS

        # 1) PyMuPDF 기반 PDF 텍스트 추출 검증 (실제 메모리 PDF 생성)
        pdf_doc = pymupdf.open()
        page = pdf_doc.new_page()
        page.insert_text((72, 72), "PyMuPDF academic two-column extraction verification text.")
        pdf_bytes = pdf_doc.tobytes()
        pdf_doc.close()
        extracted_pdf = extract_text_from_pdf_bytes(pdf_bytes)
        self.assertIn("PyMuPDF academic two-column extraction", extracted_pdf)

        # 2) trafilatura 본문 추출 검증 (사이드바·네비게이션 노이즈 제거)
        long_body = " ".join(
            [
                "Institutional economics explains how formal rules and informal social norms shape long-run economic performance."
            ]
            * 10
        )
        sample_html = (
            f"<html><body><nav>Home Menu Login</nav>"
            f"<article><h1>Institutional Economics</h1><p>{long_body}</p></article>"
            f"<footer>Copyright 2026</footer></body></html>"
        ).encode("utf-8")

        class _FakeHtmlResp:
            content = sample_html
            headers = {"Content-Type": "text/html; charset=utf-8"}
            encoding = "utf-8"
            apparent_encoding = "utf-8"

            def raise_for_status(self) -> None:
                return None

        with patch("deep_dive.sources.requests.get", return_value=_FakeHtmlResp()):
            extracted_html, _ = _extract_html_article_and_pdf_link("https://example.org/essay")
        self.assertIn("Institutional economics explains", extracted_html)
        self.assertNotIn("Home Menu Login", extracted_html)

        # 3) OpenAlex /sources 배치 조회로 2yr_mean_citedness(IF 근사치) 추출 검증
        class _FakeSourcesResp:
            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict:
                return {
                    "results": [
                        {
                            "id": "https://openalex.org/S114265899",
                            "summary_stats": {"2yr_mean_citedness": 14.84},
                        }
                    ]
                }

        with patch("deep_dive.sources.requests.get", return_value=_FakeSourcesResp()):
            if_map = _fetch_openalex_source_metrics(["https://openalex.org/S114265899"])
        self.assertEqual(if_map.get("S114265899"), 14.8)

        # 4) 학술 저널 RSS에서 Correction:/Retraction: 정정 공지 자동 배제 검증
        plos_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <entry>
            <title>Correction: Some Old Study</title>
            <link href="https://journals.plos.org/plosmedicine/article?id=10.1371/corr" />
            <updated>2026-11-20T00:00:00Z</updated>
          </entry>
          <entry>
            <title>Cardiorespiratory Fitness and Longevity Meta-Analysis</title>
            <link href="https://journals.plos.org/plosmedicine/article?id=10.1371/real" />
            <updated>2026-11-20T00:00:00Z</updated>
          </entry>
        </feed>"""

        class _FakeRssResp:
            content = plos_xml

            def raise_for_status(self) -> None:
                return None

        plos_spec = RssFeedSpec(
            name="PLOS Medicine",
            url="https://journals.plos.org/plosmedicine/feed/atom",
            source_kind="paper",
            issn="1549-1676",
            lookback_days=3650,
        )
        with patch("deep_dive.sources.requests.get", return_value=_FakeRssResp()):
            plos_items = fetch_rss_candidates(plos_spec, theme_id="health_medicine")
        self.assertEqual(len(plos_items), 1)
        self.assertIn("Cardiorespiratory Fitness", plos_items[0].title)
        self.assertIn("SCIE", plos_items[0].wos_editions)

        # 5) 하드 페이월 피드(Foreign Affairs, MIT Technology Review) 제거 확인
        all_feed_names = {rf.name for slot in THEME_SLOTS.values() for rf in slot.rss_feeds}
        self.assertNotIn("Foreign Affairs", all_feed_names)
        self.assertNotIn("MIT Technology Review", all_feed_names)
        self.assertIn("Stanford Encyclopedia of Philosophy", all_feed_names)
        self.assertIn("PLOS Medicine", all_feed_names)
        self.assertIn("CEPR VoxEU", all_feed_names)
        self.assertIn("Epoch AI", all_feed_names)

    def test_gemini_tts_truncation_detection_and_recovery(self) -> None:
        import io
        import wave
        from types import SimpleNamespace
        from audio_generator import (
            _is_tts_audio_truncated,
            _synthesize_gemini_dialogue_parts,
            generate_audio_from_segments,
        )
        from deep_dive.gemini_pool import GeminiClientPool

        def _make_wav(duration_sec: float, rate: int = 24000) -> bytes:
            buf = io.BytesIO()
            with wave.open(buf, "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(rate)
                wf.writeframes(b"\x00\x00" * int(rate * duration_sec))
            return buf.getvalue()

        # 1) 904자 -> 52초 (오늘 실제 장애 수준)는 누락 감지, 125초는 정상, 113자 짧은 클로징은 스킵,
        #    손상된 WAV 및 0초 WAV는 길이에 관계없이 재시도 대상
        self.assertTrue(_is_tts_audio_truncated("가" * 904, _make_wav(52.0))[0])
        self.assertFalse(_is_tts_audio_truncated("가" * 904, _make_wav(125.0))[0])
        self.assertFalse(_is_tts_audio_truncated("가" * 113, _make_wav(5.0))[0])
        self.assertTrue(_is_tts_audio_truncated("가" * 113, b"not-a-wav")[0])
        self.assertTrue(_is_tts_audio_truncated("가" * 300, _make_wav(0.0))[0])

        # 2) 단일 화자 모닝 브리핑: 묶인 파트가 짧게 나오면 세그먼트별로 자동 분할 재합성
        seg1_text = "오프닝입니다. " + ("가" * 260)
        seg2_text = "첫 번째 기사입니다. " + ("나" * 610)
        seg3_text = "두 번째 기사입니다. " + ("다" * 600)

        recorded_texts: list[str] = []

        class _FakePool(GeminiClientPool):
            def __init__(self) -> None:
                super().__init__(free_api_key="free", paid_api_key="paid", mode="auto")

            def is_free_tier_for(self, model: str = "") -> bool:
                return False  # 테스트에서 22초 대기 생략

            def create_interaction(self, **kwargs: object) -> tuple[object, str]:
                inp = kwargs["input"]
                txt = inp[0]["text"]  # type: ignore[index]
                recorded_texts.append(txt)
                # 처음 묶인 (seg1 + seg2) 호출만 비정상적으로 짧은 52초 반환
                if len(recorded_texts) == 1 and seg1_text in txt and seg2_text in txt:
                    wav = _make_wav(52.0)
                else:
                    wav = _make_wav(max(5.0, len(txt) * 0.14))
                return SimpleNamespace(output_audio=SimpleNamespace(data=wav)), "free"

        fake_pool = _FakePool()
        with tempfile.TemporaryDirectory() as tmp:
            out_mp3 = Path(tmp) / "briefing.mp3"
            with patch("audio_generator._concat_audio_parts_to_mp3") as mock_concat, patch(
                "audio_generator._get_media_duration_seconds", return_value=210.0
            ):
                def _fake_concat(audio_parts: list[bytes], output_mp3: Path, **kwargs: object) -> None:
                    output_mp3.write_bytes(b"FAKE_MP3")

                mock_concat.side_effect = _fake_concat
                generate_audio_from_segments(
                    segments=[
                        ("Opening", seg1_text),
                        ("Story 1", seg2_text),
                        ("Story 2", seg3_text),
                    ],
                    output_mp3=out_mp3,
                    tts_provider="gemini_tts",
                    max_gemini_parts=2,
                    gemini_pool=fake_pool,
                )
                # Part 1(seg1+seg2) 실패 후 seg1, seg2 개별 호출 + Part 2(seg3) 호출 = 총 4회 호출, 최종 3개 오디오 파트 결합
                self.assertEqual(len(recorded_texts), 4)
                self.assertEqual(recorded_texts[1], seg1_text)
                self.assertEqual(recorded_texts[2], seg2_text)
                self.assertEqual(recorded_texts[3], seg3_text)
                called_parts = mock_concat.call_args.kwargs["audio_parts"]
                self.assertEqual(len(called_parts), 3)

        # 3) 딥다이브 대화형 TTS: 파트가 짧으면 2등분 분할 재합성
        dialogue_calls: list[int] = []

        class _FakeDialoguePool(GeminiClientPool):
            def __init__(self) -> None:
                super().__init__(free_api_key="free", paid_api_key="paid", mode="auto")

            def is_free_tier_for(self, model: str = "") -> bool:
                return False

            def create_interaction(self, **kwargs: object) -> tuple[object, str]:
                inp = kwargs["input"]
                turn_count = len(inp)  # type: ignore[arg-type]
                total_chars = sum(len(p["text"]) for p in inp)  # type: ignore[index]
                dialogue_calls.append(turn_count)
                # 첫 4턴 일괄 호출만 짧은 30초 반환 -> 2턴 + 2턴으로 분할 재합성 유도
                if len(dialogue_calls) == 1 and turn_count == 4:
                    wav = _make_wav(30.0)
                else:
                    wav = _make_wav(max(5.0, total_chars * 0.14))
                return SimpleNamespace(output_audio=SimpleNamespace(data=wav)), "free"

        items = [
            ("Ch1", "S1" if i % 2 == 0 else "S2", "가" * 250, i == 3)
            for i in range(4)
        ]
        res_parts, _ = _synthesize_gemini_dialogue_parts(
            dialogue_items=items,
            voice_map={"S1": "Kore", "S2": "Charon"},
            gemini_pool=_FakeDialoguePool(),
        )
        self.assertEqual(dialogue_calls, [4, 2, 2])
        self.assertEqual(len(res_parts), 2)
        self.assertFalse(res_parts[0][1])
        self.assertTrue(res_parts[1][1])

    def test_flash_lite_selection_thinking_level_upgrade(self) -> None:
        from datetime import datetime, timezone
        import json
        import os
        from types import SimpleNamespace
        from unittest import mock

        from curator import select_articles
        from deep_dive.gemini_pool import GeminiClientPool
        from guardian_fetcher import ArticleCandidate

        # 1) GeminiClientPool: free_fallback_generation_config는 무료 대체 모델 호출에만 적용되고
        #    원래 모델(무료/유료 우회)의 generation_config는 변경하지 않음
        pool = GeminiClientPool(free_api_key="free", paid_api_key="paid", mode="auto")
        recorded_free: list[tuple[str, dict]] = []
        recorded_paid: list[tuple[str, dict]] = []

        class _FreeInteractions:
            def __init__(self, fail_alt: bool) -> None:
                self.fail_alt = fail_alt

            def create(self, **kwargs: object) -> object:
                model_name = str(kwargs.get("model", ""))
                gen_cfg = dict(kwargs.get("generation_config") or {})  # type: ignore[arg-type]
                recorded_free.append((model_name, gen_cfg))
                if model_name == "gemini-4-hydrogen" or self.fail_alt:
                    raise RuntimeError("503 UNAVAILABLE: high demand")
                return SimpleNamespace(output_text="ok-alt", usage=None)

        class _PaidInteractions:
            def create(self, **kwargs: object) -> object:
                model_name = str(kwargs.get("model", ""))
                gen_cfg = dict(kwargs.get("generation_config") or {})  # type: ignore[arg-type]
                recorded_paid.append((model_name, gen_cfg))
                return SimpleNamespace(output_text="ok-paid", usage=None)

        orig_cfg = {"thinking_level": "low", "max_output_tokens": 4096}
        pool._free_client = SimpleNamespace(interactions=_FreeInteractions(fail_alt=False))  # type: ignore[assignment]
        pool._paid_client = SimpleNamespace(interactions=_PaidInteractions())  # type: ignore[assignment]
        with mock.patch("deep_dive.gemini_pool.time.sleep"):
            _, tier = pool.create_interaction(
                model="gemini-4-hydrogen",
                stage="기사 선별",
                free_fallback_model="gemini-3.5-flash-lite",
                free_fallback_generation_config={"thinking_level": "medium", "max_output_tokens": 8192},
                generation_config=orig_cfg,
                input="headlines",
            )
        self.assertEqual(tier, "free")
        self.assertEqual(orig_cfg, {"thinking_level": "low", "max_output_tokens": 4096})
        self.assertEqual(recorded_free[0], ("gemini-4-hydrogen", {"thinking_level": "low", "max_output_tokens": 4096}))
        self.assertEqual(recorded_free[-1], ("gemini-3.5-flash-lite", {"thinking_level": "medium", "max_output_tokens": 8192}))
        self.assertEqual(recorded_paid, [])

        # 무료 대체 모델도 실패 시 유료 우회 호출은 원래 generation_config(low/4096)로 복원
        pool2 = GeminiClientPool(free_api_key="free", paid_api_key="paid", mode="auto")
        recorded_free.clear()
        recorded_paid.clear()
        pool2._free_client = SimpleNamespace(interactions=_FreeInteractions(fail_alt=True))  # type: ignore[assignment]
        pool2._paid_client = SimpleNamespace(interactions=_PaidInteractions())  # type: ignore[assignment]
        with mock.patch("deep_dive.gemini_pool.time.sleep"):
            _, tier2 = pool2.create_interaction(
                model="gemini-4-hydrogen",
                stage="기사 선별",
                free_fallback_model="gemini-3.5-flash-lite",
                free_fallback_generation_config={"thinking_level": "medium", "max_output_tokens": 8192},
                generation_config=orig_cfg,
                input="headlines",
            )
        self.assertEqual(tier2, "paid")
        self.assertEqual(recorded_free[-1], ("gemini-3.5-flash-lite", {"thinking_level": "medium", "max_output_tokens": 8192}))
        self.assertEqual(recorded_paid, [("gemini-4-hydrogen", {"thinking_level": "low", "max_output_tokens": 4096})])

        # 2) select_articles: 기본(hydrogen + flash-lite 폴백) 및 직접 flash-lite 지정 시 thinking_level 검증
        now = datetime.now(timezone.utc)
        candidates = [
            ArticleCandidate(
                article_id=f"id-{i}",
                section="Technology",
                title=f"Story {i}",
                trail_text=f"Summary {i}",
                url=f"https://example.com/{i}",
                published_at=now,
                wordcount=800,
                source=("The Guardian", "BBC", "CNBC", "NPR")[i % 4],
            )
            for i in range(1, 13)
        ]
        valid_json = json.dumps(
            {
                "selected": [
                    {"candidate_index": i, "category_kr": "테크·AI"}
                    for i in range(1, 12)
                ]
            }
        )

        captured: list[dict] = []

        class _CapturingPool:
            def create_interaction(self, **kwargs: object) -> tuple[object, str]:
                captured.append(dict(kwargs))
                return SimpleNamespace(output_text=valid_json), "free"

        clean_env = {
            k: v
            for k, v in os.environ.items()
            if k
            not in (
                "GEMINI_SELECTION_MODEL",
                "GEMINI_MODEL",
                "GEMINI_SELECTION_FREE_FALLBACK_MODEL",
                "GEMINI_SELECTION_THINKING",
                "GEMINI_SELECTION_FREE_FALLBACK_THINKING",
            )
        }
        with mock.patch.dict(os.environ, clean_env, clear=True):
            picked = select_articles(candidates, gemini_pool=_CapturingPool())  # type: ignore[arg-type]
            self.assertEqual(len(picked), 11)
            self.assertEqual(captured[-1]["model"], "gemini-4-hydrogen")
            self.assertEqual(
                captured[-1]["generation_config"],
                {"thinking_level": "low", "max_output_tokens": 4096},
            )
            self.assertEqual(captured[-1]["free_fallback_model"], "gemini-3.5-flash-lite")
            self.assertEqual(
                captured[-1]["free_fallback_generation_config"],
                {"thinking_level": "medium", "max_output_tokens": 8192},
            )

            picked_lite = select_articles(
                candidates, model="gemini-3.5-flash-lite", gemini_pool=_CapturingPool()  # type: ignore[arg-type]
            )
            self.assertEqual(len(picked_lite), 11)
            self.assertEqual(captured[-1]["model"], "gemini-3.5-flash-lite")
            self.assertEqual(
                captured[-1]["generation_config"],
                {"thinking_level": "medium", "max_output_tokens": 8192},
            )

    def test_stage1_study_note_corruption_detection_and_auto_retry(self) -> None:
        """Stage 1 기본 thinking=medium, 구조 붕괴('a'/'b'/'c' 더미·라벨 폭주) 감지 및 1회 자동 재시도 복구를 검증합니다."""
        import os
        from types import SimpleNamespace
        from unittest import mock

        from deep_dive.writer import (
            DEFAULT_NOTE_QUALITY_RETRIES,
            DEFAULT_NOTE_THINKING,
            _step_down_thinking_level,
            find_study_note_corruption_issues,
            generate_study_note,
        )

        # 1) 기본값은 medium / 재시도 1회, 재시도 시 단계적 하향
        self.assertEqual(DEFAULT_NOTE_THINKING, "medium")
        self.assertEqual(DEFAULT_NOTE_QUALITY_RETRIES, 1)
        self.assertEqual(_step_down_thinking_level("gemini-4-hydrogen", "xhigh"), "high")
        self.assertEqual(_step_down_thinking_level("gemini-4-hydrogen", "high"), "medium")
        self.assertEqual(_step_down_thinking_level("gemini-4-hydrogen", "medium"), "low")
        self.assertEqual(_step_down_thinking_level("gemini-4-hydrogen", "low"), "low")

        # 2) 정상 노트 및 오탐 방지 회귀 케이스(영어 바이그램 반복, 2글자 약어, 일반 표현)는 문제 0건
        healthy_note = _sample_note()
        self.assertEqual(find_study_note_corruption_issues(healthy_note), [])

        edge_healthy_note = healthy_note.model_copy(
            update={
                "summary_table": [
                    SummaryTableRow(item="AI", detail_kr="item은 실험 조건별 정확도를 비교한 지표다."),
                    SummaryTableRow(item="US", detail_kr="미국 표본 집단에서의 장기 추적 결과를 정리했다."),
                    SummaryTableRow(item="지연 회상 성과", detail_kr="7일 이상 지연 검사에서 인출 연습이 일관된 우위"),
                ],
                "key_quotes": [
                    KeyQuote(
                        quote_original=(
                            "The structure of the argument depends on the evidence of the study "
                            "and the interpretation of the primary data across cohorts."
                        ),
                        translation_kr="잠깐, 이 논증의 구조는 코호트 전반의 연구 근거와 1차 자료 해석에 달려 있다.",
                        source_label="EU",
                    ),
                    healthy_note.key_quotes[1],
                ],
            }
        )
        self.assertEqual(find_study_note_corruption_issues(edge_healthy_note), [])

        # 3) 2026-12-03 실제 붕괴 사례 재현(라벨 길이 폭주 + 'a'/'b'/'c' 더미)
        corrupted_note = healthy_note.model_copy(
            update={
                "summary_table": [
                    SummaryTableRow(
                        item=(
                            "소비 지출 급감 (2020년 4월 저점 대비 2월 기준 변화율 및 비중 분석 결과 "
                            "요약 표기 반영 확인 포함 내역 정리 항목 수정 확인 완료 항목 정리 완료 점검 완료 — 아, 깔끔하게 표기해야 함!)"
                        ),
                        detail_kr="잠깐, item은 간결한 항목명이어야 한다.",
                    ),
                    SummaryTableRow(
                        item="소비 지출 급감 (원문 요약 수치만 서술해야 함!)",
                        detail_kr="아차, 실수 방지",
                    ),
                    SummaryTableRow(
                        item="소비 지출 급감 (정리본 확인 완료 반영!)",
                        detail_kr="잠시만, 바로 수정해서 출력한다!",
                    ),
                ],
                "key_quotes": [
                    KeyQuote(quote_original="a", translation_kr="b", source_label="c"),
                    KeyQuote(quote_original="a", translation_kr="b", source_label="c"),
                ],
                "author_stated_limitations_kr": ["a"],
                "author_conclusions_kr": ["a", "b"],
                "chapters": [
                    ChapterBlueprint(chapter_number=i, title_kr="a", focus_kr="a", key_points=["a", "a"])
                    for i in range(1, 5)
                ],
            }
        )
        issues = find_study_note_corruption_issues(corrupted_note)
        self.assertTrue(len(issues) >= 10, f"expected many corruption issues, got: {issues}")
        joined = "\n".join(issues)
        self.assertIn("summary_table[1].item", joined)
        self.assertIn("key_quotes[1].quote_original", joined)
        self.assertIn("chapters[1].title_kr", joined)

        # 4) generate_study_note: 1차 호출이 붕괴 JSON 반환 시 thinking=medium -> low로 자동 재시도 후 복구
        doc = FetchedDocument(
            candidate=SourceCandidate(
                title="The Economic Impacts of COVID-19",
                url="https://example.org/covid-qje",
                source_name="QJE",
                theme_id="econ_geopolitics",
            ),
            full_text="Private sector data tracking economic impacts of COVID-19. " * 100,
            text_source="pmc_xml",
        )
        theme = resolve_theme_slot("econ_geopolitics")
        decision = CurationDecision(
            mode="single_deep_dive",
            unifying_angle_kr="민간 실시간 데이터로 본 코로나19 경제 충격",
            sub_subject_kr="거시경제·실증 데이터 분석",
            picks=[CuratedPick(candidate_index=1, why_selected_kr="대표 실증 연구")],
        )

        corrupted_json = corrupted_note.model_dump_json()
        healthy_json = healthy_note.model_dump_json()
        recorded_calls: list[dict] = []

        class _SequencedPool:
            def __init__(self, responses: list[str]) -> None:
                self._responses = list(responses)

            def active_tier_for(self, _model: str = "") -> str:
                return "free"

            def create_interaction(self, **kwargs: object) -> tuple[object, str]:
                recorded_calls.append(dict(kwargs))
                payload = self._responses.pop(0)
                return SimpleNamespace(output_text=payload), "free"

        clean_env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("DEEP_NOTE_MODEL", "DEEP_NOTE_THINKING")
        }
        with mock.patch.dict(os.environ, clean_env, clear=True):
            recovered = generate_study_note(
                docs=[doc],
                theme=theme,
                decision=decision,
                gemini_pool=_SequencedPool([corrupted_json, healthy_json]),  # type: ignore[arg-type]
            )
            self.assertEqual(recovered.episode_title_kr, healthy_note.episode_title_kr)
            self.assertEqual(len(recorded_calls), 2)
            self.assertEqual(recorded_calls[0]["generation_config"]["thinking_level"], "medium")
            self.assertEqual(recorded_calls[1]["generation_config"]["thinking_level"], "low")
            # Implicit Context Caching 보존: 원문 프리픽스가 바이트 동일해야 함
            self.assertTrue(
                str(recorded_calls[1]["input"]).startswith(str(recorded_calls[0]["input"]))
            )

            # 5) 재시도 소진 시에도 계속 붕괴되면 조용히 통과시키지 않고 RuntimeError 발생
            with self.assertRaises(RuntimeError):
                generate_study_note(
                    docs=[doc],
                    theme=theme,
                    decision=decision,
                    gemini_pool=_SequencedPool([corrupted_json, corrupted_json]),  # type: ignore[arg-type]
                    max_quality_retries=1,
                )

    def test_gemini_decision_pool_and_usage_tracker(self) -> None:
        from types import SimpleNamespace
        from unittest import mock

        from deep_dive.gemini_pool import GeminiClientPool
        from usage_tracker import RunUsageTracker

        # 1) auto 모드에서 유료 키가 있으면 decision 그룹은 기본 유료 티어를 선택하고 text 그룹과 독립
        pool = GeminiClientPool(free_api_key="free-key", paid_api_key="paid-key", mode="auto")
        self.assertEqual(pool.active_tier_for("gemini-4-hydrogen"), "free")
        self.assertEqual(pool.active_tier_for("gemini-decision-2"), "paid")

        # 2) mode="free" 또는 GEMINI_DECISION_TIER=free이면 무료 키 사용
        pool_free = GeminiClientPool(free_api_key="free-key", paid_api_key="paid-key", mode="free")
        self.assertEqual(pool_free.active_tier_for("gemini-decision-2"), "free")
        with mock.patch.dict("os.environ", {"GEMINI_DECISION_TIER": "free"}):
            pool_env_free = GeminiClientPool(free_api_key="free-key", paid_api_key="paid-key", mode="auto")
            self.assertEqual(pool_env_free.active_tier_for("gemini-decision-2"), "free")

        # 3) create_decision 호출 + UsageTracker 과금 검증 ($0.10/1M input, $0 output)
        recorded: list[dict] = []

        class _FakeDecisions:
            def create(self, **kwargs: object) -> object:
                recorded.append(dict(kwargs))
                return SimpleNamespace(
                    answers={"q1": SimpleNamespace(noul=0.92, confidence=0.92)},
                    usage=SimpleNamespace(
                        total_input_tokens=10_000,
                        total_output_tokens=0,
                        total_tokens=10_000,
                    ),
                )

        pool._paid_client = SimpleNamespace(decisions=_FakeDecisions())  # type: ignore[assignment]
        tracker = RunUsageTracker(api_tier="free")
        resp, used_tier = pool.create_decision(
            input="sample context",
            questions={"q1": {"type": "noul", "instructions": "Test?"}},
            stage="기사 선별 (1차 평가)",
            usage_tracker=tracker,
        )
        self.assertEqual(used_tier, "paid")
        self.assertEqual(recorded[0]["model"], "gemini-decision-2")
        self.assertAlmostEqual(resp.answers["q1"].noul, 0.92)
        self.assertEqual(tracker.total_input_tokens, 10_000)
        self.assertEqual(tracker.total_billable_output_tokens, 0)
        self.assertAlmostEqual(tracker.actual_paid_usd(), 0.001, places=6)
        self.assertFalse(tracker.fallback_to_paid)

    def test_morning_briefing_decision_selection_and_fallback(self) -> None:
        from datetime import datetime, timezone
        import json
        import os
        from types import SimpleNamespace
        from unittest import mock

        from curator import select_articles
        from guardian_fetcher import ArticleCandidate

        now = datetime.now(timezone.utc)
        # 15건: 노이즈 2건, 타매체 중복 속보(g2 & b1) + 동일매체 해설 중복(g2 & g6), 나머지 유효 글로벌 기사 10건
        candidates = [
            ArticleCandidate("g1", "Business", "UK council row escalates", "Local politics.", "https://ex.com/g1", now, 500, "The Guardian"),
            ArticleCandidate("g2", "Technology", "NVIDIA unveils next AI chip architecture", "Major semiconductor shift.", "https://ex.com/g2", now, 900, "The Guardian"),
            ArticleCandidate("b1", "Technology", "NVIDIA announces Rubin GPU roadmap", "AI chip launch.", "https://ex.com/b1", now, 600, "BBC"),
            ArticleCandidate("g6", "Technology", "What NVIDIA chip roadmap reveals for AI supply chain", "Same-outlet explainer.", "https://ex.com/g6", now, 800, "The Guardian"),
            ArticleCandidate("c1", "Economy", "Fed signals pause on rate cuts", "Macro monetary policy.", "https://ex.com/c1", now, 700, "CNBC"),
            ArticleCandidate("n1", "Science", "Brain sleep clearance mechanism discovered", "Neuroscience breakthrough.", "https://ex.com/n1", now, 800, "NPR"),
            ArticleCandidate("g3", "Environment", "Data centers drive grid power overhaul", "Energy infra bottleneck.", "https://ex.com/g3", now, 850, "The Guardian"),
            ArticleCandidate("b2", "World", "EU tightens semiconductor export controls", "Geopolitics and supply chain.", "https://ex.com/b2", now, 750, "BBC"),
            ArticleCandidate("c2", "Finance", "Global M&A rebounds in cloud software", "Corporate consolidation.", "https://ex.com/c2", now, 650, "CNBC"),
            ArticleCandidate("n2", "Technology", "Open-weight reasoning models narrow frontier gap", "AI competition.", "https://ex.com/n2", now, 700, "NPR"),
            ArticleCandidate("g4", "Science", "GLP-1 trial shows cardiovascular benefit", "Clinical trial results.", "https://ex.com/g4", now, 900, "The Guardian"),
            ArticleCandidate("b3", "Business", "Shipping chokepoints reshape Asia-Europe trade", "Supply chain shift.", "https://ex.com/b3", now, 700, "BBC"),
            ArticleCandidate("c3", "Technology", "Robotics startups scale factory deployment", "Industrial automation.", "https://ex.com/c3", now, 650, "CNBC"),
            ArticleCandidate("n3", "World", "Celebrity awards show sparks fashion debate", "Entertainment fluff.", "https://ex.com/n3", now, 400, "NPR"),
            ArticleCandidate("g5", "World", "Copper supply crunch threatens grid buildout", "Energy transition.", "https://ex.com/g5", now, 800, "The Guardian"),
        ]

        class _FakeDecisionPool:
            def __init__(self, fail_decision: bool = False) -> None:
                self.fail_decision = fail_decision
                self.decision_calls: list[dict] = []
                self.interaction_calls: list[dict] = []

            def create_decision(self, **kwargs: object) -> tuple[object, str]:
                if self.fail_decision:
                    raise RuntimeError("Decisions endpoint unavailable")
                self.decision_calls.append(dict(kwargs))
                questions = kwargs["questions"]
                assert isinstance(questions, dict)
                answers: dict[str, object] = {}
                if any(k.startswith("n_") for k in questions):
                    cat_map = {
                        1: "global_affairs", 2: "tech_ai", 3: "tech_ai", 4: "tech_ai", 5: "econ_invest",
                        6: "health_science", 7: "infra_energy", 8: "global_affairs", 9: "global_corp",
                        10: "tech_ai", 11: "health_science", 12: "global_affairs", 13: "infra_energy",
                        14: "global_affairs", 15: "infra_energy",
                    }
                    for i in range(1, len(candidates) + 1):
                        is_noise = i in (1, 14)
                        answers[f"n_{i}"] = SimpleNamespace(noul=0.92 if is_noise else 0.05, confidence=0.92)
                        answers[f"s_{i}"] = SimpleNamespace(
                            score=0.2 if is_noise else (3.8 - i * 0.05),
                            confidence=0.88,
                        )
                        answers[f"c_{i}"] = SimpleNamespace(choice=cat_map[i], confidence=0.90)
                else:
                    # 2패스 중복 판별: 타매체(0,1) + 동일매체 해설(0,2) 모두 중복 판정 (0.88 >= 0.85 검증)
                    # 비핵심 경계 쌍은 0.81 (< 0.85)로 응답해 상향된 임계값에서 유지되는지 함께 검증
                    for qk in questions:
                        is_nvidia_dup = qk in ("dup_0_1", "dup_0_2")
                        answers[qk] = SimpleNamespace(
                            noul=0.88 if is_nvidia_dup else 0.81, confidence=0.85
                        )
                return SimpleNamespace(answers=answers, usage=None), "paid"

            def create_interaction(self, **kwargs: object) -> tuple[object, str]:
                self.interaction_calls.append(dict(kwargs))
                payload = json.dumps(
                    {"selected": [{"candidate_index": i, "category_kr": "테크·AI"} for i in range(1, 12)]}
                )
                return SimpleNamespace(output_text=payload), "free"

        clean_env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("GEMINI_SELECTION_MODEL", "GEMINI_MODEL", "GEMINI_USE_DECISION_SELECTION")
        }
        with mock.patch.dict(os.environ, clean_env, clear=True):
            pool = _FakeDecisionPool(fail_decision=False)
            picked = select_articles(candidates, gemini_pool=pool)  # type: ignore[arg-type]
            picked_ids = [art.article_id for art, _ in picked]
            self.assertEqual(len(picked), 11)
            self.assertNotIn("g1", picked_ids)
            self.assertNotIn("n3", picked_ids)
            # 타매체 중복(b1)과 동일매체 해설 중복(g6) 모두 탈락하고 g2만 살아남아야 함
            self.assertIn("g2", picked_ids)
            self.assertNotIn("b1", picked_ids)
            self.assertNotIn("g6", picked_ids)
            # 루브릭은 shared_input에 1회만 포함되고 개별 n_1 질문은 criteria를 반복하지 않음
            self.assertIn("[Evaluation Rubric for Articles 1..N]", str(pool.decision_calls[0]["input"]))
            self.assertNotIn("criteria", pool.decision_calls[0]["questions"]["n_1"])
            self.assertIn("dup_0_2", pool.decision_calls[1]["questions"])
            # 앞쪽 배치 규칙: 테크·AI / 경제·투자 / 글로벌 기업이 인프라·건강·시사보다 앞에 위치
            front_cats = {"테크·AI", "경제·투자", "글로벌 기업"}
            seen_back = False
            for _, cat_kr in picked:
                if cat_kr not in front_cats:
                    seen_back = True
                elif seen_back:
                    self.fail(f"Front category {cat_kr} appeared after back category in {picked}")
            self.assertEqual(len(pool.interaction_calls), 0)

            # Decisions 실패 시 기존 생성형 LLM(create_interaction)으로 안전 폴백
            fallback_pool = _FakeDecisionPool(fail_decision=True)
            picked_fb = select_articles(candidates, gemini_pool=fallback_pool)  # type: ignore[arg-type]
            self.assertEqual(len(picked_fb), 11)
            self.assertEqual(len(fallback_pool.interaction_calls), 1)

    def test_deep_dive_decision_prescreen_and_doc_gate(self) -> None:
        from types import SimpleNamespace
        from unittest import mock

        from deep_dive.curator import (
            curate_candidates,
            prescreen_curator_pool,
            validate_fetched_document_with_decision,
        )
        from deep_dive.models import FetchedDocument, SourceCandidate
        from deep_dive.themes import resolve_theme_slot

        theme = resolve_theme_slot("humanities_society")
        # 42건 후보: 기존 35건 컷에서 밀려날 수 있는 40번째 에세이 후보에 최고 점수 부여 검증
        cands = [
            SourceCandidate(
                title=f"Journal Paper {i}",
                url=f"https://example.org/j/{i}",
                source_name="Journal X",
                theme_id="humanities_society",
                abstract="Abstract text",
                venue_type="journal",
                wos_editions=["SSCI"],
            )
            for i in range(1, 36)
        ] + [
            SourceCandidate(
                title=f"Editorial Essay {i}",
                url=f"https://example.org/e/{i}",
                source_name="Aeon",
                theme_id="humanities_society",
                abstract="Deep philosophical essay.",
                venue_type="essay",
                authority_tier=1,
            )
            for i in range(36, 43)
        ]

        class _FakeDeepPool:
            def __init__(self, reject_doc: bool = False, fail: bool = False) -> None:
                self.reject_doc = reject_doc
                self.fail = fail
                self.decision_calls: list[dict] = []
                self.interaction_calls: list[dict] = []

            def create_decision(self, **kwargs: object) -> tuple[object, str]:
                if self.fail:
                    raise RuntimeError("boom")
                self.decision_calls.append(dict(kwargs))
                questions = kwargs["questions"]
                assert isinstance(questions, dict)
                answers: dict[str, object] = {}
                if "is_substantive_body" in questions:
                    answers["is_substantive_body"] = SimpleNamespace(
                        noul=0.12 if self.reject_doc else 0.94, confidence=0.92
                    )
                    answers["is_clean_text"] = SimpleNamespace(noul=0.91, confidence=0.91)
                    answers["is_not_stub_or_notice"] = SimpleNamespace(noul=0.93, confidence=0.93)
                else:
                    for i in range(1, len(cands) + 1):
                        is_top_essay = i == 40
                        answers[f"fit_{i}"] = SimpleNamespace(score=3.95 if is_top_essay else 2.0, confidence=0.9)
                        answers[f"dep_{i}"] = SimpleNamespace(score=3.95 if is_top_essay else 2.0, confidence=0.9)
                        answers[f"exc_{i}"] = SimpleNamespace(noul=0.92 if i == 1 else 0.05, confidence=0.9)
                return SimpleNamespace(answers=answers, usage=None), "paid"

            def create_interaction(self, **kwargs: object) -> tuple[object, str]:
                self.interaction_calls.append(dict(kwargs))
                payload = (
                    '{"mode":"single_deep_dive","unifying_angle_kr":"테스트 관통 질문",'
                    '"sub_subject_kr":"철학·제도","picks":[{"candidate_index":1,"why_selected_kr":"최고 점수"}],'
                    '"backup_picks":[]}'
                )
                return SimpleNamespace(output_text=payload), "free"

        pool = _FakeDeepPool()
        screened = prescreen_curator_pool(
            candidates=cands,
            theme=theme,
            gemini_pool=pool,  # type: ignore[arg-type]
            max_pool=20,
        )
        self.assertEqual(len(screened), 20)
        self.assertEqual(screened[0].title, "Editorial Essay 40")
        self.assertNotIn("Journal Paper 1", [c.title for c in screened])

        # preselected_pool 전달 시 인덱스 1이 Editorial Essay 40과 정확히 일치
        decision = curate_candidates(
            candidates=cands,
            theme=theme,
            gemini_pool=pool,  # type: ignore[arg-type]
            preselected_pool=screened,
        )
        self.assertEqual(decision.picks[0].candidate_index, 1)
        self.assertIn("Editorial Essay 40", str(pool.interaction_calls[0]["input"]))

        # 스크리닝 예외 시 build_curator_pool(35건)으로 폴백
        fallback_screened = prescreen_curator_pool(
            candidates=cands,
            theme=theme,
            gemini_pool=_FakeDeepPool(fail=True),  # type: ignore[arg-type]
            max_pool=20,
        )
        self.assertEqual(len(fallback_screened), 35)

        # 문서 품질 게이트 검증 (장문 논문은 앞+중앙+뒤 3분할 발췌 전달)
        long_academic_text = (
            ("Abstract: Introductory summary. " * 90)
            + ("Methods and Results: MIDDLE_EMPIRICAL_RESULTS_MARKER " * 80)
            + ("References: Citation list. " * 90)
        )
        doc = FetchedDocument(
            candidate=cands[-1],
            full_text=long_academic_text,
            text_source="pdf",
        )
        ok_pass, _ = validate_fetched_document_with_decision(doc, gemini_pool=pool)  # type: ignore[arg-type]
        self.assertTrue(ok_pass)
        gate_input = str(pool.decision_calls[-1]["input"])
        self.assertIn("[Head]", gate_input)
        self.assertIn("[Middle Body Excerpt]", gate_input)
        self.assertIn("MIDDLE_EMPIRICAL_RESULTS_MARKER", gate_input)
        self.assertIn("[Tail]", gate_input)

        ok_reject, reason = validate_fetched_document_with_decision(
            doc, gemini_pool=_FakeDeepPool(reject_doc=True)  # type: ignore[arg-type]
        )
        self.assertFalse(ok_reject)
        self.assertIn("페이월", reason)

        # 오류 시 fail-open(True)
        ok_err, _ = validate_fetched_document_with_decision(
            doc, gemini_pool=_FakeDeepPool(fail=True)  # type: ignore[arg-type]
        )
        self.assertTrue(ok_err)

        # manual_pdf는 게이트 생략
        manual_doc = FetchedDocument(
            candidate=cands[-1],
            full_text="User uploaded PDF.",
            text_source="manual_pdf",
        )
        with mock.patch.object(pool, "create_decision") as mock_cd:
            ok_manual, _ = validate_fetched_document_with_decision(manual_doc, gemini_pool=pool)  # type: ignore[arg-type]
            self.assertTrue(ok_manual)
            mock_cd.assert_not_called()

    def test_gemini_pool_embed_contents_failover_and_usage(self) -> None:
        from types import SimpleNamespace
        from unittest import mock

        from deep_dive.gemini_pool import GeminiClientPool
        from usage_tracker import RunUsageTracker

        class _FakeModels:
            def __init__(self, tier: str, log: list[dict]) -> None:
                self.tier = tier
                self.log = log

            def embed_content(self, *, model: str, contents: list, config: object) -> object:
                self.log.append({"tier": self.tier, "model": model, "contents": contents, "config": config})
                if self.tier == "free":
                    raise RuntimeError("429 RESOURCE_EXHAUSTED quota exceeded")
                embs = [
                    SimpleNamespace(
                        values=[3.0, 4.0] + [0.0] * 766,
                        statistics=SimpleNamespace(token_count=12),
                    )
                    for _ in contents
                ]
                return SimpleNamespace(
                    embeddings=embs,
                    usage_metadata=SimpleNamespace(prompt_token_count=len(contents) * 12),
                )

        call_log: list[dict] = []
        pool = GeminiClientPool(free_api_key="free-k", paid_api_key="paid-k", mode="auto")
        self.assertEqual(pool.active_tier_for("gemini-embedding-2"), "free")
        fake_free = SimpleNamespace(models=_FakeModels("free", call_log))
        fake_paid = SimpleNamespace(models=_FakeModels("paid", call_log))
        tracker = RunUsageTracker(api_tier="free")

        with mock.patch.object(
            pool,
            "_get_client",
            side_effect=lambda tier: fake_free if tier == "free" else fake_paid,
        ):
            vecs, used_tier = pool.embed_contents(
                texts=["First paper abstract", "Second paper abstract"],
                stage="테스트 임베딩",
                usage_tracker=tracker,
            )

        self.assertEqual(used_tier, "paid")
        self.assertEqual(pool.active_tier_for("gemini-embedding-2"), "paid")
        self.assertTrue(tracker.fallback_to_paid)
        self.assertEqual(len(vecs), 2)
        self.assertEqual(len(vecs[0]), 768)
        self.assertAlmostEqual(vecs[0][0], 0.6, places=5)
        self.assertAlmostEqual(vecs[0][1], 0.8, places=5)
        # gemini-embedding-2 단일 벡터 합산 방지를 위해 항목별 types.Content로 래핑되었는지 확인
        paid_call = [c for c in call_log if c["tier"] == "paid"][0]
        self.assertEqual(len(paid_call["contents"]), 2)
        self.assertTrue(hasattr(paid_call["contents"][0], "parts"))
        self.assertEqual(tracker.total_input_tokens, 24)
        self.assertAlmostEqual(tracker.actual_paid_usd(), 24 / 1_000_000 * 0.20, places=8)

    def test_morning_embedding_recall_and_cross_day_repeat_dedup(self) -> None:
        from datetime import datetime, timezone
        import json
        import os
        from types import SimpleNamespace
        from unittest import mock

        from curator import DailyBriefing, CuratedArticle, select_articles
        from guardian_fetcher import ArticleCandidate
        from main import load_recent_covered_stories
        from podcast_feed import build_episode_show_notes_html

        # 1) HTML 쇼노트에서 최근 회차 기사 목록 파싱 검증
        briefing = DailyBriefing(
            morning_intro_kr="오늘의 글로벌 요약입니다.",
            articles=[
                CuratedArticle(
                    category_kr="테크·AI",
                    source="CNBC",
                    title_kr="오픈AI, 차세대 추론 모델 공개",
                    title_en="OpenAI launches next-gen reasoning model",
                    summary_bullets=["성능이 향상됐습니다.", "기업용 API 가격을 낮췄습니다."],
                    url="https://example.com/past-1",
                )
            ]
            + [
                CuratedArticle(
                    category_kr="글로벌 시사",
                    source="BBC",
                    title_kr=f"과거 기사 {k}",
                    title_en=f"Past Story {k}",
                    summary_bullets=["요약 문장 A.", "요약 문장 B."],
                    url=f"https://example.com/past-{k}",
                )
                for k in range(2, 11)
            ],
        )
        desc_html = build_episode_show_notes_html(briefing)
        with tempfile.TemporaryDirectory() as tmp:
            pages_dir = Path(tmp)
            ep_dir = pages_dir / "episodes"
            ep_dir.mkdir(parents=True, exist_ok=True)
            (ep_dir / "metadata.json").write_text(
                json.dumps([{"date_slug": "20261213", "description_html": desc_html}], ensure_ascii=False),
                encoding="utf-8",
            )
            recent_stories = load_recent_covered_stories(pages_dir, max_episodes=3)
            self.assertEqual(len(recent_stories), 10)
            self.assertEqual(recent_stories[0]["title_en"], "OpenAI launches next-gen reasoning model")
            self.assertEqual(recent_stories[0]["source"], "CNBC")

        # 2) 당일 교차 카테고리 무겹침 키워드 쌍 + 다일 단순 재탕 제외 + 새 진전 보호 검증
        now = datetime(2026, 12, 14, 0, 0, tzinfo=timezone.utc)
        candidates = [
            ArticleCandidate("a1", "Technology", "Jensen Huang unveils Rubin GPU architecture", "New chip platform.", "https://cnbc.com/a1", now, 700, "CNBC"),
            ArticleCandidate("a2", "World", "Nvidia reveals next generation silicon roadmap", "Semiconductor shift.", "https://guardian.com/a2", now, 700, "The Guardian"),
            ArticleCandidate("a3", "Technology", "Echo recap of OpenAI model launch", "Delayed summary without news.", "https://bbc.com/a3", now, 600, "BBC"),
            ArticleCandidate("a4", "Technology", "OpenAI signs Pentagon safety pact after model launch", "New defense contract.", "https://npr.org/a4", now, 650, "NPR"),
        ] + [
            ArticleCandidate(
                f"k{i}",
                "Business",
                f"Distinct macro development topic {i} alpha beta",
                "Detailed macro report.",
                f"https://example.com/k{i}",
                now,
                600,
                ["The Guardian", "BBC", "CNBC", "NPR"][i % 4],
            )
            for i in range(5, 16)
        ]

        class _FakeMorningPool:
            def __init__(self, fail_embed: bool = False) -> None:
                self.fail_embed = fail_embed
                self.decision_calls: list[dict] = []

            def embed_contents(self, *, texts: list[str], **kwargs: object) -> tuple[list[list[float]], str]:
                if self.fail_embed:
                    raise RuntimeError("Embedding unavailable")
                vecs: list[list[float]] = []
                for idx, t in enumerate(texts):
                    v = [0.0] * 64
                    if "Rubin GPU" in t or "next generation silicon" in t:
                        v[0] = 1.0  # a1, a2는 카테고리와 단어가 달라도 임베딩 유사도 1.0
                    elif "OpenAI" in t:
                        v[1] = 1.0  # a3, a4와 기출 P1의 1:1 임베딩 유사도 1.0 (>= 0.76)
                    else:
                        v[idx + 2] = 1.0
                    vecs.append(v)
                return vecs, "free"

            def create_decision(self, **kwargs: object) -> tuple[object, str]:
                self.decision_calls.append(dict(kwargs))
                questions = kwargs["questions"]
                assert isinstance(questions, dict)
                answers: dict[str, object] = {}
                if any(k.startswith("n_") for k in questions):
                    for i, cand in enumerate(candidates, start=1):
                        cat = "global_affairs" if cand.article_id == "a2" else "tech_ai"
                        answers[f"n_{i}"] = SimpleNamespace(noul=0.05)
                        answers[f"s_{i}"] = SimpleNamespace(score=4.0 - i * 0.05)
                        answers[f"c_{i}"] = SimpleNamespace(choice=cat)
                else:
                    for qk in questions:
                        if qk == "dup_0_1":
                            answers[qk] = SimpleNamespace(noul=0.85)  # a1 vs a2 동일 속보 판정
                        elif qk == "rep_2_0":
                            answers[qk] = SimpleNamespace(noul=0.88)  # a3는 P1의 단순 재탕
                        elif qk == "rep_3_0":
                            answers[qk] = SimpleNamespace(noul=0.15)  # a4는 P1 대비 새 진전
                        else:
                            answers[qk] = SimpleNamespace(noul=0.05)
                return SimpleNamespace(answers=answers, usage=None), "paid"

        clean_env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("GEMINI_SELECTION_MODEL", "GEMINI_MODEL", "GEMINI_USE_DECISION_SELECTION", "GEMINI_USE_EMBEDDING_DEDUP")
        }
        with mock.patch.dict(os.environ, clean_env, clear=True):
            pool = _FakeMorningPool(fail_embed=False)
            picked = select_articles(
                candidates,
                gemini_pool=pool,  # type: ignore[arg-type]
                recent_covered_stories=recent_stories,
            )
            picked_ids = [art.article_id for art, _ in picked]
            self.assertEqual(len(picked), 11)
            pass2_questions = pool.decision_calls[1]["questions"]
            self.assertIn("dup_0_1", pass2_questions)
            self.assertIn("rep_2_0", pass2_questions)
            self.assertIn("rep_3_0", pass2_questions)
            # 무관한 후보(k5 등)에는 다일 재탕 질문이 생성되지 않아야 함
            self.assertFalse(any(qk.startswith("rep_4_") for qk in pass2_questions))
            self.assertIn("a1", picked_ids)
            self.assertNotIn("a2", picked_ids)  # 당일 임베딩 리콜 + Decision 판별로 제거
            self.assertNotIn("a3", picked_ids)  # 최근 회차 단순 재탕 제거
            self.assertIn("a4", picked_ids)     # 새 진전 포함 후속 보도는 유지

            # 임베딩 오류 시에도 기존 휴리스틱으로 fail-open 정상 동작
            fail_pool = _FakeMorningPool(fail_embed=True)
            picked_fb = select_articles(
                candidates,
                gemini_pool=fail_pool,  # type: ignore[arg-type]
                recent_covered_stories=recent_stories,
            )
            self.assertEqual(len(picked_fb), 11)

    def test_deep_dive_embedding_history_backfill_mirror_and_fatigue(self) -> None:
        import json
        from types import SimpleNamespace
        from unittest import mock

        from deep_dive.curator import curate_candidates, prescreen_curator_pool
        from deep_dive.embedding_store import (
            append_episode_embedding,
            load_history_store,
            sync_history_store_with_metadata,
        )
        from deep_dive.models import (
            CurationDecision,
            CuratedPick,
            FetchedDocument,
            SourceCandidate,
        )
        from deep_dive.themes import resolve_theme_slot

        theme = resolve_theme_slot("science_mind")

        class _FakeEmbedDecisionPool:
            def __init__(self, fail_embed: bool = False) -> None:
                self.fail_embed = fail_embed
                self.embed_calls: list[list[str]] = []
                self.interaction_calls: list[dict] = []

            def embed_contents(self, *, texts: list[str], **kwargs: object) -> tuple[list[list[float]], str]:
                if self.fail_embed:
                    raise RuntimeError("Embedding 503")
                self.embed_calls.append(list(texts))
                vecs: list[list[float]] = []
                for t in texts:
                    v = [0.0] * 768
                    low = t.lower()
                    if "sleep consolidation" in low or "수면과 기억 공고화" in low:
                        v[0] = 1.0
                    elif "circadian memory" in low:
                        # cos sim = 0.85 (>= 0.76 fatigue, < 0.92 mirror)
                        v[0] = 0.85
                        v[1] = (1.0 - 0.85 ** 2) ** 0.5
                    elif "alzheimer molecular" in low:
                        # cos sim = 0.80 (>= 0.76 recall, Decision에서 오탐 해제)
                        v[0] = 0.80
                        v[4] = (1.0 - 0.80 ** 2) ** 0.5
                    elif "mirror twin paper" in low:
                        # cos sim = 0.96 (>= 0.92 mirror)
                        v[0] = 0.96
                        v[2] = (1.0 - 0.96 ** 2) ** 0.5
                    else:
                        v[3] = 1.0
                    vecs.append(v)
                return vecs, "free"

            def create_decision(self, **kwargs: object) -> tuple[object, str]:
                questions = kwargs["questions"]
                assert isinstance(questions, dict)
                raw_input = str(kwargs.get("input") or "")
                c_title_by_num: dict[str, str] = {}
                for line in raw_input.splitlines():
                    if line.startswith("[C") and "]" in line:
                        tag = line[2 : line.index("]")]
                        c_title_by_num[tag] = line.lower()
                answers: dict[str, object] = {}
                for qk in questions:
                    if qk.startswith("fit_") or qk.startswith("dep_"):
                        answers[qk] = SimpleNamespace(score=3.0)
                    elif qk.startswith("exc_"):
                        answers[qk] = SimpleNamespace(noul=0.05)
                    elif qk.startswith("fat_"):
                        c_num = qk.split("_")[1]
                        c_line = c_title_by_num.get(c_num, "")
                        if "circadian memory" in c_line:
                            answers[qk] = SimpleNamespace(noul=0.88)
                        elif "alzheimer molecular" in c_line:
                            answers[qk] = SimpleNamespace(noul=0.12)
                        else:
                            answers[qk] = SimpleNamespace(noul=0.10)
                return SimpleNamespace(answers=answers, usage=None), "paid"

            def create_interaction(self, **kwargs: object) -> tuple[object, str]:
                self.interaction_calls.append(dict(kwargs))
                payload = (
                    '{"mode":"single_deep_dive","unifying_angle_kr":"테스트 관통 질문",'
                    '"sub_subject_kr":"신경과학","picks":[{"candidate_index":1,"why_selected_kr":"신선한 주제"}],'
                    '"backup_picks":[]}'
                )
                return SimpleNamespace(output_text=payload), "free"

        with tempfile.TemporaryDirectory() as tmp:
            deep_dir = Path(tmp)
            ep_dir = deep_dir / "episodes"
            ep_dir.mkdir(parents=True, exist_ok=True)
            (ep_dir / "metadata.json").write_text(
                json.dumps(
                    [
                        {
                            "guid": "deep-dive-2026-12-10-science_mind-120000",
                            "date_slug": "2026-12-10",
                            "theme_id": "science_mind",
                            "title": "[종합과학·뇌인지] 수면과 기억 공고화 메커니즘 | 2026.12.10",
                            "subtitle_kr": "서파 수면이 해마 기억을 공고화하는 과정",
                            "sub_subject_kr": "수면 신경과학",
                            "source_urls": ["https://example.org/orig-sleep"],
                            "description_html": (
                                "<section id='sec-sources'><ul>"
                                "<li><strong>Sleep Consolidation in Hippocampal Networks</strong> "
                                "<a href='https://example.org/orig-sleep'>원문 보기</a></li>"
                                "</ul></section>"
                            ),
                        }
                    ],
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            pool = _FakeEmbedDecisionPool()
            store1 = sync_history_store_with_metadata(deep_dir, gemini_pool=pool)  # type: ignore[arg-type]
            self.assertEqual(len(store1["entries"]), 1)
            self.assertTrue(store1["entries"][0].get("embed_text"))
            self.assertEqual(len(pool.embed_calls), 1)
            # 2회차 호출은 멱등성(추가 임베딩 호출 0회)
            store2 = sync_history_store_with_metadata(deep_dir, gemini_pool=pool)  # type: ignore[arg-type]
            self.assertEqual(len(store2["entries"]), 1)
            self.assertEqual(len(pool.embed_calls), 1)

            # 모델/차원 불일치 시 빈 스토어로 간주 후 재백필
            hist_path = ep_dir / "history_embeddings.json"
            bad_store = json.loads(hist_path.read_text(encoding="utf-8"))
            bad_store["model"] = "legacy-model"
            hist_path.write_text(json.dumps(bad_store), encoding="utf-8")
            store3 = sync_history_store_with_metadata(deep_dir, gemini_pool=pool)  # type: ignore[arg-type]
            self.assertEqual(store3["model"], "gemini-embedding-2")
            self.assertEqual(len(pool.embed_calls), 2)

            # 미러 차단(>=0.92), 유사 주제 감점(0.76~0.92), 프롬프트 힌트 검증
            mirror_cand = SourceCandidate(
                title="Mirror Twin Paper on Sleep",
                url="https://arxiv.org/abs/9999.0001",
                source_name="arXiv",
                theme_id="science_mind",
                abstract="Mirror twin paper.",
            )
            fatigue_cand = SourceCandidate(
                title="Circadian Memory Study",
                url="https://example.org/circadian",
                source_name="Nature",
                theme_id="science_mind",
                abstract="Circadian memory interactions.",
            )
            false_pos_cand = SourceCandidate(
                title="Alzheimer Molecular Drug Trial",
                url="https://example.org/alzheimer",
                source_name="Nature",
                theme_id="science_mind",
                abstract="Tau phosphorylation pathway inhibition in Alzheimer models.",
            )
            fresh_cands = [
                SourceCandidate(
                    title=f"Fresh Neuroplasticity Topic {i}",
                    url=f"https://example.org/fresh/{i}",
                    source_name="Neuron",
                    theme_id="science_mind",
                    abstract="Novel neuroplasticity findings.",
                )
                for i in range(1, 23)
            ]
            all_cands = [mirror_cand, fatigue_cand, false_pos_cand] + fresh_cands
            matches_out: dict = {}
            pre_audit: dict = {}
            screened = prescreen_curator_pool(
                candidates=all_cands,
                theme=theme,
                gemini_pool=pool,  # type: ignore[arg-type]
                max_pool=20,
                history_entries=store3["entries"],
                history_matches_out=matches_out,
                today_kst=datetime(2026, 12, 14, 18, 0, tzinfo=KST),
                audit_out=pre_audit,
            )
            screened_titles = [c.title for c in screened]
            self.assertNotIn("Mirror Twin Paper on Sleep", screened_titles)
            # 진짜 주제 중복(fatigue_cand)은 Decision 검증 후 감점, 무관한 임베딩 오탐(false_pos_cand)은 감점 해제
            self.assertIn(id(fatigue_cand), matches_out)
            self.assertGreater(matches_out[id(fatigue_cand)].fatigue_penalty, 0.5)
            self.assertAlmostEqual(matches_out[id(fatigue_cand)].decision_prob or 0.0, 0.88, places=2)
            self.assertNotIn(id(false_pos_cand), matches_out)
            self.assertNotEqual(screened[0].title, "Circadian Memory Study")
            evals_by_title = {
                e["title"]: e for e in pre_audit["history_embedding"]["embedding_evaluations"]
            }
            self.assertEqual(evals_by_title["Circadian Memory Study"]["classification"], "fatigue")
            self.assertEqual(
                evals_by_title["Alzheimer Molecular Drug Trial"]["classification"],
                "cleared_by_decision",
            )

            # curate_candidates 프롬프트에 fatigue_cand만 [기출 유사: ...] 주석 포함 확인
            curate_candidates(
                candidates=all_cands,
                theme=theme,
                gemini_pool=pool,  # type: ignore[arg-type]
                preselected_pool=[fatigue_cand, false_pos_cand] + fresh_cands[:4],
                history_matches=matches_out,
            )
            curator_input = str(pool.interaction_calls[0]["input"])
            self.assertEqual(curator_input.count("[기출 유사: 2026-12-10"), 1)

            # 신규 발행분 append + 순수 영어 embed_text 저장 + max_entries 상한 트리밍 검증
            new_doc = FetchedDocument(
                candidate=fresh_cands[0],
                full_text="Full neuroplasticity paper body. " * 40,
                text_source="html",
                char_count=1200,
            )
            ok_append = append_episode_embedding(
                deep_dir,
                guid="deep-dive-2026-12-14-science_mind-181700",
                date_slug="2026-12-14",
                theme_id="science_mind",
                note=_sample_note(),
                docs=[new_doc],
                decision=CurationDecision(
                    mode="single_deep_dive",
                    unifying_angle_kr="신규 주제",
                    sub_subject_kr="신경가소성",
                    picks=[CuratedPick(candidate_index=1, why_selected_kr="신선")],
                ),
                gemini_pool=pool,  # type: ignore[arg-type]
                max_entries=1,
            )
            self.assertTrue(ok_append)
            trimmed = load_history_store(deep_dir)
            self.assertEqual(len(trimmed["entries"]), 1)
            self.assertEqual(trimmed["entries"][0]["date_slug"], "2026-12-14")
            saved_embed_text = trimmed["entries"][0].get("embed_text", "")
            self.assertIn("Primary Source 1 Title:", saved_embed_text)
            self.assertNotIn("Title (KR):", saved_embed_text)

            # 임베딩 API 오류 시 fail-open 정상 동작
            fail_pool = _FakeEmbedDecisionPool(fail_embed=True)
            screened_fb = prescreen_curator_pool(
                candidates=all_cands,
                theme=theme,
                gemini_pool=fail_pool,  # type: ignore[arg-type]
                max_pool=20,
                history_entries=store3["entries"],
                today_kst=datetime(2026, 12, 14, 18, 0, tzinfo=KST),
            )
            self.assertEqual(len(screened_fb), 20)

    def test_youtube_friendly_rss_descriptions_and_no_publish_time(self) -> None:
        import json
        import xml.etree.ElementTree as ET

        from bs4 import BeautifulSoup
        from curator import CuratedArticle, DailyBriefing
        from deep_dive.models import CurationDecision, CuratedPick, FetchedDocument, SourceCandidate
        from deep_dive.themes import resolve_theme_slot
        from deep_dive.web_publisher import publish_deep_dive
        from podcast_feed import publish_podcast_episode, rebuild_unified_root_feed

        briefing = DailyBriefing(
            morning_intro_kr="오늘 아침 글로벌 시장은 반도체 공급망과 통화정책 전환에 주목했습니다.",
            articles=[
                CuratedArticle(
                    category_kr="테크·AI",
                    source=["The Guardian", "BBC", "CNBC", "NPR"][i % 4],
                    title_kr=f"글로벌 핵심 뉴스 헤드라인 {i}",
                    title_en=f"Global Headline {i}",
                    summary_bullets=[
                        f"상세 요약 문장 A-{i}는 웹 아카이브에서만 길게 제공됩니다.",
                        f"상세 요약 문장 B-{i}는 구체적 수치 99.{i}%를 포함합니다.",
                    ],
                    url=f"https://example.com/news/{i}",
                )
                for i in range(1, 11)
            ],
        )

        theme = resolve_theme_slot("science_mind")
        note = _sample_note()
        decision = CurationDecision(
            mode="single_deep_dive",
            unifying_angle_kr="능동 인출의 기억 공고화 메커니즘",
            sub_subject_kr="학습·메타인지",
            picks=[CuratedPick(candidate_index=1, why_selected_kr="대표 메타분석 리뷰")],
        )
        doc = FetchedDocument(
            candidate=SourceCandidate(
                title="Retrieval Practice Review",
                url="https://pmc.ncbi.nlm.nih.gov/articles/PMC999999/",
                source_name="Trends in Cognitive Sciences",
                theme_id="science_mind",
                published="2026-11",
            ),
            full_text="Full text body " * 200,
            text_source="pmc_xml",
        )
        usage_footer = "<hr/><p><small><strong>📊 이번 회차 생성 리포트</strong><br/>• Gemini API 비용 $0.01</small></p>"

        with tempfile.TemporaryDirectory() as tmp:
            pages_dir = Path(tmp)
            dummy_mp3 = pages_dir / "sample.mp3"
            dummy_mp3.write_bytes(b"ID3" + b"\x00" * 128)
            base_url = "https://dndlr56.github.io/nyt-briefing"

            # 1) 모닝 브리핑 발행
            publish_podcast_episode(
                pages_dir=pages_dir,
                base_url=base_url,
                mp3_path=dummy_mp3,
                episode_title="[모닝 브리핑] 테스트 에피소드 | 2026.12.14",
                duration_seconds=900,
                date_slug="20261214",
                briefing=briefing,
                usage_footer_html=usage_footer,
            )
            root_index_html = (pages_dir / "index.html").read_text(encoding="utf-8")
            for forbidden in ("07:00", "아침 7시", "매일 오전"):
                self.assertNotIn(forbidden, root_index_html)
            # 웹 아카이브에는 상세 요약이 유지됨
            self.assertIn("상세 요약 문장 A-1는 웹 아카이브에서만 길게 제공됩니다.", root_index_html)

            # 2) Deep Dive 발행 + 통합 피드 재빌드
            deep_dir = pages_dir / "deep"
            pub = publish_deep_dive(
                deep_dir=deep_dir,
                base_url=f"{base_url}/deep",
                date_slug="2026-12-14",
                theme=theme,
                decision=decision,
                note=note,
                docs=[doc],
                mp3_path=dummy_mp3,
                duration_seconds=1800,
                usage_footer_html=usage_footer,
            )
            deep_index_html = (deep_dir / "index.html").read_text(encoding="utf-8")
            for forbidden in ("07:30", "매일 오전"):
                self.assertNotIn(forbidden, deep_index_html)
            # 웹 리더 개별 포스트에는 전체 연구 노트 유지
            article_html = pub.article_path.read_text(encoding="utf-8")
            self.assertIn("단순 반복 읽기의 한계와 유창성 착각", article_html)

            # deep/feed.xml 검증
            deep_root = ET.fromstring(pub.feed_path.read_text(encoding="utf-8"))
            deep_desc_html = (deep_root.find(".//channel/item/description").text or "")
            deep_desc_plain = BeautifulSoup(deep_desc_html, "html.parser").get_text("\n", strip=True)
            self.assertLess(len(deep_desc_plain), 2500)
            self.assertIn("핵심 요약", deep_desc_plain)
            self.assertIn("에피소드 구성", deep_desc_plain)
            self.assertIn(pub.article_url, deep_desc_plain)
            self.assertIn(f"{base_url}/deep/", deep_desc_plain)
            self.assertIn("https://pmc.ncbi.nlm.nih.gov/articles/PMC999999/", deep_desc_plain)
            self.assertNotIn("단순 반복 읽기의 한계와 유창성 착각", deep_desc_plain)
            self.assertNotIn("이번 회차 생성 리포트", deep_desc_plain)
            self.assertNotIn("Google Drive", deep_desc_plain)

            # 통합 root feed.xml 검증 (Deep Dive + Morning 모두 간략 설명 사용 + 구형 metadata 폴백 확인)
            unified_path = rebuild_unified_root_feed(pages_dir=pages_dir, base_url=base_url)
            unified_xml = unified_path.read_text(encoding="utf-8")
            for forbidden in ("07:00", "07:30", "아침 7시"):
                self.assertNotIn(forbidden, unified_xml)

            unified_root = ET.fromstring(unified_xml)
            items = unified_root.findall(".//channel/item")
            self.assertEqual(len(items), 2)
            morning_descs = [
                (it.findtext("description") or "")
                for it in items
                if "모닝 브리핑" in (it.findtext("title") or "")
            ]
            self.assertEqual(len(morning_descs), 1)
            morning_plain = BeautifulSoup(morning_descs[0], "html.parser").get_text("\n", strip=True)
            self.assertLess(len(morning_plain), 2500)
            self.assertIn("오늘의 주요 뉴스 (10건)", morning_plain)
            self.assertIn("글로벌 핵심 뉴스 헤드라인 1", morning_plain)
            self.assertIn(f"{base_url}/", morning_plain)
            self.assertNotIn("상세 요약 문장 A-1", morning_plain)
            self.assertNotIn("이번 회차 생성 리포트", morning_plain)

            # 구형 metadata(rss_description_html 없음) 폴백 동작 확인
            news_meta_path = pages_dir / "episodes" / "metadata.json"
            news_meta = json.loads(news_meta_path.read_text(encoding="utf-8"))
            news_meta[0].pop("rss_description_html", None)
            news_meta_path.write_text(json.dumps(news_meta, ensure_ascii=False), encoding="utf-8")
            fallback_xml = rebuild_unified_root_feed(pages_dir=pages_dir, base_url=base_url).read_text(encoding="utf-8")
            self.assertIn("상세 요약 문장 A-1", fallback_xml)

    def test_compact_telegram_completion_notifications(self) -> None:
        from bs4 import BeautifulSoup
        from deep_dive.models import CurationDecision, CuratedPick, FetchedDocument, SourceCandidate
        from deep_dive.notifier import build_deep_dive_telegram_message
        from deep_dive.themes import resolve_theme_slot
        from deep_dive.web_publisher import PublishedDeepDive
        from telegram_sender import build_morning_completion_message
        from usage_tracker import GeminiCallUsage, RunUsageTracker

        # 1) 티어별 1줄 사용량 요약 검증 (무료 전용 / 무료+유료 혼합 / 유료 전용)
        free_tracker = RunUsageTracker(api_tier="free")
        free_tracker.calls.append(
            GeminiCallUsage(stage="대본", model="gemini-4-hydrogen", input_tokens=10_000, output_tokens=2_000, total_tokens=12_000, tier="free")
        )
        free_line = free_tracker.format_telegram_compact_summary()
        self.assertIn("무료 1회 ($0", free_line)
        self.assertIn("총 12,000토큰", free_line)

        mixed_tracker = RunUsageTracker(api_tier="free")
        mixed_tracker.calls.extend([
            GeminiCallUsage(stage="대본", model="gemini-4-hydrogen", input_tokens=20_000, output_tokens=3_000, total_tokens=23_000, tier="free"),
            GeminiCallUsage(stage="선별", model="gemini-decision-2", input_tokens=10_000, output_tokens=0, total_tokens=10_000, tier="paid"),
        ])
        mixed_line = mixed_tracker.format_telegram_compact_summary()
        self.assertIn("무료 1회 + 유료 1회", mixed_line)
        self.assertIn("총 33,000토큰", mixed_line)

        paid_tracker = RunUsageTracker(api_tier="paid")
        paid_tracker.calls.append(
            GeminiCallUsage(stage="요약", model="gemini-4-hydrogen", input_tokens=10_000, output_tokens=2_000, total_tokens=12_000, tier="paid")
        )
        paid_line = paid_tracker.format_telegram_compact_summary()
        self.assertIn("유료 1회 · $", paid_line)
        self.assertIn("총 12,000토큰", paid_line)

        # 2) 모닝 브리핑 완료 알림 검증
        morning_msg = build_morning_completion_message(
            date_slug="20261214",
            episode_title="[모닝 브리핑] AI 인프라 투자와 글로벌 통화정책 | 2026.12.14",
            story_count=11,
            duration_seconds=975,
            page_url="https://dndlr56.github.io/nyt-briefing/",
            usage_line=mixed_line,
        )
        morning_plain = BeautifulSoup(morning_msg, "html.parser").get_text("\n", strip=True)
        self.assertLess(len(morning_plain), 400)
        self.assertIn("글로벌 모닝 브리핑 완료", morning_plain)
        self.assertIn("2026.12.14", morning_plain)
        self.assertIn("약 16분 15초 · 기사 11건", morning_plain)
        self.assertIn("• 사용량: 무료 1회 + 유료 1회", morning_plain)
        self.assertIn("https://dndlr56.github.io/nyt-briefing/", morning_msg)

        # 3) Deep Dive 완료 알림 검증
        theme = resolve_theme_slot("science_mind")
        note = _sample_note()
        decision = CurationDecision(
            mode="single_deep_dive",
            unifying_angle_kr="능동 인출의 기억 공고화",
            sub_subject_kr="학습·메타인지",
            picks=[CuratedPick(candidate_index=1, why_selected_kr="대표 메타분석")],
        )
        doc = FetchedDocument(
            candidate=SourceCandidate(
                title="Retrieval Practice Review",
                url="https://pmc.ncbi.nlm.nih.gov/articles/PMC999999/",
                source_name="Trends in Cognitive Sciences",
                theme_id="science_mind",
                wos_editions=["SSCI"],
            ),
            full_text="Full text " * 100,
            text_source="pmc_xml",
        )
        pub = PublishedDeepDive(
            feed_path=Path("deep/feed.xml"),
            article_path=Path("deep/posts/2026-12-14_science_mind_retrieval.html"),
            article_url="https://dndlr56.github.io/nyt-briefing/deep/posts/2026-12-14_science_mind_retrieval.html",
            feed_url="https://dndlr56.github.io/nyt-briefing/feed.xml",
            mp3_url="https://dndlr56.github.io/nyt-briefing/deep/episodes/ep.mp3",
            slug="2026-12-14_science_mind_retrieval",
            guid="guid-1",
        )
        deep_msg = build_deep_dive_telegram_message(
            date_slug="2026-12-14",
            theme=theme,
            decision=decision,
            note=note,
            docs=[doc],
            published=pub,
            duration_seconds=1840,
            usage_summary_text=free_line,
        )
        deep_plain = BeautifulSoup(deep_msg, "html.parser").get_text("\n", strip=True)
        self.assertLess(len(deep_plain), 600)
        self.assertIn("Deep Dive 브리핑 완료", deep_plain)
        self.assertIn("[SSCI]", deep_plain)
        self.assertIn("2인 대화 약 31분 (1편 심층)", deep_plain)
        self.assertIn("• 사용량: 무료 1회 ($0", deep_plain)
        self.assertIn(pub.article_url, deep_msg)
        self.assertIn("https://dndlr56.github.io/nyt-briefing/deep/", deep_msg)
        # 상세 요약·원문 목록·<pre> 상세 리포트는 포함되지 않아야 함
        self.assertNotIn("인출 연습은 단순 재독 대비", deep_plain)
        self.assertNotIn("원문 출처", deep_plain)
        self.assertNotIn("<pre>", deep_msg)

    def test_archive_pages_include_android_app_banner(self) -> None:
        from deep_dive.web_publisher import (
            _render_archive_index_html,
            resolve_android_releases_url,
        )
        from podcast_feed import _render_index_html

        expected_url = "https://github.com/dndlr56/nyt-briefing/releases/latest"
        self.assertEqual(
            resolve_android_releases_url("https://dndlr56.github.io/nyt-briefing"),
            expected_url,
        )
        self.assertEqual(
            resolve_android_releases_url("https://dndlr56.github.io/nyt-briefing/deep"),
            expected_url,
        )
        self.assertEqual(
            resolve_android_releases_url("https://alice.github.io/my-briefing"),
            "https://github.com/alice/my-briefing/releases/latest",
        )

        morning_html = _render_index_html(
            episodes=[],
            base_url="https://dndlr56.github.io/nyt-briefing",
        )
        self.assertIn('class="app-banner"', morning_html)
        self.assertIn("Briefing", morning_html)
        self.assertIn(expected_url, morning_html)

        deep_html = _render_archive_index_html(
            episodes=[],
            base_url="https://dndlr56.github.io/nyt-briefing/deep",
        )
        self.assertIn('class="app-banner"', deep_html)
        self.assertIn("Briefing", deep_html)
        self.assertIn(expected_url, deep_html)

    def test_morning_recent_covered_urls_unescapes_html_entities(self) -> None:
        import json
        from main import _load_recent_covered_urls

        with tempfile.TemporaryDirectory() as tmp:
            pages_dir = Path(tmp)
            ep_dir = pages_dir / "episodes"
            ep_dir.mkdir(parents=True, exist_ok=True)
            (ep_dir / "metadata.json").write_text(
                json.dumps(
                    [
                        {
                            "date_slug": "20261213",
                            "description_html": (
                                '<p><a href="https://www.bbc.co.uk/news/articles/c6y80m73jd1go?at_medium=RSS&amp;at_campaign=rss">원문 기사 보기</a></p>'
                            ),
                        },
                        {
                            "date_slug": "20261212",
                            "stories": [
                                {
                                    "url": "https://www.cnbc.com/2026/12/12/sample.html?foo=1&amp;bar=2/",
                                }
                            ],
                        },
                    ],
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            urls = _load_recent_covered_urls(pages_dir, max_episodes=3)
            self.assertIn(
                "https://www.bbc.co.uk/news/articles/c6y80m73jd1go?at_medium=RSS&at_campaign=rss",
                urls,
            )
            self.assertIn(
                "https://www.cnbc.com/2026/12/12/sample.html?foo=1&bar=2",
                urls,
            )

    def test_morning_and_deep_dive_audit_reports(self) -> None:
        from datetime import datetime, timezone
        import os
        from types import SimpleNamespace
        from unittest import mock

        from audit_report import write_deep_dive_audit_files, write_morning_audit_files
        from curator import select_articles
        from deep_dive.curator import (
            prescreen_curator_pool,
            validate_fetched_document_with_decision,
        )
        from deep_dive.models import FetchedDocument, SourceCandidate
        from deep_dive.themes import resolve_theme_slot
        from guardian_fetcher import ArticleCandidate

        # 1) Morning Briefing 감사 데이터 + 리포트 생성 검증
        now = datetime(2026, 12, 15, 0, 0, tzinfo=timezone.utc)
        candidates = [
            ArticleCandidate("m1", "Tech", "Frontier AI compute alliance forms", "Chip buildout.", "https://cnbc.com/m1", now, 700, "CNBC"),
            ArticleCandidate("m2", "World", "Allied chipmakers expand AI infrastructure", "Datacenter expansion.", "https://guardian.com/m2", now, 700, "The Guardian"),
            ArticleCandidate("m3", "World", "Near miss quantum optics story", "Physics update.", "https://bbc.com/m3", now, 650, "BBC"),
            ArticleCandidate("m4", "Tech", "Recap of yesterday tariff news", "No new figures.", "https://npr.org/m4", now, 600, "NPR"),
            ArticleCandidate("m5", "Sport", "Premier League match gossip", "Local football.", "https://bbc.com/m5", now, 400, "BBC"),
        ] + [
            ArticleCandidate(
                f"k{i}",
                "Business",
                f"Distinct global macro policy event {i}",
                "Macro report.",
                f"https://example.com/k{i}",
                now,
                600,
                ["The Guardian", "BBC", "CNBC", "NPR"][i % 4],
            )
            for i in range(6, 17)
        ]

        class _FakeMorningAuditPool:
            def embed_contents(self, *, texts: list[str], **kwargs: object) -> tuple[list[list[float]], str]:
                vecs: list[list[float]] = []
                for idx, t in enumerate(texts):
                    v = [0.0] * 64
                    if "compute alliance" in t or "Allied chipmakers" in t:
                        v[0] = 1.0  # m1 vs m2 sim = 1.0 (>= 0.78)
                    elif "Near miss quantum" in t:
                        v[0] = 0.58
                        v[1] = (1.0 - 0.58 ** 2) ** 0.5  # m1 vs m3 near-miss sim = 0.58
                    elif "tariff news" in t.lower():
                        v[2] = 1.0  # m4 vs P1 sim = 1.0 (>= 0.76)
                    else:
                        v[idx + 3] = 1.0
                    vecs.append(v)
                return vecs, "free"

            def create_decision(self, **kwargs: object) -> tuple[object, str]:
                questions = kwargs["questions"]
                assert isinstance(questions, dict)
                answers: dict[str, object] = {}
                if any(k.startswith("n_") for k in questions):
                    for i, cand in enumerate(candidates, start=1):
                        if cand.article_id == "m5":
                            answers[f"n_{i}"] = SimpleNamespace(noul=0.92)
                            answers[f"s_{i}"] = SimpleNamespace(score=0.5)
                        else:
                            answers[f"n_{i}"] = SimpleNamespace(noul=0.05)
                            answers[f"s_{i}"] = SimpleNamespace(score=4.0 - i * 0.05)
                        answers[f"c_{i}"] = SimpleNamespace(choice="tech_ai" if i <= 4 else "econ_invest")
                else:
                    for qk in questions:
                        if qk == "dup_0_1":
                            answers[qk] = SimpleNamespace(noul=0.88)
                        elif qk == "rep_3_0":
                            answers[qk] = SimpleNamespace(noul=0.85)
                        else:
                            answers[qk] = SimpleNamespace(noul=0.04)
                return SimpleNamespace(answers=answers, usage=None), "paid"

        clean_env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("GEMINI_SELECTION_MODEL", "GEMINI_MODEL", "GEMINI_USE_DECISION_SELECTION", "GEMINI_USE_EMBEDDING_DEDUP")
        }
        selection_audit: dict = {}
        with mock.patch.dict(os.environ, clean_env, clear=True):
            picked = select_articles(
                candidates,
                gemini_pool=_FakeMorningAuditPool(),  # type: ignore[arg-type]
                recent_covered_stories=[{"date_slug": "20261214", "source": "CNBC", "title_en": "Yesterday tariff news"}],
                audit_out=selection_audit,
            )
        self.assertEqual(len(picked), 11)
        self.assertEqual(selection_audit["engine"], "gemini-decision-2")
        self.assertEqual(selection_audit["thresholds"]["max_per_source"], 7)
        self.assertEqual(selection_audit["pass2_embedding"]["mode"], "embedding+keyword")
        self.assertTrue(selection_audit["pass2_embedding"]["near_miss_pairs"])
        self.assertEqual(selection_audit["pass2_embedding"]["near_miss_pairs"][0]["sim"], 0.58)
        self.assertTrue(any(d["triggered"] for d in selection_audit["pass2_same_day_dups"]))
        self.assertTrue(any(r["triggered"] and r["p_idx"] == 1 for r in selection_audit["pass2_cross_day_repeats"]))
        statuses = {c["title"]: c["final_status"] for c in selection_audit["pass1_candidates"]}
        self.assertEqual(statuses["Premier League match gossip"], "dropped_noise")
        self.assertEqual(statuses["Allied chipmakers expand AI infrastructure"], "dropped_same_day_dup")
        self.assertEqual(statuses["Recap of yesterday tariff news"], "dropped_cross_day_repeat")

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            m_json, m_md = write_morning_audit_files(
                out_dir,
                "20261215",
                {
                    "date_slug": "20261215",
                    "hours": 24,
                    "prefilter": {"fetched_total": 17, "covered_urls_count": 30, "excluded_by_recent_urls": []},
                    "selection": selection_audit,
                },
            )
            self.assertTrue(m_json.exists())
            self.assertTrue(m_md.exists())
            md_text = m_md.read_text(encoding="utf-8")
            self.assertIn("Embedding Near-Misses", md_text)
            self.assertIn("0.580", md_text)
            self.assertIn("Premier League match gossip", md_text)
            self.assertIn("P1", md_text)
            self.assertIn("Yesterday tariff news", md_text)

        # 2) Deep Dive 감사 데이터 + 리포트 생성 검증
        theme = resolve_theme_slot("ai_tech")
        deep_cands = [
            SourceCandidate(
                title=f"Candidate Paper {i}",
                url=f"https://example.org/deep/{i}",
                source_name="Nature" if i <= 20 else "Noise Blog",
                theme_id="ai_tech",
                abstract=f"Abstract {i}",
            )
            for i in range(1, 25)
        ]
        history_entries = [
            {
                "guid": "old-1",
                "date_slug": "2026-12-01",
                "title_kr": "과거 에이전트 논문",
                "source_titles": ["Past Agent Paper"],
                "source_urls": ["https://example.org/old-agent"],
                "source_dois": [],
                "vector": [1.0] + [0.0] * 767,
            }
        ]

        class _FakeDeepAuditPool:
            def embed_contents(self, *, texts: list[str], **kwargs: object) -> tuple[list[list[float]], str]:
                vecs: list[list[float]] = []
                for idx, _t in enumerate(texts):
                    v = [0.0] * 768
                    if idx == 0:
                        v[0] = 0.82
                        v[1] = (1.0 - 0.82 ** 2) ** 0.5
                    else:
                        v[(idx % 700) + 2] = 1.0
                    vecs.append(v)
                return vecs, "free"

            def create_decision(self, **kwargs: object) -> tuple[object, str]:
                questions = kwargs["questions"]
                assert isinstance(questions, dict)
                answers: dict[str, object] = {}
                if "is_substantive_body" in questions:
                    answers["is_substantive_body"] = SimpleNamespace(noul=0.91)
                    answers["is_clean_text"] = SimpleNamespace(noul=0.95)
                    answers["is_not_stub_or_notice"] = SimpleNamespace(noul=0.89)
                else:
                    for qk in questions:
                        if qk.startswith("fit_") or qk.startswith("dep_"):
                            idx_num = int(qk.split("_")[1])
                            answers[qk] = SimpleNamespace(score=4.0 if idx_num <= 20 else 1.0)
                        elif qk.startswith("exc_"):
                            idx_num = int(qk.split("_")[1])
                            answers[qk] = SimpleNamespace(noul=0.90 if idx_num == 24 else 0.05)
                        elif qk.startswith("fat_"):
                            answers[qk] = SimpleNamespace(noul=0.86)
                return SimpleNamespace(answers=answers, usage=None), "paid"

        pre_audit: dict = {}
        deep_pool = _FakeDeepAuditPool()
        selected_pool = prescreen_curator_pool(
            candidates=deep_cands,
            theme=theme,
            gemini_pool=deep_pool,  # type: ignore[arg-type]
            max_pool=20,
            history_entries=history_entries,
            today_kst=datetime(2026, 12, 15, 18, 0, tzinfo=KST),
            audit_out=pre_audit,
        )
        self.assertEqual(len(selected_pool), 20)
        self.assertEqual(pre_audit["engine"], "gemini-decision-2")
        self.assertEqual(len(pre_audit["history_embedding"]["embedding_evaluations"]), 24)
        self.assertEqual(pre_audit["history_embedding"]["embedding_evaluations"][0]["classification"], "fatigue")
        self.assertAlmostEqual(
            pre_audit["history_embedding"]["embedding_evaluations"][0]["decision_fatigue_prob"],
            0.86,
            places=2,
        )
        self.assertTrue(any(c["excluded_by_exc"] for c in pre_audit["scored_candidates"]))

        gate_audit: dict = {"role": "primary", "stage": "decision_gate"}
        ok_gate, _ = validate_fetched_document_with_decision(
            FetchedDocument(candidate=selected_pool[0], full_text="Substantive paper prose. " * 200, text_source="html", char_count=5000),
            gemini_pool=deep_pool,  # type: ignore[arg-type]
            audit_out=gate_audit,
        )
        self.assertTrue(ok_gate)
        self.assertAlmostEqual(gate_audit["p_body"], 0.91, places=2)
        self.assertAlmostEqual(gate_audit["p_clean"], 0.95, places=2)
        self.assertAlmostEqual(gate_audit["p_real"], 0.89, places=2)

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            d_json, d_md = write_deep_dive_audit_files(
                out_dir,
                "2026-12-15",
                "ai_tech",
                {
                    "date_slug": "2026-12-15",
                    "theme_id": "ai_tech",
                    "raw_candidates_count": 24,
                    "covered_urls_count": 25,
                    "prescreen": pre_audit,
                    "curator_decision": {
                        "mode": "single_deep_dive",
                        "sub_subject_kr": "AI 에이전트",
                        "unifying_angle_kr": "테스트 각도",
                        "picks": [{"candidate_index": 1}],
                        "backup_picks": [{"candidate_index": 2}],
                    },
                    "doc_quality_gates": [gate_audit],
                    "final_selected_docs": [{"title": selected_pool[0].title, "source_name": "Nature", "url": selected_pool[0].url, "text_source": "html", "char_count": 5000}],
                },
            )
            self.assertTrue(d_json.exists())
            self.assertTrue(d_md.exists())
            d_md_text = d_md.read_text(encoding="utf-8")
            self.assertIn("History Embedding Evaluation", d_md_text)
            self.assertIn("Decision Prescreen Top 20", d_md_text)
            self.assertIn("Document Quality Gate", d_md_text)
            self.assertIn("0.820", d_md_text)
            self.assertIn("0.86", d_md_text)
            self.assertIn("0.91", d_md_text)

    def test_morning_no_source_cap_and_calibrated_thresholds(self) -> None:
        from datetime import datetime, timezone
        import os
        from types import SimpleNamespace
        from unittest import mock

        from audit_report import write_morning_audit_files
        from curator import _select_articles_with_decision, select_articles
        from guardian_fetcher import ArticleCandidate

        now = datetime(2026, 12, 15, 0, 0, tzinfo=timezone.utc)
        # 1..8위 CNBC(독립 주제, 기본 cap=7에서 c8 탈락 검증), 9..10위 경계 쌍(0.81), 11..13위 3중 중복(0,1,2 -> 1-2 skipped 검증)
        candidates = [
            ArticleCandidate(f"c{i}", "Markets", f"CNBC macro topic alpha{i}", "Distinct CNBC story.", f"https://cnbc.com/{i}", now, 700, "CNBC")
            for i in range(1, 9)
        ] + [
            ArticleCandidate("g9", "World", "Israel government launches inquiry", "Event A.", "https://guardian.com/9", now, 700, "The Guardian"),
            ArticleCandidate("b10", "World", "Morocco names Israel envoy", "Event B.", "https://bbc.com/10", now, 700, "BBC"),
            ArticleCandidate("b11", "World", "Earthquake strikes Gansu province", "Quake 1.", "https://bbc.com/11", now, 700, "BBC"),
            ArticleCandidate("g12", "World", "Gansu earthquake rescue widens", "Quake 2.", "https://guardian.com/12", now, 700, "The Guardian"),
            ArticleCandidate("n13", "World", "Northwest China earthquake toll rises", "Quake 3.", "https://npr.org/13", now, 700, "NPR"),
            ArticleCandidate("n14", "World", "Global shipping freight outlook shifts", "Maritime trade.", "https://npr.org/14", now, 700, "NPR"),
            ArticleCandidate("g15", "Science", "Battery chemistry achieves higher density", "Grid storage.", "https://guardian.com/15", now, 700, "The Guardian"),
        ]

        class _FakeCalibratedPool:
            def embed_contents(self, *, texts: list[str], **kwargs: object) -> tuple[list[list[float]], str]:
                vecs: list[list[float]] = []
                for idx, t in enumerate(texts):
                    v = [0.0] * 64
                    if "Israel" in t:
                        v[0] = 1.0  # g9 vs b10 sim = 1.0 (리콜되지만 dup=0.81 < 0.85 이므로 유지)
                    elif "earthquake" in t.lower() or "quake" in t.lower():
                        v[1] = 1.0  # b11, g12, n13 3중 클러스터
                    else:
                        v[idx + 2] = 1.0
                    vecs.append(v)
                return vecs, "free"

            def create_decision(self, **kwargs: object) -> tuple[object, str]:
                questions = kwargs["questions"]
                assert isinstance(questions, dict)
                answers: dict[str, object] = {}
                if any(k.startswith("n_") for k in questions):
                    for i, cand in enumerate(candidates, start=1):
                        answers[f"n_{i}"] = SimpleNamespace(noul=0.05)
                        answers[f"s_{i}"] = SimpleNamespace(score=4.0 - i * 0.05)
                        answers[f"c_{i}"] = SimpleNamespace(
                            choice="econ_invest" if cand.source == "CNBC" else "global_affairs"
                        )
                else:
                    for qk in questions:
                        if qk == "dup_8_9":
                            answers[qk] = SimpleNamespace(noul=0.81)  # 0.81 < 0.85 -> 비종속 별개 사건 유지
                        elif qk in ("dup_10_11", "dup_10_12"):
                            answers[qk] = SimpleNamespace(noul=0.96)
                        elif qk == "dup_11_12":
                            answers[qk] = SimpleNamespace(noul=0.98)
                        else:
                            answers[qk] = SimpleNamespace(noul=0.05)
                return SimpleNamespace(answers=answers, usage=None), "paid"

        clean_env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("GEMINI_SELECTION_MODEL", "GEMINI_MODEL", "GEMINI_USE_DECISION_SELECTION", "GEMINI_USE_EMBEDDING_DEDUP")
        }
        audit_default: dict = {}
        with mock.patch.dict(os.environ, clean_env, clear=True):
            pool = _FakeCalibratedPool()
            picked_default = select_articles(
                candidates,
                gemini_pool=pool,  # type: ignore[arg-type]
                audit_out=audit_default,
            )
            picked_ids = [art.article_id for art, _ in picked_default]
            self.assertEqual(len(picked_default), 11)
            # B안 기본 매체 상한(7) 적용: CNBC는 7건까지만 선정(c8 제외)
            self.assertEqual(sum(1 for art, _ in picked_default if art.source == "CNBC"), 7)
            self.assertNotIn("c8", picked_ids)
            # 0.81 경계 쌍(g9, b10) 모두 살아남아야 함
            self.assertIn("g9", picked_ids)
            self.assertIn("b10", picked_ids)
            # 3중 지진 클러스터는 b11만 살아남고 g12, n13은 탈락
            self.assertIn("b11", picked_ids)
            self.assertNotIn("g12", picked_ids)
            self.assertNotIn("n13", picked_ids)

            # dup_11_12는 선행 쌍에서 이미 탈락해 skipped_already_dropped=True로 기록되어야 함
            rec_11_12 = next(
                r for r in audit_default["pass2_same_day_dups"]
                if (r["i"], r["j"]) == (11, 12)
            )
            self.assertFalse(rec_11_12["triggered"])
            self.assertTrue(rec_11_12["skipped_already_dropped"])

            with tempfile.TemporaryDirectory() as tmp:
                _, md_path = write_morning_audit_files(
                    Path(tmp),
                    "20261215",
                    {
                        "date_slug": "20261215",
                        "hours": 24,
                        "prefilter": {"fetched_total": 15, "covered_urls_count": 0, "excluded_by_recent_urls": []},
                        "selection": audit_default,
                    },
                )
                md_text = md_path.read_text(encoding="utf-8")
                self.assertIn("Max Per Source: `7`", md_text)
                self.assertIn("| skipped | 12-13 |", md_text)

            # max_per_source=None(무제한) 또는 5 지정 시 즉시 전환 가능해야 함
            picked_unlimited = _select_articles_with_decision(
                candidates,
                client_pool=pool,  # type: ignore[arg-type]
                max_per_source=None,
            )
            self.assertEqual(sum(1 for art, _ in picked_unlimited if art.source == "CNBC"), 8)

            picked_capped = _select_articles_with_decision(
                candidates,
                client_pool=pool,  # type: ignore[arg-type]
                max_per_source=5,
            )
            self.assertEqual(sum(1 for art, _ in picked_capped if art.source == "CNBC"), 5)
            self.assertEqual(audit_default["thresholds"]["noise_penalty_weight"], 0.5)

            # 노이즈 감점 계수(0.5) 완화 검증: 중요도 2.72(n=0.35)가 2.45(n=0.08)보다 높은 랭크 점수 획득
            weight_cands = [
                ArticleCandidate("hi_imp", "World", "Trump and Xi meet at summit", "Major summit.", "https://bbc.com/w1", now, 700, "BBC"),
                ArticleCandidate("lo_imp", "Markets", "Routine index move", "Small gain.", "https://cnbc.com/w2", now, 700, "CNBC"),
            ] + [
                ArticleCandidate(f"fill{i}", "Business", f"Distinct story {i}", "Body.", f"https://npr.org/f{i}", now, 600, "NPR")
                for i in range(3, 13)
            ]

            class _FakeNoiseWeightPool:
                def embed_contents(self, *, texts: list[str], **kwargs: object) -> tuple[list[list[float]], str]:
                    vecs = []
                    for idx, _ in enumerate(texts):
                        v = [0.0] * 32
                        v[idx] = 1.0
                        vecs.append(v)
                    return vecs, "free"

                def create_decision(self, **kwargs: object) -> tuple[object, str]:
                    questions = kwargs["questions"]
                    assert isinstance(questions, dict)
                    answers: dict[str, object] = {}
                    if any(k.startswith("n_") for k in questions):
                        for i, cand in enumerate(weight_cands, start=1):
                            if cand.article_id == "hi_imp":
                                answers[f"n_{i}"] = SimpleNamespace(noul=0.35)
                                answers[f"s_{i}"] = SimpleNamespace(score=2.72)
                                answers[f"c_{i}"] = SimpleNamespace(choice="global_affairs")
                            elif cand.article_id == "lo_imp":
                                answers[f"n_{i}"] = SimpleNamespace(noul=0.08)
                                answers[f"s_{i}"] = SimpleNamespace(score=2.45)
                                answers[f"c_{i}"] = SimpleNamespace(choice="econ_invest")
                            else:
                                answers[f"n_{i}"] = SimpleNamespace(noul=0.05)
                                answers[f"s_{i}"] = SimpleNamespace(score=2.0)
                                answers[f"c_{i}"] = SimpleNamespace(choice="global_affairs")
                    else:
                        for qk in questions:
                            answers[qk] = SimpleNamespace(noul=0.02)
                    return SimpleNamespace(answers=answers, usage=None), "paid"

            weight_audit: dict = {}
            select_articles(
                weight_cands,
                gemini_pool=_FakeNoiseWeightPool(),  # type: ignore[arg-type]
                audit_out=weight_audit,
            )
            weight_ranks = {c["title"]: c["rank"] for c in weight_audit["pass1_candidates"]}
            self.assertLess(
                weight_ranks["Trump and Xi meet at summit"],
                weight_ranks["Routine index move"],
            )


if __name__ == "__main__":
    unittest.main()
