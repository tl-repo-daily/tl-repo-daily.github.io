#!/usr/bin/env python3
"""Build the static GitHub Pages archive from README.md.

README.md stays the single source of truth. Run this after adding a daily
row, then commit README.md and docs/ together.
"""
from __future__ import annotations

import html
import re
import shutil
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DOCS = ROOT / "docs"

LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^)]+)\)")


def split_row(line: str) -> list[str]:
    parts, current, escaped = [], [], False
    for char in line.strip().strip("|"):
        if escaped:
            current.append(char)
            escaped = False
        elif char == "\\":
            escaped = True
        elif char == "|":
            parts.append("".join(current).strip())
            current = []
        else:
            current.append(char)
    parts.append("".join(current).strip())
    return parts


def parse_projects() -> list[dict[str, str]]:
    month = ""
    projects = []
    for line in README.read_text(encoding="utf-8").splitlines():
        if line.startswith("## ") and re.search(r"\d{4}$", line.strip()):
            month = line[3:].strip()
            continue
        if not month or not line.startswith("| ") or line.startswith("| Date") or line.startswith("|---"):
            continue
        cells = split_row(line)
        if len(cells) != 4:
            raise ValueError(f"Unexpected archive row ({len(cells)} cells): {line[:120]}")
        date, repo_cell, description, post_cell = cells
        repo = LINK_RE.search(repo_cell)
        post = LINK_RE.search(post_cell)
        if not repo or not post:
            raise ValueError(f"Missing link in archive row: {line[:120]}")
        full_name = repo.group(1)
        owner, _, name = full_name.partition("/")
        projects.append({
            "month": month,
            "date": date,
            "full_name": full_name,
            "owner": owner,
            "name": name or full_name,
            "github": repo.group(2),
            "description": description,
            "instagram": post.group(2),
        })
    if not projects:
        raise ValueError("No projects parsed from README.md")
    if len({p['full_name'].lower() for p in projects}) != len(projects):
        raise ValueError("Duplicate repository in README.md")
    return projects


def esc(value: str) -> str:
    return html.escape(value, quote=True)

CATEGORIES = {
    "AI Agents": """pierridotite/mobile-agent-testers wrong-nebula/forma cathrynlavery/diagram-design
      elementalsouls/Claude-BugHunter mvanhorn/last30days-skill heydamir/unslop pingdotgg/t3code
      obra/superpowers elie222/rakazo HKUDS/CLI-Anything 0xMassi/webclaw persiyanov/herdr-reviewr
      milind-soni/OpenMausBot homeassistant-ai/ha-mcp meta/astryx anthropics/claude-quickstarts
      garrytan/gbrain vercel-labs/agent-browser""".split(),
    "Rust & Systems": """erkamyaman/rust-anything anefzaoui/misterdownloadmanager EL4CTEO/fast-anything
      Zagitta/gpu-unlock ruvnet/RuView ghostty-org/ghostty restic/restic""".split(),
    "Self-Hosted": """miniflux/v2 binwiederhier/ntfy navidrome/navidrome go-gitea/gitea
      syncthing/syncthing caddyserver/caddy actualbudget/actual paperless-ngx/paperless-ngx
      dani-garcia/vaultwarden""".split(),
    "Dev Tools": """vladkens/twscrape coldteadotai/pr-lens afnanenayet/diffsitter dandavison/delta
      gohugoio/hugo atuinsh/atuin usebruno/bruno""".split(),
    "Privacy & Media": """Gathin23/cleanyourtv zhouxiaoka/autoclip gary23w/f-ck_data_brokers
      betterleaks/betterleaks""".split(),
}
CATEGORY_BY_REPO = {repo.lower(): cat for cat, repos in CATEGORIES.items() for repo in repos}
STATS_RE = re.compile(r"\s\(([\d,]+ stars · [^)]+)\)$")


def enrich(project: dict[str, str]) -> dict[str, str]:
    text = f"{project['full_name']} {project['description']}".lower()
    category = CATEGORY_BY_REPO.get(project["full_name"].lower())
    if not category:
        if any(w in text for w in ("agent", "llm", "mcp", "claude", "ai ")):
            category = "AI Agents"
        elif any(w in text for w in ("rust", "gpu", "kernel", "terminal")):
            category = "Rust & Systems"
        elif any(w in text for w in ("self-hosted", "self hosted", "host yourself")):
            category = "Self-Hosted"
        elif any(w in text for w in ("privacy", "video", "media", "secret")):
            category = "Privacy & Media"
        else:
            category = "Dev Tools"
    project["category"] = category
    match = STATS_RE.search(project["description"])
    project["stats"] = match.group(1).replace(" stars", " ★") if match else ""
    if match:
        project["description"] = project["description"][:match.start()]
    return project


def row(project: dict[str, str]) -> str:
    search = " ".join(project[k] for k in
                      ("full_name", "description", "date", "month", "category", "stats")).lower()
    stats = f'<p class="stats">{esc(project["stats"])}</p>' if project["stats"] else ""
    return f'''<article class="row" data-category="{esc(project['category'])}" data-repo="{esc(project['full_name'])}" data-search="{esc(search)}">
  <time>{esc(project['date'])}</time>
  <button class="star" type="button" aria-label="Save {esc(project['full_name'])}" aria-pressed="false">☆</button>
  <div class="repo"><a href="{esc(project['github'])}">{esc(project['full_name'])}</a>{stats}<span class="tag">{esc(project['category'])}</span></div>
  <p class="description">{esc(project['description'])}</p>
  <a class="post" href="{esc(project['instagram'])}">Instagram ↗</a>
</article>'''


def build() -> None:
    projects = [enrich(p) for p in parse_projects()]
    latest = projects[0]
    months = list(dict.fromkeys(p["month"] for p in projects))
    counts = Counter(p["category"] for p in projects)
    DOCS.mkdir(exist_ok=True)
    (DOCS / "assets").mkdir(exist_ok=True)
    shutil.copy2(ROOT / "assets" / "mascot.png", DOCS / "assets" / "mascot.png")
    (DOCS / ".nojekyll").write_text("", encoding="utf-8")

    filters = [f'<button class="filter active" data-filter="">All <b>{len(projects)}</b></button>']
    filters += [f'<button class="filter" data-filter="{esc(c)}">{esc(c)} <b>{counts[c]}</b></button>'
                for c in CATEGORIES if counts[c]]
    filters.append('<button class="filter" data-filter="__saved">Saved <span class="gold">★</span> <b id="saved-count">0</b></button>')
    latest_chips = "".join(
        f'<a href="{esc(p["github"])}">{esc(p["name"])}</a>' for p in projects[:7])
    sections = []
    for month in months:
        items = [p for p in projects if p["month"] == month]
        sections.append(f'''<section class="month" data-month="{esc(month)}">
<h2>{esc(month)} <span>— {len(items)} projects</span></h2>
{chr(10).join(row(p) for p in items)}
</section>''')
    latest_date = f"{latest['date']}, {latest['month'].split()[-1]}"

    page = f'''<!doctype html>
<html lang="en" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>tl.repo.daily — Daily Highlights</title>
<meta name="description" content="One open-source repository a day, curated for builders. AI agents, developer tools, self-hosted infrastructure, and local ML systems.">
<link rel="icon" href="assets/mascot.png">
<style>
:root{{--bg:#101318;--surface:#171b22;--surface2:#1b2029;--cream:#f1eee5;--muted:#a6abb5;--faint:#747c89;--line:#2a303b;--green:#8fe6a8;--green2:#3ed97e;--gold:#f2cf7e;--ink:#0b1710}}
html[data-theme=light]{{--bg:#f4f1e8;--surface:#fffdf7;--surface2:#ece7da;--cream:#1c2028;--muted:#555d69;--faint:#7a818c;--line:#d8d0bf;--green:#177a43;--green2:#58c985;--gold:#9a6a00;--ink:#07130c}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--cream);font:15px/1.5 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}}
a{{color:inherit}} .wrap{{width:min(1180px,100% - 40px);margin:auto}}
header{{display:flex;align-items:center;justify-content:space-between;gap:24px;padding:24px 0;border-bottom:1px solid var(--line)}}
.identity{{display:flex;align-items:center;gap:13px;min-width:0}} .identity img{{width:48px;height:48px;object-fit:cover;border-radius:12px;border:1px solid var(--line)}}
.identity strong{{display:block;font-size:19px;letter-spacing:-.02em}} .identity span{{display:block;color:var(--muted);font-size:12px}}
nav{{display:flex;align-items:center;gap:22px;font-size:13px;white-space:nowrap}} nav a{{text-decoration:none;color:var(--muted)}} nav a:hover{{color:var(--cream)}}
#theme{{border:1px solid var(--line);background:transparent;color:var(--muted);border-radius:999px;padding:5px 11px;cursor:pointer}}
.hero{{padding:58px 0 38px}} h1{{font:600 clamp(34px,5vw,54px)/1.08 Georgia,"Times New Roman",serif;letter-spacing:-.025em;margin:0 0 16px;max-width:980px}}
.hero p{{color:var(--muted);font-size:17px;margin:0 0 7px}} .hero .save-line{{color:var(--green);font-size:14px}}
.controls{{display:flex;align-items:center;gap:8px;flex-wrap:wrap;padding:12px 0}}
.search{{position:relative;flex:1 1 310px;max-width:430px}} .search input{{width:100%;height:38px;border:1px solid var(--line);border-radius:9px;background:var(--surface);color:var(--cream);padding:0 38px 0 36px;font:inherit;font-size:13px}}
.search:before{{content:"⌕";position:absolute;left:13px;top:5px;color:var(--faint);font-size:19px}} kbd{{position:absolute;right:9px;top:8px;border:1px solid var(--line);border-radius:5px;padding:0 6px;color:var(--faint);font-size:11px}}
.filter{{height:34px;border:1px solid var(--line);background:var(--surface);color:var(--cream);border-radius:999px;padding:0 13px;cursor:pointer;font:inherit;font-size:12px}}
.filter b{{color:var(--faint);font-weight:500;margin-left:4px}} .filter.active{{background:var(--green);border-color:var(--green);color:var(--ink);font-weight:700}} .filter.active b{{color:var(--ink)}} .gold{{color:var(--gold)}}
.latest{{display:flex;align-items:center;gap:7px;flex-wrap:wrap;color:var(--muted);font-size:12px;padding:8px 0 26px}}
.latest a{{text-decoration:none;border:1px solid var(--line);background:var(--surface);border-radius:6px;padding:3px 8px;color:var(--muted)}} .latest a:hover{{color:var(--gold);border-color:var(--gold)}}
.month{{border:1px solid var(--line);border-radius:13px;overflow:hidden;margin:0 0 24px;background:var(--surface)}}
.month h2{{font-size:14px;margin:0;padding:15px 18px;background:var(--surface2);border-bottom:1px solid var(--line)}} .month h2 span{{color:var(--muted);font-weight:500}}
.row{{display:grid;grid-template-columns:62px 28px 285px minmax(0,1fr) 88px;gap:14px;align-items:start;padding:17px 18px;border-bottom:1px solid var(--line)}}
.row:last-child{{border-bottom:0}} .row[hidden],.month[hidden]{{display:none}} time{{color:var(--muted);font-size:12px;padding-top:2px;white-space:nowrap}}
.star{{border:0;background:none;color:var(--muted);font-size:19px;line-height:1;cursor:pointer;padding:0}} .star.saved{{color:var(--gold)}}
.repo>a{{color:var(--gold);font-weight:700;text-decoration:none;overflow-wrap:anywhere}} .repo>a:hover{{text-decoration:underline}}
.stats{{color:var(--muted);font-size:11px;margin:3px 0 7px}} .tag{{display:inline-block;color:var(--green);border:1px solid color-mix(in srgb,var(--green) 35%,transparent);border-radius:999px;padding:1px 8px;font-size:10px;margin-top:5px}}
.description{{margin:0;color:var(--muted);font-size:13px;line-height:1.55}} .post{{color:var(--green);font-size:12px;text-decoration:none;white-space:nowrap;text-align:right}}
.empty{{display:none;text-align:center;color:var(--muted);border:1px dashed var(--line);border-radius:13px;padding:38px;margin-bottom:30px}}
footer{{display:flex;justify-content:space-between;gap:20px;color:var(--faint);font-size:12px;border-top:1px solid var(--line);padding:24px 0 40px}} footer a{{color:var(--gold)}}
button:focus-visible,a:focus-visible,input:focus-visible{{outline:2px solid var(--gold);outline-offset:2px}}
@media(max-width:850px){{.row{{grid-template-columns:54px 26px minmax(0,1fr) 80px}} .description{{grid-column:3/5}} .post{{grid-column:4;grid-row:1}}}}
@media(max-width:600px){{.wrap{{width:calc(100% - 24px)}} header{{align-items:flex-start}} nav{{gap:12px}} nav a:first-child{{display:none}} .hero{{padding:38px 0 26px}} .search{{max-width:none;flex-basis:100%}} .row{{grid-template-columns:48px 24px minmax(0,1fr);gap:10px;padding:16px 14px}} .description{{grid-column:3}} .post{{grid-column:3;grid-row:auto;text-align:left}} footer{{flex-direction:column}}}}
</style>
</head>
<body><div class="wrap">
<header>
  <div class="identity"><img src="assets/mascot.png" alt="tl.repo.daily mascot"><div><strong>tl.repo.daily</strong><span>{len(projects)} repositories archived · {esc(latest_date)}</span></div></div>
  <nav><a href="https://www.instagram.com/tl.repo.daily/">◎ @tl.repo.daily</a><a href="https://github.com/tl-repo-daily/tl.repo.daily">GitHub Archive ↗</a><button id="theme" type="button">Dark</button></nav>
</header>
<main>
  <section class="hero">
    <h1>One open-source repository a day, curated for builders.</h1>
    <p>AI agents, developer tools, self-hosted infrastructure, and local ML systems.</p>
    <p class="save-line">Star the ones you will actually use — saved locally.</p>
  </section>
  <div class="controls">
    <label class="search"><input id="search" type="search" placeholder="Filter by repository, tool, or problem…" autocomplete="off"><kbd>/</kbd></label>
    {''.join(filters)}
  </div>
  <div class="latest"><span>Latest 7:</span>{latest_chips}</div>
  {''.join(sections)}
  <p class="empty" id="empty">No repository matches that filter yet.</p>
</main>
<footer><span>Human-curated. One useful repo at a time.</span><span><a href="https://www.instagram.com/tl.repo.daily/">Instagram</a> · <a href="https://github.com/tl-repo-daily/tl.repo.daily">Archive source</a></span></footer>
</div>
<script>
const rows=[...document.querySelectorAll('.row')],sections=[...document.querySelectorAll('.month')],search=document.querySelector('#search'),empty=document.querySelector('#empty');
let active='',saved=new Set(JSON.parse(localStorage.getItem('tl-repo-saved')||'[]'));
function paintStars(){{for(const r of rows){{const on=saved.has(r.dataset.repo),b=r.querySelector('.star');b.textContent=on?'★':'☆';b.classList.toggle('saved',on);b.setAttribute('aria-pressed',on)}}document.querySelector('#saved-count').textContent=saved.size}}
function filter(){{const q=search.value.trim().toLowerCase();let shown=0;for(const r of rows){{const ok=(!q||r.dataset.search.includes(q))&&(!active||(active==='__saved'?saved.has(r.dataset.repo):r.dataset.category===active));r.hidden=!ok;if(ok)shown++}}for(const s of sections)s.hidden=![...s.querySelectorAll('.row')].some(r=>!r.hidden);empty.style.display=shown?'none':'block'}}
for(const r of rows)r.querySelector('.star').addEventListener('click',()=>{{saved.has(r.dataset.repo)?saved.delete(r.dataset.repo):saved.add(r.dataset.repo);localStorage.setItem('tl-repo-saved',JSON.stringify([...saved]));paintStars();filter()}});
for(const b of document.querySelectorAll('.filter'))b.addEventListener('click',()=>{{active=b.dataset.filter;document.querySelectorAll('.filter').forEach(x=>x.classList.toggle('active',x===b));filter()}});
search.addEventListener('input',filter);document.addEventListener('keydown',e=>{{if(e.key==='/'&&document.activeElement!==search){{e.preventDefault();search.focus()}}}});
const theme=document.querySelector('#theme');function setTheme(t){{document.documentElement.dataset.theme=t;theme.textContent=t==='dark'?'Dark':'Light';localStorage.setItem('tl-repo-theme',t)}}
setTheme(localStorage.getItem('tl-repo-theme')||'dark');theme.addEventListener('click',()=>setTheme(document.documentElement.dataset.theme==='dark'?'light':'dark'));
paintStars();filter();
</script></body></html>
'''
    (DOCS / "index.html").write_text(page, encoding="utf-8")
    print(f"Built docs/index.html with {len(projects)} projects; latest {latest['full_name']}; categories {dict(counts)}")


if __name__ == "__main__":
    build()
