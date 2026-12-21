"""Deep Dive 테마·학술 문헌 수집·전문 추출·WoS 인덱스 테스트."""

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


class DeepDiveSourcesTests(unittest.TestCase):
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

    def test_full_text_preserved_without_truncation_and_beyond_65_pages(self) -> None:
        import pymupdf
        from deep_dive.sources import (
            extract_text_from_pdf_bytes,
            fetch_full_document,
            load_manual_source,
        )

        # 1) 70페이지 PDF에서 기본 호출 시 65페이지를 넘어 전체 페이지가 추출되고, 명시적 max_pages는 존중되는지 검증
        pdf_doc = pymupdf.open()
        for page_num in range(1, 71):
            page = pdf_doc.new_page()
            page.insert_text((72, 72), f"PAGE_{page_num:02d}_MARKER")
        pdf_bytes = pdf_doc.tobytes()
        pdf_doc.close()

        extracted_all = extract_text_from_pdf_bytes(pdf_bytes)
        self.assertIn("PAGE_01_MARKER", extracted_all)
        self.assertIn("PAGE_70_MARKER", extracted_all)

        extracted_two = extract_text_from_pdf_bytes(pdf_bytes, max_pages=2)
        self.assertIn("PAGE_01_MARKER", extracted_two)
        self.assertNotIn("PAGE_03_MARKER", extracted_two)

        # 2) fetch_full_document가 75,000자 초과 문서도 중간 생략 없이 전체 보존하는지 검증
        long_text = (
            ("Head paragraph content for testing archival completeness. " * 750)
            + "UNIQUE_MIDDLE_MARKER_9911"
            + (" Tail paragraph content for testing archival completeness." * 750)
        )
        self.assertGreater(len(long_text), 80_000)

        cand = SourceCandidate(
            title="Long Monograph Essay",
            url="https://example.org/long-monograph",
            source_name="Example Press",
            theme_id="humanities_society",
        )
        with patch(
            "deep_dive.sources._extract_html_article_and_pdf_link",
            return_value=(long_text, ""),
        ):
            doc = fetch_full_document(cand)

        self.assertIsNotNone(doc)
        assert doc is not None
        self.assertEqual(doc.full_text, long_text)
        self.assertIn("UNIQUE_MIDDLE_MARKER_9911", doc.full_text)
        self.assertFalse(doc.truncated_for_llm)
        self.assertEqual(doc.char_count, len(long_text))

        # 3) load_manual_source(pdf_path=...) 역시 긴 PDF 텍스트를 자르지 않고 전체 보존하는지 검증
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_pdf = Path(tmpdir) / "long_manual.pdf"
            tmp_pdf.write_bytes(b"%PDF-1.4\n%dummy")
            with patch(
                "deep_dive.sources.extract_text_from_pdf_bytes",
                return_value=long_text,
            ):
                manual_doc = load_manual_source(pdf_path=tmp_pdf)

        self.assertEqual(manual_doc.full_text, long_text)
        self.assertIn("UNIQUE_MIDDLE_MARKER_9911", manual_doc.full_text)
        self.assertFalse(manual_doc.truncated_for_llm)

if __name__ == "__main__":
    unittest.main()
