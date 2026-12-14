"""TTS 파트 실측 길이 기반 타임스탬프 대본 JSON 빌더."""

from __future__ import annotations

from typing import Any


def _clean_text(text: str) -> str:
    return " ".join((text or "").split()).strip()


def build_timed_transcript_payload(
    channel: str,
    items: list[dict[str, Any]],
    part_measurements: list[tuple[int, float, float]] | None = None,
    total_duration_seconds: float = 0.0,
) -> dict[str, Any]:
    """
    대본 세그먼트 목록과 TTS 파트별 실측 길이[(item_count, audio_dur_sec, pause_after_sec), ...]를
    결합해 앱 팔로업 하이라이트용 타임스탬프 JSON을 생성합니다.
    """
    cleaned_items: list[dict[str, Any]] = []
    for idx, raw in enumerate(items):
        text = _clean_text(str(raw.get("text") or ""))
        if not text:
            continue
        cleaned_items.append(
            {
                "index": idx,
                "section": str(raw.get("section") or ""),
                "speaker": str(raw.get("speaker") or ""),
                "speaker_slot": int(raw.get("speaker_slot") or 1),
                "headline": str(raw.get("headline") or ""),
                "category": str(raw.get("category") or ""),
                "text": text,
            }
        )

    total_dur = max(0.0, float(total_duration_seconds or 0.0))
    if not cleaned_items:
        return {
            "version": 1,
            "channel": channel,
            "timing_source": "estimated",
            "duration_seconds": round(total_dur),
            "segments": [],
        }

    measurements = list(part_measurements or [])
    valid_measurements = (
        bool(measurements)
        and sum(max(0, int(cnt)) for cnt, _, _ in measurements) == len(cleaned_items)
        and all(cnt > 0 and dur > 0.0 for cnt, dur, _ in measurements)
    )

    segments: list[dict[str, Any]] = []
    if valid_measurements:
        timing_source = "tts_parts"
        cursor = 0.0
        item_pos = 0
        for part_idx, (count, audio_dur, pause_after) in enumerate(measurements):
            chunk = cleaned_items[item_pos : item_pos + count]
            item_pos += count
            weights = [max(1, len(it["text"])) for it in chunk]
            weight_sum = sum(weights)
            part_start = cursor
            for offset, (it, w) in enumerate(zip(chunk, weights)):
                seg_dur = audio_dur * (w / weight_sum)
                seg_start = cursor
                seg_end = part_start + audio_dur if offset == len(chunk) - 1 else cursor + seg_dur
                segments.append(
                    {
                        **it,
                        "index": len(segments),
                        "start_sec": seg_start,
                        "end_sec": seg_end,
                    }
                )
                cursor = seg_end
            if part_idx < len(measurements) - 1 and pause_after > 0:
                cursor += float(pause_after)

        measured_span = cursor
        if total_dur > 0.0 and measured_span > 0.0 and abs(total_dur - measured_span) > 0.5:
            scale = total_dur / measured_span
            for seg in segments:
                seg["start_sec"] *= scale
                seg["end_sec"] *= scale
    else:
        timing_source = "estimated"
        effective_total = total_dur if total_dur > 0.0 else float(len(cleaned_items) * 15)
        weights = [max(1, len(it["text"])) for it in cleaned_items]
        weight_sum = sum(weights)
        cursor = 0.0
        for idx, (it, w) in enumerate(zip(cleaned_items, weights)):
            seg_dur = effective_total * (w / weight_sum)
            seg_start = cursor
            seg_end = effective_total if idx == len(cleaned_items) - 1 else cursor + seg_dur
            segments.append(
                {
                    **it,
                    "index": idx,
                    "start_sec": seg_start,
                    "end_sec": seg_end,
                }
            )
            cursor = seg_end

    for seg in segments:
        seg["start_sec"] = round(seg["start_sec"], 1)
        seg["end_sec"] = round(max(seg["start_sec"], seg["end_sec"]), 1)

    final_duration = round(total_dur if total_dur > 0.0 else segments[-1]["end_sec"])
    return {
        "version": 1,
        "channel": channel,
        "timing_source": timing_source,
        "duration_seconds": int(final_duration),
        "segments": segments,
    }


def build_morning_transcript_items(script: Any) -> list[dict[str, Any]]:
    """RoundupAudioScript에서 모닝 브리핑 대본 세그먼트 목록을 추출합니다."""
    items: list[dict[str, Any]] = []
    opening = _clean_text(getattr(script, "opening", ""))
    if opening:
        items.append(
            {
                "section": "오프닝",
                "speaker": "앵커",
                "speaker_slot": 1,
                "headline": "오늘의 글로벌 뉴스 흐름",
                "category": "오프닝",
                "text": opening,
            }
        )
    for idx, story in enumerate(getattr(script, "stories", []) or [], start=1):
        narration = _clean_text(getattr(story, "narration", ""))
        if not narration:
            continue
        cat = _clean_text(getattr(story, "category_kr", ""))
        headline = _clean_text(getattr(story, "headline_kr", ""))
        items.append(
            {
                "section": f"기사 {idx}",
                "speaker": "앵커",
                "speaker_slot": 1,
                "headline": headline,
                "category": cat,
                "text": narration,
            }
        )
    closing = _clean_text(getattr(script, "closing", ""))
    if closing:
        items.append(
            {
                "section": "클로징",
                "speaker": "앵커",
                "speaker_slot": 1,
                "headline": "브리핑 마무리",
                "category": "클로징",
                "text": closing,
            }
        )
    return items


def build_deep_dive_transcript_items(script: Any) -> list[dict[str, Any]]:
    """DeepDiveScript에서 화자 라벨과 챕터가 포함된 대화 대본 세그먼트 목록을 추출합니다."""
    label_map = script.speaker_label_map() if hasattr(script, "speaker_label_map") else {}
    slot_map: dict[str, int] = {}
    cast = getattr(script, "cast", None)
    speakers = getattr(cast, "speakers", []) if cast is not None else []
    for idx, sp in enumerate(speakers, start=1):
        sid = getattr(sp, "speaker_id", "")
        if sid:
            slot_map[sid] = idx

    items: list[dict[str, Any]] = []
    raw_items = script.to_dialogue_items() if hasattr(script, "to_dialogue_items") else []
    for sec_label, speaker_id, text, _is_sec_end in raw_items:
        cleaned = _clean_text(text)
        if not cleaned:
            continue
        if sec_label == "Opening":
            sec_kr = "오프닝"
        elif sec_label == "Closing":
            sec_kr = "클로징"
        elif sec_label.startswith("Chapter ") and ": " in sec_label:
            ch_head, ch_title = sec_label.split(": ", 1)
            sec_kr = f"{ch_head}. {ch_title}"
        else:
            sec_kr = sec_label
        default_slot = 1 if speaker_id == "S1" else (2 if speaker_id == "S2" else 3)
        items.append(
            {
                "section": sec_kr,
                "speaker": label_map.get(speaker_id, speaker_id),
                "speaker_slot": slot_map.get(speaker_id, default_slot),
                "headline": "",
                "category": "",
                "text": cleaned,
            }
        )
    return items
