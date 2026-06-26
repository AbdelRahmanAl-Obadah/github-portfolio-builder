"""
Report Generator
================
Produces an HTML portfolio dashboard summarizing all processed projects.
"""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from jinja2 import Environment, BaseLoader

from src.models import ProcessingResult, UploadStatus


REPORT_TEMPLATE = """\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>GitHub Portfolio Report</title>
<style>
  :root {
    --bg: #0d1117;
    --surface: #161b22;
    --border: #30363d;
    --text: #e6edf3;
    --muted: #8b949e;
    --green: #3fb950;
    --red: #f85149;
    --yellow: #d29922;
    --blue: #58a6ff;
    --purple: #bc8cff;
    --accent: #238636;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: var(--bg); color: var(--text); font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, monospace; line-height: 1.6; }
  
  header {
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    padding: 24px 32px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    position: sticky;
    top: 0;
    z-index: 100;
  }
  header h1 { font-size: 1.4rem; font-weight: 700; color: var(--blue); }
  header .meta { font-size: 0.8rem; color: var(--muted); }
  
  .stats-bar {
    display: flex;
    gap: 24px;
    padding: 20px 32px;
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    flex-wrap: wrap;
  }
  .stat { text-align: center; }
  .stat-value { font-size: 2rem; font-weight: 700; }
  .stat-label { font-size: 0.75rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; }
  .stat.success .stat-value { color: var(--green); }
  .stat.failed .stat-value { color: var(--red); }
  .stat.skipped .stat-value { color: var(--yellow); }
  .stat.total .stat-value { color: var(--blue); }
  
  main { padding: 24px 32px; max-width: 1600px; margin: 0 auto; }
  
  .filters {
    display: flex;
    gap: 12px;
    margin-bottom: 20px;
    flex-wrap: wrap;
    align-items: center;
  }
  .filter-btn {
    padding: 6px 14px;
    border: 1px solid var(--border);
    border-radius: 6px;
    background: var(--surface);
    color: var(--muted);
    cursor: pointer;
    font-size: 0.8rem;
    transition: all 0.15s;
  }
  .filter-btn:hover, .filter-btn.active { border-color: var(--blue); color: var(--blue); }
  .search-input {
    padding: 6px 12px;
    border: 1px solid var(--border);
    border-radius: 6px;
    background: var(--surface);
    color: var(--text);
    font-size: 0.85rem;
    width: 220px;
  }
  .search-input:focus { outline: none; border-color: var(--blue); }

  table { width: 100%; border-collapse: collapse; font-size: 0.85rem; }
  th {
    text-align: left;
    padding: 10px 14px;
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--muted);
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    position: sticky;
    top: 73px;
  }
  td {
    padding: 12px 14px;
    border-bottom: 1px solid var(--border);
    vertical-align: middle;
  }
  tr:hover td { background: rgba(88,166,255,0.04); }
  
  .badge {
    display: inline-block;
    padding: 2px 8px;
    border-radius: 12px;
    font-size: 0.72rem;
    font-weight: 600;
  }
  .badge.success { background: rgba(63,185,80,0.15); color: var(--green); }
  .badge.failed { background: rgba(248,81,73,0.15); color: var(--red); }
  .badge.skipped { background: rgba(210,153,34,0.15); color: var(--yellow); }
  .badge.pending { background: rgba(139,148,158,0.15); color: var(--muted); }
  
  .lang-badge {
    display: inline-block;
    padding: 2px 8px;
    border-radius: 4px;
    font-size: 0.72rem;
    background: rgba(188,140,255,0.1);
    color: var(--purple);
    font-family: monospace;
  }
  
  .repo-link {
    color: var(--blue);
    text-decoration: none;
    font-weight: 500;
  }
  .repo-link:hover { text-decoration: underline; }
  
  .name-cell { font-weight: 600; color: var(--text); }
  .summary-cell { color: var(--muted); font-size: 0.8rem; max-width: 300px; }
  .error-cell { color: var(--red); font-size: 0.75rem; font-family: monospace; max-width: 200px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .time-cell { color: var(--muted); font-family: monospace; font-size: 0.78rem; }
  
  .icon { font-size: 0.9rem; }
  
  footer {
    text-align: center;
    padding: 32px;
    color: var(--muted);
    font-size: 0.78rem;
    border-top: 1px solid var(--border);
    margin-top: 40px;
  }
  
  .no-results { text-align: center; padding: 40px; color: var(--muted); display: none; }
</style>
</head>
<body>

<header>
  <div>
    <h1>🚀 GitHub Portfolio Builder</h1>
    <div class="meta">Generated {{ generated_at }} &nbsp;·&nbsp; {{ username }}</div>
  </div>
  <div class="meta">{{ total }} projects &nbsp;·&nbsp; {{ elapsed }}</div>
</header>

<div class="stats-bar">
  <div class="stat total">
    <div class="stat-value">{{ total }}</div>
    <div class="stat-label">Total</div>
  </div>
  <div class="stat success">
    <div class="stat-value">{{ success_count }}</div>
    <div class="stat-label">Uploaded</div>
  </div>
  <div class="stat skipped">
    <div class="stat-value">{{ skipped_count }}</div>
    <div class="stat-label">Skipped</div>
  </div>
  <div class="stat failed">
    <div class="stat-value">{{ failed_count }}</div>
    <div class="stat-label">Failed</div>
  </div>
  <div class="stat" style="margin-left: auto;">
    <div class="stat-value" style="color: var(--text); font-size: 1.1rem;">{{ languages }}</div>
    <div class="stat-label">Languages</div>
  </div>
</div>

<main>
  <div class="filters">
    <input type="text" class="search-input" placeholder="🔍 Search projects..." oninput="filterTable()" id="searchInput">
    <button class="filter-btn active" onclick="setFilter('all', this)">All</button>
    <button class="filter-btn" onclick="setFilter('success', this)">✅ Uploaded</button>
    <button class="filter-btn" onclick="setFilter('skipped', this)">⏭ Skipped</button>
    <button class="filter-btn" onclick="setFilter('failed', this)">❌ Failed</button>
  </div>

  <table id="resultsTable">
    <thead>
      <tr>
        <th>#</th>
        <th>Project</th>
        <th>Language</th>
        <th>Framework</th>
        <th>Status</th>
        <th>README</th>
        <th>License</th>
        <th>GitHub</th>
        <th>Time</th>
        <th>Summary / Error</th>
      </tr>
    </thead>
    <tbody>
    {% for r in results %}
    <tr data-status="{{ r.status.value }}" data-name="{{ r.project_name | lower }}">
      <td style="color: var(--muted);">{{ loop.index }}</td>
      <td class="name-cell">{{ r.project_name }}</td>
      <td><span class="lang-badge">{{ r.primary_language or '—' }}</span></td>
      <td style="color: var(--muted); font-size: 0.8rem;">{{ r.framework or '—' }}</td>
      <td>
        <span class="badge {{ r.status.value }}">
          {% if r.status.value == 'success' %}✅ uploaded
          {% elif r.status.value == 'skipped' %}⏭ skipped
          {% elif r.status.value == 'failed' %}❌ failed
          {% else %}⏳ {{ r.status.value }}
          {% endif %}
        </span>
      </td>
      <td>{% if r.readme_generated %}<span style="color: var(--green);">✅</span>{% else %}<span style="color: var(--muted);">—</span>{% endif %}</td>
      <td>{% if r.license_added %}<span style="color: var(--green);">✅</span>{% else %}<span style="color: var(--muted);">—</span>{% endif %}</td>
      <td>
        {% if r.github_url %}
          <a href="{{ r.github_url }}" target="_blank" class="repo-link">{{ r.repo_name }}</a>
        {% else %}—{% endif %}
      </td>
      <td class="time-cell">{{ "%.1f"|format(r.elapsed_seconds) }}s</td>
      <td>
        {% if r.errors %}
          <span class="error-cell" title="{{ r.errors | join(', ') }}">{{ r.errors[0][:80] }}</span>
        {% elif r.ai_summary %}
          <span class="summary-cell" title="{{ r.ai_summary }}">{{ r.ai_summary[:100] }}…</span>
        {% else %}—{% endif %}
      </td>
    </tr>
    {% endfor %}
    </tbody>
  </table>
  <div class="no-results" id="noResults">No projects match your filter.</div>
</main>

<footer>
  Generated by <strong>GitHub Portfolio Builder</strong> &nbsp;·&nbsp; {{ generated_at }}
</footer>

<script>
let currentFilter = 'all';

function setFilter(status, btn) {
  currentFilter = status;
  document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  filterTable();
}

function filterTable() {
  const search = document.getElementById('searchInput').value.toLowerCase();
  const rows = document.querySelectorAll('#resultsTable tbody tr');
  let visible = 0;
  rows.forEach(row => {
    const matchesStatus = currentFilter === 'all' || row.dataset.status === currentFilter;
    const matchesSearch = !search || row.dataset.name.includes(search) ||
      row.textContent.toLowerCase().includes(search);
    const show = matchesStatus && matchesSearch;
    row.style.display = show ? '' : 'none';
    if (show) visible++;
  });
  document.getElementById('noResults').style.display = visible === 0 ? 'block' : 'none';
}
</script>

</body>
</html>
"""


class ReportGenerator:
    """Generates an HTML portfolio dashboard from processing results.

    Args:
        config_username: GitHub username for display.
        logger: Logger instance.
    """

    def __init__(
        self,
        config_username: str = "",
        logger: Optional[logging.Logger] = None,
    ) -> None:
        self.username = config_username
        self.logger = logger or logging.getLogger("portfolio_builder.report")
        self._env = Environment(loader=BaseLoader())

    def generate(
        self,
        results: List[ProcessingResult],
        output_path: Path,
        elapsed_seconds: float = 0.0,
    ) -> Path:
        """Render and write the HTML report.

        Args:
            results: List of processing results to display.
            output_path: Where to write the HTML file.
            elapsed_seconds: Total pipeline elapsed time.

        Returns:
            Path to the written report file.
        """
        template = self._env.from_string(REPORT_TEMPLATE)

        success_count = sum(1 for r in results if r.status == UploadStatus.SUCCESS)
        failed_count = sum(1 for r in results if r.status == UploadStatus.FAILED)
        skipped_count = sum(1 for r in results if r.status == UploadStatus.SKIPPED)

        # Unique languages
        langs = sorted({r.primary_language for r in results if r.primary_language})
        lang_display = ", ".join(langs[:8])
        if len(langs) > 8:
            lang_display += f" +{len(langs) - 8}"

        # Format elapsed
        if elapsed_seconds < 60:
            elapsed_str = f"{elapsed_seconds:.1f}s"
        else:
            mins = int(elapsed_seconds // 60)
            secs = int(elapsed_seconds % 60)
            elapsed_str = f"{mins}m {secs}s"

        html = template.render(
            results=results,
            total=len(results),
            success_count=success_count,
            failed_count=failed_count,
            skipped_count=skipped_count,
            languages=lang_display,
            username=self.username or "Portfolio",
            generated_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
            elapsed=elapsed_str,
        )

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(html, encoding="utf-8")

        self.logger.info(f"Report written to {output_path}")
        return output_path
