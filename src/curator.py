"""Gemini Interactions API를 사용해 The Guardian · BBC · CNBC · NPR 글로벌 기사를 2단계로 선별·요약합니다."""

from __future__ import annotations

import os
import re
import time
from typing import Any, List

from pydantic import BaseModel, Field, ValidationError

from deep_dive.embedding_store import cosine_similarity
from gemini_pool import (
    CACHE_CONTROL_OFF,
    GeminiClientPool,
    read_decision_choice,
    read_decision_confidence,
    read_decision_noul,
    read_decision_score,
)
from guardian_fetcher import ArticleCandidate, FullArticle
from usage_tracker import RunUsageTracker


class SelectedArticleRef(BaseModel):
    candidate_index: int = Field(
        description="입력 후보 목록의 1-based 정수 번호 (예: 1, 2, 3)"
    )
    category_kr: str = Field(
        description="한국어 카테고리 라벨 (예: '테크·AI', '경제·투자', '글로벌 기업', '인프라·에너지', '건강·과학', '글로벌 시사')"
    )


class SelectionResult(BaseModel):
    selected: List[SelectedArticleRef] = Field(
        min_length=10,
        max_length=12,
        description="독자 프로필에 맞춰 엄선된 10~12개 글로벌 기사 목록",
    )


class CompactSummaryItem(BaseModel):
    article_index: int = Field(
        description="입력 기사 목록의 1-based 정수 번호"
    )
    title_kr: str = Field(description="자연스럽고 명확한 한국어 번역 제목")
    summary_bullets: List[str] = Field(
        min_length=2,
        max_length=3,
        description="읽기 편하게 정리한 핵심 요약 2~3문장 (핵심 사실·수치·배경 맥락 중심, 상투적 맺음말 배제)",
    )


class CompactSummaryResult(BaseModel):
    morning_intro_kr: str = Field(
        description="오늘 아침 글로벌 뉴스의 핵심 흐름을 1~2문장으로 짚어주는 인사말"
    )
    articles: List[CompactSummaryItem] = Field(
        min_length=10,
        max_length=12,
        description="입력 기사 순서대로 정리한 10~12개의 글로벌 주요 기사 요약",
    )


class CuratedArticle(BaseModel):
    category_kr: str = Field(
        description="한국어 카테고리 라벨 (예: '테크·AI', '경제·투자', '글로벌 기업', '인프라·에너지', '건강·과학', '글로벌 시사')"
    )
    source: str = Field(
        description="기사 출처 (예: 'The Guardian' 또는 'BBC')"
    )
    title_kr: str = Field(description="자연스럽고 명확한 한국어 번역 제목")
    title_en: str = Field(description="원문 영어 헤드라인 (수정 없이 그대로)")
    summary_bullets: List[str] = Field(
        min_length=2,
        max_length=3,
        description="읽기 편하게 정리한 핵심 요약 2~3문장 (핵심 사실·수치·배경 맥락 중심, 상투적 맺음말 배제)",
    )
    url: str = Field(description="입력 기사 목록의 원문 URL (반드시 그대로 복사)")


class DailyBriefing(BaseModel):
    morning_intro_kr: str = Field(
        description="오늘 아침 글로벌 뉴스의 핵심 흐름을 1~2문장으로 짚어주는 인사말"
    )
    articles: List[CuratedArticle] = Field(
        min_length=10,
        max_length=12,
        description="읽기용으로 깔끔하게 정리한 10~12개의 글로벌 주요 기사",
    )


SELECTION_SYSTEM_INSTRUCTION = """당신은 지적 호기심이 넓고 깊이 있는 맥락을 중시하는 한국인 독자를 위한 **글로벌 모닝 뉴스 브리핑** 수석 에디터입니다.
제공된 **The Guardian · BBC · CNBC · NPR** (4개 매체 모두 전문 확보 가능) 기사 후보 목록에서 **11개(최소 10개, 최대 12개)** 기사를 엄선하세요.

[강력 선호 주제 — 최우선 선정]
1. **빅테크·AI·기술 패러다임**: 프론티어 AI 경쟁, 반도체·컴퓨팅 생태계, 신기술 돌파구, 플랫폼·기술 규제 및 산업 지형 변화
2. **글로벌 거시경제·시장·기업 전략**: 금리·통화·무역 정책, 자본 흐름, 주요 기업 실적·인수합병·전략 전환
3. **모빌리티·인프라·에너지**: 자율주행·로보틱스, 대형 IT/클라우드/전력망 이슈, 데이터센터 전력·에너지 전환 등 구조적 파급력이 큰 사건
4. **의학·뇌과학·기초과학 성과**: 임상·신약 돌파구, 뇌인지·장수·공중보건, 주요 과학적 발견
5. **국제 정세·제도 핵심 변화**: 글로벌 공급망·안보·국제 규범에 실질적 변화를 일으키는 주요 국제 이슈 (단, 지엽적 내부 정쟁 제외)

[엄격 제외 대상 — 노이즈 필터]
- **영국·유럽·미국 내부의 지엽적 정쟁**: 정당 간 공방, 이민·행정 스캔들, 지방 의회/총리실 내부 다툼, 정치인 간 소송
- **영국/미국 로컬 연예·방송·노조·문화계 소식** (예: 방송사 내부 인사, 현지 배우/노조 협상 등)
- **평범한 국제기구 사회 통계·캠페인, 역사 가십, 단순 흥미 위주 단신, 스포츠, 리뷰, 퀴즈**
- 한국 국내 뉴스는 다른 채널로 듣고 있으므로 글로벌 이슈에만 집중하세요.

[소스 배분 및 중복 방지 규칙]
1. **중요도·주제 다양성 우선**: 중요도와 카테고리 다양성을 우선하되, 단일 매체가 지나치게 독식(7개 초과)하지 않도록 **The Guardian(유럽·글로벌), BBC(지정학·속보), CNBC(미국 시장·거시·테크), NPR(미국 정책·과학)** 후보 중 가장 가치가 높은 기사를 선별하세요.
2. **오늘 후보 풀 내 1사건 1기사 원칙**: 서로 다른 매체가 오늘 동시간대에 본질적으로 같은 사건을 보도한 경우, 중복 선정하지 말고 가장 분석이 깊고 팩트가 풍부한 **단 1편**만 고르세요. (단, 다른 사건이나 뚜렷한 별개 논점의 기사는 제외하지 마세요.)
3. `candidate_index`는 입력 목록의 1-based 정수 번호만 사용하세요.
4. 배치 순서: [테크·AI / 경제·투자 / 글로벌 기업]을 앞쪽(1~6번), [인프라·에너지 / 글로벌 시사 / 건강·과학]을 뒤쪽(7~12번)에 배치하세요.
"""


SUMMARY_SYSTEM_INSTRUCTION = """당신은 한국인 독자를 위한 글로벌 뉴스 모닝 브리핑 에디터입니다.
제공된 10~12개 글로벌 기사를 읽고, **눈으로 빠르게 훑어 읽기 좋은 텍스트 브리핑**으로 정리하세요.

[작성 규칙]
1. 각 기사는 한국어 번역 제목(title_kr), 원문 영어 헤드라인(title_en), 출처(source), 원문 URL(url)을 함께 제공합니다.
2. summary_bullets는 아나운서 구어체 대본이 아니라, **눈으로 읽기 편한 밀도 있는 요약 2~3문장**으로 작성하세요. 구체적 사실, 수치, 인과적 배경을 정확히 짚되, 억지로 투자·일상 교훈을 덧붙이거나 "향후 귀추가 주목된다" 같은 상투적 마무리는 넣지 마세요.
3. 영어 표현 공부나 단어 풀이는 넣지 마세요.
4. url과 source는 입력으로 주어진 값을 절대 변형하지 말고 그대로 사용합니다.
"""


DEFAULT_SELECTION_MODEL = "gemini-helium"
DEFAULT_DECISION_MODEL = "gemini-decision-2"
DEFAULT_SELECTION_FREE_FALLBACK_MODEL = "gemini-3.5-flash-lite"
DEFAULT_SELECTION_THINKING = "low"
DEFAULT_SELECTION_FREE_FALLBACK_THINKING = "medium"
DEFAULT_SUMMARY_MODEL = "gemini-helium"
DEFAULT_SUMMARY_FREE_FALLBACK_MODEL = "gemini-4-hydrogen"

DECISION_CATEGORY_SHORT_CRITERIA: dict[str, str] = {
    "tech_ai": "Tech/AI",
    "econ_invest": "Macro/Markets",
    "global_corp": "Corporate",
    "infra_energy": "Infra/Energy",
    "health_science": "Health/Science",
    "global_affairs": "Geopolitics",
}
DECISION_SCORE_SHORT_CRITERIA: list[str] = [
    "0: Noise",
    "1: Minor",
    "2: Solid",
    "3: Important",
    "4: Major",
]
DECISION_PASS1_RUBRIC = """[Evaluation Rubric for Articles 1..N]
1. Noise/Exclude (`n_i`, Yes/No):
   - True (Exclude): UK/US/European domestic partisan politics, local immigration or council scandals, celebrity/entertainment/TV/broadcasting union news, sports, product reviews, quizzes, trivial human-interest stories, or South Korea domestic-only news.
   - False (Keep): Substantive global tech/AI, macroeconomics, markets, corporate strategy, infrastructure/energy, medical/scientific breakthroughs, or major geopolitics/supply chains.
2. Importance Score (`s_i`, 0..4):
   - 0 (Noise): Noise, trivial brief, local politics, entertainment, or off-topic.
   - 1 (Minor): Routine incremental update with narrow or short-lived impact.
   - 2 (Solid): Solid global news with clear facts but moderate broader significance.
   - 3 (Important): Important tech, economic, corporate, scientific, or geopolitical development.
   - 4 (Major): Major structural shift, frontier breakthrough, or high-impact macro/industry event.
3. Category (`c_i`):
   - tech_ai: Frontier AI, semiconductors, computing, robotics, autonomous mobility, tech platforms, or AI regulation.
   - econ_invest: Global macroeconomics, interest rates, monetary/trade policy, capital markets, and inflation.
   - global_corp: Major corporate earnings, M&A, executive strategy shifts, and global industry competition.
   - infra_energy: Power grids, data center energy, renewables, nuclear, aviation, telecom, or critical supply chains.
   - health_science: Clinical breakthroughs, biotech/pharma, neuroscience, longevity, public health, climate science, or physics.
   - global_affairs: Geopolitics, international security, sanctions, diplomacy, and major institutional or legal shifts."""

DECISION_DEDUP_RUBRIC = """[Story-Cluster Deduplication Rubric]
Evaluate whether two articles cover the same specific core story or event:
- True: Same specific core story or event — including a main report paired with an explainer, key takeaways, follow-up hearing notice, interview, or reaction on that exact same event (whether from the same outlet or different outlets).
- False: Clearly distinct events or unrelated topics, OR distinct developments within the same broader saga (e.g., a diplomatic appointment vs. an inquiry under the same new government, or a ceasefire confirmation vs. a summit speech in the same war)."""

DECISION_REPEAT_RUBRIC = """[Cross-Day Story Repeat Rubric]
Evaluate whether today's article [i] merely repeats the specific past article [Pk] from [Recent Covered Stories]:
- True: Today's article [i] merely repeats, recaps, or provides delayed/echo coverage of the same core fact/event already covered in [Pk] without materially new developments, fresh official/market reactions, or new figures.
- False: Clearly distinct event or topic, OR a genuinely new follow-up development, decision, or reaction with substantive new information even if on the same ongoing topic."""

MORNING_EMBED_DUP_THRESHOLD = 0.74
MORNING_SAME_DAY_DUP_THRESHOLD = 0.85
MORNING_REPEAT_EMBED_THRESHOLD = 0.74
MORNING_REPEAT_THRESHOLD = 0.80
MORNING_MAX_REPEAT_MATCHES_PER_STORY = 2
MORNING_NOISE_PENALTY_WEIGHT = 0.5
DEFAULT_MAX_PER_SOURCE: int | None = 7

DECISION_CATEGORY_TO_KR: dict[str, str] = {
    "tech_ai": "테크·AI",
    "econ_invest": "경제·투자",
    "global_corp": "글로벌 기업",
    "infra_energy": "인프라·에너지",
    "health_science": "건강·과학",
    "global_affairs": "글로벌 시사",
}
FRONT_CATEGORIES = frozenset({"테크·AI", "경제·투자", "글로벌 기업"})
_TITLE_STOPWORDS = frozenset(
    {
        "the", "and", "for", "with", "from", "that", "this", "after", "over", "into",
        "about", "says", "said", "will", "amid", "more", "than", "what", "when", "why",
        "how", "news", "global", "world", "report", "could", "would", "have", "been",
    }
)


def _format_candidate_block(idx: int, art: ArticleCandidate) -> str:
    pub_str = art.published_at.strftime("%Y-%m-%d %H:%M UTC")
    wc_str = (
        f"Words: {art.wordcount} (Full-Text 가능)"
        if art.source == "The Guardian"
        else "HTML Full-Text 가능"
    )
    summary_snippet = (art.trail_text or "(요약 없음)").strip()
    if len(summary_snippet) > 280:
        summary_snippet = summary_snippet[:277].rstrip() + "..."
    return (
        f"[{idx}] Source: {art.source} | Section: {art.section} | Published: {pub_str} | {wc_str}\n"
        f"Title: {art.title}\n"
        f"Summary: {summary_snippet}\n"
    )


def _title_overlap_tokens(title: str) -> set[str]:
    return {
        tok
        for tok in re.findall(r"[a-z0-9]+", (title or "").lower())
        if len(tok) >= 4 and tok not in _TITLE_STOPWORDS
    }


def _build_pass2_pairs(
    shortlist: list[dict[str, Any]],
    recent_stories: list[dict[str, str]],
    client_pool: GeminiClientPool,
    usage_tracker: RunUsageTracker | None = None,
    audit_out: dict[str, Any] | None = None,
) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """
    상위 후보 풀의 당일 중복 의심 쌍과 다일 재탕 의심 1:1 쌍을 생성합니다.
    - 임베딩(`gemini-embedding-2`) 사용 가능 시 배치 호출로 당일·기출 임베딩을 함께 계산해
      코사인 유사도 + 제목 키워드 겹침을 결합.
    - 임베딩 비활성화/오류 시 휴리스틱(당일 same_cat or shared_kw, 다일 shared_kw)으로 안전 폴백.
    """
    title_tokens = [_title_overlap_tokens(item["art"].title) for item in shortlist]
    recent_tokens = [
        _title_overlap_tokens(str(st.get("title_en") or st.get("title_kr") or ""))
        for st in recent_stories
    ]
    use_embed = os.getenv("GEMINI_USE_EMBEDDING_DEDUP", "1").strip().lower() not in (
        "0",
        "false",
        "no",
    )
    embed_error = ""
    total_same_checked = len(shortlist) * (len(shortlist) - 1) // 2
    total_repeat_checked = len(shortlist) * len(recent_stories)

    if (
        use_embed
        and hasattr(client_pool, "embed_contents")
        and (len(shortlist) >= 2 or (len(shortlist) >= 1 and len(recent_stories) >= 1))
    ):
        try:
            shortlist_texts = [
                f"{item['art'].title}\n{(item['art'].trail_text or '')[:300]}"
                for item in shortlist
            ]
            recent_texts = [
                (st.get("title_en") or st.get("title_kr") or "").strip()
                for st in recent_stories
            ]
            texts = shortlist_texts + recent_texts
            vecs, _ = client_pool.embed_contents(
                texts=texts,
                stage="기사 선별 (유사도 임베딩)",
                usage_tracker=usage_tracker,
            )
            if len(vecs) == len(texts):
                short_vecs = vecs[: len(shortlist)]
                recent_vecs = vecs[len(shortlist) :]

                scored_pairs: list[tuple[float, bool, int, int]] = []
                near_misses: list[tuple[float, int, int]] = []
                for i in range(len(shortlist)):
                    for j in range(i + 1, len(shortlist)):
                        sim = cosine_similarity(short_vecs[i], short_vecs[j])
                        shared_kw = bool(title_tokens[i] & title_tokens[j])
                        if sim >= MORNING_EMBED_DUP_THRESHOLD or shared_kw:
                            scored_pairs.append((sim, shared_kw, i, j))
                        elif sim >= 0.50:
                            near_misses.append((sim, i, j))
                scored_pairs.sort(key=lambda item: item[0], reverse=True)
                near_misses.sort(key=lambda item: item[0], reverse=True)
                top_same_pairs = scored_pairs[:120]

                all_repeat_matches: list[tuple[float, bool, int, int]] = []
                for pos in range(len(shortlist)):
                    per_pos_matches: list[tuple[float, bool, int, int]] = []
                    for r_idx in range(len(recent_stories)):
                        sim = cosine_similarity(short_vecs[pos], recent_vecs[r_idx])
                        shared_kw = bool(title_tokens[pos] & recent_tokens[r_idx])
                        if sim >= MORNING_REPEAT_EMBED_THRESHOLD or shared_kw:
                            per_pos_matches.append((sim, shared_kw, pos, r_idx))
                    per_pos_matches.sort(key=lambda item: item[0], reverse=True)
                    all_repeat_matches.extend(
                        per_pos_matches[:MORNING_MAX_REPEAT_MATCHES_PER_STORY]
                    )
                all_repeat_matches.sort(key=lambda item: item[0], reverse=True)
                top_repeat_pairs = all_repeat_matches[:60]

                if audit_out is not None:
                    audit_out.clear()
                    audit_out.update(
                        {
                            "mode": "embedding+keyword",
                            "threshold": MORNING_EMBED_DUP_THRESHOLD,
                            "total_pairs_checked": total_same_checked,
                            "sent_pairs_count": len(top_same_pairs),
                            "pair_sims": {
                                f"{i}_{j}": {
                                    "sim": round(float(sim), 4),
                                    "shared_kw": shared_kw,
                                }
                                for sim, shared_kw, i, j in top_same_pairs
                            },
                            "near_miss_pairs": [
                                {
                                    "i": i,
                                    "j": j,
                                    "sim": round(float(sim), 4),
                                    "source_i": shortlist[i]["art"].source,
                                    "title_i": shortlist[i]["art"].title,
                                    "source_j": shortlist[j]["art"].source,
                                    "title_j": shortlist[j]["art"].title,
                                }
                                for sim, i, j in near_misses[:10]
                            ],
                            "repeat_threshold": MORNING_REPEAT_EMBED_THRESHOLD,
                            "repeat_pairs_checked": total_repeat_checked,
                            "sent_repeat_pairs_count": len(top_repeat_pairs),
                            "repeat_pair_sims": {
                                f"{pos}_{r_idx}": {
                                    "sim": round(float(sim), 4),
                                    "shared_kw": shared_kw,
                                }
                                for sim, shared_kw, pos, r_idx in top_repeat_pairs
                            },
                        }
                    )
                return (
                    [(i, j) for _, _, i, j in top_same_pairs],
                    [(pos, r_idx) for _, _, pos, r_idx in top_repeat_pairs],
                )
        except Exception as exc:
            embed_error = str(exc)
            print(f"      [WARN] Stage 1 embedding recall failed ({exc}); using heuristic pairs.")

    dup_pairs: list[tuple[int, int]] = []
    for i in range(len(shortlist)):
        for j in range(i + 1, len(shortlist)):
            same_cat = shortlist[i]["cat_kr"] == shortlist[j]["cat_kr"]
            shared_kw = bool(title_tokens[i] & title_tokens[j])
            if same_cat or shared_kw:
                dup_pairs.append((i, j))
                if len(dup_pairs) >= 120:
                    break
        if len(dup_pairs) >= 120:
            break

    all_heuristic_repeats: list[tuple[int, int, int]] = []
    for pos in range(len(shortlist)):
        per_pos_hits: list[tuple[int, int, int]] = []
        for r_idx in range(len(recent_stories)):
            overlap = len(title_tokens[pos] & recent_tokens[r_idx])
            if overlap >= 1:
                per_pos_hits.append((overlap, pos, r_idx))
        per_pos_hits.sort(key=lambda item: item[0], reverse=True)
        all_heuristic_repeats.extend(
            per_pos_hits[:MORNING_MAX_REPEAT_MATCHES_PER_STORY]
        )
    all_heuristic_repeats.sort(key=lambda item: item[0], reverse=True)
    repeat_pairs = [(pos, r_idx) for _, pos, r_idx in all_heuristic_repeats[:60]]

    if audit_out is not None:
        audit_out.clear()
        audit_out.update(
            {
                "mode": "heuristic_fallback",
                "error": embed_error,
                "threshold": MORNING_EMBED_DUP_THRESHOLD,
                "total_pairs_checked": total_same_checked,
                "sent_pairs_count": len(dup_pairs),
                "pair_sims": {},
                "near_miss_pairs": [],
                "repeat_threshold": MORNING_REPEAT_EMBED_THRESHOLD,
                "repeat_pairs_checked": total_repeat_checked,
                "sent_repeat_pairs_count": len(repeat_pairs),
                "repeat_pair_sims": {
                    f"{pos}_{r_idx}": {"sim": None, "shared_kw": True}
                    for pos, r_idx in repeat_pairs
                },
            }
        )
    return dup_pairs, repeat_pairs


def _select_articles_with_decision(
    candidates: list[ArticleCandidate],
    client_pool: GeminiClientPool,
    usage_tracker: RunUsageTracker | None = None,
    model: str = DEFAULT_DECISION_MODEL,
    target_count: int = 11,
    max_per_source: int | None = DEFAULT_MAX_PER_SOURCE,
    recent_covered_stories: list[dict[str, str]] | None = None,
    audit_out: dict[str, Any] | None = None,
) -> list[tuple[ArticleCandidate, str]]:
    """Decisions API(`gemini-decision-2`) 2패스 평가로 노이즈 필터·중요도 점수·카테고리·중복 제거를 수행합니다."""
    pool = candidates[:120]
    shared_input = (
        DECISION_PASS1_RUBRIC
        + "\n\n"
        + "\n".join(_format_candidate_block(idx, art) for idx, art in enumerate(pool, start=1))
    )

    questions: dict[str, dict[str, Any]] = {}
    for idx in range(1, len(pool) + 1):
        questions[f"n_{idx}"] = {
            "type": "noul",
            "instructions": f"Is [{idx}] noise/exclude per rubric?",
        }
        questions[f"s_{idx}"] = {
            "type": "score",
            "instructions": f"Importance score for [{idx}] per rubric.",
            "criteria": DECISION_SCORE_SHORT_CRITERIA,
        }
        questions[f"c_{idx}"] = {
            "type": "choice",
            "instructions": f"Best category for [{idx}] per rubric.",
            "criteria": DECISION_CATEGORY_SHORT_CRITERIA,
        }

    resp1, _ = client_pool.create_decision(
        model=model,
        stage="기사 선별 (1차 평가)",
        input=shared_input,
        questions=questions,
        usage_tracker=usage_tracker,
    )
    answers1 = getattr(resp1, "answers", None) or {}

    scored_items: list[dict[str, Any]] = []
    for idx, art in enumerate(pool, start=1):
        noise_prob = read_decision_noul(answers1.get(f"n_{idx}"), default=0.0)
        rel_score = read_decision_score(answers1.get(f"s_{idx}"), default=0.0)
        rel_conf = read_decision_confidence(answers1.get(f"s_{idx}"), default=None)
        cat_key = read_decision_choice(answers1.get(f"c_{idx}"), default="global_affairs")
        cat_conf = read_decision_confidence(answers1.get(f"c_{idx}"), default=None)
        cat_kr = DECISION_CATEGORY_TO_KR.get(cat_key, "글로벌 시사")
        rank_score = rel_score - MORNING_NOISE_PENALTY_WEIGHT * noise_prob
        scored_items.append(
            {
                "idx": idx,
                "art": art,
                "cat_key": cat_key,
                "cat_kr": cat_kr,
                "noise_prob": noise_prob,
                "rel_score": rel_score,
                "rel_conf": rel_conf,
                "cat_conf": cat_conf,
                "rank_score": rank_score,
            }
        )

    scored_items.sort(key=lambda item: item["rank_score"], reverse=True)
    kept = [item for item in scored_items if item["noise_prob"] < 0.72]
    min_needed = min(max(10, target_count), len(pool))
    if len(kept) < min_needed:
        kept = scored_items[: max(min_needed, min(len(scored_items), 16))]

    shortlist = kept[: min(len(kept), 28)]

    # 2패스: 상위 후보 풀 내 당일 중복 + 임베딩·키워드 매칭 기반 1:1 다일 재탕 판별
    recent_stories = [s for s in (recent_covered_stories or []) if isinstance(s, dict)][:36]
    embed_audit: dict[str, Any] = {}
    dup_pairs, repeat_pairs = _build_pass2_pairs(
        shortlist=shortlist,
        recent_stories=recent_stories,
        client_pool=client_pool,
        usage_tracker=usage_tracker,
        audit_out=embed_audit,
    )

    same_day_losers: set[int] = set()
    same_day_loser_reason: dict[int, str] = {}
    cross_day_losers: set[int] = set()
    cross_day_loser_reason: dict[int, str] = {}
    same_day_dup_records: list[dict[str, Any]] = []
    cross_day_repeat_records: list[dict[str, Any]] = []
    pass2_error = ""

    if dup_pairs or repeat_pairs:
        input_sections = [
            DECISION_DEDUP_RUBRIC,
            "\n".join(
                _format_candidate_block(pos + 1, item["art"])
                for pos, item in enumerate(shortlist)
            ),
        ]
        dup_questions: dict[str, dict[str, Any]] = {
            f"dup_{i}_{j}": {
                "type": "noul",
                "instructions": f"Are [{i + 1}] and [{j + 1}] the same core story per rubric?",
            }
            for i, j in dup_pairs
        }

        if repeat_pairs:
            matched_r_indices = sorted({r_idx for _, r_idx in repeat_pairs})
            recent_lines: list[str] = []
            for r_idx in matched_r_indices:
                st = recent_stories[r_idx]
                r_date = st.get("date_slug") or ""
                r_src = st.get("source") or ""
                r_title = st.get("title_en") or st.get("title_kr") or ""
                r_sum = (st.get("summary") or "")[:180]
                recent_lines.append(
                    f"[P{r_idx + 1}] ({r_date} | {r_src}) {r_title}"
                    + (f" — {r_sum}" if r_sum else "")
                )
            input_sections.append(
                DECISION_REPEAT_RUBRIC
                + "\n\n[Recent Covered Stories]\n"
                + "\n".join(recent_lines)
            )
            for pos, r_idx in repeat_pairs:
                dup_questions[f"rep_{pos}_{r_idx}"] = {
                    "type": "noul",
                    "instructions": (
                        f"Is today's [{pos + 1}] merely repeating [P{r_idx + 1}] "
                        "without materially new developments per rubric?"
                    ),
                }

        shortlist_input = "\n\n".join(input_sections)
        try:
            resp2, _ = client_pool.create_decision(
                model=model,
                stage="기사 선별 (중복 판별)",
                input=shortlist_input,
                questions=dup_questions,
                usage_tracker=usage_tracker,
            )
            answers2 = getattr(resp2, "answers", None) or {}
            pair_sims = embed_audit.get("pair_sims", {})
            repeat_pair_sims = embed_audit.get("repeat_pair_sims", {})
            for i, j in dup_pairs:
                dup_prob = read_decision_noul(answers2.get(f"dup_{i}_{j}"), default=0.0)
                pair_info = pair_sims.get(f"{i}_{j}", {}) if isinstance(pair_sims, dict) else {}
                embed_sim = pair_info.get("sim")
                shared_kw = bool(pair_info.get("shared_kw", False))
                already_dropped = i in same_day_losers or j in same_day_losers
                triggered = (not already_dropped) and dup_prob >= MORNING_SAME_DAY_DUP_THRESHOLD
                if triggered:
                    same_day_losers.add(j)
                    sim_note = f"{embed_sim:.2f}" if isinstance(embed_sim, (int, float)) else "n/a"
                    same_day_loser_reason[j] = (
                        f"same-day dup of [{i + 1}] (dup={dup_prob:.2f}, sim={sim_note})"
                    )
                if audit_out is not None:
                    same_day_dup_records.append(
                        {
                            "i": i,
                            "j": j,
                            "source_i": shortlist[i]["art"].source,
                            "title_i": shortlist[i]["art"].title,
                            "source_j": shortlist[j]["art"].source,
                            "title_j": shortlist[j]["art"].title,
                            "embed_sim": embed_sim,
                            "shared_kw": shared_kw,
                            "dup_prob": round(dup_prob, 4),
                            "triggered": triggered,
                            "skipped_already_dropped": already_dropped,
                        }
                    )
            if repeat_pairs:
                for pos, r_idx in repeat_pairs:
                    rep_prob = read_decision_noul(
                        answers2.get(f"rep_{pos}_{r_idx}"), default=0.0
                    )
                    rep_info = (
                        repeat_pair_sims.get(f"{pos}_{r_idx}", {})
                        if isinstance(repeat_pair_sims, dict)
                        else {}
                    )
                    embed_sim = rep_info.get("sim")
                    shared_kw = bool(rep_info.get("shared_kw", False))
                    already_dropped = pos in cross_day_losers
                    triggered = (not already_dropped) and rep_prob >= MORNING_REPEAT_THRESHOLD
                    if triggered:
                        cross_day_losers.add(pos)
                        sim_note = (
                            f"{embed_sim:.2f}"
                            if isinstance(embed_sim, (int, float))
                            else "n/a"
                        )
                        cross_day_loser_reason[pos] = (
                            f"cross-day repeat of [P{r_idx + 1}] (rep={rep_prob:.2f}, sim={sim_note})"
                        )
                    if audit_out is not None:
                        st = recent_stories[r_idx]
                        cross_day_repeat_records.append(
                            {
                                "pos": pos,
                                "p_idx": r_idx + 1,
                                "source": shortlist[pos]["art"].source,
                                "title": shortlist[pos]["art"].title,
                                "matched_date": str(st.get("date_slug") or ""),
                                "matched_source": str(st.get("source") or ""),
                                "matched_title": str(
                                    st.get("title_en") or st.get("title_kr") or ""
                                ),
                                "embed_sim": embed_sim,
                                "shared_kw": shared_kw,
                                "rep_prob": round(rep_prob, 4),
                                "triggered": triggered,
                                "skipped_already_dropped": already_dropped,
                            }
                        )
                if cross_day_losers:
                    print(
                        f"      [Dedup] 최근 회차 단순 재탕 의심 {len(cross_day_losers)}건 제외 대상 반영"
                    )
        except Exception as exc:
            pass2_error = str(exc)
            print(f"      [WARN] Stage 1 duplicate check skipped ({exc}).")

    desired_total = min(target_count, len(pool))
    chosen_positions: list[int] = []
    chosen_set: set[int] = set()
    chosen_mode: dict[int, str] = {}
    source_cap_dropped: set[int] = set()
    source_counts: dict[str, int] = {}

    for pos, item in enumerate(shortlist):
        if len(chosen_positions) >= desired_total:
            break
        if pos in same_day_losers or pos in cross_day_losers:
            continue
        src = item["art"].source
        if max_per_source is not None and source_counts.get(src, 0) >= max_per_source:
            source_cap_dropped.add(pos)
            continue
        chosen_positions.append(pos)
        chosen_set.add(pos)
        chosen_mode[pos] = "selected"
        source_counts[src] = source_counts.get(src, 0) + 1

    # 매체 상한으로 인해 최소 10건에 미달할 경우 상한 완화 보충 (당일·다일 중복 제외 유지)
    if max_per_source is not None and len(chosen_positions) < min(10, len(pool)):
        for pos, item in enumerate(shortlist):
            if len(chosen_positions) >= desired_total:
                break
            if pos in chosen_set or pos in same_day_losers or pos in cross_day_losers:
                continue
            chosen_positions.append(pos)
            chosen_set.add(pos)
            chosen_mode[pos] = "selected_source_cap_relax"

    # 여전히 최소 10건 미달 시, 당일 중복은 엄격히 제외하되 다일 재탕 제외만 완화해 편수 확보
    if len(chosen_positions) < min(10, len(pool)) and cross_day_losers:
        for pos, item in enumerate(shortlist):
            if len(chosen_positions) >= desired_total:
                break
            if pos in chosen_set or pos in same_day_losers:
                continue
            chosen_positions.append(pos)
            chosen_set.add(pos)
            chosen_mode[pos] = "selected_repeat_relax"

    if not chosen_positions:
        raise RuntimeError("Decisions API 선별 결과가 비어 있습니다.")

    # 앞쪽(테크·AI / 경제·투자 / 글로벌 기업) -> 뒤쪽(인프라·에너지 / 글로벌 시사 / 건강·과학) 배치
    chosen_positions.sort(
        key=lambda pos: (0 if shortlist[pos]["cat_kr"] in FRONT_CATEGORIES else 1, pos)
    )

    if audit_out is not None:
        shortlist_pos_by_id = {id(item["art"]): pos for pos, item in enumerate(shortlist)}
        kept_ids = {id(item["art"]) for item in kept}
        pass1_candidates: list[dict[str, Any]] = []
        for rank_idx, item in enumerate(scored_items, start=1):
            art = item["art"]
            pos = shortlist_pos_by_id.get(id(art))
            in_shortlist = pos is not None
            if pos is not None:
                if pos in chosen_set:
                    final_status = chosen_mode[pos]
                    drop_detail = ""
                elif pos in same_day_losers:
                    final_status = "dropped_same_day_dup"
                    drop_detail = same_day_loser_reason.get(pos, "same-day dup")
                elif pos in cross_day_losers:
                    final_status = "dropped_cross_day_repeat"
                    drop_detail = cross_day_loser_reason.get(pos, "cross-day repeat")
                elif pos in source_cap_dropped:
                    final_status = "dropped_source_cap"
                    drop_detail = f"source cap ({art.source} >= {max_per_source})"
                else:
                    final_status = "dropped_rank_cutoff"
                    drop_detail = f"shortlist rank cutoff (desired={desired_total})"
            elif id(art) in kept_ids:
                final_status = "dropped_below_shortlist"
                drop_detail = "outside top 28 shortlist"
            else:
                final_status = "dropped_noise"
                drop_detail = f"noise_prob={item['noise_prob']:.2f} >= 0.72"

            summary_snippet = (art.trail_text or "").strip()
            if len(summary_snippet) > 280:
                summary_snippet = summary_snippet[:277].rstrip() + "..."

            pass1_candidates.append(
                {
                    "input_idx": item["idx"],
                    "rank": rank_idx,
                    "source": art.source,
                    "section": art.section,
                    "published_at": art.published_at.isoformat(),
                    "title": art.title,
                    "summary_snippet": summary_snippet,
                    "url": art.url,
                    "rel_score": round(float(item["rel_score"]), 4),
                    "rel_conf": (
                        round(float(item["rel_conf"]), 4)
                        if item.get("rel_conf") is not None
                        else None
                    ),
                    "noise_prob": round(float(item["noise_prob"]), 4),
                    "rank_score": round(float(item["rank_score"]), 4),
                    "cat_key": item["cat_key"],
                    "cat_kr": item["cat_kr"],
                    "cat_conf": (
                        round(float(item["cat_conf"]), 4)
                        if item.get("cat_conf") is not None
                        else None
                    ),
                    "in_shortlist": in_shortlist,
                    "shortlist_pos": (pos + 1) if pos is not None else None,
                    "final_status": final_status,
                    "drop_detail": drop_detail,
                }
            )

        same_day_dup_records.sort(key=lambda r: r["dup_prob"], reverse=True)
        cross_day_repeat_records.sort(key=lambda r: r["rep_prob"], reverse=True)

        audit_out.clear()
        audit_out.update(
            {
                "engine": model,
                "model": model,
                "thresholds": {
                    "noise_max": 0.72,
                    "noise_penalty_weight": MORNING_NOISE_PENALTY_WEIGHT,
                    "same_day_dup_min": MORNING_SAME_DAY_DUP_THRESHOLD,
                    "cross_day_repeat_min": MORNING_REPEAT_THRESHOLD,
                    "embed_dup_min": MORNING_EMBED_DUP_THRESHOLD,
                    "embed_repeat_min": MORNING_REPEAT_EMBED_THRESHOLD,
                    "max_per_source": max_per_source,
                    "shortlist_cap": 28,
                    "target_count": target_count,
                },
                "total_candidates_passed": len(candidates),
                "input_pool_count": len(pool),
                "recent_covered_stories": [
                    {
                        "p_idx": r_idx,
                        "date_slug": str(st.get("date_slug") or ""),
                        "source": str(st.get("source") or ""),
                        "title_en": str(st.get("title_en") or ""),
                        "title_kr": str(st.get("title_kr") or ""),
                    }
                    for r_idx, st in enumerate(recent_stories, start=1)
                ],
                "pass1_candidates": pass1_candidates,
                "pass2_embedding": embed_audit,
                "pass2_error": pass2_error,
                "pass2_same_day_dups": same_day_dup_records,
                "pass2_cross_day_repeats": cross_day_repeat_records,
                "final_selected": [
                    {
                        "order": order_idx,
                        "shortlist_pos": pos + 1,
                        "source": shortlist[pos]["art"].source,
                        "cat_kr": shortlist[pos]["cat_kr"],
                        "title": shortlist[pos]["art"].title,
                        "url": shortlist[pos]["art"].url,
                        "rank_score": round(float(shortlist[pos]["rank_score"]), 4),
                        "rel_score": round(float(shortlist[pos]["rel_score"]), 4),
                        "rel_conf": (
                            round(float(shortlist[pos]["rel_conf"]), 4)
                            if shortlist[pos].get("rel_conf") is not None
                            else None
                        ),
                        "cat_conf": (
                            round(float(shortlist[pos]["cat_conf"]), 4)
                            if shortlist[pos].get("cat_conf") is not None
                            else None
                        ),
                        "noise_prob": round(float(shortlist[pos]["noise_prob"]), 4),
                    }
                    for order_idx, pos in enumerate(chosen_positions, start=1)
                ],
            }
        )

    return [(shortlist[pos]["art"], shortlist[pos]["cat_kr"]) for pos in chosen_positions]


def _is_flash_lite_model(model: str) -> bool:
    return "flash-lite" in (model or "").lower()


def _selection_max_output_tokens(thinking_level: str) -> int:
    return 8192 if thinking_level in ("medium", "high", "xhigh") else 4096


def select_articles(
    candidates: list[ArticleCandidate],
    model: str | None = None,
    usage_tracker: RunUsageTracker | None = None,
    gemini_pool: GeminiClientPool | None = None,
    recent_covered_stories: list[dict[str, str]] | None = None,
    audit_out: dict[str, Any] | None = None,
) -> list[tuple[ArticleCandidate, str]]:
    """1단계: Guardian + BBC + CNBC + NPR 후보 목록에서 10~12개 글로벌 기사를 선별합니다."""
    if not candidates:
        raise ValueError("선별할 기사 후보가 없습니다.")

    client_pool = gemini_pool or GeminiClientPool()
    explicit_model = (model or "").strip()
    env_selection_model = (os.getenv("GEMINI_SELECTION_MODEL") or os.getenv("GEMINI_MODEL") or "").strip()
    use_decision_env = os.getenv("GEMINI_USE_DECISION_SELECTION", "1").strip().lower() not in (
        "0",
        "false",
        "no",
    )

    if explicit_model:
        should_use_decision = "decision" in explicit_model.lower()
        decision_model = explicit_model if should_use_decision else DEFAULT_DECISION_MODEL
    elif env_selection_model:
        should_use_decision = "decision" in env_selection_model.lower()
        decision_model = env_selection_model if should_use_decision else DEFAULT_DECISION_MODEL
    else:
        should_use_decision = use_decision_env
        decision_model = DEFAULT_DECISION_MODEL

    decision_fallback_error = ""
    if should_use_decision and hasattr(client_pool, "create_decision"):
        try:
            return _select_articles_with_decision(
                candidates=candidates,
                client_pool=client_pool,
                usage_tracker=usage_tracker,
                model=decision_model,
                recent_covered_stories=recent_covered_stories,
                audit_out=audit_out,
            )
        except Exception as exc:
            decision_fallback_error = str(exc)
            print(
                f"      [WARN] Stage 1 Decisions API selection failed ({exc}). "
                f"Falling back to generative model ({DEFAULT_SELECTION_MODEL})..."
            )

    selected_model = (
        model
        or os.getenv("GEMINI_SELECTION_MODEL")
        or os.getenv("GEMINI_MODEL")
        or DEFAULT_SELECTION_MODEL
    )
    if "decision" in selected_model.lower():
        selected_model = DEFAULT_SELECTION_MODEL
    free_alt_model = os.getenv(
        "GEMINI_SELECTION_FREE_FALLBACK_MODEL", DEFAULT_SELECTION_FREE_FALLBACK_MODEL
    ).strip()
    env_selection_thinking = (os.getenv("GEMINI_SELECTION_THINKING") or "").strip().lower()
    selection_thinking = env_selection_thinking or (
        DEFAULT_SELECTION_FREE_FALLBACK_THINKING
        if _is_flash_lite_model(selected_model)
        else DEFAULT_SELECTION_THINKING
    )
    env_alt_thinking = (os.getenv("GEMINI_SELECTION_FREE_FALLBACK_THINKING") or "").strip().lower()
    free_alt_thinking = env_alt_thinking or (
        DEFAULT_SELECTION_FREE_FALLBACK_THINKING
        if _is_flash_lite_model(free_alt_model)
        else DEFAULT_SELECTION_THINKING
    )
    free_alt_gen_config = (
        {
            "thinking_level": free_alt_thinking,
            "max_output_tokens": _selection_max_output_tokens(free_alt_thinking),
        }
        if free_alt_model
        else None
    )

    pool = candidates[:85]

    lines = [_format_candidate_block(idx, art) for idx, art in enumerate(pool, start=1)]

    prompt = (
        "아래는 최근 수집된 The Guardian · BBC · CNBC · NPR 글로벌 기사 후보 목록입니다.\n"
        "독자 프로필에 맞춰 오늘 아침 15~18분 브리핑으로 다룰 11개(10~12개) 기사를 매체 균형 있게 선별해 "
        "`candidate_index`(1-based 정수 번호)와 `category_kr`을 JSON으로 반환해 주세요.\n\n"
        + "\n".join(lines)
    )

    last_exc: Exception | None = None
    result: SelectionResult | None = None
    for attempt in range(1, 3):
        try:
            interaction, _ = client_pool.create_interaction(
                model=selected_model,
                stage="기사 선별",
                usage_tracker=usage_tracker,
                free_fallback_model=free_alt_model or None,
                free_fallback_generation_config=free_alt_gen_config,
                system_instruction=SELECTION_SYSTEM_INSTRUCTION,
                input=prompt,
                response_mime_type="application/json",
                response_format=SelectionResult.model_json_schema(),
                generation_config={
                    "thinking_level": selection_thinking,
                    "max_output_tokens": _selection_max_output_tokens(selection_thinking),
                },
                cache_control=CACHE_CONTROL_OFF,
                store=False,
            )

            raw_json = interaction.output_text
            if not raw_json:
                last_exc = RuntimeError("1단계 기사 선별 중 Gemini API로부터 빈 응답을 받았습니다.")
            else:
                result = SelectionResult.model_validate_json(raw_json)
                break
        except (ValidationError, Exception) as exc:
            last_exc = exc

        if attempt < 2:
            print(f"      [WARN] Stage 1 JSON validation failed ({last_exc}). Retrying...")
            time.sleep(3)

    if result is None:
        raise RuntimeError(f"1단계 기사 선별 실패: {last_exc}")

    selected_pairs: list[tuple[ArticleCandidate, str]] = []
    seen_indices: set[int] = set()

    for ref in result.selected:
        if 1 <= ref.candidate_index <= len(pool) and ref.candidate_index not in seen_indices:
            seen_indices.add(ref.candidate_index)
            selected_pairs.append((pool[ref.candidate_index - 1], ref.category_kr))

    if not selected_pairs:
        raise RuntimeError("선별된 candidate_index가 후보 목록 범위를 벗어났습니다.")

    if audit_out is not None:
        audit_out.clear()
        audit_out.update(
            {
                "engine": "generative_fallback",
                "model": selected_model,
                "decision_fallback_error": decision_fallback_error,
                "total_candidates_passed": len(candidates),
                "input_pool_count": len(pool),
                "final_selected": [
                    {
                        "order": order_idx,
                        "source": art.source,
                        "cat_kr": cat_kr,
                        "title": art.title,
                        "url": art.url,
                    }
                    for order_idx, (art, cat_kr) in enumerate(selected_pairs, start=1)
                ],
            }
        )

    return selected_pairs


def summarize_full_articles(
    articles: list[FullArticle],
    model: str | None = None,
    usage_tracker: RunUsageTracker | None = None,
    gemini_pool: GeminiClientPool | None = None,
) -> DailyBriefing:
    """2단계(텍스트 전용 모드): 선별된 10~12개 기사를 읽기 편한 요약으로 정리합니다."""
    if not articles:
        raise ValueError("요약할 기사가 없습니다.")

    selected_model = (
        model
        or os.getenv("GEMINI_SUMMARY_MODEL")
        or os.getenv("GEMINI_MODEL")
        or DEFAULT_SUMMARY_MODEL
    )
    free_alt_model = (
        os.getenv("GEMINI_SUMMARY_FREE_FALLBACK_MODEL", DEFAULT_SUMMARY_FREE_FALLBACK_MODEL)
        or ""
    ).strip()
    client_pool = gemini_pool or GeminiClientPool()

    blocks: list[str] = []
    for idx, art in enumerate(articles, start=1):
        body_label = "Full Text" if len(art.body_text) > len(art.trail_text) + 120 else "Summary"
        blocks.append(
            f"[{idx}] 카테고리: {art.category_kr} | 출처: {art.source} ({art.section})\n"
            f"Title: {art.title}\n"
            f"{body_label}:\n{art.body_text}\n"
        )

    prompt = (
        f"아래는 1단계에서 엄선된 {len(articles)}개의 글로벌 기사입니다.\n"
        "각 기사를 눈으로 읽기 편한 한국어 브리핑 요약(2~3문장)으로 정리해 `article_index`(1-based)와 함께 JSON으로 작성해 주세요.\n\n"
        + "\n".join(blocks)
    )

    last_exc: Exception | None = None
    for attempt in range(1, 3):
        try:
            interaction, _ = client_pool.create_interaction(
                model=selected_model,
                stage="텍스트 요약",
                usage_tracker=usage_tracker,
                system_instruction=SUMMARY_SYSTEM_INSTRUCTION,
                input=prompt,
                response_mime_type="application/json",
                response_format=CompactSummaryResult.model_json_schema(),
                generation_config={
                    "thinking_level": "low",
                    "max_output_tokens": 12288,
                },
                free_fallback_model=free_alt_model or None,
                cache_control=CACHE_CONTROL_OFF,
                store=False,
            )

            raw_json = interaction.output_text
            if not raw_json:
                last_exc = RuntimeError("2단계 기사 요약 중 Gemini API로부터 빈 응답을 받았습니다.")
            else:
                compact = CompactSummaryResult.model_validate_json(raw_json)
                curated_items: list[CuratedArticle] = []
                seen_idx: set[int] = set()
                for item in compact.articles:
                    if 1 <= item.article_index <= len(articles) and item.article_index not in seen_idx:
                        seen_idx.add(item.article_index)
                        src_art = articles[item.article_index - 1]
                        curated_items.append(
                            CuratedArticle(
                                category_kr=src_art.category_kr,
                                source=src_art.source,
                                title_kr=item.title_kr,
                                title_en=src_art.title,
                                summary_bullets=item.summary_bullets,
                                url=src_art.url,
                            )
                        )
                return DailyBriefing(
                    morning_intro_kr=compact.morning_intro_kr,
                    articles=curated_items,
                )
        except (ValidationError, Exception) as exc:
            last_exc = exc

        if attempt < 2:
            print(f"      [WARN] Stage 2 summary JSON validation failed ({last_exc}). Retrying...")
            time.sleep(3)

    raise RuntimeError(f"2단계 기사 요약 실패: {last_exc}")
