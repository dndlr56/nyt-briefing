"""모닝 브리핑 파이프라인(RSS·중복 제거·선별·임베딩·알림·감사) 테스트."""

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


class MorningPipelineTests(unittest.TestCase):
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
                            answers[f"s_{i}"] = SimpleNamespace(score=0.5, confidence=0.81)
                        elif i == 1:
                            # confidence 누락 케이스가 None / "-"로 안전 처리되는지 함께 검증
                            answers[f"n_{i}"] = SimpleNamespace(noul=0.004)
                            answers[f"s_{i}"] = SimpleNamespace(score=4.0 - i * 0.05)
                        else:
                            answers[f"n_{i}"] = SimpleNamespace(noul=0.05)
                            answers[f"s_{i}"] = SimpleNamespace(score=4.0 - i * 0.05, confidence=0.87)
                        answers[f"c_{i}"] = SimpleNamespace(
                            choice="tech_ai" if i <= 4 else "econ_invest",
                            confidence=0.91 if i != 1 else None,
                        )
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
        by_title = {c["title"]: c for c in selection_audit["pass1_candidates"]}
        self.assertIsNone(by_title["Frontier AI compute alliance forms"]["rel_conf"])
        self.assertAlmostEqual(by_title["Near miss quantum optics story"]["rel_conf"], 0.87, places=2)
        self.assertAlmostEqual(by_title["Near miss quantum optics story"]["cat_conf"], 0.91, places=2)
        self.assertEqual(selection_audit["final_selected"][0]["rel_conf"], None)
        self.assertAlmostEqual(selection_audit["final_selected"][1]["rel_conf"], 0.87, places=2)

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
            self.assertIn("Calibration Distribution:", md_text)
            self.assertIn("Conf(s)", md_text)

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
                            answers[qk] = SimpleNamespace(
                                score=4.0 if idx_num <= 20 else 1.0,
                                confidence=0.84 if qk.startswith("fit_") else 0.79,
                            )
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
        self.assertAlmostEqual(pre_audit["scored_candidates"][0]["fit_conf"], 0.84, places=2)
        self.assertAlmostEqual(pre_audit["scored_candidates"][0]["dep_conf"], 0.79, places=2)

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
            self.assertIn("Calibration Distribution:", d_md_text)
            self.assertIn("Conf(F/D)", d_md_text)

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
