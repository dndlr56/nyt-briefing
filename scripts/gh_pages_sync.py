"""gh-pages 브랜치를 부분 클론(blob:none + sparse-checkout)으로 빠르게 동기화하고
단일 orphan 커밋으로 안전하게 배포하는 헬퍼 CLI.

- fetch: *.mp3를 제외한 메타데이터/HTML/RSS만 체크아웃해 초기 fetch 용량과 시간을 대폭 줄임.
- publish: 변경된 텍스트/HTML과 신규 MP3만 추가하고, metadata.json에서 제외된 오래된 MP3만
  원격 blob 다운로드 없이 인덱스에서 삭제(`git rm --cached --sparse`)한 뒤 단일 orphan 커밋으로 푸시.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import time
from typing import Any


REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from publishing.store import load_metadata_list  # noqa: E402


BOT_NAME = "github-actions[bot]"
BOT_EMAIL = "41898282+github-actions[bot]@users.noreply.github.com"
_TOKEN_URL_RE = re.compile(r"://[^/@\s]+@")
_RM_CHUNK_SIZE = 100


def _mask_secret(text: str) -> str:
    return _TOKEN_URL_RE.sub("://***@", text or "")


def _remove_dir_force(path: Path) -> None:
    if not path.exists():
        return

    def _on_exc(func: Any, target: str, _exc: BaseException) -> None:
        try:
            os.chmod(target, stat.S_IWRITE | stat.S_IREAD)
            func(target)
        except OSError:
            pass

    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=_on_exc)
    else:
        shutil.rmtree(path, onerror=_on_exc)  # pragma: no cover


def _resolve_repo_url(repo_url: str | None) -> str:
    cleaned = (repo_url or "").strip()
    if cleaned:
        return cleaned
    token = (os.getenv("GITHUB_TOKEN") or "").strip()
    repository = (os.getenv("GITHUB_REPOSITORY") or "").strip()
    if not repository:
        raise RuntimeError(
            "GITHUB_REPOSITORY 환경 변수 또는 --repo-url 인자가 필요합니다."
        )
    if token:
        return f"https://x-access-token:{token}@github.com/{repository}.git"
    return f"https://github.com/{repository}.git"


def _run_git(
    args: list[str],
    *,
    cwd: Path | None = None,
    timeout_seconds: int = 180,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    cmd = ["git", *args]
    display_cmd = " ".join(_mask_secret(part) for part in cmd)
    try:
        result = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd is not None else None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_seconds,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(
            f"git 명령 타임아웃 ({timeout_seconds}s): {display_cmd}"
        ) from exc

    if check and result.returncode != 0:
        stderr = _mask_secret((result.stderr or "").strip())
        stdout = _mask_secret((result.stdout or "").strip())
        detail = stderr or stdout or f"exit={result.returncode}"
        raise RuntimeError(f"git 명령 실패 ({display_cmd}): {detail}")
    return result


def _run_with_retries(
    fn: Any,
    *,
    label: str,
    retries: int = 3,
    base_backoff_seconds: float = 5.0,
) -> Any:
    attempts = max(1, int(retries))
    last_exc: BaseException | None = None
    for attempt in range(1, attempts + 1):
        try:
            return fn(attempt)
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            if attempt >= attempts:
                break
            wait_s = base_backoff_seconds * (2 ** (attempt - 1))
            print(
                f"[WARN] {label} 실패 (시도 {attempt}/{attempts}): "
                f"{_mask_secret(str(exc))} -> {wait_s:.0f}초 후 재시도...",
                flush=True,
            )
            time.sleep(wait_s)
    assert last_exc is not None
    raise last_exc


def fetch_gh_pages(
    repo_url: str,
    work_dir: Path,
    timeout_seconds: int = 180,
    retries: int = 3,
) -> dict[str, Any]:
    """기존 gh-pages 브랜치를 MP3 제외 부분 클론(blob:none + sparse-checkout)으로 가져옵니다."""
    start = time.monotonic()
    ls_res = _run_with_retries(
        lambda _attempt: _run_git(
            ["ls-remote", "--exit-code", "--heads", repo_url, "gh-pages"],
            timeout_seconds=timeout_seconds,
            check=False,
        ),
        label="gh-pages 존재 확인(ls-remote)",
        retries=retries,
    )
    if ls_res.returncode == 2:
        work_dir.mkdir(parents=True, exist_ok=True)
        (work_dir / "episodes").mkdir(parents=True, exist_ok=True)
        (work_dir / "deep").mkdir(parents=True, exist_ok=True)
        elapsed = round(time.monotonic() - start, 2)
        print(
            f"[gh-pages fetch] 원격 gh-pages 브랜치가 아직 없습니다. 빈 작업 디렉터리를 준비했습니다 ({elapsed}s).",
            flush=True,
        )
        return {"branch_existed": False, "checked_out_files": 0, "elapsed_seconds": elapsed}
    if ls_res.returncode != 0:
        detail = _mask_secret((ls_res.stderr or ls_res.stdout or "").strip())
        raise RuntimeError(f"git ls-remote 실패 (exit={ls_res.returncode}): {detail}")

    def _clone_and_checkout(_attempt: int) -> None:
        _remove_dir_force(work_dir)
        work_dir.parent.mkdir(parents=True, exist_ok=True)
        _run_git(
            [
                "clone",
                "--depth=1",
                "--single-branch",
                "--branch",
                "gh-pages",
                "--filter=blob:none",
                "--no-checkout",
                repo_url,
                str(work_dir),
            ],
            timeout_seconds=timeout_seconds,
        )
        _run_git(
            ["-C", str(work_dir), "sparse-checkout", "init", "--no-cone"],
            timeout_seconds=timeout_seconds,
        )
        sparse_file = work_dir / ".git" / "info" / "sparse-checkout"
        sparse_file.parent.mkdir(parents=True, exist_ok=True)
        sparse_file.write_text("/*\n!*.mp3\n", encoding="utf-8")
        _run_git(
            ["-C", str(work_dir), "checkout", "gh-pages"],
            timeout_seconds=timeout_seconds,
        )

    _run_with_retries(
        _clone_and_checkout,
        label="gh-pages sparse clone/checkout",
        retries=retries,
    )

    (work_dir / "episodes").mkdir(parents=True, exist_ok=True)
    (work_dir / "deep").mkdir(parents=True, exist_ok=True)

    checked_out_files = sum(
        1
        for p in work_dir.rglob("*")
        if p.is_file() and ".git" not in p.relative_to(work_dir).parts
    )
    elapsed = round(time.monotonic() - start, 2)
    print(
        f"[gh-pages fetch] sparse 체크아웃 완료: {checked_out_files}개 파일 ({elapsed}s, MP3 제외)",
        flush=True,
    )
    return {
        "branch_existed": True,
        "checked_out_files": checked_out_files,
        "elapsed_seconds": elapsed,
    }


def _collect_pruned_mp3_paths(work_dir: Path, scope: str) -> list[str]:
    ls_res = _run_git(
        ["-C", str(work_dir), "ls-files", "-z", "*.mp3"],
        timeout_seconds=60,
    )
    tracked_mp3s = [p for p in ls_res.stdout.split("\0") if p]
    if not tracked_mp3s:
        return []

    to_remove: list[str] = []
    if scope in ("morning", "all"):
        meta_path = work_dir / "episodes" / "metadata.json"
        if meta_path.exists():
            active_morning = {
                f"episodes/{(ep.get('mp3_filename') or '').strip()}"
                for ep in load_metadata_list(meta_path)
                if isinstance(ep, dict) and (ep.get("mp3_filename") or "").strip()
            }
            for rel in tracked_mp3s:
                if rel.startswith("episodes/") and "/" not in rel[len("episodes/") :]:
                    if rel not in active_morning:
                        to_remove.append(rel)

    if scope in ("deep", "all"):
        meta_path = work_dir / "deep" / "episodes" / "metadata.json"
        if meta_path.exists():
            active_deep = {
                f"deep/episodes/{(ep.get('mp3_filename') or '').strip()}"
                for ep in load_metadata_list(meta_path)
                if isinstance(ep, dict) and (ep.get("mp3_filename") or "").strip()
            }
            for rel in tracked_mp3s:
                if rel.startswith("deep/episodes/") and "/" not in rel[len("deep/episodes/") :]:
                    if rel not in active_deep:
                        to_remove.append(rel)

    return sorted(set(to_remove))


def publish_gh_pages(
    work_dir: Path,
    repo_url: str,
    scope: str,
    commit_message: str,
    *,
    require_file: str | None = None,
    rebuild_unified_root_base_url: str | None = None,
    timeout_seconds: int = 180,
    retries: int = 3,
) -> dict[str, Any]:
    """work_dir 변경사항을 단일 orphan 커밋으로 만들어 gh-pages에 강제 푸시합니다."""
    if scope not in ("morning", "deep", "all"):
        raise ValueError(f"지원하지 않는 scope: {scope}")

    if require_file:
        req_path = work_dir / require_file
        if not req_path.exists():
            print(
                f"[gh-pages publish] 필수 파일 없음({require_file}); 배포를 건너뜁니다.",
                flush=True,
            )
            return {"published": False, "reason": "missing_required_file"}

    start = time.monotonic()
    if rebuild_unified_root_base_url:
        from podcast_feed import rebuild_unified_root_feed

        unified_path = rebuild_unified_root_feed(work_dir, rebuild_unified_root_base_url)
        print(f"[gh-pages publish] 통합 RSS 재생성 완료: {unified_path}", flush=True)

    (work_dir / ".nojekyll").touch()

    removed_mp3s: list[str] = []
    if (work_dir / ".git").exists():
        _run_git(["-C", str(work_dir), "config", "user.name", BOT_NAME])
        _run_git(["-C", str(work_dir), "config", "user.email", BOT_EMAIL])
        _run_git(["-C", str(work_dir), "add", "-A", "--sparse"], timeout_seconds=timeout_seconds)

        removed_mp3s = _collect_pruned_mp3_paths(work_dir, scope)
        for i in range(0, len(removed_mp3s), _RM_CHUNK_SIZE):
            chunk = removed_mp3s[i : i + _RM_CHUNK_SIZE]
            _run_git(
                ["-C", str(work_dir), "rm", "--cached", "--sparse", "--", *chunk],
                timeout_seconds=timeout_seconds,
            )

        # 부분 클론에서 git status 호출 시 promisor blob lazy-fetch가 유발될 수 있으므로
        # write-tree + commit-tree로 단일 orphan 커밋을 직접 생성합니다.
        tree_sha = _run_git(["-C", str(work_dir), "write-tree"]).stdout.strip()
        commit_sha = _run_git(
            ["-C", str(work_dir), "commit-tree", tree_sha, "-m", commit_message]
        ).stdout.strip()
        _run_with_retries(
            lambda _attempt: _run_git(
                ["-C", str(work_dir), "push", "--force", repo_url, f"{commit_sha}:refs/heads/gh-pages"],
                timeout_seconds=timeout_seconds,
            ),
            label="gh-pages orphan push",
            retries=retries,
        )
        mode = "sparse_orphan"
    else:
        _run_git(["-C", str(work_dir), "init", "-b", "gh-pages"])
        _run_git(["-C", str(work_dir), "config", "user.name", BOT_NAME])
        _run_git(["-C", str(work_dir), "config", "user.email", BOT_EMAIL])
        _run_git(["-C", str(work_dir), "add", "-A"], timeout_seconds=timeout_seconds)
        _run_git(["-C", str(work_dir), "commit", "-m", commit_message])
        commit_sha = _run_git(["-C", str(work_dir), "rev-parse", "HEAD"]).stdout.strip()
        _run_git(["-C", str(work_dir), "remote", "add", "origin", repo_url])
        _run_with_retries(
            lambda _attempt: _run_git(
                ["-C", str(work_dir), "push", "--force", "origin", "gh-pages"],
                timeout_seconds=timeout_seconds,
            ),
            label="gh-pages initial push",
            retries=retries,
        )
        mode = "initial"

    elapsed = round(time.monotonic() - start, 2)
    print(
        f"[gh-pages publish] 배포 완료 (mode={mode}, removed_mp3={len(removed_mp3s)}, commit={commit_sha[:10]}, {elapsed}s)",
        flush=True,
    )
    return {
        "published": True,
        "mode": mode,
        "commit": commit_sha,
        "removed_mp3s": removed_mp3s,
        "elapsed_seconds": elapsed,
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="gh-pages sparse sync 헬퍼")
    sub = parser.add_subparsers(dest="command", required=True)

    p_fetch = sub.add_parser("fetch", help="기존 gh-pages를 MP3 제외 sparse 클론")
    p_fetch.add_argument("--work-dir", type=Path, required=True)
    p_fetch.add_argument("--repo-url", default=None)
    p_fetch.add_argument("--timeout", type=int, default=180)
    p_fetch.add_argument("--retries", type=int, default=3)

    p_pub = sub.add_parser("publish", help="gh-pages 단일 orphan 커밋 배포")
    p_pub.add_argument("--work-dir", type=Path, required=True)
    p_pub.add_argument("--repo-url", default=None)
    p_pub.add_argument("--scope", choices=["morning", "deep", "all"], required=True)
    p_pub.add_argument("--commit-message", required=True)
    p_pub.add_argument("--require-file", default=None)
    p_pub.add_argument("--rebuild-unified-root-base-url", default=None)
    p_pub.add_argument("--timeout", type=int, default=180)
    p_pub.add_argument("--retries", type=int, default=3)

    return parser


def main() -> int:
    args = _build_parser().parse_args()
    repo_url = _resolve_repo_url(args.repo_url)
    if args.command == "fetch":
        fetch_gh_pages(
            repo_url=repo_url,
            work_dir=args.work_dir,
            timeout_seconds=args.timeout,
            retries=args.retries,
        )
        return 0
    if args.command == "publish":
        publish_gh_pages(
            work_dir=args.work_dir,
            repo_url=repo_url,
            scope=args.scope,
            commit_message=args.commit_message,
            require_file=args.require_file,
            rebuild_unified_root_base_url=args.rebuild_unified_root_base_url,
            timeout_seconds=args.timeout,
            retries=args.retries,
        )
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
