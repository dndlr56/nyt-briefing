"""transcript_sync.py 단위 테스트."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest
from types import SimpleNamespace


SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from transcript_sync import (  # noqa: E402
    build_deep_dive_transcript_items,
    build_morning_transcript_items,
    build_timed_transcript_payload,
)


class TranscriptSyncTest(unittest.TestCase):
    def test_build_timed_transcript_with_tts_parts_and_scaling(self) -> None:
        items = [
            {"section": "오프닝", "speaker": "지수 (진행)", "speaker_slot": 1, "text": "안녕하세요 첫 번째 발화입니다."},
            {"section": "Chapter 1", "speaker": "현수 (해설)", "speaker_slot": 2, "text": "두 번째 발화는 조금 더 깁니다. 핵심 맥락을 설명해 드리겠습니다."},
            {"section": "Chapter 1", "speaker": "지수 (진행)", "speaker_slot": 1, "text": "세 번째 발화입니다."},
            {"section": "클로징", "speaker": "현수 (해설)", "speaker_slot": 2, "text": "마지막 마무리 인사입니다."},
        ]
        # Part 1 covers 2 items (18.0s + 0.28s pause), Part 2 covers 2 items (14.0s + 0.85s trailing)
        measurements = [
            (2, 18.0, 0.28),
            (2, 14.0, 0.85),
        ]
        payload = build_timed_transcript_payload(
            channel="deep_dive",
            items=items,
            part_measurements=measurements,
            total_duration_seconds=33.0,
        )
        self.assertEqual(payload["version"], 1)
        self.assertEqual(payload["channel"], "deep_dive")
        self.assertEqual(payload["timing_source"], "tts_parts")
        self.assertEqual(payload["duration_seconds"], 33)

        segs = payload["segments"]
        self.assertEqual(len(segs), 4)
        self.assertEqual(segs[0]["start_sec"], 0.0)
        self.assertAlmostEqual(segs[-1]["end_sec"], 33.0, delta=0.2)
        for prev, curr in zip(segs, segs[1:]):
            self.assertLessEqual(prev["end_sec"], curr["start_sec"] + 0.1)
            self.assertLess(curr["start_sec"], curr["end_sec"])

    def test_build_timed_transcript_fallback_estimated_when_mismatched(self) -> None:
        items = [
            {"section": "오프닝", "speaker": "앵커", "speaker_slot": 1, "text": "가" * 100},
            {"section": "기사 1", "speaker": "앵커", "speaker_slot": 1, "text": "나" * 300},
        ]
        payload = build_timed_transcript_payload(
            channel="morning",
            items=items,
            part_measurements=[(1, 50.0, 0.6)],  # mismatched count (1 != 2)
            total_duration_seconds=400.0,
        )
        self.assertEqual(payload["timing_source"], "estimated")
        segs = payload["segments"]
        self.assertEqual(len(segs), 2)
        self.assertEqual(segs[0]["start_sec"], 0.0)
        self.assertAlmostEqual(segs[0]["end_sec"], 100.0, delta=0.2)
        self.assertAlmostEqual(segs[1]["start_sec"], 100.0, delta=0.2)
        self.assertAlmostEqual(segs[1]["end_sec"], 400.0, delta=0.2)

    def test_extractors_for_morning_and_deep_dive_scripts(self) -> None:
        morning_script = SimpleNamespace(
            opening="좋은 아침입니다.",
            stories=[
                SimpleNamespace(category_kr="테크·AI", headline_kr="엔비디아 소식", narration="반도체 공급망 변화입니다."),
            ],
            closing="내일 뵙겠습니다.",
        )
        m_items = build_morning_transcript_items(morning_script)
        self.assertEqual([x["section"] for x in m_items], ["오프닝", "기사 1", "클로징"])
        self.assertEqual(m_items[1]["category"], "테크·AI")
        self.assertEqual(m_items[1]["headline"], "엔비디아 소식")

        deep_script = SimpleNamespace(
            cast=SimpleNamespace(
                speakers=[
                    SimpleNamespace(speaker_id="S1"),
                    SimpleNamespace(speaker_id="S2"),
                ]
            ),
            speaker_label_map=lambda: {"S1": "지수 (진행)", "S2": "현수 (해설)"},
            to_dialogue_items=lambda: [
                ("Opening", "S1", "오늘 주제는 예측입니다.", True),
                ("Chapter 1: 이론", "S2", "확률 예측이 핵심입니다.", True),
            ],
        )
        d_items = build_deep_dive_transcript_items(deep_script)
        self.assertEqual(len(d_items), 2)
        self.assertEqual(d_items[0]["speaker"], "지수 (진행)")
        self.assertEqual(d_items[0]["speaker_slot"], 1)
        self.assertEqual(d_items[1]["section"], "Chapter 1. 이론")
        self.assertEqual(d_items[1]["speaker"], "현수 (해설)")
        self.assertEqual(d_items[1]["speaker_slot"], 2)


if __name__ == "__main__":
    unittest.main()
