"""Deep Dive 장기 의미 기억(과거 브리핑 임베딩 저장소, 백필, 미러·주제 피로도 평가) 모듈."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
import math
import os
from pathlib import Path
import re
from typing import Any

from bs4 import BeautifulSoup

from gemini_pool import (
    DEFAULT_DECISION_MODEL,
    DEFAULT_EMBEDDING_DIM,
    DEFAULT_EMBEDDING_MODEL,
    GeminiClientPool,
    read_decision_noul,
)
from deep_dive.models import (
    CurationDecision,
    DeepDiveStudyNote,
    FetchedDocument,
    SourceCandidate,
)
from deep_dive.themes import normalize_theme_id
from usage_tracker import RunUsageTracker


KST = timezone(timedelta(hours=9))
HISTORY_FILENAME = "history_embeddings.json"
MAX_HISTORY_ENTRIES = 365
MIRROR_SIM_THRESHOLD = 0.92
FATIGUE_SIM_THRESHOLD = 0.76
FATIGUE_DECISION_THRESHOLD = 0.65
FATIGUE_DECISION_TOP_K_PER_CAND = 2
FATIGUE_DECISION_MAX_PAIRS = 25
DEEP_FATIGUE_DECISION_RUBRIC = """[Topic Fatigue Verification Rubric]
Determine whether a candidate document [C_i] substantially overlaps in core topic, research question, or subject matter with a recently covered Deep Dive episode [H_j] such that listeners would experience topic repetition/fatigue:
- True (Topic Fatigue): Same or closely adjacent core subject/phenomenon (e.g., AI personalized e-learning vs. AI adaptive learning in educational neuroscience; salience network in cognition vs. default mode network in cognition; AI solving mathematics vs. multi-agent AI co-scientist).
- False (Distinct Topic): Clearly different domain, disease, mechanism, or core subject even if both belong to broad science/medicine/tech (e.g., Alzheimer's drug mechanisms vs. educational neuroscience; Parkinson's signaling or spinal cord injury vs. metabolic disease; explainable AI vs. e-learning pedagogy)."""


@dataclass
class HistoryMatch:
    is_mirror: bool
    similarity: float
    matched_date: str
    matched_title: str
    days_ago: int | None
    fatigue_penalty: float
    reason: str
    decision_prob: float | None = None


def is_embedding_history_enabled() -> bool:
    return os.getenv("DEEP_USE_EMBEDDING_HISTORY", "1").strip().lower() not in (
        "0",
        "false",
        "no",
    )


def l2_normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vec))
    if norm <= 0.0:
        return list(vec)
    return [v / norm for v in vec]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = 0.0
    na = 0.0
    nb = 0.0
    for x, y in zip(a, b):
        dot += x * y
        na += x * x
        nb += y * y
    if na <= 0.0 or nb <= 0.0:
        return 0.0
    # 이미 정규화된 단위 벡터면 불필요한 sqrt 오차를 줄이고, 아니면 정규화 나눗셈 적용
    if abs(na - 1.0) <= 1e-3 and abs(nb - 1.0) <= 1e-3:
        return max(-1.0, min(1.0, dot))
    return max(-1.0, min(1.0, dot / (math.sqrt(na) * math.sqrt(nb))))


def round_vector(vec: list[float], decimals: int = 5) -> list[float]:
    return [round(float(v), decimals) for v in vec]


def normalize_url(url: str) -> str:
    return (url or "").strip().rstrip("/").lower()


def normalize_doi(doi: str) -> str:
    cleaned = (doi or "").strip().lower()
    for prefix in ("https://doi.org/", "http://doi.org/", "http://dx.doi.org/", "https://dx.doi.org/", "doi:"):
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix) :]
            break
    return cleaned.strip().rstrip("/")


def normalize_title_key(title: str) -> str:
    return re.sub(r"\W+", "", (title or "").lower())[:80]


def build_candidate_embedding_text(cand: SourceCandidate) -> str:
    abstract = (cand.abstract or "").strip()
    if len(abstract) > 1800:
        abstract = abstract[:1797].rstrip() + "..."
    parts = [f"Title: {(cand.title or '').strip()}"]
    if cand.source_name:
        parts.append(f"Source: {cand.source_name.strip()}")
    if cand.sub_topic_hint:
        parts.append(f"Sub-topic: {cand.sub_topic_hint.strip()}")
    if abstract:
        parts.append(f"Abstract: {abstract}")
    return "\n".join(parts)


def build_episode_embedding_text(
    note: DeepDiveStudyNote,
    docs: list[FetchedDocument],
    decision: CurationDecision,
) -> str:
    en_parts: list[str] = []
    has_abstract = False
    for idx, doc in enumerate(docs[:3], start=1):
        c = doc.candidate
        title = (c.title or "").strip()
        abstract = (c.abstract or "").strip()
        if not abstract and doc.full_text:
            abstract = " ".join(doc.full_text[:1000].split())
        if len(abstract) > 1200:
            abstract = abstract[:1197].rstrip() + "..."
        if title:
            en_parts.append(f"Primary Source {idx} Title: {title}")
        if abstract:
            en_parts.append(f"Primary Source {idx} Abstract: {abstract}")
            has_abstract = True

    if has_abstract and en_parts:
        return "\n".join(en_parts)

    parts = list(en_parts)
    if note.episode_title_kr:
        parts.append(f"Title (KR): {note.episode_title_kr.strip()}")
    if decision.sub_subject_kr:
        parts.append(f"Sub-subject: {decision.sub_subject_kr.strip()}")
    if note.subtitle_kr:
        parts.append(f"Subtitle: {note.subtitle_kr.strip()}")
    if note.tldr_bullets:
        bullets = " / ".join(b.strip() for b in note.tldr_bullets[:3] if b and b.strip())
        if bullets:
            parts.append(f"Key Takeaways: {bullets}")
    return "\n".join(parts)


def _extract_source_titles_from_html(desc_html: str) -> list[str]:
    if not desc_html:
        return []
    titles: list[str] = []
    try:
        soup = BeautifulSoup(desc_html, "html.parser")
        sec = soup.find("section", id="sec-sources")
        if sec is not None:
            for strong in sec.find_all("strong"):
                txt = " ".join(strong.get_text(" ", strip=True).split())
                if txt and txt not in titles:
                    titles.append(txt)
        if not titles:
            for li in soup.find_all("li"):
                if "원문 보기" in li.get_text(" ", strip=True):
                    strong = li.find("strong")
                    if strong is not None:
                        txt = " ".join(strong.get_text(" ", strip=True).split())
                        if txt and txt not in titles:
                            titles.append(txt)
    except Exception:
        return []
    return titles


def build_metadata_backfill_text(ep: dict[str, Any]) -> str:
    parts: list[str] = []
    raw_titles = ep.get("source_titles")
    source_titles: list[str] = (
        [t.strip() for t in raw_titles if isinstance(t, str) and t.strip()]
        if isinstance(raw_titles, list)
        else []
    )
    if not source_titles:
        source_titles = _extract_source_titles_from_html(str(ep.get("description_html") or ""))
    for idx, st in enumerate(source_titles[:3], start=1):
        parts.append(f"Primary Source {idx} Title: {st}")

    raw_title = str(ep.get("title") or "").strip()
    clean_title = re.sub(r"^\[[^\]]+\]\s*", "", raw_title)
    clean_title = re.sub(r"\s*\|\s*\d{4}\.\d{2}\.\d{2}$", "", clean_title).strip() or raw_title
    if clean_title:
        parts.append(f"Title (KR): {clean_title}")
    if ep.get("sub_subject_kr"):
        parts.append(f"Sub-subject: {str(ep['sub_subject_kr']).strip()}")
    if ep.get("subtitle_kr"):
        parts.append(f"Subtitle: {str(ep['subtitle_kr']).strip()}")
    if ep.get("summary_plain"):
        parts.append(f"Summary: {str(ep['summary_plain']).strip()}")
    return "\n".join(parts)


def _empty_store(model: str, dim: int) -> dict[str, Any]:
    return {
        "model": model,
        "dim": int(dim),
        "entries": [],
    }


def _history_path(deep_dir: Path) -> Path:
    return deep_dir / "episodes" / HISTORY_FILENAME


def load_history_store(
    deep_dir: Path,
    model: str = DEFAULT_EMBEDDING_MODEL,
    dim: int = DEFAULT_EMBEDDING_DIM,
) -> dict[str, Any]:
    path = _history_path(deep_dir)
    if not path.exists():
        return _empty_store(model, dim)
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(loaded, dict):
            return _empty_store(model, dim)
        if loaded.get("model") != model or int(loaded.get("dim", 0) or 0) != int(dim):
            return _empty_store(model, dim)
        entries = loaded.get("entries")
        if not isinstance(entries, list):
            return _empty_store(model, dim)
        return {
            "model": model,
            "dim": int(dim),
            "entries": [e for e in entries if isinstance(e, dict)],
        }
    except (OSError, json.JSONDecodeError, TypeError, ValueError):
        return _empty_store(model, dim)


def save_history_store(
    deep_dir: Path,
    store: dict[str, Any],
    max_entries: int = MAX_HISTORY_ENTRIES,
) -> Path:
    path = _history_path(deep_dir)
    path.parent.mkdir(parents=True, exist_ok=True)

    deduped: list[dict[str, Any]] = []
    seen_guids: set[str] = set()
    for entry in store.get("entries", []):
        if not isinstance(entry, dict):
            continue
        guid = str(entry.get("guid") or "").strip()
        if guid:
            if guid in seen_guids:
                continue
            seen_guids.add(guid)
        deduped.append(entry)

    deduped.sort(key=lambda e: str(e.get("date_slug") or ""), reverse=True)
    if max_entries > 0:
        deduped = deduped[:max_entries]

    payload = {
        "model": store.get("model", DEFAULT_EMBEDDING_MODEL),
        "dim": int(store.get("dim", DEFAULT_EMBEDDING_DIM)),
        "entries": deduped,
    }
    path.write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    return path


def _entry_matches_episode(entry: dict[str, Any], ep: dict[str, Any]) -> bool:
    ep_guid = str(ep.get("guid") or "").strip()
    entry_guid = str(entry.get("guid") or "").strip()
    if ep_guid and entry_guid and ep_guid == entry_guid:
        return True

    ep_date = str(ep.get("date_slug") or "").strip()
    entry_date = str(entry.get("date_slug") or "").strip()
    if ep_date and entry_date and ep_date == entry_date:
        ep_urls = {normalize_url(u) for u in (ep.get("source_urls") or []) if isinstance(u, str) and u.strip()}
        entry_urls = {normalize_url(u) for u in (entry.get("source_urls") or []) if isinstance(u, str) and u.strip()}
        if ep_urls and entry_urls and (ep_urls & entry_urls):
            return True
    return False


def sync_history_store_with_metadata(
    deep_dir: Path,
    gemini_pool: GeminiClientPool | None,
    usage_tracker: RunUsageTracker | None = None,
    model: str = DEFAULT_EMBEDDING_MODEL,
    dim: int = DEFAULT_EMBEDDING_DIM,
    max_entries: int = MAX_HISTORY_ENTRIES,
) -> dict[str, Any]:
    """metadata.json의 기존 에피소드 중 임베딩 이력이 누락된 항목을 자동 백필합니다."""
    store = load_history_store(deep_dir, model=model, dim=dim)
    if (
        not is_embedding_history_enabled()
        or gemini_pool is None
        or not hasattr(gemini_pool, "embed_contents")
    ):
        return store

    metadata_path = deep_dir / "episodes" / "metadata.json"
    if not metadata_path.exists():
        return store

    try:
        episodes = json.loads(metadata_path.read_text(encoding="utf-8"))
        if not isinstance(episodes, list):
            return store
    except (OSError, json.JSONDecodeError):
        return store

    existing_entries = store.get("entries", [])
    missing_eps: list[dict[str, Any]] = []
    for ep in episodes:
        if not isinstance(ep, dict):
            continue
        if any(_entry_matches_episode(entry, ep) for entry in existing_entries):
            continue
        text = build_metadata_backfill_text(ep)
        if text.strip():
            missing_eps.append(ep)

    if not missing_eps:
        return store

    try:
        texts = [build_metadata_backfill_text(ep) for ep in missing_eps]
        vectors, _ = gemini_pool.embed_contents(
            texts=texts,
            stage="아카이브 이력 백필 임베딩",
            model=model,
            output_dimensionality=dim,
            usage_tracker=usage_tracker,
        )
        if len(vectors) != len(missing_eps):
            return store

        for ep, text, vec in zip(missing_eps, texts, vectors):
            raw_title = str(ep.get("title") or "").strip()
            clean_title = re.sub(r"^\[[^\]]+\]\s*", "", raw_title)
            clean_title = re.sub(r"\s*\|\s*\d{4}\.\d{2}\.\d{2}$", "", clean_title).strip() or raw_title
            source_titles = _extract_source_titles_from_html(str(ep.get("description_html") or ""))
            source_urls = [
                normalize_url(u)
                for u in (ep.get("source_urls") or [])
                if isinstance(u, str) and u.strip()
            ]
            existing_entries.append(
                {
                    "guid": str(ep.get("guid") or "").strip(),
                    "date_slug": str(ep.get("date_slug") or "").strip(),
                    "theme_id": normalize_theme_id(str(ep.get("theme_id") or "")),
                    "title_kr": clean_title,
                    "source_titles": source_titles,
                    "source_urls": source_urls,
                    "source_dois": [],
                    "embed_text": text[:2500],
                    "vector": round_vector(vec),
                }
            )
        store["entries"] = existing_entries
        save_history_store(deep_dir, store, max_entries=max_entries)
        print(f"   -> [Embedding] 기존 아카이브 {len(missing_eps)}건 임베딩 이력 백필 완료")
        return load_history_store(deep_dir, model=model, dim=dim)
    except Exception as exc:
        print(f"   [WARN] 아카이브 이력 임베딩 백필 생략 ({exc})")
        return store


def append_episode_embedding(
    deep_dir: Path,
    *,
    guid: str,
    date_slug: str,
    theme_id: str,
    note: DeepDiveStudyNote,
    docs: list[FetchedDocument],
    decision: CurationDecision,
    gemini_pool: GeminiClientPool | None,
    usage_tracker: RunUsageTracker | None = None,
    model: str = DEFAULT_EMBEDDING_MODEL,
    dim: int = DEFAULT_EMBEDDING_DIM,
    max_entries: int = MAX_HISTORY_ENTRIES,
) -> bool:
    """새로 발행된 Deep Dive 에피소드의 임베딩을 영속 이력에 추가/갱신합니다."""
    if (
        not is_embedding_history_enabled()
        or gemini_pool is None
        or not hasattr(gemini_pool, "embed_contents")
    ):
        return False

    try:
        text = build_episode_embedding_text(note, docs, decision)
        vectors, _ = gemini_pool.embed_contents(
            texts=[text],
            stage="신규 에피소드 임베딩 저장",
            model=model,
            output_dimensionality=dim,
            usage_tracker=usage_tracker,
        )
        if not vectors:
            return False

        store = load_history_store(deep_dir, model=model, dim=dim)
        norm_theme = normalize_theme_id(theme_id)
        new_urls = [normalize_url(d.candidate.url) for d in docs if d.candidate.url.strip()]
        new_urls_set = set(new_urls)
        new_dois = [normalize_doi(d.candidate.doi) for d in docs if d.candidate.doi.strip()]
        source_titles = [d.candidate.title.strip() for d in docs if d.candidate.title.strip()]

        def _should_replace(entry: dict[str, Any]) -> bool:
            if guid and str(entry.get("guid") or "").strip() == guid:
                return True
            if (
                str(entry.get("date_slug") or "").strip() == date_slug
                and normalize_theme_id(str(entry.get("theme_id") or "")) == norm_theme
            ):
                return True
            if new_urls_set:
                e_urls = {
                    normalize_url(u)
                    for u in (entry.get("source_urls") or [])
                    if isinstance(u, str) and u.strip()
                }
                if e_urls and e_urls == new_urls_set:
                    return True
            return False

        filtered = [e for e in store.get("entries", []) if not _should_replace(e)]
        new_entry = {
            "guid": guid,
            "date_slug": date_slug,
            "theme_id": norm_theme,
            "title_kr": (note.episode_title_kr or "").strip(),
            "source_titles": source_titles,
            "source_urls": new_urls,
            "source_dois": new_dois,
            "embed_text": text[:2500],
            "vector": round_vector(vectors[0]),
        }
        filtered.insert(0, new_entry)
        store["entries"] = filtered
        save_history_store(deep_dir, store, max_entries=max_entries)
        return True
    except Exception as exc:
        print(f"   [WARN] 신규 에피소드 임베딩 저장 생략 ({exc})")
        return False


def _days_since(date_slug: str, today_kst: datetime) -> int | None:
    raw = (date_slug or "").strip()
    if not raw:
        return None
    try:
        dt = datetime.strptime(raw[:10], "%Y-%m-%d").replace(tzinfo=KST)
        return max(0, (today_kst.date() - dt.date()).days)
    except ValueError:
        return None


def _compute_fatigue_penalty(similarity: float, days_ago: int | None) -> float:
    if similarity < FATIGUE_SIM_THRESHOLD:
        return 0.0
    span = max(1e-6, MIRROR_SIM_THRESHOLD - FATIGUE_SIM_THRESHOLD)
    sim_excess = min(1.0, max(0.0, (similarity - FATIGUE_SIM_THRESHOLD) / span))
    if days_ago is None:
        recency_weight = 0.60
    elif days_ago <= 14:
        recency_weight = 1.0
    elif days_ago <= 30:
        recency_weight = 0.75
    elif days_ago <= 60:
        recency_weight = 0.50
    elif days_ago <= 120:
        recency_weight = 0.30
    else:
        recency_weight = 0.15
    return round((0.45 + 1.55 * sim_excess) * recency_weight, 3)


def evaluate_candidates_against_history(
    candidates: list[SourceCandidate],
    history_entries: list[dict[str, Any]],
    gemini_pool: GeminiClientPool | None,
    usage_tracker: RunUsageTracker | None = None,
    today_kst: datetime | None = None,
    model: str = DEFAULT_EMBEDDING_MODEL,
    dim: int = DEFAULT_EMBEDDING_DIM,
    decision_model: str = DEFAULT_DECISION_MODEL,
    audit_out: dict[str, Any] | None = None,
) -> dict[int, HistoryMatch]:
    """
    후보 목록을 과거 이력(URL/DOI/제목 정확 일치 + 임베딩 코사인 유사도 + Decision 2차 주제 피로도 검증)과 대조합니다.
    반환 딕셔너리는 `id(cand) -> HistoryMatch` 매핑입니다.
    """
    if not candidates or not history_entries:
        if audit_out is not None:
            audit_out.clear()
            audit_out.update(
                {
                    "history_entry_count": len(history_entries or []),
                    "vector_entry_count": 0,
                    "candidate_count": len(candidates or []),
                    "thresholds": {
                        "mirror_sim": MIRROR_SIM_THRESHOLD,
                        "fatigue_sim": FATIGUE_SIM_THRESHOLD,
                        "fatigue_decision_min": FATIGUE_DECISION_THRESHOLD,
                        "decision_model": decision_model,
                    },
                    "exact_matches": [],
                    "embedding_evaluations": [],
                    "error": "",
                    "fatigue_decision_error": "",
                }
            )
        return {}

    ref_now = today_kst or datetime.now(KST)
    results: dict[int, HistoryMatch] = {}
    exact_matches_log: list[dict[str, Any]] = []
    embed_eval_log: list[dict[str, Any]] = []
    embed_error = ""
    fatigue_decision_error = ""

    url_map: dict[str, dict[str, Any]] = {}
    doi_map: dict[str, dict[str, Any]] = {}
    title_map: dict[str, dict[str, Any]] = {}
    vector_entries: list[tuple[dict[str, Any], list[float]]] = []

    for entry in history_entries:
        if not isinstance(entry, dict):
            continue
        for u in entry.get("source_urls") or []:
            nu = normalize_url(str(u))
            if nu and nu not in url_map:
                url_map[nu] = entry
        for d in entry.get("source_dois") or []:
            nd = normalize_doi(str(d))
            if nd and nd not in doi_map:
                doi_map[nd] = entry
        for t in entry.get("source_titles") or []:
            nt = normalize_title_key(str(t))
            if len(nt) >= 12 and nt not in title_map:
                title_map[nt] = entry
        vec = entry.get("vector")
        if isinstance(vec, list) and len(vec) == dim:
            vector_entries.append((entry, [float(v) for v in vec]))

    remaining: list[SourceCandidate] = []
    for cand in candidates:
        matched_entry: dict[str, Any] | None = None
        match_reason = ""

        nu = normalize_url(cand.url)
        nd = normalize_doi(cand.doi)
        nt = normalize_title_key(cand.title)

        if nu and nu in url_map:
            matched_entry = url_map[nu]
            match_reason = "URL 일치"
        elif nd and nd in doi_map:
            matched_entry = doi_map[nd]
            match_reason = "DOI 일치"
        elif len(nt) >= 12 and nt in title_map:
            matched_entry = title_map[nt]
            match_reason = "제목 일치"

        if matched_entry is not None:
            m_date = str(matched_entry.get("date_slug") or "")
            m_title = str(matched_entry.get("title_kr") or "") or (
                str((matched_entry.get("source_titles") or [""])[0])
            )
            results[id(cand)] = HistoryMatch(
                is_mirror=True,
                similarity=1.0,
                matched_date=m_date,
                matched_title=m_title,
                days_ago=_days_since(m_date, ref_now),
                fatigue_penalty=0.0,
                reason=match_reason,
            )
            if audit_out is not None:
                exact_matches_log.append(
                    {
                        "title": cand.title,
                        "source_name": cand.source_name,
                        "url": cand.url,
                        "reason": match_reason,
                        "matched_date": m_date,
                        "matched_title": m_title,
                    }
                )
        else:
            remaining.append(cand)

    if (
        remaining
        and vector_entries
        and is_embedding_history_enabled()
        and gemini_pool is not None
        and hasattr(gemini_pool, "embed_contents")
    ):
        try:
            texts = [build_candidate_embedding_text(c) for c in remaining]
            cand_vecs, _ = gemini_pool.embed_contents(
                texts=texts,
                stage="후보 이력 유사도 임베딩",
                model=model,
                output_dimensionality=dim,
                usage_tracker=usage_tracker,
            )
            if len(cand_vecs) == len(remaining):
                def _entry_label(entry: dict[str, Any]) -> tuple[str, str]:
                    m_date = str(entry.get("date_slug") or "")
                    m_title = str(entry.get("title_kr") or "") or (
                        str((entry.get("source_titles") or [""])[0])
                    )
                    return m_date, m_title

                def _record_fatigue(
                    cand: SourceCandidate,
                    sim: float,
                    entry: dict[str, Any],
                    decision_prob: float | None = None,
                ) -> None:
                    m_date, m_title = _entry_label(entry)
                    days_ago = _days_since(m_date, ref_now)
                    penalty = _compute_fatigue_penalty(sim, days_ago)
                    reason = (
                        f"유사 주제 (sim={sim:.2f}, fat={decision_prob:.2f})"
                        if decision_prob is not None
                        else f"유사 주제 (sim={sim:.2f})"
                    )
                    results[id(cand)] = HistoryMatch(
                        is_mirror=False,
                        similarity=sim,
                        matched_date=m_date,
                        matched_title=m_title,
                        days_ago=days_ago,
                        fatigue_penalty=penalty,
                        reason=reason,
                        decision_prob=decision_prob,
                    )
                    if audit_out is not None:
                        embed_eval_log.append(
                            {
                                "title": cand.title,
                                "source_name": cand.source_name,
                                "url": cand.url,
                                "best_sim": round(float(sim), 4),
                                "matched_date": m_date,
                                "matched_title": m_title,
                                "days_ago": days_ago,
                                "classification": "fatigue",
                                "fatigue_penalty": penalty,
                                "decision_fatigue_prob": decision_prob,
                            }
                        )

                fatigue_candidates: list[
                    tuple[int, SourceCandidate, float, dict[str, Any], list[tuple[float, dict[str, Any]]]]
                ] = []

                for cand_pos, (cand, cvec) in enumerate(zip(remaining, cand_vecs)):
                    scored_entries: list[tuple[float, dict[str, Any]]] = []
                    for entry, evec in vector_entries:
                        sim = cosine_similarity(cvec, evec)
                        scored_entries.append((sim, entry))
                    if not scored_entries:
                        continue
                    scored_entries.sort(key=lambda item: item[0], reverse=True)
                    best_sim, best_entry = scored_entries[0]

                    if best_sim >= MIRROR_SIM_THRESHOLD:
                        m_date, m_title = _entry_label(best_entry)
                        days_ago = _days_since(m_date, ref_now)
                        results[id(cand)] = HistoryMatch(
                            is_mirror=True,
                            similarity=best_sim,
                            matched_date=m_date,
                            matched_title=m_title,
                            days_ago=days_ago,
                            fatigue_penalty=0.0,
                            reason=f"임베딩 미러 (sim={best_sim:.2f})",
                        )
                        if audit_out is not None:
                            embed_eval_log.append(
                                {
                                    "title": cand.title,
                                    "source_name": cand.source_name,
                                    "url": cand.url,
                                    "best_sim": round(float(best_sim), 4),
                                    "matched_date": m_date,
                                    "matched_title": m_title,
                                    "days_ago": days_ago,
                                    "classification": "mirror",
                                    "fatigue_penalty": 0.0,
                                    "decision_fatigue_prob": None,
                                }
                            )
                    elif best_sim >= FATIGUE_SIM_THRESHOLD:
                        top_hist = [
                            (s, e)
                            for s, e in scored_entries
                            if s >= FATIGUE_SIM_THRESHOLD
                        ][:FATIGUE_DECISION_TOP_K_PER_CAND]
                        fatigue_candidates.append(
                            (cand_pos, cand, best_sim, best_entry, top_hist)
                        )
                    else:
                        if audit_out is not None:
                            m_date, m_title = _entry_label(best_entry)
                            embed_eval_log.append(
                                {
                                    "title": cand.title,
                                    "source_name": cand.source_name,
                                    "url": cand.url,
                                    "best_sim": round(float(best_sim), 4),
                                    "matched_date": m_date,
                                    "matched_title": m_title,
                                    "days_ago": _days_since(m_date, ref_now),
                                    "classification": "clear",
                                    "fatigue_penalty": 0.0,
                                    "decision_fatigue_prob": None,
                                }
                            )

                use_decision_fatigue = os.getenv(
                    "DEEP_USE_DECISION_FATIGUE", "1"
                ).strip().lower() not in ("0", "false", "no")

                if fatigue_candidates:
                    verified_by_cand: dict[
                        int, list[tuple[float, float, dict[str, Any]]]
                    ] = {}
                    if (
                        use_decision_fatigue
                        and gemini_pool is not None
                        and hasattr(gemini_pool, "create_decision")
                    ):
                        raw_pairs: list[tuple[float, int, SourceCandidate, dict[str, Any]]] = []
                        for cand_pos, cand, _best_sim, _best_entry, top_hist in fatigue_candidates:
                            for sim, entry in top_hist:
                                raw_pairs.append((sim, cand_pos, cand, entry))
                        raw_pairs.sort(key=lambda item: item[0], reverse=True)
                        selected_pairs = raw_pairs[:FATIGUE_DECISION_MAX_PAIRS]

                        cand_num_by_pos: dict[int, int] = {}
                        cand_blocks: list[str] = []
                        hist_num_by_id: dict[int, int] = {}
                        hist_blocks: list[str] = []
                        fat_questions: dict[str, dict[str, Any]] = {}
                        pair_lookup: list[tuple[str, int, float, dict[str, Any]]] = []

                        for sim, cand_pos, cand, entry in selected_pairs:
                            if cand_pos not in cand_num_by_pos:
                                c_num = len(cand_num_by_pos) + 1
                                cand_num_by_pos[cand_pos] = c_num
                                abs_snip = " ".join((cand.abstract or "").split())
                                if len(abs_snip) > 260:
                                    abs_snip = abs_snip[:257].rstrip() + "..."
                                c_block = f"[C{c_num}] Title: {cand.title} | Source: {cand.source_name}"
                                if abs_snip:
                                    c_block += f"\nAbstract: {abs_snip}"
                                cand_blocks.append(c_block)

                            e_id = id(entry)
                            if e_id not in hist_num_by_id:
                                h_num = len(hist_num_by_id) + 1
                                hist_num_by_id[e_id] = h_num
                                m_date, m_title = _entry_label(entry)
                                h_theme = str(entry.get("theme_id") or "")
                                src_titles = [
                                    str(t).strip()
                                    for t in (entry.get("source_titles") or [])[:2]
                                    if str(t).strip()
                                ]
                                h_block = f"[H{h_num}] ({m_date} | {h_theme}) {m_title}"
                                if src_titles:
                                    h_block += f" | Sources: {', '.join(src_titles)}"
                                hist_blocks.append(h_block)

                            c_num = cand_num_by_pos[cand_pos]
                            h_num = hist_num_by_id[e_id]
                            qk = f"fat_{c_num}_{h_num}"
                            if qk not in fat_questions:
                                fat_questions[qk] = {
                                    "type": "noul",
                                    "instructions": (
                                        f"Does candidate [C{c_num}] substantially overlap in core topic "
                                        f"with past episode [H{h_num}] per rubric?"
                                    ),
                                }
                                pair_lookup.append((qk, cand_pos, sim, entry))

                        if fat_questions:
                            decision_input = (
                                DEEP_FATIGUE_DECISION_RUBRIC
                                + "\n\n[Candidate Documents]\n"
                                + "\n".join(cand_blocks)
                                + "\n\n[Past Episodes]\n"
                                + "\n".join(hist_blocks)
                            )
                            try:
                                resp_fat, _ = gemini_pool.create_decision(
                                    model=decision_model,
                                    stage="이력 주제 피로도 판별",
                                    input=decision_input,
                                    questions=fat_questions,
                                    usage_tracker=usage_tracker,
                                )
                                answers_fat = getattr(resp_fat, "answers", None) or {}
                                for qk, cand_pos, sim, entry in pair_lookup:
                                    raw_ans = answers_fat.get(qk)
                                    if raw_ans is None:
                                        continue
                                    fat_prob = read_decision_noul(raw_ans, default=0.0)
                                    verified_by_cand.setdefault(cand_pos, []).append(
                                        (fat_prob, sim, entry)
                                    )
                            except Exception as exc:
                                fatigue_decision_error = str(exc)
                                print(
                                    f"   [WARN] 이력 주제 피로도 Decision 검증 생략 ({exc}); 임베딩 단독 기준 적용"
                                )

                    for cand_pos, cand, best_sim, best_entry, _top_hist in fatigue_candidates:
                        cand_answers = verified_by_cand.get(cand_pos)
                        if not cand_answers:
                            _record_fatigue(cand, best_sim, best_entry, decision_prob=None)
                            continue
                        cand_answers.sort(key=lambda item: (item[0], item[1]), reverse=True)
                        best_fat_prob, pair_sim, pair_entry = cand_answers[0]
                        rounded_prob = round(float(best_fat_prob), 4)
                        if best_fat_prob >= FATIGUE_DECISION_THRESHOLD:
                            _record_fatigue(
                                cand, pair_sim, pair_entry, decision_prob=rounded_prob
                            )
                        elif audit_out is not None:
                            m_date, m_title = _entry_label(pair_entry)
                            embed_eval_log.append(
                                {
                                    "title": cand.title,
                                    "source_name": cand.source_name,
                                    "url": cand.url,
                                    "best_sim": round(float(pair_sim), 4),
                                    "matched_date": m_date,
                                    "matched_title": m_title,
                                    "days_ago": _days_since(m_date, ref_now),
                                    "classification": "cleared_by_decision",
                                    "fatigue_penalty": 0.0,
                                    "decision_fatigue_prob": rounded_prob,
                                }
                            )
        except Exception as exc:
            embed_error = str(exc)
            print(f"   [WARN] 후보 이력 임베딩 유사도 비교 생략 ({exc})")

    if audit_out is not None:
        embed_eval_log.sort(key=lambda r: r["best_sim"], reverse=True)
        audit_out.clear()
        audit_out.update(
            {
                "history_entry_count": len(history_entries),
                "vector_entry_count": len(vector_entries),
                "candidate_count": len(candidates),
                "thresholds": {
                    "mirror_sim": MIRROR_SIM_THRESHOLD,
                    "fatigue_sim": FATIGUE_SIM_THRESHOLD,
                    "fatigue_decision_min": FATIGUE_DECISION_THRESHOLD,
                    "decision_model": decision_model,
                },
                "exact_matches": exact_matches_log,
                "embedding_evaluations": embed_eval_log,
                "error": embed_error,
                "fatigue_decision_error": fatigue_decision_error,
            }
        )

    return results
