"""웹 퍼블리싱·RSS 피드·Android 앱 계약 테스트."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

from _fixtures import KST, REPO_ROOT, SRC_DIR, _sample_cast, _sample_note, ensure_test_paths  # noqa: E402

ensure_test_paths()

from deep_dive.drive_archiver import is_drive_configured  # noqa: E402
from deep_dive.models import (  # noqa: E402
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
from deep_dive.notifier import build_deep_dive_telegram_message  # noqa: E402
from deep_dive.sources import _looks_paywalled, fetch_rss_candidates  # noqa: E402
from deep_dive.themes import resolve_theme_slot  # noqa: E402
from deep_dive.web_publisher import load_covered_urls_from_pages, publish_deep_dive  # noqa: E402


class PublishingTests(unittest.TestCase):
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

    def test_android_briefing_app_json_and_html_contracts(self) -> None:
        """Android Briefing 앱(JSON 파서·WebView CSS/JS 주입·대본 폴백 파서)이 의존하는 계약을 검증합니다."""
        import json
        import re
        from types import SimpleNamespace

        from curator import CuratedArticle, DailyBriefing
        from podcast_feed import publish_podcast_episode

        with tempfile.TemporaryDirectory() as tmp:
            pages_dir = Path(tmp) / "pages"
            pages_dir.mkdir()
            morning_mp3 = Path(tmp) / "morning.mp3"
            morning_mp3.write_bytes(b"FAKE_MORNING_MP3")
            deep_mp3 = Path(tmp) / "deep.mp3"
            deep_mp3.write_bytes(b"FAKE_DEEP_MP3")

            briefing = DailyBriefing(
                morning_intro_kr="좋은 아침입니다. 오늘의 글로벌 핵심 뉴스입니다.",
                articles=[
                    CuratedArticle(
                        category_kr="테크·AI",
                        title_kr=f"반도체 공급망 재편 {i}",
                        title_en=f"Chip Supply Chain Shift {i}",
                        source="The Guardian",
                        url=f"https://example.com/chip/{i}",
                        summary_bullets=["핵심 요약 1", "핵심 요약 2"],
                        significance_kr="공급망 다변화 가속",
                    )
                    for i in range(1, 11)
                ],
            )
            morning_script = SimpleNamespace(
                opening="좋은 아침입니다.",
                stories=[
                    SimpleNamespace(
                        category_kr="테크·AI",
                        headline_kr="반도체 공급망 재편",
                        narration="반도체 공급망 변화입니다.",
                    )
                ],
                closing="내일 뵙겠습니다.",
            )
            publish_podcast_episode(
                pages_dir=pages_dir,
                base_url="https://dndlr56.github.io/nyt-briefing",
                mp3_path=morning_mp3,
                episode_title="글로벌 모닝 브리핑 (2026.12.16)",
                duration_seconds=360,
                date_slug="2026-12-16",
                briefing=briefing,
                script=morning_script,
            )

            morning_meta = json.loads(
                (pages_dir / "episodes" / "metadata.json").read_text(encoding="utf-8")
            )
            self.assertEqual(len(morning_meta), 1)
            m_ep = morning_meta[0]
            for key in (
                "guid",
                "date_slug",
                "title",
                "pub_date_rfc2822",
                "published_iso",
                "mp3_filename",
                "file_size_bytes",
                "duration_seconds",
                "summary_plain",
                "description_html",
                "transcript_filename",
            ):
                self.assertIn(key, m_ep)
                self.assertTrue(bool(m_ep[key]), f"morning metadata key empty: {key}")

            morning_story_re = re.compile(
                r"<p>\s*<strong>(\d+)\.\s*(?:\[([^\]]+)\]\s*)?(.*?)</strong>.*?</p>(?:\s*<ul>(.*?)</ul>)?",
                re.IGNORECASE | re.DOTALL,
            )
            self.assertIsNotNone(morning_story_re.search(m_ep["description_html"]))

            m_tx = json.loads(
                (pages_dir / "episodes" / "transcripts" / m_ep["transcript_filename"]).read_text(
                    encoding="utf-8"
                )
            )
            for key in ("version", "channel", "timing_source", "duration_seconds", "segments"):
                self.assertIn(key, m_tx)
            self.assertTrue(m_tx["segments"])
            for key in ("index", "section", "speaker", "speaker_slot", "headline", "category", "text", "start_sec", "end_sec"):
                self.assertIn(key, m_tx["segments"][0])

            theme = resolve_theme_slot("science_mind")
            decision = CurationDecision(
                mode="single_deep_dive",
                sub_subject_kr="메타인지",
                unifying_angle_kr="인출 연습의 장기 기억 효과",
                picks=[CuratedPick(candidate_index=1, why_selected_kr="핵심 리뷰")],
            )
            doc = FetchedDocument(
                candidate=SourceCandidate(
                    title="Retrieval Practice Review",
                    url="https://example.org/retrieval",
                    source_name="Psychological Science",
                    published="2026-12-01",
                    theme_id="science_mind",
                    wos_editions=["SSCI"],
                ),
                full_text="Full text " * 300,
                text_source="pmc_xml",
                char_count=3000,
            )
            note = _sample_note()
            deep_script = DeepDiveScript(
                episode_title="[과학·뇌인지] 메타인지와 인출 연습 | 2026.12.16",
                cast=_sample_cast(),
                opening_turns=[
                    DialogueTurn(speaker_id="S1", text="안녕하세요."),
                    DialogueTurn(speaker_id="S2", text="반갑습니다."),
                ],
                chapters=[
                    (
                        "인출 연습의 원리",
                        [
                            DialogueTurn(speaker_id="S1", text="첫 질문입니다."),
                            DialogueTurn(speaker_id="S2", text="핵심 메커니즘을 설명하겠습니다."),
                        ],
                    )
                ],
                closing_turns=[DialogueTurn(speaker_id="S1", text="감사합니다.")],
            )
            published = publish_deep_dive(
                deep_dir=pages_dir / "deep",
                base_url="https://dndlr56.github.io/nyt-briefing/deep",
                date_slug="2026-12-16",
                theme=theme,
                decision=decision,
                note=note,
                docs=[doc],
                script=deep_script,
                mp3_path=deep_mp3,
                duration_seconds=900,
            )

            deep_meta = json.loads(
                (pages_dir / "deep" / "episodes" / "metadata.json").read_text(encoding="utf-8")
            )
            self.assertEqual(len(deep_meta), 1)
            d_ep = deep_meta[0]
            for key in (
                "guid",
                "date_slug",
                "theme_id",
                "theme_label",
                "sub_subject_kr",
                "title",
                "subtitle_kr",
                "dialogue_cast_summary",
                "pub_date_rfc2822",
                "published_iso",
                "article_filename",
                "mp3_filename",
                "file_size_bytes",
                "duration_seconds",
                "source_urls",
                "wos_editions",
                "summary_plain",
                "description_html",
                "transcript_filename",
            ):
                self.assertIn(key, d_ep)
                self.assertTrue(bool(d_ep[key]), f"deep metadata key empty: {key}")

            d_tx = json.loads(
                (pages_dir / "deep" / "episodes" / "transcripts" / d_ep["transcript_filename"]).read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(d_tx["channel"], "deep_dive")
            self.assertTrue(d_tx["segments"])

            article_html = published.article_path.read_text(encoding="utf-8")
            for css_var in (
                "--surface-page",
                "--surface-sheet",
                "--surface-subtle",
                "--ink-primary",
                "--ink-secondary",
                "--ink-muted",
                "--accent",
                "--accent-hover",
                "--accent-soft",
                "--border",
                "--border-strong",
            ):
                self.assertIn(css_var, article_html)

            for marker in (
                "data-color-mode",
                "briefing-color-mode",
                "progress-track",
                'class="masthead"',
                'class="audio-deck"',
                'class="reader-shell"',
                "paper-sheet",
                "sec-transcript",
            ):
                self.assertIn(marker, article_html)

            self.assertIsNotNone(
                re.search(
                    r"<details[^>]*class=['\"]transcript['\"][^>]*>(.*?)</details>",
                    article_html,
                    re.IGNORECASE | re.DOTALL,
                )
            )
            self.assertIsNotNone(
                re.search(
                    r"<p\s+class=['\"]turn['\"][^>]*>\s*<strong\s+class=['\"][^'\"]*s2[^'\"]*['\"]",
                    article_html,
                    re.IGNORECASE | re.DOTALL,
                )
            )

    def test_publishing_rss_deterministic_last_build_and_cdata_escaping(self) -> None:
        from publishing.rss import render_rss_xml

        fixed_now = datetime(2026, 12, 16, 7, 0, 0, tzinfo=KST)
        episodes = [
            {
                "guid": "ep-1",
                "title": "Test & <Episode>",
                "pub_date_rfc2822": "Wed, 16 Dec 2026 07:00:00 +0900",
                "mp3_filename": "ep1.mp3",
                "article_filename": "ep1.html",
                "duration_seconds": 125,
                "file_size_bytes": 1024,
                "summary_plain": "Plain & simple",
                "rss_description_html": "<p>Body with ]]> marker</p>",
            }
        ]
        morning_xml = render_rss_xml(
            episodes=episodes,
            base_url="https://example.github.io/site/",
            podcast_title="Morning",
            podcast_description="Desc",
            podcast_author="Author",
            categories_xml='    <itunes:category text="News">\n      <itunes:category text="Daily News"/>\n    </itunes:category>',
            has_cover=True,
            owner_email="owner@example.com",
            now_kst=fixed_now,
        )
        self.assertIn("<lastBuildDate>Wed, 16 Dec 2026 07:00:00 +0900</lastBuildDate>", morning_xml)
        self.assertIn("]]]]><![CDATA[>", morning_xml)
        self.assertIn('<itunes:category text="Daily News"/>', morning_xml)
        self.assertNotIn("<link>https://example.github.io/site/posts/ep1.html</link>", morning_xml)

        deep_xml = render_rss_xml(
            episodes=episodes,
            base_url="https://example.github.io/site/deep",
            podcast_title="Deep",
            podcast_description="Desc",
            podcast_author="Author",
            categories_xml='    <itunes:category text="Education"/>\n    <itunes:category text="Science"/>',
            has_cover=False,
            now_kst=fixed_now,
            default_link_builder=lambda ep, cb: f"{cb}/posts/{ep['article_filename']}",
        )
        self.assertIn("<link>https://example.github.io/site/deep/posts/ep1.html</link>", deep_xml)
        self.assertIn('<itunes:category text="Education"/>', deep_xml)
        self.assertNotIn("cover.jpg", deep_xml)

    def test_publishing_store_replacement_and_retention_pruning(self) -> None:
        from publishing.store import upsert_and_prune_episodes

        with tempfile.TemporaryDirectory() as tmp:
            deep_dir = Path(tmp) / "deep"
            episodes_dir = deep_dir / "episodes"
            tx_dir = episodes_dir / "transcripts"
            posts_dir = deep_dir / "posts"
            episodes_dir.mkdir(parents=True)
            tx_dir.mkdir(parents=True)
            posts_dir.mkdir(parents=True)

            # 기존 에피소드 파일들 생성
            for name in ("old_replace.mp3", "oldest.mp3", "new_replace.mp3"):
                (episodes_dir / name).write_bytes(b"MP3")
            for name in ("old_replace.json", "oldest.json", "new_replace.json"):
                (tx_dir / name).write_text("{}", encoding="utf-8")
            for name in ("old_replace.html", "oldest.html", "new_replace.html"):
                (posts_dir / name).write_text("<html></html>", encoding="utf-8")

            existing = [
                {
                    "guid": "g-replace",
                    "date_slug": "2026-12-16",
                    "published_iso": "2026-12-16T18:00:00+09:00",
                    "mp3_filename": "old_replace.mp3",
                    "transcript_filename": "old_replace.json",
                    "article_filename": "old_replace.html",
                },
                {
                    "guid": "g-oldest",
                    "date_slug": "2026-12-14",
                    "published_iso": "2026-12-14T18:00:00+09:00",
                    "mp3_filename": "oldest.mp3",
                    "transcript_filename": "oldest.json",
                    "article_filename": "oldest.html",
                },
            ]
            new_entry = {
                "guid": "g-replace-2",
                "date_slug": "2026-12-16",
                "published_iso": "2026-12-16T18:17:00+09:00",
                "mp3_filename": "new_replace.mp3",
                "transcript_filename": "new_replace.json",
                "article_filename": "new_replace.html",
            }
            updated = upsert_and_prune_episodes(
                episodes=existing,
                new_entry=new_entry,
                is_replaced=lambda ep: ep.get("date_slug") == "2026-12-16",
                episodes_dir=episodes_dir,
                max_episodes=1,
                posts_dir=posts_dir,
            )
            self.assertEqual([e["guid"] for e in updated], ["g-replace-2"])
            # 동일 회차 교체 시 이전 MP3/대본/HTML 모두 정리
            self.assertFalse((episodes_dir / "old_replace.mp3").exists())
            self.assertFalse((tx_dir / "old_replace.json").exists())
            self.assertFalse((posts_dir / "old_replace.html").exists())
            # 보관 한도 초과 정리는 MP3/대본만 삭제하고 Deep Dive 웹 포스트 HTML은 보존
            self.assertFalse((episodes_dir / "oldest.mp3").exists())
            self.assertFalse((tx_dir / "oldest.json").exists())
            self.assertTrue((posts_dir / "oldest.html").exists())

    def test_embedding_store_prefers_structured_source_titles_and_falls_back(self) -> None:
        from deep_dive.embedding_store import build_metadata_backfill_text

        ep_structured = {
            "title": "[AI] 테스트",
            "source_titles": ["Structured Paper Title A", "Structured Paper Title B"],
            "description_html": "<section id='sec-sources'><strong>Fallback HTML Title</strong></section>",
        }
        txt_structured = build_metadata_backfill_text(ep_structured)
        self.assertIn("Primary Source 1 Title: Structured Paper Title A", txt_structured)
        self.assertIn("Primary Source 2 Title: Structured Paper Title B", txt_structured)
        self.assertNotIn("Fallback HTML Title", txt_structured)

        ep_legacy = {
            "title": "[AI] 구형 에피소드",
            "description_html": "<section id='sec-sources'><strong>Legacy HTML Title</strong></section>",
        }
        txt_legacy = build_metadata_backfill_text(ep_legacy)
        self.assertIn("Primary Source 1 Title: Legacy HTML Title", txt_legacy)

    def test_no_circular_import_and_rebuild_gh_pages_ui_smoke(self) -> None:
        import json

        podcast_feed_src = (SRC_DIR / "podcast_feed.py").read_text(encoding="utf-8")
        self.assertNotIn("deep_dive.web_publisher", podcast_feed_src)

        scripts_dir = REPO_ROOT / "scripts"
        if str(scripts_dir) not in sys.path:
            sys.path.insert(0, str(scripts_dir))
        import rebuild_gh_pages_ui  # noqa: E402

        with tempfile.TemporaryDirectory() as tmp:
            pages_dir = Path(tmp) / "pages"
            (pages_dir / "episodes").mkdir(parents=True)
            (pages_dir / "deep" / "episodes").mkdir(parents=True)
            (pages_dir / "deep" / "posts").mkdir(parents=True)

            (pages_dir / "episodes" / "metadata.json").write_text(
                json.dumps(
                    [
                        {
                            "guid": "m1",
                            "date_slug": "2026-12-16",
                            "title": "모닝 테스트",
                            "mp3_filename": "m1.mp3",
                            "duration_seconds": 60,
                            "description_html": "<p>요약</p>",
                        }
                    ]
                ),
                encoding="utf-8",
            )
            (pages_dir / "deep" / "episodes" / "metadata.json").write_text(
                json.dumps(
                    [
                        {
                            "guid": "d1",
                            "date_slug": "2026-12-16",
                            "theme_id": "ai_tech",
                            "title": "[AI·기술] 테스트 | 2026.12.16",
                            "subtitle_kr": "부제",
                            "article_filename": "d1.html",
                            "mp3_filename": "d1.mp3",
                            "duration_seconds": 120,
                            "description_html": "<section id='sec-tldr'><h2>핵심</h2></section>",
                        }
                    ]
                ),
                encoding="utf-8",
            )
            stats = rebuild_gh_pages_ui.rebuild_pages(
                pages_dir, "https://dndlr56.github.io/nyt-briefing"
            )
            self.assertEqual(stats["news_episodes"], 1)
            self.assertEqual(stats["deep_posts"], 1)
            self.assertTrue((pages_dir / "index.html").exists())
            self.assertTrue((pages_dir / "deep" / "index.html").exists())
            self.assertTrue((pages_dir / "deep" / "posts" / "d1.html").exists())

    def test_audio_retention_count_and_byte_caps_preserve_web_notes(self) -> None:
        import json

        from podcast_feed import _render_index_html, publish_podcast_episode, rebuild_unified_root_feed
        from publishing.store import upsert_and_prune_episodes

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)

            # 1) Deep Dive: byte cap + count cap
            deep_dir = tmp_path / "deep"
            ep_dir = deep_dir / "episodes"
            tx_dir = ep_dir / "transcripts"
            posts_dir = deep_dir / "posts"
            ep_dir.mkdir(parents=True)
            tx_dir.mkdir(parents=True)
            posts_dir.mkdir(parents=True)

            sample_html = (
                "<html><body>"
                "<div class='audio-deck'><audio controls src='../episodes/x.mp3'></audio></div>"
                "<main><section id='sec-tldr'><h2>핵심</h2><p>보존 본문</p></section>"
                "<details class='transcript'><summary>대본</summary><p>대화 내용</p></details></main>"
                "</body></html>"
            )
            for name in ("ep_new.mp3", "ep_mid.mp3", "ep_old.mp3"):
                (ep_dir / name).write_bytes(b"X" * 100)
            for name in ("ep_new.json", "ep_mid.json", "ep_old.json"):
                (tx_dir / name).write_text("{}", encoding="utf-8")
            for name in ("ep_new.html", "ep_mid.html", "ep_old.html"):
                (posts_dir / name).write_text(sample_html, encoding="utf-8")

            existing = [
                {
                    "guid": "g-mid",
                    "date_slug": "2026-12-25",
                    "published_iso": "2026-12-25T18:00:00+09:00",
                    "mp3_filename": "ep_mid.mp3",
                    "file_size_bytes": 100,
                    "transcript_filename": "ep_mid.json",
                    "article_filename": "ep_mid.html",
                    "title": "Mid",
                    "pub_date_rfc2822": "Fri, 25 Dec 2026 18:00:00 +0900",
                },
                {
                    "guid": "g-old",
                    "date_slug": "2026-12-24",
                    "published_iso": "2026-12-24T18:00:00+09:00",
                    "mp3_filename": "ep_old.mp3",
                    "file_size_bytes": 100,
                    "transcript_filename": "ep_old.json",
                    "article_filename": "ep_old.html",
                    "title": "Old",
                    "pub_date_rfc2822": "Thu, 24 Dec 2026 18:00:00 +0900",
                },
            ]
            new_entry = {
                "guid": "g-new",
                "date_slug": "2026-12-26",
                "published_iso": "2026-12-26T18:00:00+09:00",
                "mp3_filename": "ep_new.mp3",
                "file_size_bytes": 100,
                "transcript_filename": "ep_new.json",
                "article_filename": "ep_new.html",
                "title": "New",
                "pub_date_rfc2822": "Sat, 26 Dec 2026 18:00:00 +0900",
            }
            # max_audio_bytes=50 (< single ep 100) => 최신 1개는 반드시 유지, 나머지는 오디오만 아카이빙
            updated_bytes = upsert_and_prune_episodes(
                episodes=[dict(e) for e in existing],
                new_entry=dict(new_entry),
                is_replaced=lambda _ep: False,
                episodes_dir=ep_dir,
                max_episodes=10,
                posts_dir=posts_dir,
                max_audio_episodes=5,
                max_audio_bytes=50,
            )
            self.assertEqual(len(updated_bytes), 3)
            self.assertEqual(updated_bytes[0]["mp3_filename"], "ep_new.mp3")
            self.assertTrue((ep_dir / "ep_new.mp3").exists())
            self.assertIn("audio-deck", (posts_dir / "ep_new.html").read_text(encoding="utf-8"))

            for archived in updated_bytes[1:]:
                self.assertEqual(archived["mp3_filename"], "")
                self.assertEqual(archived["file_size_bytes"], 0)
                self.assertTrue(archived.get("audio_archived"))
                self.assertNotIn("transcript_filename", archived)
            self.assertFalse((ep_dir / "ep_mid.mp3").exists())
            self.assertFalse((ep_dir / "ep_old.mp3").exists())
            self.assertFalse((tx_dir / "ep_mid.json").exists())
            self.assertFalse((tx_dir / "ep_old.json").exists())

            mid_html = (posts_dir / "ep_mid.html").read_text(encoding="utf-8")
            self.assertNotIn("audio-deck", mid_html)
            self.assertIn("보존 본문", mid_html)
            self.assertIn("대화 내용", mid_html)

            # 2) count cap 테스트 (ep_a, ep_b만 유지하고 ep_c만 아카이빙)
            for name in ("ep_a.mp3", "ep_b.mp3", "ep_c.mp3"):
                (ep_dir / name).write_bytes(b"Y" * 10)
            updated_count = upsert_and_prune_episodes(
                episodes=[
                    {
                        "guid": "g-b",
                        "published_iso": "2026-12-25T10:00:00+09:00",
                        "mp3_filename": "ep_b.mp3",
                        "file_size_bytes": 10,
                    },
                    {
                        "guid": "g-c",
                        "published_iso": "2026-12-24T10:00:00+09:00",
                        "mp3_filename": "ep_c.mp3",
                        "file_size_bytes": 10,
                    },
                ],
                new_entry={
                    "guid": "g-a",
                    "published_iso": "2026-12-26T10:00:00+09:00",
                    "mp3_filename": "ep_a.mp3",
                    "file_size_bytes": 10,
                },
                is_replaced=lambda _ep: False,
                episodes_dir=ep_dir,
                max_episodes=10,
                max_audio_episodes=2,
            )
            self.assertTrue((ep_dir / "ep_a.mp3").exists())
            self.assertTrue((ep_dir / "ep_b.mp3").exists())
            self.assertFalse((ep_dir / "ep_c.mp3").exists())
            self.assertEqual(updated_count[2]["mp3_filename"], "")
            self.assertTrue(updated_count[2].get("audio_archived"))

            # 3) Morning 브리핑 아카이빙 후 웹 아카이브 렌더링 & 통합 RSS 제외 검증
            pages_dir = tmp_path / "pages"
            m_ep_dir = pages_dir / "episodes"
            m_ep_dir.mkdir(parents=True)
            old_morning_mp3 = m_ep_dir / "global_briefing_20261224_070000.mp3"
            old_morning_mp3.write_bytes(b"OLD_MP3")
            (m_ep_dir / "metadata.json").write_text(
                json.dumps(
                    [
                        {
                            "guid": "global-briefing-20261224-070000",
                            "date_slug": "20261224",
                            "title": "Old Morning",
                            "pub_date_rfc2822": "Thu, 24 Dec 2026 07:00:00 +0900",
                            "published_iso": "2026-12-24T07:00:00+09:00",
                            "mp3_filename": "global_briefing_20261224_070000.mp3",
                            "file_size_bytes": len(b"OLD_MP3"),
                            "duration_seconds": 600,
                            "summary_plain": "old summary",
                            "description_html": "<p>old notes</p>",
                        }
                    ],
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            new_morning_mp3 = tmp_path / "new_morning.mp3"
            new_morning_mp3.write_bytes(b"NEW_MP3_DATA")
            publish_podcast_episode(
                pages_dir=pages_dir,
                base_url="https://example.github.io/site",
                mp3_path=new_morning_mp3,
                episode_title="New Morning",
                duration_seconds=600,
                date_slug="20261226",
                max_episodes=10,
                max_audio_episodes=1,
            )
            self.assertFalse(old_morning_mp3.exists())
            root_html = (pages_dir / "index.html").read_text(encoding="utf-8")
            self.assertIn("텍스트 아카이브", root_html)
            self.assertEqual(root_html.count("<audio "), 1)

            rss_xml = rebuild_unified_root_feed(
                pages_dir=pages_dir, base_url="https://example.github.io/site"
            ).read_text(encoding="utf-8")
            self.assertIn("New Morning", rss_xml)
            self.assertNotIn("Old Morning", rss_xml)

            archived_only_html = _render_index_html(
                episodes=[
                    {
                        "guid": "g-arch",
                        "date_slug": "20261224",
                        "title": "Archived Only",
                        "mp3_filename": "",
                        "duration_seconds": 0,
                        "description_html": "<p>summary</p>",
                    }
                ],
                base_url="https://example.github.io/site",
            )
            self.assertNotIn("<div class='audio-deck'>", archived_only_html)
            self.assertNotIn("<audio ", archived_only_html)
            self.assertIn("텍스트 아카이브", archived_only_html)

    def test_gh_pages_sync_sparse_fetch_and_orphan_publish(self) -> None:
        import json
        import os
        import subprocess

        scripts_dir = REPO_ROOT / "scripts"
        if str(scripts_dir) not in sys.path:
            sys.path.insert(0, str(scripts_dir))
        import gh_pages_sync  # noqa: E402

        def _git(args: list[str], cwd: Path | None = None) -> str:
            res = subprocess.run(
                ["git", *args],
                cwd=str(cwd) if cwd is not None else None,
                capture_output=True,
                text=True,
                check=True,
            )
            return res.stdout

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            origin = base / "origin.git"
            seed = base / "seed"
            work = base / "work"

            _git(["init", "--bare", "-b", "gh-pages", str(origin)])
            _git(["config", "uploadpack.allowFilter", "true"], cwd=origin)
            origin_url = origin.resolve().as_uri()

            # 1) 초기 원격 gh-pages 시드 생성 (큰 랜덤 MP3 2개 + HTML + metadata.json)
            (seed / "episodes").mkdir(parents=True)
            (seed / "deep" / "episodes").mkdir(parents=True)
            (seed / "deep" / "posts").mkdir(parents=True)

            keep_mp3_bytes = os.urandom(512 * 1024)
            prune_mp3_bytes = os.urandom(512 * 1024)
            (seed / "deep" / "episodes" / "keep.mp3").write_bytes(keep_mp3_bytes)
            (seed / "deep" / "episodes" / "prune.mp3").write_bytes(prune_mp3_bytes)
            (seed / "episodes" / "morning.mp3").write_bytes(os.urandom(256 * 1024))
            (seed / "index.html").write_text("<html>root</html>", encoding="utf-8")
            (seed / "deep" / "posts" / "keep.html").write_text("<html>v1</html>", encoding="utf-8")
            (seed / "deep" / "posts" / "del.html").write_text("<html>old</html>", encoding="utf-8")
            (seed / "deep" / "feed.xml").write_text("<rss/>", encoding="utf-8")
            (seed / "episodes" / "metadata.json").write_text(
                json.dumps([{"guid": "m1", "mp3_filename": "morning.mp3"}]),
                encoding="utf-8",
            )
            (seed / "deep" / "episodes" / "metadata.json").write_text(
                json.dumps(
                    [
                        {"guid": "d-keep", "mp3_filename": "keep.mp3"},
                        {"guid": "d-prune", "mp3_filename": "prune.mp3"},
                    ]
                ),
                encoding="utf-8",
            )

            _git(["init", "-b", "gh-pages"], cwd=seed)
            _git(["config", "user.email", "test@example.com"], cwd=seed)
            _git(["config", "user.name", "Test"], cwd=seed)
            _git(["add", "-A"], cwd=seed)
            _git(["commit", "-m", "seed"], cwd=seed)
            _git(["remote", "add", "origin", origin_url], cwd=seed)
            _git(["push", "origin", "gh-pages"], cwd=seed)

            # 기존 keep.mp3 blob SHA 기록
            seed_tree = _git(["ls-tree", "-r", "gh-pages"], cwd=origin)
            keep_sha = next(
                line.split()[2]
                for line in seed_tree.splitlines()
                if line.endswith("\tdeep/episodes/keep.mp3")
            )

            # 2) sparse fetch: MP3 미체크아웃 + 로컬 pack 크기 최소
            fetch_info = gh_pages_sync.fetch_gh_pages(
                repo_url=origin_url, work_dir=work, timeout_seconds=30, retries=2
            )
            self.assertTrue(fetch_info["branch_existed"])
            self.assertTrue((work / "deep" / "posts" / "keep.html").exists())
            self.assertFalse((work / "deep" / "episodes" / "keep.mp3").exists())
            self.assertFalse((work / "deep" / "episodes" / "prune.mp3").exists())
            self.assertFalse((work / "episodes" / "morning.mp3").exists())

            pack_bytes_before = sum(
                p.stat().st_size for p in (work / ".git" / "objects").rglob("*") if p.is_file()
            )
            self.assertLess(pack_bytes_before, 100 * 1024)

            # 3) HTML 수정/삭제, 신규 MP3 추가, metadata에서 prune.mp3 제거 후 publish
            (work / "deep" / "posts" / "keep.html").write_text("<html>v2</html>", encoding="utf-8")
            (work / "deep" / "posts" / "del.html").unlink()
            (work / "deep" / "episodes" / "new.mp3").write_bytes(b"NEW_MP3_PAYLOAD")
            (work / "deep" / "episodes" / "metadata.json").write_text(
                json.dumps(
                    [
                        {"guid": "d-new", "mp3_filename": "new.mp3"},
                        {"guid": "d-keep", "mp3_filename": "keep.mp3"},
                    ]
                ),
                encoding="utf-8",
            )
            pub_info = gh_pages_sync.publish_gh_pages(
                work_dir=work,
                repo_url=origin_url,
                scope="deep",
                commit_message="update deep",
                require_file="deep/feed.xml",
                timeout_seconds=30,
                retries=2,
            )
            self.assertTrue(pub_info["published"])
            self.assertEqual(pub_info["mode"], "sparse_orphan")
            self.assertEqual(pub_info["removed_mp3s"], ["deep/episodes/prune.mp3"])

            # 기존 MP3를 lazy-fetch하지 않았는지 검증
            pack_bytes_after = sum(
                p.stat().st_size for p in (work / ".git" / "objects").rglob("*") if p.is_file()
            )
            self.assertLess(pack_bytes_after, 100 * 1024)

            # 원격 트리 상태 검증
            remote_tree = _git(["ls-tree", "-r", "gh-pages"], cwd=origin)
            self.assertIn(f"{keep_sha}\tdeep/episodes/keep.mp3", remote_tree)
            self.assertIn("episodes/morning.mp3", remote_tree)
            self.assertIn("deep/episodes/new.mp3", remote_tree)
            self.assertNotIn("deep/episodes/prune.mp3", remote_tree)
            self.assertNotIn("deep/posts/del.html", remote_tree)
            self.assertEqual(
                _git(["show", "gh-pages:deep/posts/keep.html"], cwd=origin),
                "<html>v2</html>",
            )
            self.assertEqual(_git(["rev-list", "--count", "gh-pages"], cwd=origin).strip(), "1")

            # 4) 빈 원격 저장소(gh-pages 브랜치 없음)에서도 정상 동작
            empty_origin = base / "empty_origin.git"
            empty_work = base / "empty_work"
            _git(["init", "--bare", "-b", "main", str(empty_origin)])
            empty_url = empty_origin.resolve().as_uri()
            empty_fetch = gh_pages_sync.fetch_gh_pages(
                repo_url=empty_url, work_dir=empty_work, timeout_seconds=30, retries=2
            )
            self.assertFalse(empty_fetch["branch_existed"])
            (empty_work / "deep" / "feed.xml").write_text("<rss/>", encoding="utf-8")
            empty_pub = gh_pages_sync.publish_gh_pages(
                work_dir=empty_work,
                repo_url=empty_url,
                scope="deep",
                commit_message="initial",
                require_file="deep/feed.xml",
                timeout_seconds=30,
                retries=2,
            )
            self.assertTrue(empty_pub["published"])
            self.assertEqual(empty_pub["mode"], "initial")
            self.assertEqual(_git(["rev-list", "--count", "gh-pages"], cwd=empty_origin).strip(), "1")


if __name__ == "__main__":
    unittest.main()
