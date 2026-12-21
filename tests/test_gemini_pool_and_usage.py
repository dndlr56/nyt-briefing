"""GeminiClientPool 및 RunUsageTracker 단위 테스트."""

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


class GeminiPoolAndUsageTests(unittest.TestCase):
    def test_gemini_client_pool_free_to_paid_failover(self) -> None:
        from types import SimpleNamespace
        from gemini_pool import GeminiClientPool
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

    def test_morning_briefing_dedup_and_503_single_call_failover(self) -> None:
        import json
        from types import SimpleNamespace
        from unittest import mock
        from gemini_pool import GeminiClientPool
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

        with mock.patch("gemini_pool.time.sleep") as sleep_mock:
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
            mock.patch("gemini_pool.time.monotonic", side_effect=_fake_monotonic),
            mock.patch("gemini_pool.time.sleep") as slow_sleep,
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

        with mock.patch("gemini_pool.time.sleep"):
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

    def test_explicit_context_cache_and_safe_fallback(self) -> None:
        from types import SimpleNamespace
        from gemini_pool import GeminiClientPool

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
        from gemini_pool import GeminiClientPool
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

        with mock.patch("gemini_pool.time.sleep"):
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
            with mock.patch("gemini_pool.time.sleep"):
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
        with mock.patch("gemini_pool.time.sleep"):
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

    def test_flash_lite_selection_thinking_level_upgrade(self) -> None:
        from datetime import datetime, timezone
        import json
        import os
        from types import SimpleNamespace
        from unittest import mock

        from curator import select_articles
        from gemini_pool import GeminiClientPool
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
        with mock.patch("gemini_pool.time.sleep"):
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
        with mock.patch("gemini_pool.time.sleep"):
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
            self.assertEqual(captured[-1]["model"], "gemini-helium")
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

    def test_gemini_decision_pool_and_usage_tracker(self) -> None:
        from types import SimpleNamespace
        from unittest import mock

        from gemini_pool import (
            GeminiClientPool,
            read_decision_confidence,
            read_decision_noul,
        )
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

        # 4) Decision 2 full [0, 1] noul 경계 및 spread-aware confidence 헬퍼 검증
        for edge in (0.0, 0.004, 0.997, 1.0):
            self.assertAlmostEqual(read_decision_noul(SimpleNamespace(noul=edge)), edge)
        self.assertAlmostEqual(
            read_decision_confidence(SimpleNamespace(score=2.1, confidence=0.83)), 0.83
        )
        self.assertAlmostEqual(
            read_decision_confidence(SimpleNamespace(noul=1.0, confidence=1.0)), 1.0
        )
        self.assertIsNone(read_decision_confidence(SimpleNamespace(score=2.1), default=None))
        self.assertEqual(read_decision_confidence(SimpleNamespace(score=2.1)), 0.0)

    def test_gemini_pool_embed_contents_failover_and_usage(self) -> None:
        from types import SimpleNamespace
        from unittest import mock

        from gemini_pool import GeminiClientPool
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

    def test_cache_control_model_gating_and_safe_fallback(self) -> None:
        import json
        import os
        from types import SimpleNamespace
        from unittest import mock

        from curator import select_articles, summarize_full_articles
        from gemini_pool import CACHE_CONTROL_OFF, GeminiClientPool
        from guardian_fetcher import ArticleCandidate, FullArticle
        from script_writer import write_roundup_script

        # 1) Gemini 4 텍스트 모델에는 cache_control 전달, Gemini 3 텍스트/TTS 모델에는 자동 제거
        pool = GeminiClientPool(free_api_key="free", paid_api_key="paid", mode="auto")
        recorded_free: list[dict[str, object]] = []

        class _RecordingInteractions:
            def __init__(self, target: list[dict[str, object]]) -> None:
                self.target = target

            def create(self, **kwargs: object) -> object:
                self.target.append(dict(kwargs))
                return SimpleNamespace(output_text="ok", usage=None)

        pool._free_client = SimpleNamespace(interactions=_RecordingInteractions(recorded_free))  # type: ignore[assignment]
        pool.create_interaction(
            model="gemini-helium",
            stage="Helium 단발 호출",
            input="hi",
            cache_control=CACHE_CONTROL_OFF,
        )
        self.assertEqual(recorded_free[-1].get("cache_control"), {"mode": "off"})

        pool.create_interaction(
            model="gemini-4-hydrogen",
            stage="단발 호출",
            input="hi",
            cache_control=CACHE_CONTROL_OFF,
        )
        self.assertEqual(recorded_free[-1].get("cache_control"), {"mode": "off"})

        pool.create_interaction(
            model="gemini-3.5-flash-lite",
            stage="Gemini 3 텍스트",
            input="hi",
            cache_control=CACHE_CONTROL_OFF,
        )
        self.assertNotIn("cache_control", recorded_free[-1])

        pool.create_interaction(
            model="gemini-3.8-flash-tts",
            stage="Gemini 3 TTS",
            input="hi",
            cache_control=CACHE_CONTROL_OFF,
        )
        self.assertNotIn("cache_control", recorded_free[-1])

        # 2) free_fallback_model 전환 시: free g4 포함 -> free g3.5 제거 -> paid g4 복원
        failover_pool = GeminiClientPool(free_api_key="free", paid_api_key="paid", mode="auto")
        trace_calls: list[tuple[str, str, object]] = []

        class _FailAllFree:
            def create(self, **kwargs: object) -> object:
                trace_calls.append(("free", str(kwargs.get("model", "")), kwargs.get("cache_control")))
                raise RuntimeError("503 UNAVAILABLE: overloaded")

        class _OkPaid:
            def create(self, **kwargs: object) -> object:
                trace_calls.append(("paid", str(kwargs.get("model", "")), kwargs.get("cache_control")))
                return SimpleNamespace(output_text="ok-paid", usage=None)

        failover_pool._free_client = SimpleNamespace(interactions=_FailAllFree())  # type: ignore[assignment]
        failover_pool._paid_client = SimpleNamespace(interactions=_OkPaid())  # type: ignore[assignment]
        with mock.patch("gemini_pool.time.sleep"):
            _, used_tier = failover_pool.create_interaction(
                model="gemini-4-hydrogen",
                stage="기사 선별",
                free_fallback_model="gemini-3.5-flash-lite",
                cache_control=CACHE_CONTROL_OFF,
                input="headlines",
            )
        self.assertEqual(used_tier, "paid")
        self.assertEqual(
            trace_calls,
            [
                ("free", "gemini-4-hydrogen", {"mode": "off"}),
                ("free", "gemini-4-hydrogen", {"mode": "off"}),
                ("free", "gemini-3.5-flash-lite", None),
                ("paid", "gemini-4-hydrogen", {"mode": "off"}),
            ],
        )

        # 2-b) gemini-helium -> free gemini-4-hydrogen 폴백 시 양쪽 모두 cache_control 유지 + 단가 검증
        from usage_tracker import MODEL_PRICING_PER_1M

        self.assertEqual(MODEL_PRICING_PER_1M["gemini-helium"], (1.50, 0.075, 7.50))
        helium_trace: list[tuple[str, str, object]] = []

        class _FailHeliumThenOkHydrogen:
            def create(self, **kwargs: object) -> object:
                m = str(kwargs.get("model", ""))
                helium_trace.append(("free", m, kwargs.get("cache_control")))
                if m == "gemini-helium":
                    raise RuntimeError("503 UNAVAILABLE: overloaded")
                return SimpleNamespace(output_text="ok-hydrogen-free", usage=None)

        helium_pool = GeminiClientPool(free_api_key="free", paid_api_key="paid", mode="auto")
        helium_pool._free_client = SimpleNamespace(interactions=_FailHeliumThenOkHydrogen())  # type: ignore[assignment]
        with mock.patch("gemini_pool.time.sleep"):
            h_res, h_tier = helium_pool.create_interaction(
                model="gemini-helium",
                stage="Helium 폴백 검증",
                free_fallback_model="gemini-4-hydrogen",
                cache_control=CACHE_CONTROL_OFF,
                input="doc",
            )
        self.assertEqual(h_tier, "free")
        self.assertEqual(h_res.output_text, "ok-hydrogen-free")
        self.assertEqual(
            helium_trace,
            [
                ("free", "gemini-helium", {"mode": "off"}),
                ("free", "gemini-helium", {"mode": "off"}),
                ("free", "gemini-4-hydrogen", {"mode": "off"}),
            ],
        )

        # 3) cached_content 활성 시 cache_control 제거
        cache_calls: list[dict[str, object]] = []
        pool_cache = GeminiClientPool(free_api_key="free", paid_api_key="paid", mode="auto")
        pool_cache._free_client = SimpleNamespace(interactions=_RecordingInteractions(cache_calls))  # type: ignore[assignment]
        pool_cache.create_interaction(
            model="gemini-4-hydrogen",
            stage="명시적 캐시 호출",
            input="part prompt",
            cached_content="cachedContents/xyz",
            cached_tier="free",
            cache_control=CACHE_CONTROL_OFF,
        )
        self.assertEqual(cache_calls[-1].get("cached_content"), "cachedContents/xyz")
        self.assertNotIn("cache_control", cache_calls[-1])

        # 4) API가 cache_control 파라미터 오류를 반환하면 즉시 cache_control 없이 재시도 성공
        fb_calls: list[dict[str, object]] = []

        class _RejectCacheControlOnce:
            def create(self, **kwargs: object) -> object:
                fb_calls.append(dict(kwargs))
                if "cache_control" in kwargs:
                    raise RuntimeError("400 INVALID_ARGUMENT: unknown field cache_control")
                return SimpleNamespace(output_text="ok-fallback", usage=None)

        pool_fb = GeminiClientPool(free_api_key="free", paid_api_key="paid", mode="auto")
        pool_fb._free_client = SimpleNamespace(interactions=_RejectCacheControlOnce())  # type: ignore[assignment]
        res_fb, tier_fb = pool_fb.create_interaction(
            model="gemini-4-hydrogen",
            stage="폴백 검증",
            input="hi",
            cache_control=CACHE_CONTROL_OFF,
        )
        self.assertEqual(tier_fb, "free")
        self.assertEqual(res_fb.output_text, "ok-fallback")
        self.assertEqual(len(fb_calls), 2)
        self.assertEqual(fb_calls[0].get("cache_control"), {"mode": "off"})
        self.assertNotIn("cache_control", fb_calls[1])

        # 5) 모닝 브리핑 단발 호출(select_articles 폴백, summarize_full_articles, write_roundup_script) 검증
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
        full_articles = [
            FullArticle(
                article_id=c.article_id,
                section=c.section,
                category_kr="테크·AI",
                title=c.title,
                trail_text=c.trail_text,
                byline="",
                body_text="Detailed body paragraph. " * 20,
                url=c.url,
                published_at=now,
                wordcount=c.wordcount,
                source=c.source,
            )
            for c in candidates[:10]
        ]

        captured_morning: list[tuple[str, dict[str, object]]] = []

        class _MorningCapturePool:
            def create_interaction(self, **kwargs: object) -> tuple[object, str]:
                stage = str(kwargs.get("stage", ""))
                captured_morning.append((stage, dict(kwargs)))
                if stage == "기사 선별":
                    payload = json.dumps(
                        {"selected": [{"candidate_index": i, "category_kr": "테크·AI"} for i in range(1, 11)]}
                    )
                elif stage == "텍스트 요약":
                    payload = json.dumps(
                        {
                            "morning_intro_kr": "오늘 아침 글로벌 주요 소식입니다.",
                            "articles": [
                                {
                                    "article_index": i,
                                    "title_kr": f"기사 {i}",
                                    "summary_bullets": ["첫째 요약입니다.", "둘째 요약입니다."],
                                }
                                for i in range(1, 11)
                            ],
                        },
                        ensure_ascii=False,
                    )
                else:
                    payload = json.dumps(
                        {
                            "episode_title": "글로벌 모닝 브리핑 | 2026.12.17",
                            "morning_intro_kr": "오늘 아침 글로벌 주요 소식입니다.",
                            "opening": "안녕하세요, 글로벌 모닝 브리핑입니다.",
                            "stories": [
                                {
                                    "category_kr": "테크·AI",
                                    "headline_kr": f"기사 {i}",
                                    "summary_bullets": ["첫째 요약입니다.", "둘째 요약입니다."],
                                    "narration": "첫 번째 소식입니다. 상세한 배경을 전해드립니다.",
                                }
                                for i in range(1, 11)
                            ],
                            "closing": "오늘 브리핑을 마칩니다.",
                        },
                        ensure_ascii=False,
                    )
                return SimpleNamespace(output_text=payload), "free"

        clean_env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("GEMINI_USE_DECISION_SELECTION", "GEMINI_SELECTION_MODEL", "GEMINI_MODEL")
        }
        with mock.patch.dict(os.environ, {**clean_env, "GEMINI_USE_DECISION_SELECTION": "0"}, clear=True):
            capture_pool = _MorningCapturePool()
            select_articles(candidates, gemini_pool=capture_pool)  # type: ignore[arg-type]
            summarize_full_articles(full_articles, gemini_pool=capture_pool)  # type: ignore[arg-type]
            write_roundup_script(full_articles, gemini_pool=capture_pool)  # type: ignore[arg-type]

        self.assertEqual([s for s, _ in captured_morning], ["기사 선별", "텍스트 요약", "요약+오디오 대본"])
        for stage_name, kw in captured_morning:
            self.assertEqual(kw.get("cache_control"), {"mode": "off"}, f"missing opt-out at {stage_name}")

if __name__ == "__main__":
    unittest.main()
