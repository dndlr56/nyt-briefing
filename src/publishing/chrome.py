"""모닝·Deep Dive 웹 아카이브 및 아티클 페이지가 공유하는 에디토리얼 스타일/스크립트/배너."""

from __future__ import annotations

import html
import re


SHARED_FONTS_HEAD = (
    '<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin />'
    '<link rel="preconnect" href="https://fonts.googleapis.com" />'
    '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />'
    '<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css" />'
    '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Serif+KR:wght@400;600&display=swap" />'
)

THEME_INIT_SCRIPT = """<script>
(function(){
  try {
    var saved = localStorage.getItem('briefing-color-mode');
    if (saved === 'dark' || saved === 'light') {
      document.documentElement.setAttribute('data-color-mode', saved);
    }
  } catch (e) {}
})();
</script>"""

SHARED_EDITORIAL_CSS = """
    :root {
      --surface-page: #F5F7FA;
      --surface-sheet: #FFFFFF;
      --surface-subtle: #EDF1F6;
      --ink-primary: #0F172A;
      --ink-secondary: #334155;
      --ink-muted: #64748B;
      --accent: #1E40AF;
      --accent-hover: #1E3A8A;
      --accent-soft: #EBF2FF;
      --speaker-alt: #0F766E;
      --border: #D8E0EA;
      --border-strong: #BAC6D6;
      --font-sans: "Pretendard Variable", Pretendard, -apple-system, BlinkMacSystemFont, "Noto Sans KR", "Malgun Gothic", sans-serif;
      --font-serif: "Noto Serif KR", Georgia, serif;
    }
    @media (prefers-color-scheme: dark) {
      :root:not([data-color-mode="light"]) {
        --surface-page: #0B1018;
        --surface-sheet: #121A26;
        --surface-subtle: #1A2434;
        --ink-primary: #E6EDF6;
        --ink-secondary: #B4C2D4;
        --ink-muted: #7C8FA6;
        --accent: #7FB3FF;
        --accent-hover: #A5C8FF;
        --accent-soft: #172742;
        --speaker-alt: #5EEAD4;
        --border: #233044;
        --border-strong: #33455F;
      }
    }
    :root[data-color-mode="dark"] {
      --surface-page: #0B1018;
      --surface-sheet: #121A26;
      --surface-subtle: #1A2434;
      --ink-primary: #E6EDF6;
      --ink-secondary: #B4C2D4;
      --ink-muted: #7C8FA6;
      --accent: #7FB3FF;
      --accent-hover: #A5C8FF;
      --accent-soft: #172742;
      --speaker-alt: #5EEAD4;
      --border: #233044;
      --border-strong: #33455F;
    }
    * { box-sizing: border-box; }
    html { scroll-behavior: smooth; }
    @media (prefers-reduced-motion: reduce) { html { scroll-behavior: auto; } }
    body {
      margin: 0;
      font-family: var(--font-sans);
      background: var(--surface-page);
      color: var(--ink-primary);
      line-height: 1.78;
      word-break: keep-all;
      overflow-wrap: break-word;
      -webkit-font-smoothing: antialiased;
    }
    a { color: var(--accent); text-decoration: none; }
    a:hover { color: var(--accent-hover); text-decoration: underline; }
    a:focus-visible, button:focus-visible, input:focus-visible, summary:focus-visible {
      outline: 2px solid var(--accent);
      outline-offset: 2px;
    }
    .masthead {
      border-bottom: 1px solid var(--border);
      background: var(--surface-sheet);
    }
    .masthead-inner {
      max-width: 1080px;
      margin: 0 auto;
      padding: 0.85rem 1.25rem;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.75rem;
    }
    .channel-tabs {
      display: inline-flex;
      align-items: center;
      gap: 0.35rem;
      background: var(--surface-subtle);
      padding: 0.25rem;
      border-radius: 8px;
      border: 1px solid var(--border);
    }
    .channel-tab {
      padding: 0.38rem 0.8rem;
      border-radius: 6px;
      font-size: 0.86rem;
      font-weight: 600;
      color: var(--ink-secondary);
      text-decoration: none;
    }
    .channel-tab:hover { color: var(--ink-primary); text-decoration: none; }
    .channel-tab.active {
      background: var(--surface-sheet);
      color: var(--accent);
      box-shadow: 0 1px 2px rgba(15, 23, 42, 0.06);
    }
    .masthead-tools {
      display: flex;
      align-items: center;
      gap: 0.5rem;
    }
    .tool-btn {
      border: 1px solid var(--border);
      background: var(--surface-sheet);
      color: var(--ink-secondary);
      font-family: inherit;
      font-size: 0.82rem;
      font-weight: 500;
      padding: 0.36rem 0.72rem;
      border-radius: 6px;
      cursor: pointer;
    }
    .tool-btn:hover { border-color: var(--border-strong); color: var(--ink-primary); }
    .app-banner {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.85rem 1.25rem;
      background: var(--surface-sheet);
      border: 1px solid var(--border-strong);
      border-left: 3.5px solid var(--accent);
      border-radius: 10px;
      padding: 1rem 1.2rem;
      margin-bottom: 1.35rem;
    }
    .app-banner-body { flex: 1 1 320px; min-width: 0; }
    .app-banner-eyebrow {
      display: inline-block;
      font-size: 0.72rem;
      font-weight: 700;
      letter-spacing: 0.04em;
      color: var(--accent);
      background: var(--accent-soft);
      padding: 0.14rem 0.48rem;
      border-radius: 4px;
      margin-bottom: 0.35rem;
    }
    .app-banner-title {
      margin: 0 0 0.25rem;
      font-size: 0.98rem;
      font-weight: 700;
      color: var(--ink-primary);
      letter-spacing: -0.01em;
    }
    .app-banner-desc {
      margin: 0;
      font-size: 0.85rem;
      color: var(--ink-secondary);
      line-height: 1.55;
    }
    .app-download-btn {
      display: inline-flex;
      align-items: center;
      gap: 0.4rem;
      white-space: nowrap;
      background: var(--accent);
      color: #FFFFFF;
      font-size: 0.85rem;
      font-weight: 600;
      padding: 0.52rem 0.95rem;
      border-radius: 7px;
      text-decoration: none;
      transition: opacity 120ms ease;
    }
    .app-download-btn:hover { opacity: 0.9; text-decoration: none; }
    @media (prefers-color-scheme: dark) {
      :root:not([data-color-mode="light"]) .app-download-btn { color: #0B1018; }
    }
    :root[data-color-mode="dark"] .app-download-btn { color: #0B1018; }
    @media (max-width: 600px) {
      .app-download-btn { width: 100%; justify-content: center; }
    }
"""

SHARED_UI_SCRIPT = """<script>
(function(){
  var modeBtn = document.getElementById('color-mode-btn');
  if (modeBtn) {
    modeBtn.addEventListener('click', function(){
      var root = document.documentElement;
      var current = root.getAttribute('data-color-mode');
      var isDark = current ? current === 'dark' : window.matchMedia('(prefers-color-scheme: dark)').matches;
      var next = isDark ? 'light' : 'dark';
      root.setAttribute('data-color-mode', next);
      try { localStorage.setItem('briefing-color-mode', next); } catch (e) {}
    });
  }
  document.querySelectorAll('[data-copy-rss]').forEach(function(btn){
    btn.addEventListener('click', function(){
      var url = btn.getAttribute('data-copy-rss');
      if (!url || !navigator.clipboard) return;
      var orig = btn.textContent;
      navigator.clipboard.writeText(url).then(function(){
        btn.textContent = 'RSS 주소 복사됨';
        setTimeout(function(){ btn.textContent = orig; }, 1800);
      });
    });
  });
  document.querySelectorAll('[data-speed]').forEach(function(btn){
    btn.addEventListener('click', function(){
      var rate = parseFloat(btn.getAttribute('data-speed') || '1');
      var container = btn.closest('.audio-deck') || document;
      var audio = container.querySelector('audio');
      if (audio) audio.playbackRate = rate;
      container.querySelectorAll('[data-speed]').forEach(function(b){
        b.classList.toggle('active', b === btn);
      });
    });
  });
})();
</script>"""

DEFAULT_ANDROID_RELEASES_URL = "https://github.com/dndlr56/nyt-briefing/releases/latest"


def resolve_android_releases_url(base_url: str) -> str:
    """GitHub Pages URL로부터 저장소의 Releases(latest) URL을 추론합니다."""
    m = re.match(r"^https?://([^./]+)\.github\.io/([^/]+)", (base_url or "").strip())
    if m:
        owner, repo = m.group(1), m.group(2)
        return f"https://github.com/{owner}/{repo}/releases/latest"
    return DEFAULT_ANDROID_RELEASES_URL


def render_android_app_banner_html(base_url: str) -> str:
    """웹 아카이브 상단에 노출할 Briefing Android 앱 안내 및 APK 다운로드 배너 HTML."""
    esc = html.escape
    releases_url = resolve_android_releases_url(base_url)
    return (
        '<aside class="app-banner" aria-label="Android 앱 안내">'
        '<div class="app-banner-body">'
        '<span class="app-banner-eyebrow">ANDROID APP</span>'
        '<p class="app-banner-title">전용 Android 앱 ‘Briefing’으로 더 편하게 들어보세요</p>'
        '<p class="app-banner-desc">'
        '모닝 브리핑과 Deep Dive를 한 앱에서 — 백그라운드 재생, 오디오 대본 실시간 팔로업, 오프라인 저장, 새 브리핑 알림을 지원합니다.'
        '</p>'
        '</div>'
        f'<a class="app-download-btn" href="{esc(releases_url, quote=True)}" '
        'target="_blank" rel="noopener noreferrer">APK 다운로드 (GitHub Releases) →</a>'
        '</aside>'
    )
