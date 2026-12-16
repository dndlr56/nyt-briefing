"""테스트 스위트 공용 픽스처 및 경로 설정 헬퍼."""

from __future__ import annotations

from datetime import timedelta, timezone
from pathlib import Path
import sys


TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent
SRC_DIR = REPO_ROOT / "src"


def ensure_test_paths() -> None:
    """`src/` 및 `tests/` 경로가 `sys.path`에 포함되도록 보장합니다."""
    for path in (SRC_DIR, TESTS_DIR):
        path_str = str(path)
        if path_str not in sys.path:
            sys.path.insert(0, path_str)


ensure_test_paths()

from deep_dive.models import (  # noqa: E402
    ChapterBlueprint,
    DeepDiveStudyNote,
    DialogueCast,
    KeyQuote,
    SpeakerProfile,
    SummarySection,
    SummaryTableRow,
)


KST = timezone(timedelta(hours=9))


def _sample_cast() -> DialogueCast:
    return DialogueCast(
        format_type="host_and_expert",
        format_reason_kr="실험 근거와 인지 메커니즘을 문답식으로 명쾌하게 정리하기 위해 2인 구성을 선택했습니다.",
        speakers=[
            SpeakerProfile(
                speaker_id="S1",
                name_kr="지수",
                role_title_kr="사회자",
                perspective_kr="핵심 질문을 던지고 논의 흐름을 정리합니다.",
            ),
            SpeakerProfile(
                speaker_id="S2",
                name_kr="현수",
                role_title_kr="인지심리 패널",
                perspective_kr="원문의 실험 결과와 메커니즘을 충실히 해설합니다.",
            ),
        ],
    )


def _sample_note() -> DeepDiveStudyNote:
    return DeepDiveStudyNote(
        primary_theme_id="science_mind",
        episode_title_kr="메타인지와 인출 연습이 장기 기억을 강화하는 메커니즘",
        subtitle_kr="반복 읽기보다 능동적 인출이 지연 기억 유지에 효과적인 이유를 정리한 리뷰",
        tldr_bullets=[
            "인출 연습은 단순 재독 대비 1주 후 기억 유지율을 유의미하게 높인다.",
            "텍스트의 친숙함을 이해로 오인하는 착각이 비효율적 학습 전략 선택으로 이어진다.",
            "간격 복습과 결합할 때 장기 기억 공고화 효과가 가장 크게 나타났다.",
        ],
        overview_and_purpose_kr="이 리뷰는 수동적 반복 읽기와 능동적 인출 연습의 장기 기억 효과를 비교한 실험 연구들을 종합한다.",
        methodology_and_evidence_kr="다기관 무작위 대조 실험과 뇌영상 메타분석 결과를 종합해 지연 회상률과 전전두엽-해마 연결성을 비교했다.",
        body_sections=[
            SummarySection(
                heading_kr="단순 반복 읽기의 한계와 유창성 착각",
                content_kr="학습자는 본문을 여러 번 읽을 때 느껴지는 친숙함을 실제 이해로 오인하는 경향이 있다. 그러나 일주일 뒤 지연 시험에서는 단순 재독 집단의 회상률이 급격히 하락했다.",
            ),
            SummarySection(
                heading_kr="능동적 인출이 기억 흔적을 재구성하는 과정",
                content_kr="기억에서 정보를 스스로 꺼내는 과정 자체가 단서와 목표 정보 사이의 연결 경로를 강화한다. 특히 오답 직후 즉각적인 피드백이 제공될 때 오류 고착이 방지된다.",
            ),
            SummarySection(
                heading_kr="간격 복습과 난이도 조절의 상호작용",
                content_kr="인출 연습을 시간 간격을 두고 분산 배치할수록 단기 성취는 낮아 보여도 장기 유지율은 일관되게 상승했다.",
            ),
        ],
        summary_table=[
            SummaryTableRow(item="핵심 메커니즘", detail_kr="단순 재노출 대비 능동 인출 경로 강화"),
            SummaryTableRow(item="학습 당시 체감", detail_kr="재독은 수월하지만 인출은 인지적 부하가 큼"),
            SummaryTableRow(item="지연 회상 성과", detail_kr="7일 이상 지연 검사에서 인출 연습이 일관된 우위"),
        ],
        author_stated_limitations_kr=[
            "저자들은 분석 대상 실험 상당수가 단어·단문 과제여서 복합적 실전 문제 해결에 대한 장기 추적 연구가 더 필요하다고 밝혔다.",
        ],
        author_conclusions_kr=[
            "교육 현장에서는 단순 복습보다 저부담 형성 평가와 즉각 피드백을 결합하는 설계가 권장된다.",
            "학습자는 즉각적인 유창성보다 지연 인출 성공 여부를 기준으로 이해도를 점검해야 한다.",
        ],
        key_quotes=[
            KeyQuote(
                quote_original="Testing is not merely a neutral assessment of learning; it is a powerful engine of learning itself.",
                translation_kr="시험은 학습 결과를 단순히 측정하는 중립적 도구가 아니라, 학습 자체를 일으키는 강력한 엔진이다.",
                source_label="Sample Cognitive Science Review (2026)",
            ),
            KeyQuote(
                quote_original="Fluency during study often misleads learners into overestimating long-term retention.",
                translation_kr="공부할 때의 매끄러운 유창감은 학습자가 장기 기억 유지력을 과대평가하게 만든다.",
                source_label="Sample Cognitive Science Review (2026)",
            ),
        ],
        dialogue_cast=_sample_cast(),
        chapters=[
            ChapterBlueprint(chapter_number=1, title_kr="왜 열심히 읽어도 기억이 안 날까", focus_kr="유창성 착각과 수동 학습의 한계", key_points=["친숙함과 이해의 차이", "지연 시험 결과"]),
            ChapterBlueprint(chapter_number=2, title_kr="인출 연습의 신경 메커니즘", focus_kr="해마와 전전두엽의 재활성화", key_points=["인출 경로 강화", "피드백 효과"]),
            ChapterBlueprint(chapter_number=3, title_kr="실험 근거와 저자가 밝힌 한계", focus_kr="메타분석 결과와 연구 한계", key_points=["지연 회상 효과", "복합 과제 검증 필요"]),
            ChapterBlueprint(chapter_number=4, title_kr="원문의 결론과 교육적 제언", focus_kr="저자들이 제시한 실천 원칙", key_points=["형성 평가 활용", "간격 복습 결합"]),
        ],
    )
