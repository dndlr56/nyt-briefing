"""에피소드 메타데이터 JSON, 커버 이미지, 타임스탬프 대본 및 보관 정리를 담당하는 저장소 헬퍼."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
from typing import Any, Callable

from bs4 import BeautifulSoup

from transcript_sync import build_timed_transcript_payload


def load_metadata_list(metadata_path: Path) -> list[dict[str, Any]]:
    """metadata.json 배열을 안전하게 읽어 반환합니다 (누락·손상 시 빈 목록)."""
    if not metadata_path.exists():
        return []
    try:
        loaded = json.loads(metadata_path.read_text(encoding="utf-8"))
        return loaded if isinstance(loaded, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def save_metadata_list(metadata_path: Path, episodes: list[dict[str, Any]]) -> None:
    """에피소드 메타데이터 목록을 UTF-8 JSON 파일로 저장합니다."""
    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    metadata_path.write_text(
        json.dumps(episodes, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def ensure_cover_image(default_cover_path: Path, target_cover_path: Path) -> bool:
    """기본 커버 이미지를 대상 경로에 복사하고 커버 존재 여부를 반환합니다."""
    if default_cover_path.exists():
        if default_cover_path.resolve() != target_cover_path.resolve():
            target_cover_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(default_cover_path, target_cover_path)
        return True
    return target_cover_path.exists()


def write_timed_transcript_file(
    *,
    episodes_dir: Path,
    mp3_stem: str,
    channel: str,
    items: list[dict[str, Any]],
    part_measurements: list[tuple[int, float, float]] | None,
    total_duration_seconds: float,
) -> str:
    """대본 아이템을 타임스탬프 JSON으로 저장하고 생성된 파일명을 반환합니다."""
    if not items:
        return ""
    transcripts_dir = episodes_dir / "transcripts"
    transcripts_dir.mkdir(parents=True, exist_ok=True)
    transcript_filename = f"{mp3_stem}.json"
    transcript_payload = build_timed_transcript_payload(
        channel=channel,
        items=items,
        part_measurements=part_measurements,
        total_duration_seconds=total_duration_seconds,
    )
    (transcripts_dir / transcript_filename).write_text(
        json.dumps(transcript_payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return transcript_filename


def _strip_audio_deck_from_post_html(article_path: Path) -> None:
    """보관 정리로 오디오가 제거된 Deep Dive 웹 포스트 HTML에서 오디오 플레이어 영역만 삭제합니다."""
    if not article_path.exists():
        return
    html_text = article_path.read_text(encoding="utf-8")
    soup = BeautifulSoup(html_text, "html.parser")
    decks = soup.select("div.audio-deck")
    if not decks:
        return
    for deck in decks:
        deck.decompose()
    article_path.write_text(str(soup), encoding="utf-8")


def upsert_and_prune_episodes(
    *,
    episodes: list[dict[str, Any]],
    new_entry: dict[str, Any],
    is_replaced: Callable[[dict[str, Any]], bool],
    episodes_dir: Path,
    max_episodes: int,
    posts_dir: Path | None = None,
    max_audio_episodes: int | None = None,
    max_audio_bytes: int | None = None,
) -> list[dict[str, Any]]:
    """
    동일 조건의 기존 에피소드를 교체(이전 MP3/대본 및 선택적 HTML 정리)하고,
    `published_iso` 내림차순 정렬 후 `max_episodes`를 초과한 오래된 오디오·대본을 정리합니다.
    (Deep Dive 웹 포스트 HTML은 RSS/보관 한도 초과 정리 시에도 아카이브 열람용으로 보존합니다.)
    또한 `max_audio_episodes` 또는 `max_audio_bytes`가 지정되면 메타데이터와 웹 노트는 보존한 채
    오래된 MP3·타임스탬프 대본 및 포스트 내 오디오 플레이어만 분리 정리합니다.
    """
    new_mp3 = (new_entry.get("mp3_filename") or "").strip()
    new_tx = (new_entry.get("transcript_filename") or "").strip()
    new_art = (new_entry.get("article_filename") or "").strip()

    replaced = [ep for ep in episodes if is_replaced(ep)]
    for old_ep in replaced:
        old_mp3 = old_ep.get("mp3_filename")
        if old_mp3 and old_mp3 != new_mp3:
            (episodes_dir / old_mp3).unlink(missing_ok=True)
        if posts_dir is not None:
            old_art = old_ep.get("article_filename")
            if old_art and old_art != new_art:
                (posts_dir / old_art).unlink(missing_ok=True)
        old_tx = old_ep.get("transcript_filename")
        if old_tx and old_tx != new_tx:
            (episodes_dir / "transcripts" / old_tx).unlink(missing_ok=True)

    updated = [ep for ep in episodes if not is_replaced(ep)]
    updated.insert(0, new_entry)
    updated.sort(key=lambda ep: ep.get("published_iso", ""), reverse=True)

    if len(updated) > max_episodes:
        removed = updated[max_episodes:]
        updated = updated[:max_episodes]
        for old_ep in removed:
            old_mp3 = old_ep.get("mp3_filename")
            if old_mp3:
                (episodes_dir / old_mp3).unlink(missing_ok=True)
            old_tx = old_ep.get("transcript_filename")
            if old_tx:
                (episodes_dir / "transcripts" / old_tx).unlink(missing_ok=True)

    if max_audio_episodes is not None or max_audio_bytes is not None:
        kept_audio_count = 0
        kept_audio_bytes = 0
        for ep in updated:
            mp3_filename = (ep.get("mp3_filename") or "").strip()
            if not mp3_filename:
                continue
            mp3_path = episodes_dir / mp3_filename
            ep_bytes = int(ep.get("file_size_bytes") or 0)
            if ep_bytes <= 0 and mp3_path.exists():
                ep_bytes = mp3_path.stat().st_size

            should_prune = False
            if kept_audio_count > 0:
                if max_audio_episodes is not None and kept_audio_count >= max_audio_episodes:
                    should_prune = True
                elif max_audio_bytes is not None and kept_audio_bytes + ep_bytes > max_audio_bytes:
                    should_prune = True

            if should_prune:
                mp3_path.unlink(missing_ok=True)
                old_tx = (ep.get("transcript_filename") or "").strip()
                if old_tx:
                    (episodes_dir / "transcripts" / old_tx).unlink(missing_ok=True)
                    ep.pop("transcript_filename", None)
                ep["mp3_filename"] = ""
                ep["file_size_bytes"] = 0
                ep["audio_archived"] = True
                if posts_dir is not None:
                    art_fn = (ep.get("article_filename") or "").strip()
                    if art_fn:
                        _strip_audio_deck_from_post_html(posts_dir / art_fn)
            else:
                kept_audio_count += 1
                kept_audio_bytes += ep_bytes

    return updated
