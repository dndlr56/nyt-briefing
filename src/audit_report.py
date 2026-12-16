"""Decisions API 및 Embedding API 판별 이력을 JSON/Markdown 감사 리포트로 저장합니다 (추가 토큰 0)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _md_cell(val: Any, limit: int = 80) -> str:
    text = " ".join(str(val or "").replace("|", "/").split())
    if len(text) > limit:
        return text[: limit - 3].rstrip() + "..."
    return text


def _fmt_opt(val: Any, fmt: str = ".2f") -> str:
    if val is None or val == "":
        return "-"
    try:
        return format(float(val), fmt)
    except (TypeError, ValueError):
        return str(val)


def _fmt_pair_opt(a: Any, b: Any, fmt: str = ".2f") -> str:
    return f"{_fmt_opt(a, fmt)}/{_fmt_opt(b, fmt)}"


def _median_opt(vals: list[float]) -> float | None:
    if not vals:
        return None
    s = sorted(vals)
    mid = len(s) // 2
    if len(s) % 2 == 1:
        return s[mid]
    return (s[mid - 1] + s[mid]) / 2.0


def _write_json(path: Path, payload: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return path


def write_morning_audit_files(
    output_dir: Path,
    date_slug: str,
    audit: dict[str, Any],
) -> tuple[Path, Path]:
    """모닝 브리핑 Decision/Embedding 감사 리포트(.json + .md)를 저장합니다."""
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = _write_json(output_dir / f"decision_audit_{date_slug}.json", audit)
    md_path = output_dir / f"decision_audit_{date_slug}.md"

    prefilter = audit.get("prefilter") or {}
    selection = audit.get("selection") or {}
    thresholds = selection.get("thresholds") or {}
    pass1 = selection.get("pass1_candidates") or []
    embed = selection.get("pass2_embedding") or {}
    same_dups = selection.get("pass2_same_day_dups") or []
    cross_reps = selection.get("pass2_cross_day_repeats") or []
    final_selected = selection.get("final_selected") or []
    excluded_urls = prefilter.get("excluded_by_recent_urls") or []

    noise_drops = [c for c in pass1 if c.get("final_status") == "dropped_noise"]
    boundary_drops = [
        c
        for c in pass1
        if str(c.get("final_status") or "").startswith("dropped_")
        and c.get("final_status") != "dropped_noise"
    ]
    noise_drops_sorted = sorted(
        noise_drops, key=lambda c: float(c.get("rel_score") or 0.0), reverse=True
    )

    max_per_source = thresholds.get("max_per_source")
    max_per_source_label = "unlimited" if max_per_source is None else str(max_per_source)

    lines: list[str] = [
        f"# Morning Briefing Decision & Embedding Audit ({date_slug})",
        "",
        "## 1. Run Summary",
        f"- Engine / Model: `{selection.get('engine', '-')}` (`{selection.get('model', '-')}`)",
        f"- Raw Candidates Fetched ({audit.get('hours', '-')}h): **{prefilter.get('fetched_total', 0)}**",
        f"- Recent URL Pre-filter: covered URLs={prefilter.get('covered_urls_count', 0)}, excluded={len(excluded_urls)}",
        f"- Pass 1 Evaluated Pool: **{selection.get('input_pool_count', 0)}** (total passed={selection.get('total_candidates_passed', 0)})",
        f"- Pass 1 Noise Drops (`n_i >= {thresholds.get('noise_max', 0.72)}`): **{len(noise_drops)}**",
        (
            f"- Pass 2 Embedding Mode: `{embed.get('mode', '-')}` "
            f"(same-day threshold=`{embed.get('threshold', '-')}`, sent_pairs={embed.get('sent_pairs_count', 0)}, "
            f"repeat threshold=`{embed.get('repeat_threshold', '-')}`, repeat_pairs={embed.get('sent_repeat_pairs_count', 0)})"
        ),
        f"- Max Per Source: `{max_per_source_label}`",
        f"- Pass 2 Triggered Drops: same-day dup={sum(1 for d in same_dups if d.get('triggered'))}, cross-day repeat={sum(1 for r in cross_reps if r.get('triggered'))}",
        f"- Final Selected Count: **{len(final_selected)}**",
    ]
    if selection.get("pass2_error"):
        lines.append(f"- Pass 2 Error: `{selection['pass2_error']}`")
    if selection.get("decision_fallback_error"):
        lines.append(f"- Decision Fallback Error: `{selection['decision_fallback_error']}`")
    if pass1:
        imp_vals = [float(c["rel_score"]) for c in pass1 if c.get("rel_score") is not None]
        conf_vals = [float(c["rel_conf"]) for c in pass1 if c.get("rel_conf") is not None]
        noise_vals = [float(c["noise_prob"]) for c in pass1 if c.get("noise_prob") is not None]
        noise_max = float(thresholds.get("noise_max", 0.72))
        cal_parts: list[str] = []
        if imp_vals:
            cal_parts.append(
                f"Imp(s)={min(imp_vals):.2f}/{_fmt_opt(_median_opt(imp_vals))}/{max(imp_vals):.2f} (min/med/max)"
            )
        if conf_vals:
            cal_parts.append(
                f"Conf(s)={min(conf_vals):.2f}/{_fmt_opt(_median_opt(conf_vals))} (min/med)"
            )
        if noise_vals:
            lt_001 = sum(1 for v in noise_vals if v < 0.01)
            gt_099 = sum(1 for v in noise_vals if v > 0.99)
            borderline = sum(1 for v in noise_vals if 0.50 <= v < noise_max)
            cal_parts.append(
                f"Noise(n) <0.01={lt_001}, >0.99={gt_099}, borderline[0.50,{noise_max:.2f})={borderline}"
            )
        if cal_parts:
            lines.append(f"- Calibration Distribution: {'; '.join(cal_parts)}")

    if excluded_urls:
        lines.extend(["", "### Pre-filter Excluded by Recent URLs", ""])
        for item in excluded_urls:
            lines.append(
                f"- [{_md_cell(item.get('source'), 20)}] {_md_cell(item.get('title'), 95)}"
            )

    lines.extend(["", "## 2. Final Selected Articles", ""])
    if final_selected:
        lines.extend(
            [
                "| # | Source | Category | Rank | Imp(s) | Conf(s) | Noise(n) | Title |",
                "|---:|---|---|---:|---:|---:|---:|---|",
            ]
        )
        for row in final_selected:
            lines.append(
                f"| {row.get('order', '')} | {_md_cell(row.get('source'), 16)} | "
                f"{_md_cell(row.get('cat_kr'), 14)} | {_fmt_opt(row.get('rank_score'))} | "
                f"{_fmt_opt(row.get('rel_score'))} | {_fmt_opt(row.get('rel_conf'))} | "
                f"{_fmt_opt(row.get('noise_prob'))} | {_md_cell(row.get('title'), 90)} |"
            )
    else:
        lines.append("_No selected articles recorded._")

    lines.extend(["", "## 3. Pass 2 Same-Day Duplicate Evaluation", ""])
    triggered_dups = [d for d in same_dups if d.get("triggered")]
    other_dups = [d for d in same_dups if not d.get("triggered")][:10]
    shown_dups = triggered_dups + other_dups
    if shown_dups:
        lines.extend(
            [
                "| Status | Pair | Sim | Kw | DupProb | Kept (i) | Dropped/Compared (j) |",
                "|---|---|---:|:---:|---:|---|---|",
            ]
        )
        for d in shown_dups:
            status = (
                "DROPPED"
                if d.get("triggered")
                else ("skipped" if d.get("skipped_already_dropped") else "kept")
            )
            lines.append(
                f"| {status} | {int(d.get('i', 0)) + 1}-{int(d.get('j', 0)) + 1} | "
                f"{_fmt_opt(d.get('embed_sim'), '.3f')} | {'Y' if d.get('shared_kw') else 'N'} | "
                f"{_fmt_opt(d.get('dup_prob'), '.2f')} | "
                f"[{_md_cell(d.get('source_i'), 12)}] {_md_cell(d.get('title_i'), 48)} | "
                f"[{_md_cell(d.get('source_j'), 12)}] {_md_cell(d.get('title_j'), 48)} |"
            )
    else:
        lines.append("_No candidate pairs triggered Pass 2 duplicate evaluation._")

    near_misses = embed.get("near_miss_pairs") or []
    if near_misses:
        lines.extend(["", "### Embedding Near-Misses (0.50 <= sim < threshold)", ""])
        lines.extend(
            [
                "| Pair | Sim | Article A | Article B |",
                "|---|---:|---|---|",
            ]
        )
        for nm in near_misses:
            lines.append(
                f"| {int(nm.get('i', 0)) + 1}-{int(nm.get('j', 0)) + 1} | {_fmt_opt(nm.get('sim'), '.3f')} | "
                f"[{_md_cell(nm.get('source_i'), 12)}] {_md_cell(nm.get('title_i'), 50)} | "
                f"[{_md_cell(nm.get('source_j'), 12)}] {_md_cell(nm.get('title_j'), 50)} |"
            )

    lines.extend(["", "## 4. Pass 2 Cross-Day Repeat Evaluation", ""])
    triggered_reps = [r for r in cross_reps if r.get("triggered")]
    top_reps = triggered_reps + [r for r in cross_reps if not r.get("triggered")][:10]
    if top_reps:
        lines.extend(
            [
                "| Status | Pos | Match | Sim | Kw | RepProb | Today Article | Matched Recent Story |",
                "|---|---:|---|---:|:---:|---:|---|---|",
            ]
        )
        for r in top_reps:
            status = (
                "DROPPED"
                if r.get("triggered")
                else ("skipped" if r.get("skipped_already_dropped") else "kept")
            )
            match_label = f"P{r['p_idx']}" if r.get("p_idx") is not None else "-"
            kw_cell = "Y" if r.get("shared_kw") else ("N" if "shared_kw" in r else "-")
            today_story = f"[{_md_cell(r.get('source'), 12)}] {_md_cell(r.get('title'), 48)}"
            matched_story = (
                f"[{_md_cell(r.get('matched_source'), 12)}] {_md_cell(r.get('matched_title'), 48)}"
                if r.get("matched_title")
                else "-"
            )
            lines.append(
                f"| {status} | {int(r.get('pos', 0)) + 1} | {match_label} | "
                f"{_fmt_opt(r.get('embed_sim'), '.3f')} | {kw_cell} | "
                f"{_fmt_opt(r.get('rep_prob'), '.2f')} | {today_story} | {matched_story} |"
            )
    else:
        lines.append("_No cross-day repeat evaluation recorded._")

    lines.extend(["", "## 5. Pass 1 Boundary & Drops", ""])
    if boundary_drops:
        lines.extend(
            [
                "### Shortlist / Rank / Cap / Dedup Drops (Top 10)",
                "",
                "| Rank | Status | Imp(s) | Conf(s) | Noise(n) | Source | Title | Detail |",
                "|---:|---|---:|---:|---:|---|---|---|",
            ]
        )
        for c in boundary_drops[:10]:
            lines.append(
                f"| {c.get('rank', '')} | `{c.get('final_status', '')}` | "
                f"{_fmt_opt(c.get('rel_score'))} | {_fmt_opt(c.get('rel_conf'))} | "
                f"{_fmt_opt(c.get('noise_prob'))} | "
                f"{_md_cell(c.get('source'), 14)} | {_md_cell(c.get('title'), 65)} | "
                f"{_md_cell(c.get('drop_detail'), 40)} |"
            )

    if noise_drops_sorted:
        lines.extend(
            [
                "",
                "### Top Noise-Dropped Articles (Sorted by Importance)",
                "",
                "| Rank | Imp(s) | Noise(n) | Source | Category | Title |",
                "|---:|---:|---:|---|---|---|",
            ]
        )
        for c in noise_drops_sorted[:10]:
            lines.append(
                f"| {c.get('rank', '')} | {_fmt_opt(c.get('rel_score'))} | "
                f"{_fmt_opt(c.get('noise_prob'))} | {_md_cell(c.get('source'), 14)} | "
                f"{_md_cell(c.get('cat_kr'), 14)} | {_md_cell(c.get('title'), 75)} |"
            )

    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return json_path, md_path


def write_deep_dive_audit_files(
    output_dir: Path,
    date_slug: str,
    theme_id: str,
    audit: dict[str, Any],
) -> tuple[Path, Path]:
    """Deep Dive Decision/Embedding 감사 리포트(.json + .md)를 저장합니다."""
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = _write_json(
        output_dir / f"decision_audit_{date_slug}_{theme_id}.json", audit
    )
    md_path = output_dir / f"decision_audit_{date_slug}_{theme_id}.md"

    prescreen = audit.get("prescreen") or {}
    counts = prescreen.get("counts") or {}
    hist = prescreen.get("history_embedding") or {}
    scored = prescreen.get("scored_candidates") or []
    curator = audit.get("curator_decision") or {}
    gates = audit.get("doc_quality_gates") or []
    final_docs = audit.get("final_selected_docs") or []

    pick_by_idx: dict[int, str] = {}
    for p in curator.get("picks") or []:
        if isinstance(p, dict) and p.get("candidate_index"):
            pick_by_idx[int(p["candidate_index"])] = "PICK"
    for rank, bp in enumerate(curator.get("backup_picks") or [], start=2):
        if isinstance(bp, dict) and bp.get("candidate_index"):
            idx = int(bp["candidate_index"])
            pick_by_idx.setdefault(idx, f"BACKUP#{rank}")

    top_pool = [c for c in scored if c.get("selected_for_curator_pool")]
    boundary_rows = [
        c
        for c in scored
        if not c.get("selected_for_curator_pool") and not c.get("excluded_by_exc")
    ][:15]
    exc_drops = sorted(
        [c for c in scored if c.get("excluded_by_exc")],
        key=lambda c: float(c.get("fit_score") or 0.0) + float(c.get("dep_score") or 0.0),
        reverse=True,
    )[:10]

    exact_matches = hist.get("exact_matches") or []
    embed_evals = hist.get("embedding_evaluations") or []
    fatigue_evals = [
        e
        for e in embed_evals
        if e.get("classification") in ("mirror", "fatigue", "cleared_by_decision")
    ]
    clear_evals = [e for e in embed_evals if e.get("classification") == "clear"][:10]
    cleared_count = sum(
        1 for e in embed_evals if e.get("classification") == "cleared_by_decision"
    )

    lines: list[str] = [
        f"# Deep Dive Decision & Embedding Audit ({date_slug} / {theme_id})",
        "",
        "## 1. Run Summary",
        f"- Prescreen Engine / Model: `{prescreen.get('engine', '-')}` (`{prescreen.get('model', '-')}`)",
        f"- Raw Collected: **{counts.get('raw_candidates', audit.get('raw_candidates_count', 0))}** | Covered URLs Known: **{audit.get('covered_urls_count', 0)}** | After URL Filter: **{counts.get('after_covered_url_filter', '-')}**",
        f"- History Embeddings: entries={hist.get('history_entry_count', 0)}, vectors={hist.get('vector_entry_count', 0)}, mirrors_excluded={counts.get('mirrors_excluded', 0)}, fatigue_penalized={sum(1 for e in embed_evals if e.get('classification') == 'fatigue')}, cleared_by_decision={cleared_count}",
        f"- Screened Pool: **{counts.get('screened', 0)}** -> Selected Curator Pool: **{counts.get('selected_pool', 0)}**",
        f"- Curator Mode: `{curator.get('mode', '-')}` | Sub-subject: `{curator.get('sub_subject_kr', '-')}`",
        f"- Final Selected Docs ({len(final_docs)}): "
        + (", ".join(_md_cell(d.get("title"), 60) for d in final_docs) or "-"),
    ]
    if prescreen.get("fallback_reason"):
        lines.append(f"- Prescreen Fallback Reason: `{prescreen['fallback_reason']}`")
    if hist.get("error"):
        lines.append(f"- History Embedding Error: `{hist['error']}`")
    if hist.get("fatigue_decision_error"):
        lines.append(f"- History Fatigue Decision Error: `{hist['fatigue_decision_error']}`")
    if scored:
        fit_vals = [float(c["fit_score"]) for c in scored if c.get("fit_score") is not None]
        dep_vals = [float(c["dep_score"]) for c in scored if c.get("dep_score") is not None]
        fit_confs = [float(c["fit_conf"]) for c in scored if c.get("fit_conf") is not None]
        dep_confs = [float(c["dep_conf"]) for c in scored if c.get("dep_conf") is not None]
        exc_vals = [float(c["exc_prob"]) for c in scored if c.get("exc_prob") is not None]
        exc_max = float((prescreen.get("thresholds") or {}).get("exc_max", 0.80))
        cal_parts: list[str] = []
        if fit_vals:
            cal_parts.append(f"Fit={_fmt_opt(_median_opt(fit_vals))}/{max(fit_vals):.2f} (med/max)")
        if dep_vals:
            cal_parts.append(f"Dep={_fmt_opt(_median_opt(dep_vals))}/{max(dep_vals):.2f} (med/max)")
        if fit_confs or dep_confs:
            cal_parts.append(
                f"Conf(F/D)={_fmt_pair_opt(_median_opt(fit_confs), _median_opt(dep_confs))} (med/med)"
            )
        if exc_vals:
            lt_001 = sum(1 for v in exc_vals if v < 0.01)
            gt_099 = sum(1 for v in exc_vals if v > 0.99)
            ge_max = sum(1 for v in exc_vals if v >= exc_max)
            cal_parts.append(
                f"Exc(n) <0.01={lt_001}, >0.99={gt_099}, >={exc_max:.2f}={ge_max}"
            )
        if cal_parts:
            lines.append(f"- Calibration Distribution: {'; '.join(cal_parts)}")

    lines.extend(["", "## 2. History Embedding Evaluation", ""])
    if exact_matches:
        lines.extend(["### Exact / Mirror Matches", ""])
        for m in exact_matches:
            lines.append(
                f"- `{m.get('reason')}` | {_md_cell(m.get('title'), 70)} <- "
                f"{m.get('matched_date')} `{_md_cell(m.get('matched_title'), 55)}`"
            )
        lines.append("")

    shown_evals = fatigue_evals + clear_evals
    if shown_evals:
        lines.extend(
            [
                "| Class | Sim | FatProb | Penalty | DaysAgo | Matched Date | Candidate Title | Matched Title |",
                "|---|---:|---:|---:|---:|---|---|---|",
            ]
        )
        for e in shown_evals:
            lines.append(
                f"| `{e.get('classification')}` | {_fmt_opt(e.get('best_sim'), '.3f')} | "
                f"{_fmt_opt(e.get('decision_fatigue_prob'), '.2f')} | "
                f"{_fmt_opt(e.get('fatigue_penalty'), '.3f')} | {e.get('days_ago') if e.get('days_ago') is not None else '-'} | "
                f"{e.get('matched_date') or '-'} | {_md_cell(e.get('title'), 55)} | "
                f"{_md_cell(e.get('matched_title'), 45)} |"
            )
    elif not exact_matches:
        lines.append("_No history embedding evaluations recorded._")

    lines.extend(["", "## 3. Decision Prescreen Top 20 (Curator Pool)", ""])
    if top_pool:
        lines.extend(
            [
                "| Pool# | Total | Fit | Dep | Conf(F/D) | Exc | Bib | Fatigue | Sim | EdQuota | Curator | Source / WoS | Title |",
                "|---:|---:|---:|---:|:---:|---:|---:|---:|---:|:---:|---|---|---|",
            ]
        )
        for c in top_pool:
            p_idx = c.get("curator_pool_idx")
            curator_tag = pick_by_idx.get(int(p_idx), "-") if p_idx else "-"
            src_label = _md_cell(c.get("source_name"), 20)
            if c.get("wos_badge"):
                src_label += f" ({c['wos_badge']})"
            lines.append(
                f"| {p_idx or '-'} | {_fmt_opt(c.get('total_score'))} | "
                f"{_fmt_opt(c.get('fit_score'), '.1f')} | {_fmt_opt(c.get('dep_score'), '.1f')} | "
                f"{_fmt_pair_opt(c.get('fit_conf'), c.get('dep_conf'))} | "
                f"{_fmt_opt(c.get('exc_prob'))} | {_fmt_opt(c.get('bib_bonus'))} | "
                f"{_fmt_opt(c.get('fatigue_penalty'))} | {_fmt_opt(c.get('history_sim'), '.3f')} | "
                f"{'Y' if c.get('protected_by_editorial_quota') else '-'} | {curator_tag} | "
                f"{src_label} | {_md_cell(c.get('title'), 75)} |"
            )
    else:
        lines.append("_No Decision prescreen scores recorded._")

    lines.extend(["", "## 4. Decision Prescreen Boundary & Exclusions", ""])
    if boundary_rows:
        lines.extend(
            [
                "### Boundary Candidates (Non-Excluded, Outside Pool)",
                "",
                "| Rank | Total | Fit | Dep | Conf(F/D) | Exc | Bib | Source | Title |",
                "|---:|---:|---:|---:|:---:|---:|---:|---|---|",
            ]
        )
        for c in boundary_rows:
            lines.append(
                f"| {c.get('rank')} | {_fmt_opt(c.get('total_score'))} | "
                f"{_fmt_opt(c.get('fit_score'), '.1f')} | {_fmt_opt(c.get('dep_score'), '.1f')} | "
                f"{_fmt_pair_opt(c.get('fit_conf'), c.get('dep_conf'))} | "
                f"{_fmt_opt(c.get('exc_prob'))} | {_fmt_opt(c.get('bib_bonus'))} | "
                f"{_md_cell(c.get('source_name'), 20)} | {_md_cell(c.get('title'), 75)} |"
            )

    if exc_drops:
        lines.extend(
            [
                "",
                "### Top Exclude-Flagged Candidates (`exc >= 0.80`)",
                "",
                "| Rank | Fit | Dep | Exc | Source | Title |",
                "|---:|---:|---:|---:|---|---|",
            ]
        )
        for c in exc_drops:
            lines.append(
                f"| {c.get('rank')} | {_fmt_opt(c.get('fit_score'), '.1f')} | "
                f"{_fmt_opt(c.get('dep_score'), '.1f')} | {_fmt_opt(c.get('exc_prob'))} | "
                f"{_md_cell(c.get('source_name'), 20)} | {_md_cell(c.get('title'), 75)} |"
            )

    lines.extend(["", "## 5. Document Quality Gate", ""])
    if gates:
        lines.extend(
            [
                "| Role | Stage | Passed | SourceType | Chars | Body | Clean | Real | Title | Reason |",
                "|---|---|:---:|---|---:|---:|---:|---:|---|---|",
            ]
        )
        for g in gates:
            lines.append(
                f"| {g.get('role', '-')} | `{g.get('stage', '-')}` | "
                f"{'PASS' if g.get('passed') else 'FAIL'} | {g.get('text_source') or '-'} | "
                f"{g.get('char_count') or 0} | {_fmt_opt(g.get('p_body'))} | "
                f"{_fmt_opt(g.get('p_clean'))} | {_fmt_opt(g.get('p_real'))} | "
                f"{_md_cell(g.get('title'), 55)} | {_md_cell(g.get('reason'), 45)} |"
            )
    else:
        lines.append("_No document quality gate checks recorded._")

    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return json_path, md_path
