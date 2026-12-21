"""무료 티어 우선 실행 + 할당량(429/RPD) 소진 시 유료 프로젝트 자동 전환(Failover) 클라이언트 풀."""

from __future__ import annotations

import math
import os
import time
from typing import Any

from google import genai
from google.genai import types as genai_types

from usage_tracker import RunUsageTracker


DEFAULT_EMBEDDING_MODEL = "gemini-embedding-2"
DEFAULT_EMBEDDING_DIM = 768
DEFAULT_DECISION_MODEL = "gemini-decision-2"
CACHE_CONTROL_OFF: dict[str, str] = {"mode": "off"}


def _is_quota_or_rate_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(
        token in msg
        for token in (
            "429",
            "resource_exhausted",
            "quota",
            "rate limit",
            "rate_limit",
            "too many requests",
        )
    )


def _is_hard_daily_quota_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(
        token in msg
        for token in (
            "per day",
            "per_day",
            "rpd",
            "daily",
            "limit: 0",
            "free_tier",
            "generaterequestsperday",
        )
    )


def _is_timeout_error(exc: Exception) -> bool:
    """요청 타임아웃/중단 오류인지 판별합니다."""
    err_lower = str(exc).lower()
    exc_name_lower = type(exc).__name__.lower()
    return (
        "timeout" in err_lower
        or "timed out" in err_lower
        or "interrupted" in err_lower
        or "timeout" in exc_name_lower
        or "interrupted" in exc_name_lower
    )


def _is_transient_503_error(exc: Exception) -> bool:
    """Gemini API 503 / 일시 과부하 오류인지 판별합니다."""
    err_lower = str(exc).lower()
    exc_name_lower = type(exc).__name__.lower()
    return (
        "503" in err_lower
        or "unavailable" in err_lower
        or "overloaded" in err_lower
        or "high demand" in err_lower
        or "internalservererror" in exc_name_lower
    )


FAST_503_THRESHOLD_SEC = 1.5
FREE_503_COOLDOWN_SEC = 180.0
FREE_503_NORMAL_WAITS = (10, 25)
FREE_503_FAST_FAIL_MAX_CONSECUTIVE = 2


def _format_exc_brief(exc: Exception, limit: int = 140) -> str:
    """예외 메시지를 한 줄 요약 문자열로 정규화합니다."""
    text = " ".join(str(exc).split())
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def _model_group(model: str) -> str:
    lowered = (model or "").lower()
    if "tts" in lowered:
        return "tts"
    if "decision" in lowered:
        return "decision"
    if "embedding" in lowered:
        return "embedding"
    return "text"


def _supports_cache_control(model: str) -> bool:
    lowered = (model or "").strip().lower()
    return (
        lowered.startswith("gemini-4") or lowered.startswith("gemini-helium")
    ) and _model_group(lowered) == "text"


def _read_answer_field(answer: Any, key: str, default: Any) -> Any:
    if answer is None:
        return default
    val = answer.get(key) if isinstance(answer, dict) else getattr(answer, key, None)
    return default if val is None else val


def read_decision_noul(answer: Any, default: float = 0.0) -> float:
    val = _read_answer_field(answer, "noul", None)
    try:
        return float(val) if val is not None else float(default)
    except (TypeError, ValueError):
        return float(default)


def read_decision_choice(answer: Any, default: str = "") -> str:
    val = _read_answer_field(answer, "choice", None)
    return str(val).strip() if val is not None else default


def read_decision_score(answer: Any, default: float = 0.0) -> float:
    val = _read_answer_field(answer, "score", None)
    if val is None:
        val = _read_answer_field(answer, "expected_score", None)
    try:
        return float(val) if val is not None else float(default)
    except (TypeError, ValueError):
        return float(default)


def read_decision_confidence(
    answer: Any, default: float | None = 0.0
) -> float | None:
    val = _read_answer_field(answer, "confidence", None)
    if val is None:
        return None if default is None else float(default)
    try:
        return float(val)
    except (TypeError, ValueError):
        return None if default is None else float(default)


class GeminiClientPool:
    """
    무료 키(GEMINI_FREE_API_KEY)로 우선 호출하다가 일일/분당 할당량이 소진되면
    실행 중간에 유료 키(GEMINI_PAID_API_KEY)로 매끄럽게 전환합니다.
    텍스트 LLM과 TTS 모델은 할당량이 별도이므로 그룹별로 독립 관리합니다.
    """

    def __init__(
        self,
        free_api_key: str | None = None,
        paid_api_key: str | None = None,
        mode: str | None = None,  # "auto" | "free" | "paid"
        api_version: str = "v1beta",
    ) -> None:
        self.api_version = api_version
        raw_mode = (mode or os.getenv("GEMINI_API_TIER") or "auto").strip().lower()
        if raw_mode not in ("auto", "free", "paid"):
            raw_mode = "auto"
        self.mode = raw_mode

        env_free = (os.getenv("GEMINI_FREE_API_KEY") or "").strip()
        env_paid = (os.getenv("GEMINI_PAID_API_KEY") or "").strip()
        env_default = (os.getenv("GEMINI_API_KEY") or "").strip()

        self.free_api_key = (free_api_key if free_api_key is not None else env_free).strip()
        self.paid_api_key = (paid_api_key if paid_api_key is not None else env_paid).strip()

        # 단일 GEMINI_API_KEY만 설정된 기존 환경 호환
        if not self.free_api_key and not self.paid_api_key and env_default:
            if self.mode == "paid":
                self.paid_api_key = env_default
            else:
                self.free_api_key = env_default
        elif not self.paid_api_key and env_default and env_default != self.free_api_key:
            self.paid_api_key = env_default

        self._free_client: genai.Client | None = None
        self._paid_client: genai.Client | None = None
        self._group_tier: dict[str, str] = {}
        self._last_call_tier: dict[str, str] = {}
        self._group_fast_503_until: dict[str, float] = {}
        self.failover_events: list[str] = []

    @property
    def has_free_key(self) -> bool:
        return bool(self.free_api_key)

    @property
    def has_paid_fallback(self) -> bool:
        return self.mode != "free" and bool(self.paid_api_key)

    def active_tier_for(self, model: str = "") -> str:
        group = _model_group(model)
        if group in self._group_tier:
            return self._group_tier[group]
        if group == "decision":
            decision_tier_env = (os.getenv("GEMINI_DECISION_TIER") or "").strip().lower()
            if self.mode == "free" or decision_tier_env == "free":
                tier = "free" if self.free_api_key else "paid"
            else:
                tier = "paid" if self.paid_api_key else "free"
            self._group_tier[group] = tier
            return tier
        if group == "embedding":
            embed_tier_env = (os.getenv("GEMINI_EMBEDDING_TIER") or "").strip().lower()
            if self.mode == "paid" or embed_tier_env == "paid":
                tier = "paid" if self.paid_api_key else "free"
            elif self.mode == "free" or embed_tier_env == "free":
                tier = "free" if self.free_api_key else "paid"
            else:
                tier = "free" if self.free_api_key else "paid"
            self._group_tier[group] = tier
            return tier
        if self.mode == "paid":
            tier = "paid" if self.paid_api_key else "free"
        elif self.free_api_key:
            tier = "free"
        elif self.paid_api_key:
            tier = "paid"
        else:
            tier = "paid" if self.mode == "paid" else "free"
        self._group_tier[group] = tier
        return tier

    def last_tier_for(self, model: str = "") -> str:
        """지정 모델 그룹의 직전 성공 호출에서 실제로 사용된 티어를 반환합니다."""
        group = _model_group(model)
        return self._last_call_tier.get(group, self.active_tier_for(model))

    def is_free_tier_for(self, model: str = "") -> bool:
        return self.active_tier_for(model) == "free"

    def _get_client(self, tier: str) -> genai.Client:
        # SDK 기본값(retry_options: max_retries=4, 즉 5회 시도)은 타임아웃/503 시
        # 한 호출 안에서 5 × timeout(최대 17분+) 동안 침묵 대기하며 풀의 유료 전환을 막습니다.
        # 따라서 SDK 내부 재시도를 끄고(attempts=1) GeminiClientPool이 직접 재시도·전환을 제어합니다.
        http_options: dict[str, Any] = {
            "api_version": self.api_version,
            "timeout": 180_000,  # hop당 180초 (ms)
            "retry_options": {"attempts": 1},
        }
        if tier == "free":
            if self._free_client is None:
                kwargs: dict[str, Any] = {"http_options": http_options}
                if self.free_api_key:
                    kwargs["api_key"] = self.free_api_key
                self._free_client = genai.Client(**kwargs)
            return self._free_client

        if self._paid_client is None:
            kwargs = {"http_options": http_options}
            if self.paid_api_key:
                kwargs["api_key"] = self.paid_api_key
            self._paid_client = genai.Client(**kwargs)
        return self._paid_client

    def switch_group_to_paid(self, model: str, reason: str) -> bool:
        """지정 모델 그룹을 유료 티어 프로젝트로 즉시 전환합니다."""
        if not self.has_paid_fallback:
            return False
        group = _model_group(model)
        if self._group_tier.get(group) == "paid":
            return False
        self._group_tier[group] = "paid"
        msg = f"[{group}] 무료 티어 할당량/지연 감지 -> 유료 프로젝트 자동 전환 ({reason})"
        self.failover_events.append(msg)
        print(f"      [FAILOVER] {msg}")
        return True

    def create_context_cache(
        self,
        *,
        model: str,
        system_instruction: str,
        contents: str,
        ttl_seconds: int = 900,
        display_name: str = "",
    ) -> tuple[str | None, str | None]:
        """
        대용량 공유 컨텍스트를 명시적 Context Cache에 올립니다.
        무료 티어 제한·미지원 등으로 실패해도 예외를 던지지 않고 (None, None)을 반환해
        기존 일반 호출 방식으로 안전하게 폴백합니다.
        """
        tier = self.active_tier_for(model)
        client = self._get_client(tier)
        try:
            config: dict[str, Any] = {
                "contents": contents,
                "system_instruction": system_instruction,
                "ttl": f"{int(ttl_seconds)}s",
            }
            if display_name:
                config["display_name"] = display_name[:64]
            cache_obj = client.caches.create(model=model, config=config)
            cache_name = getattr(cache_obj, "name", None)
            if cache_name:
                print(f"      [Cache] 명시적 컨텍스트 캐시 생성 완료 ({tier}, ttl={ttl_seconds}s)")
                return str(cache_name), tier
        except Exception as exc:
            print(f"      [Cache] 명시적 캐시 생략 -> 일반 호출로 진행 ({type(exc).__name__}: {str(exc)[:120]})")
        return None, None

    def delete_context_cache(self, cache_name: str | None, tier: str | None) -> None:
        """사용이 끝난 명시적 컨텍스트 캐시를 정리합니다 (실패 시 무시)."""
        if not cache_name or not tier:
            return
        try:
            client = self._get_client(tier)
            client.caches.delete(name=cache_name)
        except Exception:
            pass

    def create_interaction(
        self,
        *,
        model: str,
        stage: str,
        usage_tracker: RunUsageTracker | None = None,
        max_retries: int = 3,
        timeout: float = 180.0,
        cached_content: str | None = None,
        cached_tier: str | None = None,
        fallback_input: Any = None,
        fallback_system_instruction: str | None = None,
        free_fallback_model: str | None = None,
        free_fallback_generation_config: dict[str, Any] | None = None,
        **create_kwargs: Any,
    ) -> tuple[Any, str]:
        """
        client.interactions.create(...)를 호출하며:
        - SDK 내부 암묵적 재시도를 비활성화하고 각 호출에 기본 180초 타임아웃을 적용해 hang을 방지합니다.
        - 무료 티어 한도 도달, 타임아웃, 또는 반복 503 시 유료 프로젝트로 자동 전환합니다.
        - free_fallback_model 지정 시 무료 티어에서 503/할당량 초과가 나면 유료 전환 전에
          지정된 경량 모델을 무료 티어($0)로 1회 먼저 시도합니다.
        - free_fallback_generation_config 지정 시 무료 대체 모델 호출에만 generation_config를
          병합 적용합니다(예: 경량 모델의 thinking_level 상향).
        - cached_content 지정 시 동일 티어에서만 사용하고, 티어 전환 또는 캐시 오류 시 자동으로 일반 입력으로 폴백합니다.
        반환: (interaction, actual_tier)
        """
        group = _model_group(model)
        last_exc: Exception | None = None
        rpm_waited_on_free = False
        free_503_waits = list(FREE_503_NORMAL_WAITS)
        free_503_attempts = 0
        consecutive_fast_503 = 0
        in_fast_503_cooldown = self._group_fast_503_until.get(group, 0.0) > time.monotonic()
        override_tier_once: str | None = None
        override_model_once: str | None = None
        free_fallback_model_tried = False
        disable_cache = False
        disable_cache_control = False
        generic_retry_count = 0

        alt_free_model = (free_fallback_model or "").strip()
        if alt_free_model == model:
            alt_free_model = ""

        max_total_attempts = max(max_retries + 8, 12)
        for attempt in range(1, max_total_attempts):
            tier = override_tier_once or self.active_tier_for(model)
            override_tier_once = None
            active_model = override_model_once or model
            override_model_once = None
            client = self._get_client(tier)
            call_kwargs = dict(create_kwargs)
            call_kwargs.setdefault("timeout", timeout)
            if "generation_config" in call_kwargs and isinstance(call_kwargs["generation_config"], dict):
                call_kwargs["generation_config"] = dict(call_kwargs["generation_config"])
            if tier == "free" and active_model != model and free_fallback_generation_config:
                merged_gen_cfg = dict(call_kwargs.get("generation_config") or {})
                merged_gen_cfg.update(free_fallback_generation_config)
                call_kwargs["generation_config"] = merged_gen_cfg

            use_cache = bool(
                cached_content
                and cached_tier
                and tier == cached_tier
                and active_model == model
                and not disable_cache
            )
            if use_cache:
                call_kwargs["cached_content"] = cached_content
                # system_instruction이 캐시 내부에 포함되어 있으므로 중복 전달 금지
                call_kwargs.pop("system_instruction", None)
            elif cached_content:
                call_kwargs.pop("cached_content", None)
                if fallback_input is not None:
                    call_kwargs["input"] = fallback_input
                if fallback_system_instruction is not None:
                    call_kwargs["system_instruction"] = fallback_system_instruction

            if "cache_control" in call_kwargs:
                if (
                    call_kwargs["cache_control"] is None
                    or disable_cache_control
                    or use_cache
                    or not _supports_cache_control(active_model)
                ):
                    call_kwargs.pop("cache_control", None)
                elif isinstance(call_kwargs["cache_control"], dict):
                    call_kwargs["cache_control"] = dict(call_kwargs["cache_control"])
            used_cache_control = "cache_control" in call_kwargs

            started_at = time.monotonic()
            try:
                interaction = client.interactions.create(model=active_model, **call_kwargs)
                self._last_call_tier[group] = tier
                if tier == "free" and active_model == model:
                    self._group_fast_503_until.pop(group, None)
                if usage_tracker is not None:
                    if tier == "paid" and self.mode != "paid" and self.has_free_key:
                        usage_tracker.fallback_to_paid = True
                    usage_tracker.add_interaction(
                        interaction, stage=stage, model=active_model, tier=tier
                    )
                return interaction, tier
            except Exception as exc:
                last_exc = exc
                elapsed = time.monotonic() - started_at
                err_lower = str(exc).lower()
                err_brief = _format_exc_brief(exc)

                # 캐시 만료·권한·파라미터 충돌 시 즉시 캐시를 끄고 일반 입력으로 안전 재시도
                if use_cache and any(
                    tok in err_lower
                    for tok in ("cachedcontent", "cached_content", "cache", "invalid_argument", "400", "404", "403")
                ):
                    disable_cache = True
                    print(
                        f"      [Cache] {stage} 캐시 호출 실패 -> 일반 입력으로 즉시 폴백 "
                        f"({type(exc).__name__}: {err_brief})"
                    )
                    continue

                if used_cache_control and any(
                    tok in err_lower
                    for tok in ("cache_control", "cachecontrol", "requestcachecontrol")
                ):
                    disable_cache_control = True
                    print(
                        f"      [Cache] {stage} cache_control 미지원 감지 -> 기본 호출로 즉시 폴백 "
                        f"({type(exc).__name__}: {err_brief})"
                    )
                    continue

                is_quota = _is_quota_or_rate_error(exc)
                is_timeout = _is_timeout_error(exc)
                is_503 = _is_transient_503_error(exc)

                # 무료 경량 대체 모델 1회 시도가 실패한 경우 -> 원래 모델로 유료 우회(가능 시) 또는 중단
                if tier == "free" and active_model != model:
                    if self.has_paid_fallback:
                        msg = (
                            f"[{group}] {stage} 무료 대체 모델({active_model})도 실패 "
                            f"({type(exc).__name__}: {err_brief}) -> 이번 호출만 유료({model}) 1회 우회"
                        )
                        self.failover_events.append(msg)
                        print(f"      [FAILOVER-ONCE] {msg}")
                        override_tier_once = "paid"
                        continue
                    break

                if tier == "free" and is_quota:
                    # 일일 한도(RPD) 소진이거나 이미 1회 RPM 대기를 거쳤다면
                    if _is_hard_daily_quota_error(exc) or rpm_waited_on_free:
                        if alt_free_model and not free_fallback_model_tried:
                            free_fallback_model_tried = True
                            print(
                                f"      [FREE-ALT] {stage} 무료 {model} 할당량 초과 ({err_brief}) -> "
                                f"유료 전환 전 무료 {alt_free_model}($0) 1회 우선 시도..."
                            )
                            override_tier_once = "free"
                            override_model_once = alt_free_model
                            continue
                        if self.has_paid_fallback:
                            self.switch_group_to_paid(model, reason=err_brief)
                            continue
                    # 일시적 분당 제한(RPM) 가능성: 1회만 짧게 대기 후 재시도, 다시 막히면 대체/유료 전환
                    if self.has_paid_fallback or (alt_free_model and not free_fallback_model_tried):
                        rpm_waited_on_free = True
                        print(
                            f"      [WARN] {stage} 무료 티어 속도 제한(429, {elapsed:.1f}s: {err_brief}) -> "
                            "22초 대기 후 재시도 (재발 시 대체/유료 전환)..."
                        )
                        time.sleep(22)
                        continue

                if tier == "free" and is_timeout and self.has_paid_fallback:
                    # 이미 180초를 대기했으므로 무료 티어에서 또 3분을 낭비하지 않고 즉시 유료로 전환
                    self.switch_group_to_paid(
                        model,
                        reason=f"무료 티어 타임아웃 ({type(exc).__name__}, {elapsed:.1f}s)",
                    )
                    continue

                if tier == "free" and is_503 and (self.has_paid_fallback or (alt_free_model and not free_fallback_model_tried)):
                    is_fast_503 = elapsed < FAST_503_THRESHOLD_SEC
                    if is_fast_503:
                        consecutive_fast_503 += 1
                    else:
                        consecutive_fast_503 = 0

                    # 최근 3분 내 fast-fail 503 우회 이력이 있고 이번 무료 프로브도 즉시(0.2~1.5s) 거부되면
                    # 추가 재시도로 일일 무료 한도(20 RPD)를 태우지 않고 즉시 우회합니다.
                    fast_fail_exhausted = (
                        (in_fast_503_cooldown and is_fast_503)
                        or consecutive_fast_503 >= FREE_503_FAST_FAIL_MAX_CONSECUTIVE
                    )

                    if not fast_fail_exhausted and free_503_attempts < len(free_503_waits):
                        wait_s = free_503_waits[free_503_attempts]
                        free_503_attempts += 1
                        print(
                            f"      [WARN] {stage} 무료 티어 일시 과부하 "
                            f"({type(exc).__name__}, {elapsed:.1f}s: {err_brief}) -> "
                            f"{wait_s}초 후 재시도 ({free_503_attempts}/{len(free_503_waits)})..."
                        )
                        time.sleep(wait_s)
                        continue

                    if fast_fail_exhausted:
                        self._group_fast_503_until[group] = time.monotonic() + FREE_503_COOLDOWN_SEC

                    if alt_free_model and not free_fallback_model_tried:
                        free_fallback_model_tried = True
                        reason_tag = "즉시 503 지속" if fast_fail_exhausted else "503 지속"
                        print(
                            f"      [FREE-ALT] {stage} 무료 {model} {reason_tag} "
                            f"({elapsed:.1f}s: {err_brief}) -> "
                            f"유료 우회 전 무료 {alt_free_model}($0) 1회 우선 시도..."
                        )
                        override_tier_once = "free"
                        override_model_once = alt_free_model
                        continue

                    # 백오프 또는 fast-fail 감지 후에도 무료 서버 과부하가 지속되면 이번 호출 1회만 유료로 우회하고 다음 단계는 다시 무료 우선
                    reason_detail = (
                        f"즉시 503({elapsed:.1f}s) 반복"
                        if fast_fail_exhausted
                        else f"503({elapsed:.1f}s) 지속"
                    )
                    msg = (
                        f"[{group}] {stage} 무료 티어 {reason_detail} ({err_brief}) -> "
                        "이번 호출만 유료 1회 우회"
                    )
                    self.failover_events.append(msg)
                    print(f"      [FAILOVER-ONCE] {msg}")
                    override_tier_once = "paid"
                    continue

                if generic_retry_count < max_retries:
                    generic_retry_count += 1
                    wait_sec = (25 * generic_retry_count) if is_quota else (5 * generic_retry_count)
                    if tier == "paid" and self.active_tier_for(model) != "paid":
                        override_tier_once = "paid"
                    print(
                        f"      [WARN] {stage} [{tier}] failed (attempt {generic_retry_count}/{max_retries}, {elapsed:.1f}s): "
                        f"{type(exc).__name__}: {exc}. Retrying in {wait_sec}s..."
                    )
                    time.sleep(wait_sec)
                else:
                    break

        raise RuntimeError(f"{stage} 호출 실패: {last_exc}")

    def create_decision(
        self,
        *,
        input: Any,
        questions: dict[str, dict[str, Any]],
        stage: str,
        model: str = DEFAULT_DECISION_MODEL,
        usage_tracker: RunUsageTracker | None = None,
        max_retries: int = 2,
    ) -> tuple[Any, str]:
        """
        client.decisions.create(...)를 호출하며:
        - `decision` 그룹은 기본적으로 유료 키를 우선 사용합니다(mode='free' 또는 GEMINI_DECISION_TIER=free 제외).
        - 무료 키로 호출 중 할당량/503/타임아웃이 발생하고 유료 폴백이 가능하면 즉시 유료 키로 전환합니다.
        반환: (decision_response, actual_tier)
        """
        group = _model_group(model)
        last_exc: Exception | None = None
        generic_retry_count = 0
        max_total_attempts = max(max_retries + 4, 6)

        for _ in range(1, max_total_attempts):
            tier = self.active_tier_for(model)
            client = self._get_client(tier)
            decisions_api = getattr(client, "decisions", None)
            if decisions_api is None:
                raise RuntimeError("google-genai 클라이언트에 decisions API가 없습니다(google-genai>=3.2.0 필요).")

            started_at = time.monotonic()
            try:
                result = decisions_api.create(
                    model=model,
                    input=input,
                    questions=questions,
                )
                self._last_call_tier[group] = tier
                if usage_tracker is not None:
                    usage_tracker.add_decision(result, stage=stage, model=model, tier=tier)
                return result, tier
            except Exception as exc:
                last_exc = exc
                elapsed = time.monotonic() - started_at
                err_brief = _format_exc_brief(exc)

                is_quota = _is_quota_or_rate_error(exc)
                is_timeout = _is_timeout_error(exc)
                is_503 = _is_transient_503_error(exc)

                if tier == "free" and (is_quota or is_timeout or is_503) and self.has_paid_fallback:
                    if self.switch_group_to_paid(model, reason=err_brief):
                        if usage_tracker is not None:
                            usage_tracker.fallback_to_paid = True
                        continue

                if generic_retry_count < max_retries:
                    generic_retry_count += 1
                    wait_sec = 3 * generic_retry_count
                    print(
                        f"      [WARN] {stage} [{tier}] decision failed "
                        f"(attempt {generic_retry_count}/{max_retries}, {elapsed:.1f}s): "
                        f"{type(exc).__name__}: {err_brief}. Retrying in {wait_sec}s..."
                    )
                    time.sleep(wait_sec)
                else:
                    break

        raise RuntimeError(f"{stage} Decisions API 호출 실패: {last_exc}")

    def embed_contents(
        self,
        *,
        texts: list[str],
        stage: str,
        model: str = DEFAULT_EMBEDDING_MODEL,
        output_dimensionality: int = DEFAULT_EMBEDDING_DIM,
        batch_size: int = 50,
        usage_tracker: RunUsageTracker | None = None,
        max_retries: int = 2,
    ) -> tuple[list[list[float]], str]:
        """
        client.models.embed_content(...)로 텍스트 목록의 개별 임베딩을 생성합니다.
        - `gemini-embedding-2`는 list[str] 전달 시 단일 벡터로 합산하므로 항목별 types.Content로 감쌉니다.
        - `embedding` 그룹은 무료 키를 우선 사용하며 429/503/타임아웃 시 유료 키로 자동 전환합니다.
        """
        if not texts:
            return [], self.active_tier_for(model)

        sanitized: list[str] = []
        for raw in texts:
            cleaned = (raw or "").strip()[:12_000]
            sanitized.append(cleaned if cleaned else " ")

        group = _model_group(model)
        chunk_size = max(1, int(batch_size))
        all_vectors: list[list[float]] = []
        last_tier = self.active_tier_for(model)

        config = genai_types.EmbedContentConfig(
            output_dimensionality=output_dimensionality
        )

        for start in range(0, len(sanitized), chunk_size):
            batch_texts = sanitized[start : start + chunk_size]
            batch_contents = [
                genai_types.Content(parts=[genai_types.Part(text=t)])
                for t in batch_texts
            ]
            last_exc: Exception | None = None
            generic_retry_count = 0
            max_total_attempts = max(max_retries + 4, 6)
            chunk_done = False

            for _ in range(1, max_total_attempts):
                tier = self.active_tier_for(model)
                client = self._get_client(tier)
                started_at = time.monotonic()
                try:
                    resp = client.models.embed_content(
                        model=model,
                        contents=batch_contents,
                        config=config,
                    )
                    raw_embeddings = getattr(resp, "embeddings", None) or []
                    batch_vecs: list[list[float]] = []
                    for emb in raw_embeddings:
                        vals = getattr(emb, "values", None)
                        if vals is not None:
                            vec = [float(v) for v in vals]
                            norm = math.sqrt(sum(v * v for v in vec))
                            if norm > 0.0:
                                vec = [v / norm for v in vec]
                            batch_vecs.append(vec)
                    if len(batch_vecs) != len(batch_texts):
                        raise RuntimeError(
                            f"임베딩 응답 수 불일치 (요청={len(batch_texts)}, 응답={len(batch_vecs)})"
                        )
                    all_vectors.extend(batch_vecs)
                    last_tier = tier
                    self._last_call_tier[group] = tier
                    if usage_tracker is not None:
                        usage_tracker.add_embedding(
                            resp,
                            stage=stage,
                            model=model,
                            tier=tier,
                            fallback_texts=batch_texts,
                        )
                    chunk_done = True
                    break
                except Exception as exc:
                    last_exc = exc
                    elapsed = time.monotonic() - started_at
                    err_brief = _format_exc_brief(exc)

                    is_quota = _is_quota_or_rate_error(exc)
                    is_timeout = _is_timeout_error(exc)
                    is_503 = _is_transient_503_error(exc)

                    if tier == "free" and (is_quota or is_timeout or is_503) and self.has_paid_fallback:
                        if self.switch_group_to_paid(model, reason=err_brief):
                            if usage_tracker is not None:
                                usage_tracker.fallback_to_paid = True
                            continue

                    if generic_retry_count < max_retries:
                        generic_retry_count += 1
                        wait_sec = 3 * generic_retry_count
                        print(
                            f"      [WARN] {stage} [{tier}] embedding failed "
                            f"(attempt {generic_retry_count}/{max_retries}, {elapsed:.1f}s): "
                            f"{type(exc).__name__}: {err_brief}. Retrying in {wait_sec}s..."
                        )
                        time.sleep(wait_sec)
                    else:
                        break

            if not chunk_done:
                raise RuntimeError(f"{stage} Embedding API 호출 실패: {last_exc}")

        return all_vectors, last_tier
