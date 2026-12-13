import os
import re
import json
import datetime
import urllib.request
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
USERNAME = os.environ.get("GITHUB_USERNAME", "mahdijafariii")
TOKEN = os.environ.get("GITHUB_TOKEN", "")


def fetch_json(url: str):
    headers = {"User-Agent": "telemetry-updater"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_contributions(username: str):
    req = urllib.request.Request(
        f"https://github.com/users/{username}/contributions",
        headers={"User-Agent": "Mozilla/5.0"}
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        html = resp.read().decode("utf-8")

    cells = re.findall(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"', html)
    if not cells:
        cells = re.findall(r'data-level="(\d)"[^>]*data-date="(\d{4}-\d{2}-\d{2})"', html)
        cells = [(d, l) for l, d in cells]
    cells = sorted(set(cells))
    m = re.search(r'(\d[\d,]*)\s+contributions\s+in\s+the\s+last\s+year', html)
    total_str = m.group(1) if m else "0"
    return total_str, cells


def main():
    user = fetch_json(f"https://api.github.com/users/{USERNAME}")
    repos = fetch_json(f"https://api.github.com/users/{USERNAME}/repos?per_page=100")

    public_repos = int(user.get("public_repos", len(repos)))
    followers = int(user.get("followers", 0))
    total_stars = sum(int(r.get("stargazers_count", 0)) for r in repos)

    # Language bytes across authored public repos
    lang_totals = {}
    for r in repos:
        name = r.get("name", "")
        if not r.get("fork") or name.startswith("sovereign-") or name == "Data-analyze-Code_star":
            l_url = r.get("languages_url")
            if l_url:
                ldata = fetch_json(l_url)
                for k, v in ldata.items():
                    lang_totals[k] = lang_totals.get(k, 0) + int(v)

    total_contribs, cells = fetch_contributions(USERNAME)
    active_days = sum(1 for _, lv in cells if int(lv) > 0)

    # Build 52-week heatmap
    level_colors = {
        "0": "#0c1324",
        "1": "#154e63",
        "2": "#0891b2",
        "3": "#22d3ee",
        "4": "#34d399",
    }
    heatmap_rects = []
    if cells:
        start_dt = datetime.date.fromisoformat(cells[0][0])
        start_dow = (start_dt.weekday() + 1) % 7
        cell_size = 11.5
        gap = 3.2
        grid_x0 = 42
        grid_y0 = 118
        for dt_str, lv in cells:
            dt = datetime.date.fromisoformat(dt_str)
            delta = (dt - start_dt).days + start_dow
            col = delta // 7
            row = delta % 7
            x = grid_x0 + col * (cell_size + gap)
            y = grid_y0 + row * (cell_size + gap)
            col_hex = level_colors.get(lv, "#0c1324")
            stroke = ' stroke="#1e293b" stroke-width="0.6"' if lv == "0" else ""
            heatmap_rects.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell_size:.1f}" height="{cell_size:.1f}" rx="2.5" fill="{col_hex}"{stroke}/>'
            )

    # Top 4 languages + Others ("JS & Web" or "Other")
    palette = {
        "Python": "#38bdf8",
        "TypeScript": "#818cf8",
        "C#": "#a78bfa",
        "Java": "#f59e0b",
        "Go": "#00ADD8",
        "JavaScript": "#34d399",
    }
    sorted_langs = sorted(lang_totals.items(), key=lambda kv: kv[1], reverse=True)
    top_4 = sorted_langs[:4]
    other_bytes = sum(v for _, v in sorted_langs[4:])
    segments = [(k, v, palette.get(k, "#60a5fa")) for k, v in top_4]
    if other_bytes > 0:
        segments.append(("JS &amp; Web", other_bytes, "#34d399"))

    total_b = max(sum(v for _, v, _ in segments), 1)
    bar_x0, bar_w, bar_y = 32, 836, 256
    bar_rects, legend_items = [], []
    cx, lx = float(bar_x0), 32.0
    for name, b, color in segments:
        pct = b / total_b * 100.0
        w = (b / total_b) * bar_w
        bar_rects.append(f'<rect x="{cx:.1f}" y="{bar_y}" width="{max(w - 2, 2):.1f}" height="8" rx="2" fill="{color}"/>')
        cx += w
        clean_name = name.replace("&amp;", "&")
        legend_items.append(
            f'<circle cx="{lx + 4:.1f}" cy="{bar_y + 24}" r="3.5" fill="{color}"/>'
            f'<text x="{lx + 12:.1f}" y="{bar_y + 28}" class="mono" font-size="10.5" fill="#cbd5e1">{name} <tspan fill="#64748b">{pct:.1f}%</tspan></text>'
        )
        lx += len(clean_name) * 6.8 + 72

    telemetry_svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="900" height="314" viewBox="0 0 900 314" role="img" aria-label="GitHub Telemetry Dashboard for Mahdi Jafari">
  <defs>
    <clipPath id="win"><rect x="0.5" y="0.5" width="899" height="313" rx="14"/></clipPath>
    <linearGradient id="topBar" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#38bdf8"/>
      <stop offset="50%" stop-color="#818cf8"/>
      <stop offset="100%" stop-color="#34d399"/>
    </linearGradient>
    <style>
      .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }}
      .sans {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; }}
    </style>
  </defs>
  <g clip-path="url(#win)">
    <rect width="900" height="314" fill="#060913"/>
    <rect x="0" y="0" width="900" height="2.5" fill="url(#topBar)"/>

    <rect x="24" y="20" width="204" height="66" rx="9" fill="#0b1120" stroke="#1e293b"/>
    <text x="38" y="42" class="mono" font-size="10" fill="#38bdf8" letter-spacing="1">CONTRIBUTIONS (12M)</text>
    <text x="38" y="72" class="sans" font-size="24" font-weight="800" fill="#f8fafc">{total_contribs}</text>

    <rect x="240" y="20" width="204" height="66" rx="9" fill="#0b1120" stroke="#1e293b"/>
    <text x="254" y="42" class="mono" font-size="10" fill="#818cf8" letter-spacing="1">PUBLIC REPOSITORIES</text>
    <text x="254" y="72" class="sans" font-size="24" font-weight="800" fill="#f8fafc">{public_repos}</text>

    <rect x="456" y="20" width="204" height="66" rx="9" fill="#0b1120" stroke="#1e293b"/>
    <text x="470" y="42" class="mono" font-size="10" fill="#34d399" letter-spacing="1">GITHUB STARS</text>
    <text x="470" y="72" class="sans" font-size="24" font-weight="800" fill="#f8fafc">{total_stars}</text>

    <rect x="672" y="20" width="204" height="66" rx="9" fill="#0b1120" stroke="#1e293b"/>
    <text x="686" y="42" class="mono" font-size="10" fill="#f59e0b" letter-spacing="1">ACTIVE DAYS (12M)</text>
    <text x="686" y="72" class="sans" font-size="24" font-weight="800" fill="#f8fafc">{active_days}</text>

    <rect x="24" y="98" width="852" height="132" rx="10" fill="#080d1a" stroke="#1e293b"/>
    <text x="42" y="112" class="mono" font-size="9.5" fill="#64748b" letter-spacing="1">52-WEEK CONTRIBUTION ACTIVITY</text>
    <text x="856" y="112" text-anchor="end" class="mono" font-size="9.5" fill="#64748b">LESS → MORE</text>
    {''.join(heatmap_rects)}

    <text x="32" y="247" class="mono" font-size="9.5" fill="#64748b" letter-spacing="1">PUBLIC CODE FOOTPRINT (BY BYTES · PRODUCTION GO &amp; ORG REPOS PRIVATE)</text>
    {''.join(bar_rects)}
    {''.join(legend_items)}
  </g>
  <rect x="0.5" y="0.5" width="899" height="313" rx="14" fill="none" stroke="#1e293b"/>
</svg>
"""
    tel_path = os.path.join(ASSETS, "telemetry.svg")
    with open(tel_path, "w", encoding="utf-8") as f:
        f.write(telemetry_svg)
    ET.parse(tel_path)

    # Also keep matrix.svg bottom bar synced dynamically
    matrix_path = os.path.join(ASSETS, "matrix.svg")
    if os.path.exists(matrix_path):
        with open(matrix_path, "r", encoding="utf-8") as f:
            mtxt = f.read()
        new_line = (
            f'<text x="36" y="173" class="mono" font-size="11" fill="#94a3b8">'
            f'BASE: <tspan fill="#e2e8f0">University of Isfahan</tspan>   ·   '
            f'REPOS: <tspan fill="#38bdf8">{public_repos}</tspan>   ·   '
            f'STARS: <tspan fill="#34d399">{total_stars}</tspan>   ·   '
            f'FOLLOWERS: <tspan fill="#a78bfa">{followers}</tspan></text>'
        )
        mtxt = re.sub(r'<text x="36" y="173".*?</text>', new_line, mtxt, flags=re.DOTALL)
        with open(matrix_path, "w", encoding="utf-8") as f:
            f.write(mtxt)
        ET.parse(matrix_path)

    print(f"Updated telemetry: contribs={total_contribs}, repos={public_repos}, stars={total_stars}, followers={followers}, active_days={active_days}")


if __name__ == "__main__":
    main()
