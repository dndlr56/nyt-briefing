"""Deep Dive 큐레이션·임베딩 이력·요약 노트·대본·TTS·Drive 아카이빙 테스트."""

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


class DeepDiveCurationAndWriterTests(unittest.TestCase):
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

    def test_thinking_level_sanitization(self) -> None:
        from deep_dive.writer import sanitize_thinking_level

        # gemini-helium은 minimal~xhigh 5단계 전체 허용
        self.assertEqual(sanitize_thinking_level("gemini-helium", "minimal"), "minimal")
        self.assertEqual(sanitize_thinking_level("gemini-helium", "low"), "low")
        self.assertEqual(sanitize_thinking_level("gemini-helium", "xhigh"), "xhigh")
        # gemini-4-hydrogen은 minimal 미지원 -> low로 자동 보정
        self.assertEqual(sanitize_thinking_level("gemini-4-hydrogen", "minimal"), "low")
        self.assertEqual(sanitize_thinking_level("gemini-4-hydrogen", "high"), "high")
        self.assertEqual(sanitize_thinking_level("gemini-4-hydrogen", "xhigh"), "xhigh")
        # flash-lite는 minimal 허용, xhigh는 high로 보정
        self.assertEqual(sanitize_thinking_level("gemini-3.5-flash-lite", "minimal"), "minimal")
        self.assertEqual(sanitize_thinking_level("gemini-3.5-flash-lite", "xhigh"), "high")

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

    def test_gemini_tts_truncation_detection_and_recovery(self) -> None:
        import io
        import wave
        from types import SimpleNamespace
        from audio_generator import (
            _is_tts_audio_truncated,
            _synthesize_gemini_dialogue_parts,
            generate_audio_from_segments,
        )
        from gemini_pool import GeminiClientPool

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

    def test_deep_dive_cache_control_opt_out_by_stage(self) -> None:
        import json
        from types import SimpleNamespace

        from deep_dive.curator import curate_candidates
        from deep_dive.models import CurationDecision, CuratedPick, FetchedDocument, SourceCandidate
        from deep_dive.themes import resolve_theme_slot
        from deep_dive.writer import generate_longform_script, generate_study_note

        theme = resolve_theme_slot("science_mind")
        cand = SourceCandidate(
            title="Cognitive Mechanisms of Retrieval",
            url="https://example.org/retrieval",
            source_name="Psychological Science",
            theme_id="science_mind",
            abstract="Experimental study on retrieval practice.",
        )
        doc = FetchedDocument(
            candidate=cand,
            full_text="Experimental evidence on retrieval practice. " * 100,
            text_source="pmc_xml",
        )
        note = _sample_note()  # 4 chapters -> with target_minutes=30, splits into 3 parts
        decision = CurationDecision(
            mode="single_deep_dive",
            unifying_angle_kr="능동적 인출이 장기 기억을 강화하는 원리",
            sub_subject_kr="인지심리·기억",
            picks=[CuratedPick(candidate_index=1, why_selected_kr="대표 연구")],
        )

        recorded: list[tuple[str, dict[str, object]]] = []

        class _StageCapturePool:
            def active_tier_for(self, _model: str = "") -> str:
                return "paid"

            def last_tier_for(self, _model: str = "") -> str:
                return "paid"

            def is_free_tier_for(self, _model: str = "") -> bool:
                return False

            def create_interaction(self, **kwargs: object) -> tuple[object, str]:
                stage = str(kwargs.get("stage", ""))
                recorded.append((stage, dict(kwargs)))
                if stage == "문헌 선별":
                    payload = json.dumps(
                        {
                            "mode": "single_deep_dive",
                            "unifying_angle_kr": "테스트 관통 질문",
                            "sub_subject_kr": "인지심리",
                            "picks": [{"candidate_index": 1, "why_selected_kr": "선정"}],
                            "backup_picks": [],
                        },
                        ensure_ascii=False,
                    )
                elif stage.startswith("원문 번역·구조화 요약"):
                    payload = note.model_dump_json()
                else:
                    # 대본 Part 1/3, 2/3, 3/3
                    if "Part 1/3" in stage:
                        sec_ids = ["opening", "ch_1"]
                    elif "Part 2/3" in stage:
                        sec_ids = ["ch_2", "ch_3"]
                    else:
                        sec_ids = ["ch_4", "closing"]
                    payload = json.dumps(
                        {
                            "sections": [
                                {
                                    "section_id": sid,
                                    "turns": [
                                        {"speaker_id": "S1", "text": f"{sid} 질문입니다."},
                                        {"speaker_id": "S2", "text": f"{sid} 해설입니다."},
                                    ],
                                }
                                for sid in sec_ids
                            ]
                        },
                        ensure_ascii=False,
                    )
                return SimpleNamespace(output_text=payload), "paid"

        pool = _StageCapturePool()
        curate_candidates(
            candidates=[cand],
            theme=theme,
            gemini_pool=pool,  # type: ignore[arg-type]
            preselected_pool=[cand],
        )
        generate_study_note(
            docs=[doc],
            theme=theme,
            decision=decision,
            gemini_pool=pool,  # type: ignore[arg-type]
        )
        generate_longform_script(
            docs=[doc],
            theme=theme,
            decision=decision,
            note=note,
            target_minutes=30,
            inter_call_sleep=0.0,
            gemini_pool=pool,  # type: ignore[arg-type]
        )

        self.assertEqual(
            [s for s, _ in recorded],
            ["문헌 선별", "원문 번역·구조화 요약", "대본 Part 1/3", "대본 Part 2/3", "대본 Part 3/3"],
        )
        # 단발 선별 & Stage 1 요약 노트: cache_control={"mode": "off"} 및 gemini-helium -> gemini-4-hydrogen 폴백
        for _, call_kwargs in recorded:
            self.assertEqual(call_kwargs.get("model"), "gemini-helium")
            self.assertEqual(call_kwargs.get("free_fallback_model"), "gemini-4-hydrogen")
        self.assertEqual(recorded[0][1].get("cache_control"), {"mode": "off"})
        self.assertEqual(recorded[1][1].get("cache_control"), {"mode": "off"})
        # Stage 2 대본: Part 1/3, Part 2/3은 캐시 쓰기 유지(생략), 마지막 Part 3/3만 opt-out
        self.assertNotIn("cache_control", recorded[2][1])
        self.assertNotIn("cache_control", recorded[3][1])
        self.assertEqual(recorded[4][1].get("cache_control"), {"mode": "off"})

    def test_drive_archives_untruncated_full_text_while_writer_bounds_prompt(self) -> None:
        from unittest import mock
        from deep_dive.drive_archiver import archive_to_google_drive
        from deep_dive.writer import SINGLE_DOC_LLM_CHAR_LIMIT, _build_documents_context

        theme = resolve_theme_slot("science_mind")
        note = _sample_note().model_copy(update={"primary_theme_id": "science_mind"})
        decision = CurationDecision(
            mode="single_deep_dive",
            unifying_angle_kr="장문 원문 아카이빙 검증",
            sub_subject_kr="인지과학",
            picks=[CuratedPick(candidate_index=1, why_selected_kr="핵심 문헌")],
        )

        # Case A: 기존 65,000자 상한을 넘던 85,000자 문서는 이제 잘리지 않고 전문이 LLM에 투입됨
        mid_marker = "MID_DOC_85K_MARKER_5521"
        mid_text = ("M" * 55_000) + f"\n{mid_marker}\n" + ("N" * 30_000)
        mid_doc = FetchedDocument(
            candidate=SourceCandidate(
                title="Medium Cognitive Science Paper",
                url="https://example.org/mid-cogsci",
                source_name="Example Journal",
                theme_id="science_mind",
            ),
            full_text=mid_text,
            text_source="html",
        )
        mid_prompt_context = _build_documents_context([mid_doc])
        self.assertIn(mid_marker, mid_prompt_context)
        self.assertNotIn("[... 중간 세부 생략 ...]", mid_prompt_context)

        # Case B: 220,000자 초대형 문서는 Drive full_text.txt에 무생략 보존, LLM 입력만 200,000자 이하로 제한
        middle_marker = "UNIQUE_MIDDLE_ARCHIVE_MARKER_7733"
        long_text = (
            ("A" * 160_000)
            + f"\n{middle_marker}\n"
            + ("Z" * 60_000)
        )
        long_doc = FetchedDocument(
            candidate=SourceCandidate(
                title="Long Cognitive Science Monograph",
                url="https://example.org/long-cogsci",
                source_name="Example Journal",
                theme_id="science_mind",
            ),
            full_text=long_text,
            text_source="html",
        )

        uploaded_files: dict[str, bytes] = {}

        def _fake_upload(headers: dict, metadata: dict, content_bytes: bytes, content_mime: str) -> str:
            uploaded_files[str(metadata.get("name"))] = content_bytes
            return f"file_{len(uploaded_files)}"

        with (
            mock.patch("deep_dive.drive_archiver._get_auth_headers", return_value={"Authorization": "Bearer x"}),
            mock.patch("deep_dive.drive_archiver._find_or_create_folder", side_effect=["root1", "cat1", "day1"]),
            mock.patch("deep_dive.drive_archiver._upload_multipart_file", side_effect=_fake_upload),
            mock.patch("deep_dive.drive_archiver._find_or_create_master_sheet", return_value="sheet1"),
            mock.patch("deep_dive.drive_archiver._append_master_sheet_row"),
        ):
            archive_to_google_drive(
                date_slug="2026-12-17",
                theme=theme,
                decision=decision,
                note=note,
                docs=[long_doc],
            )

        self.assertIn("full_text.txt", uploaded_files)
        uploaded_full_text = uploaded_files["full_text.txt"].decode("utf-8")
        self.assertIn(middle_marker, uploaded_full_text)

        prompt_context = _build_documents_context([long_doc])
        self.assertIn("[... 중간 세부 생략 ...]", prompt_context)
        self.assertNotIn(middle_marker, prompt_context)
        body_part = prompt_context.split("--- 원문 텍스트 시작 ---\n", 1)[1].split("\n--- 원문 텍스트 끝 ---", 1)[0]
        self.assertLessEqual(len(body_part), SINGLE_DOC_LLM_CHAR_LIMIT)

    def test_resolve_effective_run_kst_rolls_back_delayed_schedule_after_midnight(self) -> None:
        from deep_dive.main import resolve_effective_run_kst

        # 12/21(월) 00:17 KST에 지연 실행된 schedule 회차 -> 12/20(일) weekend_special로 보정
        delayed_midnight = datetime(2026, 12, 21, 0, 17, tzinfo=KST)
        effective = resolve_effective_run_kst(delayed_midnight, event_name="schedule")
        self.assertEqual(effective.strftime("%Y-%m-%d"), "2026-12-20")
        self.assertEqual(resolve_theme_slot("auto", now_kst=effective).theme_id, "weekend_special")

        # 오전 11:59 KST까지는 지연 실행 보정 유지
        delayed_morning = datetime(2026, 12, 21, 11, 59, tzinfo=KST)
        effective_morning = resolve_effective_run_kst(delayed_morning, event_name="schedule")
        self.assertEqual(effective_morning.strftime("%Y-%m-%d"), "2026-12-20")

        # 정상 17:17 KST schedule 실행 -> 당일(월요일 ai_tech) 유지
        normal_run = datetime(2026, 12, 21, 17, 17, tzinfo=KST)
        effective_normal = resolve_effective_run_kst(normal_run, event_name="schedule")
        self.assertEqual(effective_normal.strftime("%Y-%m-%d"), "2026-12-21")
        self.assertEqual(resolve_theme_slot("auto", now_kst=effective_normal).theme_id, "ai_tech")

        # 수동(workflow_dispatch) 실행은 자정 이후여도 보정하지 않음
        manual_midnight = resolve_effective_run_kst(delayed_midnight, event_name="workflow_dispatch")
        self.assertEqual(manual_midnight.strftime("%Y-%m-%d"), "2026-12-21")


if __name__ == "__main__":
    unittest.main()
