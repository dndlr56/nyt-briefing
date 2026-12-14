"""큐레이션된 브리핑을 텔레그램 HTML 메시지로 포맷하고 발송합니다."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import html
import os
from pathlib import Path

import requests

from curator import CuratedArticle, DailyBriefing


KST = timezone(timedelta(hours=9))
TELEGRAM_MAX_LEN = 4000  # 4096자 제한에 여유 버퍼 확보


def _escape(text: str) -> str:
    return html.escape(text, quote=True)


def _format_article(idx: int, art: CuratedArticle) -> str:
    cat = _escape(art.category_kr)
    source = _escape(art.source)
    title_kr = _escape(art.title_kr)
    title_en = _escape(art.title_en)
    url = _escape(art.url)

    bullets = "\n".join(f"• {_escape(b)}" for b in art.summary_bullets)

    return (
        f"<b>{idx}. [{cat}] {title_kr}</b>\n"
        f"<i>{title_en}</i> ({source})\n"
        f"{bullets}\n"
        f"🔗 <a href=\"{url}\">원문 보기</a>"
    )


def build_messages(briefing: DailyBriefing) -> list[str]:
    """텔레그램 길이 제한(4096자)을 넘지 않도록 기사 단위로 안전하게 분할합니다."""
    today_kst = datetime.now(KST).strftime("%Y.%m.%d (%a)")
    header = (
        f"🗞 <b>글로벌 모닝 브리핑 | {_escape(today_kst)}</b>\n"
        f"{_escape(briefing.morning_intro_kr)}\n"
        f"{'─' * 20}"
    )

    article_blocks = [
        _format_article(idx, art)
        for idx, art in enumerate(briefing.articles, start=1)
    ]

    messages: list[str] = []
    current = header

    for block in article_blocks:
        candidate = f"{current}\n\n{block}"
        if len(candidate) > TELEGRAM_MAX_LEN:
            messages.append(current)
            current = block
        else:
            current = candidate

    if current:
        messages.append(current)

    return messages


def build_morning_completion_message(
    *,
    date_slug: str,
    episode_title: str,
    story_count: int = 0,
    duration_seconds: int = 0,
    page_url: str | None = None,
    usage_line: str | None = None,
) -> str:
    """모닝 브리핑 워크플로우 완료 시 발송할 간결한 텔레그램 알림 HTML을 생성합니다."""
    raw_ds = (date_slug or "").strip()
    if len(raw_ds) == 8 and raw_ds.isdigit():
        date_label = f"{raw_ds[:4]}.{raw_ds[4:6]}.{raw_ds[6:]}"
    else:
        date_label = raw_ds.replace("-", ".") or datetime.now(KST).strftime("%Y.%m.%d")

    lines = [
        f"✅ <b>글로벌 모닝 브리핑 완료</b> ({_escape(date_label)})",
        "",
        f"• 제목: {_escape(episode_title)}",
    ]

    meta_parts: list[str] = []
    if duration_seconds > 0:
        minutes, seconds = divmod(int(duration_seconds), 60)
        meta_parts.append(f"약 {minutes}분 {seconds:02d}초")
    if story_count > 0:
        meta_parts.append(f"기사 {story_count}건")
    if meta_parts:
        lines.append(f"• 분량: {' · '.join(meta_parts)}")

    clean_usage = (usage_line or "").strip()
    if clean_usage:
        lines.append(f"• 사용량: {_escape(clean_usage)}")

    clean_url = (page_url or "").strip()
    if clean_url:
        esc_url = _escape(clean_url)
        lines.append(f"• 페이지: <a href=\"{esc_url}\">웹 아카이브에서 보기</a>")

    return "\n".join(lines)


def send_telegram_messages(
    messages: list[str],
    bot_token: str | None = None,
    chat_id: str | None = None,
) -> None:
    """포맷된 HTML 메시지를 텔레그램 Bot API로 전송합니다."""
    token = bot_token or os.getenv("TELEGRAM_BOT_TOKEN")
    target_chat_id = chat_id or os.getenv("TELEGRAM_CHAT_ID")

    if not token or not target_chat_id:
        raise ValueError(
            "TELEGRAM_BOT_TOKEN 및 TELEGRAM_CHAT_ID 환경변수가 필요합니다."
        )

    api_url = f"https://api.telegram.org/bot{token}/sendMessage"

    for idx, text in enumerate(messages, start=1):
        resp = requests.post(
            api_url,
            json={
                "chat_id": target_chat_id,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            },
            timeout=20,
        )
        if not resp.ok:
            raise RuntimeError(
                f"텔레그램 전송 실패 (part {idx}/{len(messages)}): "
                f"{resp.status_code} {resp.text}"
            )
        print(f"[INFO] Sent Telegram message part {idx}/{len(messages)}")


def send_telegram_audio(
    audio_path: Path,
    title: str,
    performer: str = "글로벌 모닝 브리핑 (The Guardian)",
    caption: str | None = None,
    duration: int | None = None,
    bot_token: str | None = None,
    chat_id: str | None = None,
) -> None:
    """MP3 오디오 브리핑을 텔레그램 sendAudio API로 전송합니다."""
    token = bot_token or os.getenv("TELEGRAM_BOT_TOKEN")
    target_chat_id = chat_id or os.getenv("TELEGRAM_CHAT_ID")

    if not token or not target_chat_id:
        raise ValueError(
            "TELEGRAM_BOT_TOKEN 및 TELEGRAM_CHAT_ID 환경변수가 필요합니다."
        )

    if not audio_path.exists():
        raise FileNotFoundError(f"오디오 파일을 찾을 수 없습니다: {audio_path}")

    api_url = f"https://api.telegram.org/bot{token}/sendAudio"
    data: dict[str, str | int] = {
        "chat_id": target_chat_id,
        "title": title,
        "performer": performer,
    }
    if duration and duration > 0:
        data["duration"] = duration
    if caption:
        data["caption"] = caption
        data["parse_mode"] = "HTML"

    with audio_path.open("rb") as audio_file:
        resp = requests.post(
            api_url,
            data=data,
            files={"audio": (audio_path.name, audio_file, "audio/mpeg")},
            timeout=180,
        )

    if not resp.ok:
        raise RuntimeError(
            f"텔레그램 오디오 전송 실패: {resp.status_code} {resp.text}"
        )
    print(f"[INFO] Sent Telegram audio: {audio_path.name}")
