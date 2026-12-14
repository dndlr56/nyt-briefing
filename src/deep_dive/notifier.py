"""Deep Dive 브리핑 완료 시 텔레그램으로 간결한 완료 상태 및 페이지 링크 알림을 발송합니다."""

from __future__ import annotations

import html

from deep_dive.drive_archiver import DriveArchiveResult
from deep_dive.models import CurationDecision, DeepDiveStudyNote, FetchedDocument
from deep_dive.themes import ThemeSlot
from deep_dive.web_publisher import PublishedDeepDive
from telegram_sender import send_telegram_messages


def build_deep_dive_telegram_message(
    date_slug: str,
    theme: ThemeSlot,
    decision: CurationDecision,
    note: DeepDiveStudyNote,
    docs: list[FetchedDocument],
    published: PublishedDeepDive | None = None,
    drive_result: DriveArchiveResult | None = None,
    duration_seconds: int = 0,
    usage_summary_text: str | None = None,
) -> str:
    esc = html.escape
    mode_label = "1편 심층" if decision.mode == "single_deep_dive" else f"{len(docs)}편 종합"
    dur_min = round(duration_seconds / 60) if duration_seconds > 0 else 0
    speakers_n = len(note.dialogue_cast.speakers)
    if dur_min > 0:
        comp_str = f"{speakers_n}인 대화 약 {dur_min}분 ({mode_label})"
    else:
        comp_str = f"텍스트 노트 ({mode_label})"

    wos_editions: list[str] = []
    for d in docs:
        for ed in d.candidate.wos_editions:
            if ed and ed not in wos_editions:
                wos_editions.append(ed)
    wos_suffix = f" [{esc(' · '.join(wos_editions))}]" if wos_editions else ""

    links: list[str] = []
    if published is not None:
        links.append(f"<a href=\"{esc(published.article_url, quote=True)}\">연구 노트 보기</a>")
        base_deep = published.article_url.split("/posts/")[0].rstrip("/")
        if base_deep:
            links.append(f"<a href=\"{esc(base_deep + '/', quote=True)}\">아카이브</a>")
    if drive_result is not None:
        links.append(f"<a href=\"{esc(drive_result.folder_url, quote=True)}\">Drive</a>")

    lines = [
        f"✅ <b>Deep Dive 브리핑 완료</b> ({esc(date_slug)})",
        "",
        f"• 분야: {esc(theme.emoji)} {esc(theme.label_kr)} · {esc(decision.sub_subject_kr)}{wos_suffix}",
        f"• 제목: {esc(note.episode_title_kr)}",
        f"• 구성: {esc(comp_str)}",
    ]
    clean_usage = (usage_summary_text or "").strip()
    if clean_usage:
        lines.append(f"• 사용량: {esc(clean_usage)}")
    if links:
        lines.append(f"• 페이지: {' | '.join(links)}")

    return "\n".join(lines)


def notify_deep_dive_telegram(message: str) -> None:
    send_telegram_messages([message])
