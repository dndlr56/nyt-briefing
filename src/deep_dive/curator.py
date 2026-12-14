"""경량 Gemini 모델로 권위 있는 1차 문헌 후보를 선별하고 적응형 모드(1편 심층 vs 2~3편 종합)를 결정합니다."""

from __future__ import annotations

from datetime import datetime
import os
import time
from typing import Any

from pydantic import ValidationError

from deep_dive.embedding_store import (
    FATIGUE_SIM_THRESHOLD,
    HistoryMatch,
    evaluate_candidates_against_history,
)
from deep_dive.gemini_pool import (
    GeminiClientPool,
    read_decision_noul,
    read_decision_score,
)
from deep_dive.models import CurationDecision, FetchedDocument, SourceCandidate
from deep_dive.sources import _candidate_wos_score, build_curator_pool
from deep_dive.themes import ThemeSlot
from usage_tracker import RunUsageTracker


DEFAULT_CURATOR_MODEL = "gemini-4-hydrogen"
DEFAULT_DECISION_MODEL = "gemini-decision-1"
DEFAULT_CURATOR_THINKING = "low"  # 후보 35건 메타데이터 스캔·적응형 모드 및 백업 순위 판단에 적합한 경량 추론


CURATOR_SYSTEM_INSTRUCTION = """당신은 서울대학교 철학·심리학 전공(로스쿨 입학 예정, 주식 초보 투자자) 독자를 위한 'Deep Dive Knowledge Briefing' 수석 학술 편집장입니다.

[독자 프로필 & 핵심 목적]
1. 자기계발·학습 능력(인지심리, 학습·기억, 메타인지, 주의력, 의사결정·편향, 습관·정서 조절)
2. AI·과학 패러다임 변화 이해(프론티어 모델 원리·한계, 안전성/정렬, 에이전트, 기초과학·신소재 돌파구)
3. 건강·장수 의학(수면, 운동생리학·VO2max, 영양·대사·노화, 정신건강·도파민)
4. 경제·투자 감각 및 지정학(거시·통화정책, 투자 철학·행동재무학, 기업 해자, 미중·에너지·인구)
5. 인문·철학·역사·사회제도(윤리학·인식론·정치철학, 역사적 제도주의·문화진화·문명사, 법경제학·헌정·거버넌스)

[선별 원칙]
- 단순 단신 뉴스, 보도자료, 지엽적 실험(예: 특정 마우스 유전자 하나만 건드린 초미세 논문)은 제외하세요.
- 패러다임적 통찰, 리뷰/서베이/메타분석, 랜드마크 판례, 거시 보고서, 장문 에세이를 최우선으로 고르세요.
- **학술 저널 권위 검증(Web of Science Core Collection)**:
  - 학술 저널 논문 간 비교 시 **`WoS: SCIE` / `SSCI` / `AHCI`** 핵심 색인 등재 저널을 최우선으로 삼으세요.
  - `WoS: ESCI` 단독 저널이나 `WoS 미등재 저널`은 압도적인 학술적·실무적 가치가 명백한 예외가 아니면 핵심 색인 저널보다 후순위로 두세요.
  - 단, **AI·CS 탑 학회·arXiv 프리프린트, NBER·BIS·IMF·Brookings·RAND·CSIS 정책 보고서, Quanta·Aeon·Works in Progress·Just Security 장문 에세이** 등 비저널 권위 소스는 WoS 등재 대상이 아니므로 내용과 출처 권위 자체로 동등하게 평가하세요.
- **적응형 밀도 판단(mode)**:
  - `single_deep_dive`: 한 편 자체가 묵직한 대형 리뷰 논문, 정책 보고서, 랜드마크 판례, 심층 장문 에세이인 경우 1편만 선택.
  - `multi_synthesis`: 개별 길이가 비교적 짧거나 서로 같은 핵심 쟁점을 다른 각도에서 보완하는 논문/글 2~3편을 엮을 때 훨씬 큰 통찰이 나오는 경우 2~3편 선택.
- **백업 순위(`backup_picks`) 필수 제안**:
  - 1순위 문헌이 출판사 403 차단이나 유료 장벽으로 전문 추출에 실패할 경우를 대비해, `picks`와 겹치지 않는 **2~3순위 대안 문헌 2~3편**을 `backup_picks`에 우선순위 순으로 지정하세요.
  - 각 `backup_picks` 항목에는 **그 백업 문헌 자체의 `sub_subject_kr`과 `unifying_angle_kr`**을 정확히 작성하세요.
  - 가급적 `PMC전문OA`, `PDF확보`, 또는 오픈 장문 에세이·보고서처럼 접근성이 좋은 고품질 문헌을 백업에 포함하세요.
- `[기출 유사: ...]` 주석이 붙은 후보는 최근 아카이브와 주제가 겹치므로, 뚜렷이 새로운 관점·돌파구가 있는 압도적 랜드마크가 아니면 신선한 주제의 후보를 우선 선별하세요.
- `candidate_index`는 반드시 입력 목록의 1-based 번호만 사용하세요.
"""


def _format_candidate_summary(
    idx: int,
    c: SourceCandidate,
    *,
    abstract_limit: int = 380,
    history_note: str = "",
) -> str:
    badges: list[str] = []
    if c.wos_editions:
        badges.append(f"WoS: {c.wos_badge}")
        if c.wos_categories:
            badges.append("WoS분야: " + ", ".join(c.wos_categories[:2]))
    elif (c.venue_type or "").lower() == "journal":
        badges.append("WoS 미등재 저널")
    if c.journal_if_approx is not None and c.journal_if_approx > 0:
        badges.append(f"저널IF≈{c.journal_if_approx:.1f}")
    if c.top_percentile_label:
        badges.append(f"분야 {c.top_percentile_label}")
    if c.fwci is not None and c.fwci > 0:
        badges.append(f"FWCI {c.fwci:.1f}")
    if c.influential_citations > 0:
        badges.append(f"실질인용 {c.influential_citations:,}회")
    if c.cited_by_count > 0:
        badges.append(f"총피인용 {c.cited_by_count:,}회")
    if c.pdf_url:
        badges.append("PDF확보")
    if c.pmc_id:
        badges.append("PMC전문OA")
    badge_str = f" [{' | '.join(badges)}]" if badges else ""
    note_line = f"\n    주의: {history_note}" if history_note else ""
    return (
        f"[{idx}] ({c.source_name} | {c.source_kind}{badge_str} | {c.published})\n"
        f"    제목: {c.title}\n"
        f"    힌트: {c.sub_topic_hint}\n"
        f"    요약: {(c.abstract or '')[:abstract_limit]}{note_line}"
    )


def _bibliometric_bonus(c: SourceCandidate, theme: ThemeSlot) -> float:
    wos_bonus = max(-0.5, min(0.8, _candidate_wos_score(c, theme=theme) / 65.0))
    fwci_bonus = min(0.6, max(0.0, float(c.fwci or 0.0)) / 10.0)
    infl_bonus = min(0.35, max(0, c.influential_citations) / 100.0)
    oa_bonus = 0.25 if (c.pmc_id or c.pdf_url) else 0.0
    return wos_bonus + fwci_bonus + infl_bonus + oa_bonus


def prescreen_curator_pool(
    candidates: list[SourceCandidate],
    theme: ThemeSlot,
    covered_urls: set[str] | None = None,
    gemini_pool: GeminiClientPool | None = None,
    usage_tracker: RunUsageTracker | None = None,
    max_pool: int = 20,
    max_screen: int = 120,
    model: str = DEFAULT_DECISION_MODEL,
    history_entries: list[dict[str, Any]] | None = None,
    history_matches_out: dict[int, HistoryMatch] | None = None,
    today_kst: datetime | None = None,
) -> list[SourceCandidate]:
    """
    Decisions API(`gemini-decision-1`)로 전체 후보 풀(최대 120건)을 1차 스코어링·리랭킹해
    정예 Top-N(`max_pool`) 후보 풀을 구성합니다.
    과거 임베딩 이력이 있으면 동일 논문 미러 차단(>=0.92) 및 주제 피로도 감쇠 감점을 함께 적용합니다.
    """
    seen = {u.strip().rstrip("/") for u in (covered_urls or set()) if u}
    fresh = [c for c in candidates if c.url.strip().rstrip("/") not in seen]
    if not fresh:
        fresh = list(candidates)
    if not fresh:
        return []

    history_matches: dict[int, HistoryMatch] = {}
    mirrors_excluded = 0
    if history_entries:
        history_matches = evaluate_candidates_against_history(
            fresh,
            history_entries,
            gemini_pool=gemini_pool,
            usage_tracker=usage_tracker,
            today_kst=today_kst,
        )
        non_mirrors = [
            c
            for c in fresh
            if not (history_matches.get(id(c)) and history_matches[id(c)].is_mirror)
        ]
        mirrors_excluded = len(fresh) - len(non_mirrors)
        if non_mirrors:
            fresh = non_mirrors
        if history_matches_out is not None:
            for cid, m in history_matches.items():
                if not m.is_mirror:
                    history_matches_out[cid] = m
        fatigue_cnt = sum(
            1 for m in history_matches.values() if (not m.is_mirror and m.fatigue_penalty > 0)
        )
        if mirrors_excluded > 0 or fatigue_cnt > 0:
            print(
                f"   -> [Embedding] 과거 이력 대조: 미러 중복 {mirrors_excluded}건 제외, "
                f"유사 주제 피로도 감점 {fatigue_cnt}건 반영"
            )

    use_prescreen = os.getenv("DEEP_USE_DECISION_PRESCREEN", "1").strip().lower() not in (
        "0",
        "false",
        "no",
    )
    if (
        not use_prescreen
        or len(fresh) <= max_pool
        or gemini_pool is None
        or not hasattr(gemini_pool, "create_decision")
    ):
        return build_curator_pool(
            candidates=fresh,
            covered_urls=covered_urls,
            theme=theme,
            max_pool=35,
        )

    screen_list = (
        build_curator_pool(
            candidates=fresh,
            covered_urls=None,
            theme=theme,
            max_pool=max_screen,
        )
        if len(fresh) > max_screen
        else fresh
    )

    try:
        header = (
            f"Theme: {theme.label_kr} ({theme.theme_id})\n"
            f"Theme Focus: {theme.focus_prompt}\n\n"
            "[Screening Rubric for Candidates 1..N]\n"
            "1. Theme Fit (`fit_i`, 0..4): 0=Off-topic/mismatched domain, 1=Tangential, "
            "2=Moderately relevant, 3=Strong match with core theme topics, 4=Ideal flagship match.\n"
            "2. Deep-Dive Depth (`dep_i`, 0..4): 0=Trivial notice/erratum/shallow blurb, "
            "1=Overly narrow micro-experiment/routine brief, 2=Solid specialized study, "
            "3=Strong comprehensive paper/policy report/longform essay, "
            "4=Landmark review/meta-analysis/flagship report/classic essay.\n"
            "3. Exclude (`exc_i`, Yes/No): True if off-topic, erratum/correction, book review, "
            "brief news blurb, or overly narrow lab detail; False if substantive paper/review/report/case/essay.\n\n"
        )
        blocks = [
            _format_candidate_summary(idx, c, abstract_limit=260)
            for idx, c in enumerate(screen_list, start=1)
        ]
        shared_input = header + "\n\n".join(blocks)

        fit_criteria = ["0: Off-topic", "1: Weak", "2: Moderate", "3: Strong", "4: Flagship"]
        dep_criteria = ["0: Trivial", "1: Narrow", "2: Solid", "3: Comprehensive", "4: Landmark"]

        questions: dict[str, dict[str, Any]] = {}
        for idx in range(1, len(screen_list) + 1):
            questions[f"fit_{idx}"] = {
                "type": "score",
                "instructions": f"Theme fit for [{idx}] per rubric.",
                "criteria": fit_criteria,
            }
            questions[f"dep_{idx}"] = {
                "type": "score",
                "instructions": f"Deep-dive depth for [{idx}] per rubric.",
                "criteria": dep_criteria,
            }
            questions[f"exc_{idx}"] = {
                "type": "noul",
                "instructions": f"Exclude [{idx}] per rubric?",
            }

        resp, _ = gemini_pool.create_decision(
            model=model,
            stage="후보 1차 스크리닝",
            input=shared_input,
            questions=questions,
            usage_tracker=usage_tracker,
        )
        answers = getattr(resp, "answers", None) or {}

        scored: list[dict[str, Any]] = []
        for c_idx, cand in enumerate(screen_list, start=1):
            fit_s = read_decision_score(answers.get(f"fit_{c_idx}"), default=0.0)
            dep_s = read_decision_score(answers.get(f"dep_{c_idx}"), default=0.0)
            exc_p = read_decision_noul(answers.get(f"exc_{c_idx}"), default=0.0)
            bib_b = _bibliometric_bonus(cand, theme)
            hist_m = history_matches.get(id(cand))
            fatigue_pen = hist_m.fatigue_penalty if (hist_m and not hist_m.is_mirror) else 0.0
            total_score = fit_s + dep_s - 2.0 * exc_p + bib_b - fatigue_pen
            scored.append(
                {
                    "cand": cand,
                    "score": total_score,
                    "exc_p": exc_p,
                    "is_editorial": (cand.venue_type or "").strip().lower()
                    not in ("journal", "preprint", "conference", "repository"),
                }
            )

        scored.sort(key=lambda item: item["score"], reverse=True)
        filtered = [item for item in scored if item["exc_p"] < 0.80]
        target_n = min(max_pool, len(screen_list))
        if len(filtered) < target_n:
            filtered = scored[:target_n]

        # 에세이/보고서 트랙 최소 쿼터 보호 (고점 에디토리얼 후보가 있으면 최대 5편까지 우선 슬롯 보장)
        good_editorial = [
            item for item in filtered if item["is_editorial"] and item["score"] >= 4.0
        ][:5]
        selected_items: list[dict[str, Any]] = list(good_editorial)
        selected_ids = {id(item["cand"]) for item in selected_items}
        for item in filtered:
            if len(selected_items) >= target_n:
                break
            if id(item["cand"]) not in selected_ids:
                selected_items.append(item)
                selected_ids.add(id(item["cand"]))

        selected_items.sort(key=lambda item: item["score"], reverse=True)
        result_pool = [item["cand"] for item in selected_items[:target_n]]
        print(
            f"   -> [Decisions] 전체 후보 {len(screen_list)}건 중 정예 {len(result_pool)}건 1차 리랭킹 완료"
        )
        return result_pool
    except Exception as exc:
        print(
            f"   [WARN] Decisions 1차 스크리닝 실패 ({exc}) -> 기존 정적 풀(35건)으로 폴백"
        )
        return build_curator_pool(
            candidates=fresh,
            covered_urls=covered_urls,
            theme=theme,
            max_pool=35,
        )


def validate_fetched_document_with_decision(
    doc: FetchedDocument,
    gemini_pool: GeminiClientPool | None = None,
    usage_tracker: RunUsageTracker | None = None,
    model: str = DEFAULT_DECISION_MODEL,
) -> tuple[bool, str]:
    """
    추출된 전문(앞 1,200자 + 중앙 본문 1,500자 + 뒤 800자)이 실제 연구/보고서/에세이 본문인지
    Decisions API(`gemini-decision-1`)로 빠르게 검증합니다. 오류 시 fail-open(True 반환).
    """
    use_gate = os.getenv("DEEP_USE_DECISION_DOC_GATE", "1").strip().lower() not in (
        "0",
        "false",
        "no",
    )
    if (
        not use_gate
        or doc.text_source == "manual_pdf"
        or gemini_pool is None
        or not hasattr(gemini_pool, "create_decision")
    ):
        return True, "skipped"

    text = doc.full_text or ""
    if len(text) > 3600:
        mid_start = max(1200, (len(text) // 2) - 750)
        mid_end = mid_start + 1500
        sample_body = (
            "[Head]\n"
            + text[:1200].rstrip()
            + "\n\n[Middle Body Excerpt]\n"
            + text[mid_start:mid_end].strip()
            + "\n\n[Tail]\n"
            + text[-800:].lstrip()
        )
    else:
        sample_body = text

    excerpt = (
        f"Title: {doc.candidate.title}\n"
        f"Source: {doc.candidate.source_name} ({doc.candidate.source_kind})\n"
        f"Extraction: {doc.text_source}, total_chars={doc.char_count}\n\n"
        f"{sample_body}"
    )

    questions = {
        "is_substantive_body": {
            "type": "noul",
            "instructions": (
                "Does this extracted document contain the actual full body of the work "
                "(rather than a paywall notice, login/cookie wall, JavaScript error, or abstract+references stub)?"
            ),
            "criteria": {
                "true_description": "Contains real main body sections, arguments, or prose of the article/paper.",
                "false_description": "Mostly paywall/subscribe prompt, login/cookie wall, JS error, or only abstract and bibliography.",
            },
        },
        "is_clean_text": {
            "type": "noul",
            "instructions": (
                "Is the extracted text readable and coherent prose "
                "(rather than garbled PDF/OCR encoding or navigation menu boilerplate)?"
            ),
            "criteria": {
                "true_description": "Normal readable sentences and paragraphs.",
                "false_description": "Severely garbled characters, broken encoding, or mostly website navigation menus.",
            },
        },
        "is_not_stub_or_notice": {
            "type": "noul",
            "instructions": (
                "Is this a genuine research article, review, report, legal opinion, or longform essay "
                "(rather than an erratum, correction notice, brief book review blurb, or call for papers)?"
            ),
            "criteria": {
                "true_description": "Substantive research, analysis, report, case opinion, or essay.",
                "false_description": "Erratum, corrigendum, retraction notice, short book review blurb, or conference announcement.",
            },
        },
    }

    try:
        resp, _ = gemini_pool.create_decision(
            model=model,
            stage="전문 품질 검증",
            input=excerpt,
            questions=questions,
            usage_tracker=usage_tracker,
        )
        answers = getattr(resp, "answers", None) or {}
        p_body = read_decision_noul(answers.get("is_substantive_body"), default=1.0)
        p_clean = read_decision_noul(answers.get("is_clean_text"), default=1.0)
        p_real = read_decision_noul(answers.get("is_not_stub_or_notice"), default=1.0)

        if p_body < 0.35:
            return False, f"페이월/본문 누락 의심 (p={p_body:.2f})"
        if p_clean < 0.30:
            return False, f"추출 텍스트 훼손/잡음 의심 (p={p_clean:.2f})"
        if p_real < 0.25:
            return False, f"정오표/단신/스텁 의심 (p={p_real:.2f})"
        return True, f"ok(body={p_body:.2f}, clean={p_clean:.2f}, real={p_real:.2f})"
    except Exception as exc:
        print(f"      [WARN] Decisions 전문 품질 검증 오류 -> 통과 처리 ({exc})")
        return True, "decision-gate-error"


def curate_candidates(
    candidates: list[SourceCandidate],
    theme: ThemeSlot,
    covered_urls: set[str] | None = None,
    model: str | None = None,
    usage_tracker: RunUsageTracker | None = None,
    gemini_pool: GeminiClientPool | None = None,
    preselected_pool: list[SourceCandidate] | None = None,
    history_matches: dict[int, HistoryMatch] | None = None,
) -> CurationDecision:
    """수집된 후보 중 이미 다룬 URL을 제외하고 오늘의 문헌 1~3편과 순위별 백업을 선별합니다."""
    pool = (
        list(preselected_pool)
        if preselected_pool is not None
        else build_curator_pool(
            candidates=candidates,
            covered_urls=covered_urls,
            theme=theme,
            max_pool=35,
        )
    )
    if not pool:
        raise RuntimeError(f"테마 '{theme.theme_id}'에서 선별할 후보 문헌이 없습니다.")

    lines: list[str] = []
    for idx, c in enumerate(pool, start=1):
        hist_note = ""
        m = (history_matches or {}).get(id(c))
        if m is not None and not m.is_mirror and m.similarity >= FATIGUE_SIM_THRESHOLD:
            date_label = m.matched_date or "과거"
            hist_note = f"[기출 유사: {date_label} '{m.matched_title}' (유사도 {m.similarity:.2f})]"
        lines.append(_format_candidate_summary(idx, c, abstract_limit=380, history_note=hist_note))

    prompt = (
        f"오늘의 테마: {theme.emoji} {theme.label_kr} ({theme.theme_id})\n"
        f"테마 큐레이션 가이드:\n{theme.focus_prompt}\n\n"
        "최신성 자체보다 **학계·실무에서 검증·주목받은 고퀄리티 원전(WoS SCIE/SSCI/AHCI 등재 저널, 높은 FWCI, 분야 상위 1~10%, "
        "높은 실질 인용 수, 대표 리뷰/서베이, 권위 있는 정책 보고서·장문 에세이)**을 우선적으로 고르세요.\n\n"
        f"아래 {len(pool)}편의 후보 중 가장 지적 가치가 높고 전문(Full-text) 분석 가치가 뛰어난 "
        "1순위 문헌(single_deep_dive 1편 또는 multi_synthesis 2~3편)을 고르고, "
        "1순위 추출 실패 시 대체할 2~3순위 `backup_picks` 2~3편도 함께 JSON으로 응답해 주세요.\n\n"
        + "\n\n".join(lines)
    )

    selected_model = model or os.getenv("DEEP_CURATOR_MODEL", DEFAULT_CURATOR_MODEL)
    raw_thinking = os.getenv("DEEP_CURATOR_THINKING", DEFAULT_CURATOR_THINKING).strip().lower()
    if raw_thinking == "minimal" and (
        selected_model.startswith("gemini-4") or selected_model.startswith("gemini-3.8")
    ):
        raw_thinking = "low"
    thinking_level = raw_thinking
    client_pool = gemini_pool or GeminiClientPool()

    last_exc: Exception | None = None
    for attempt in range(1, 3):
        try:
            interaction, _ = client_pool.create_interaction(
                model=selected_model,
                stage="문헌 선별",
                usage_tracker=usage_tracker,
                system_instruction=CURATOR_SYSTEM_INSTRUCTION,
                input=prompt,
                response_mime_type="application/json",
                response_format=CurationDecision.model_json_schema(),
                generation_config={
                    "thinking_level": thinking_level,
                    "max_output_tokens": 2560,
                },
                store=False,
            )
            raw = interaction.output_text
            if not raw:
                last_exc = RuntimeError("문헌 선별 중 빈 응답을 받았습니다.")
            else:
                decision = CurationDecision.model_validate_json(raw)
                valid_picks = [
                    p for p in decision.picks if 1 <= p.candidate_index <= len(pool)
                ]
                if not valid_picks:
                    last_exc = RuntimeError("선별된 candidate_index가 범위를 벗어났습니다.")
                else:
                    primary_indices = {p.candidate_index for p in valid_picks}
                    seen_backup: set[int] = set()
                    valid_backups = []
                    for bp in decision.backup_picks:
                        idx = bp.candidate_index
                        if (
                            1 <= idx <= len(pool)
                            and idx not in primary_indices
                            and idx not in seen_backup
                        ):
                            seen_backup.add(idx)
                            valid_backups.append(bp)
                    decision.picks = valid_picks
                    decision.backup_picks = valid_backups
                    return decision
        except (ValidationError, Exception) as exc:
            last_exc = exc

        if attempt < 2:
            print(f"      [WARN] Curation JSON validation failed ({last_exc}). Retrying...")
            time.sleep(3)

    raise RuntimeError(f"문헌 선별 실패: {last_exc}")
