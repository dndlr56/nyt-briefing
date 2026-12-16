"""모닝 브리핑과 Deep Dive 채널이 공유하는 RSS 2.0 + iTunes XML 렌더러."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
import os
from typing import Any, Callable
from xml.sax.saxutils import escape as xml_escape


KST = timezone(timedelta(hours=9))


def format_itunes_duration(seconds: int) -> str:
    """초 단위 길이를 HH:MM:SS 형식으로 변환합니다."""
    total = max(1, int(seconds))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def cdata(text: str) -> str:
    """XML CDATA 섹션 안전 래핑."""
    safe = text.replace("]]>", "]]]]><![CDATA[>")
    return f"<![CDATA[{safe}]]>"


def render_rss_xml(
    *,
    episodes: list[dict[str, Any]],
    base_url: str,
    podcast_title: str,
    podcast_description: str,
    podcast_author: str,
    categories_xml: str,
    has_cover: bool = True,
    owner_email: str | None = None,
    now_kst: datetime | None = None,
    default_link_builder: Callable[[dict[str, Any], str], str] | None = None,
) -> str:
    """에피소드 메타데이터 목록으로 표준 RSS 2.0 + iTunes XML을 생성합니다."""
    clean_base = base_url.rstrip("/")
    feed_url = f"{clean_base}/feed.xml"
    cover_url = f"{clean_base}/cover.jpg"
    last_build = format_datetime(now_kst or datetime.now(KST))

    resolved_email = (owner_email or os.getenv("PODCAST_OWNER_EMAIL") or "").strip()
    owner_block = ""
    if resolved_email:
        owner_block = (
            "    <itunes:owner>\n"
            f"      <itunes:name>{xml_escape(podcast_author)}</itunes:name>\n"
            f"      <itunes:email>{xml_escape(resolved_email)}</itunes:email>\n"
            "    </itunes:owner>\n"
        )

    cover_block = ""
    if has_cover:
        cover_block = (
            f"    <itunes:image href=\"{xml_escape(cover_url)}\"/>\n"
            "    <image>\n"
            f"      <url>{xml_escape(cover_url)}</url>\n"
            f"      <title>{xml_escape(podcast_title)}</title>\n"
            f"      <link>{xml_escape(clean_base)}/</link>\n"
            "    </image>\n"
        )

    items_xml: list[str] = []
    for ep in episodes:
        mp3_filename = (ep.get("mp3_filename") or "").strip()
        if not mp3_filename:
            continue
        mp3_rel = (ep.get("mp3_rel_path") or f"episodes/{mp3_filename}").lstrip("/")
        mp3_url = f"{clean_base}/{mp3_rel}"
        title = xml_escape(ep["title"])
        guid = xml_escape(ep["guid"])
        pub_date = xml_escape(ep["pub_date_rfc2822"])
        duration = xml_escape(format_itunes_duration(ep.get("duration_seconds", 1)))
        size_bytes = int(ep.get("file_size_bytes", 0))
        summary_plain = xml_escape(ep.get("summary_plain") or ep["title"])
        desc_html = ep.get("rss_description_html") or ep.get("description_html") or f"<p>{title}</p>"

        link_url = (ep.get("link_url") or "").strip()
        if not link_url and default_link_builder is not None:
            link_url = (default_link_builder(ep, clean_base) or "").strip()
        link_line = f"      <link>{xml_escape(link_url)}</link>\n" if link_url else ""

        items_xml.append(
            "    <item>\n"
            f"      <title>{title}</title>\n"
            f"{link_line}"
            f"      <guid isPermaLink=\"false\">{guid}</guid>\n"
            f"      <pubDate>{pub_date}</pubDate>\n"
            f"      <description>{cdata(desc_html)}</description>\n"
            f"      <itunes:summary>{summary_plain}</itunes:summary>\n"
            f"      <itunes:duration>{duration}</itunes:duration>\n"
            "      <itunes:explicit>false</itunes:explicit>\n"
            f"      <enclosure url=\"{xml_escape(mp3_url)}\" length=\"{size_bytes}\" type=\"audio/mpeg\"/>\n"
            "    </item>"
        )

    items_block = "\n".join(items_xml)
    return (
        "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
        "<rss version=\"2.0\"\n"
        "     xmlns:itunes=\"http://www.itunes.com/dtds/podcast-1.0.dtd\"\n"
        "     xmlns:atom=\"http://www.w3.org/2005/Atom\">\n"
        "  <channel>\n"
        f"    <title>{xml_escape(podcast_title)}</title>\n"
        f"    <link>{xml_escape(clean_base)}/</link>\n"
        f"    <atom:link href=\"{xml_escape(feed_url)}\" rel=\"self\" type=\"application/rss+xml\"/>\n"
        "    <language>ko-kr</language>\n"
        f"    <description>{xml_escape(podcast_description)}</description>\n"
        f"    <lastBuildDate>{xml_escape(last_build)}</lastBuildDate>\n"
        f"    <itunes:author>{xml_escape(podcast_author)}</itunes:author>\n"
        f"{owner_block}"
        f"    <itunes:summary>{xml_escape(podcast_description)}</itunes:summary>\n"
        "    <itunes:explicit>false</itunes:explicit>\n"
        f"{cover_block}"
        f"{categories_xml}\n"
        f"{items_block}\n"
        "  </channel>\n"
        "</rss>\n"
    )
