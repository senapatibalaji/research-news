"""The daily HTML page (one self-contained file)."""

import datetime as dt
import html
import re

from . import __url__
from .text import key_sentence
from .util import long_date, short_date

CSS = """
:root{--bg:#f6f5f1;--card:#fff;--ink:#1c2329;--muted:#5d6974;--line:#e2dfd7;--accent:#0b6a87;--accent-soft:#e2f0f4;
--star:#a86a12;--chip:#eef1f3;--why:#2f6b3f;--warn:#9b3b26}
@media (prefers-color-scheme:dark){:root{--bg:#111518;--card:#1a2025;--ink:#e5e9ec;--muted:#9aa6b0;--line:#2a333a;
--accent:#5fc4e2;--accent-soft:#15323b;--star:#e3ab52;--chip:#242c33;--why:#8fd0a0;--warn:#f08f78}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
.wrap{max-width:920px;margin:0 auto;padding:28px 16px 80px}
a{color:var(--accent);text-decoration:none} a:hover{text-decoration:underline}
header .eyebrow{text-transform:uppercase;letter-spacing:.08em;font-size:12px;color:var(--muted);font-weight:600}
h1{font-size:30px;line-height:1.2;margin:4px 0 6px;font-weight:700}
header .meta{color:var(--muted);margin:0 0 10px}
.days{font-size:14px;color:var(--muted)} .days a{margin-right:10px}
h2{font-size:20px;margin:34px 0 12px}
.brief{background:var(--accent-soft);border-radius:12px;padding:14px 18px;margin-top:22px}
.brief h2{margin:0 0 6px;font-size:16px;text-transform:uppercase;letter-spacing:.06em;color:var(--accent)}
.brief ul{margin:0;padding-left:20px} .brief li{margin:5px 0}
.toolbar{position:sticky;top:0;z-index:5;background:var(--bg);padding:12px 0;display:flex;flex-wrap:wrap;gap:8px;align-items:center;border-bottom:1px solid var(--line)}
.toolbar input[type=search]{flex:1 1 240px;min-width:0;padding:9px 12px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--ink);font:inherit}
.toolbar button{padding:8px 12px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--ink);font:inherit;font-size:14px;cursor:pointer}
.toolbar button.on{background:var(--accent);border-color:var(--accent);color:var(--bg)}
.paper{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin:10px 0}
.paper.top{border-left:4px solid var(--star)}
.pmeta{font-size:13px;color:var(--muted);display:flex;flex-wrap:wrap;gap:4px 10px;align-items:center}
.pmeta .src{font-weight:600;color:var(--ink)}
.match{display:inline-block;width:42px;height:6px;border-radius:3px;background:var(--line);overflow:hidden;vertical-align:middle}
.match i{display:block;height:100%;background:var(--star)}
.paper h3{font-size:17px;line-height:1.35;margin:6px 0 4px;font-weight:600;overflow-wrap:anywhere}
.authors{font-size:13px;color:var(--muted)}
.summary{margin:8px 0 0}
.summary .tag{font-size:11px;color:var(--muted);border:1px solid var(--line);border-radius:4px;padding:0 4px;margin-left:4px;white-space:nowrap}
.why{margin:6px 0 0;color:var(--why);font-size:15px}
.chips{margin-top:8px;display:flex;flex-wrap:wrap;gap:6px}
.chips span{font-size:12px;background:var(--chip);border-radius:999px;padding:2px 9px;color:var(--muted)}
details.abs{margin-top:8px} details.abs summary{cursor:pointer;font-size:13px;color:var(--accent)}
details.abs p{margin:6px 0 0;font-size:14.5px;color:var(--ink)}
details.src{margin:8px 0;border-top:1px solid var(--line)} details.src>summary{cursor:pointer;padding:10px 0;font-weight:600}
details.src>summary .n{color:var(--muted);font-weight:400;font-size:14px;margin-left:6px}
.empty{color:var(--muted);font-style:italic}
footer{margin-top:50px;color:var(--muted);font-size:13px;border-top:1px solid var(--line);padding-top:14px}
footer .warn{color:var(--warn)}
.hidden{display:none!important}
@media (max-width:560px){h1{font-size:24px}.paper{padding:12px}}
"""

JS = """
const q=document.getElementById('q'),papers=[...document.querySelectorAll('.paper')];
let view='all';
function apply(){const t=q.value.trim().toLowerCase().split(/\\s+/).filter(Boolean);
 papers.forEach(p=>{const s=p.dataset.s;const okText=t.every(w=>s.includes(w));const okView=view==='all'||p.classList.contains('top');
  p.classList.toggle('hidden',!(okText&&okView));});
 document.querySelectorAll('details.src').forEach(d=>{const vis=d.querySelectorAll('.paper:not(.hidden)').length;
  d.classList.toggle('hidden',vis===0);d.querySelector('.n').textContent=vis;});
 document.querySelectorAll('section[data-sec]').forEach(s=>{s.classList.toggle('hidden',s.querySelectorAll('.paper:not(.hidden)').length===0&&(t.length||view!=='all'));});}
q.addEventListener('input',apply);
document.querySelectorAll('[data-view]').forEach(b=>b.addEventListener('click',()=>{view=b.dataset.view;
 document.querySelectorAll('[data-view]').forEach(x=>x.classList.toggle('on',x===b));apply();}));
let open=false;document.getElementById('abs').addEventListener('click',e=>{open=!open;
 document.querySelectorAll('details.abs').forEach(d=>d.open=open);e.target.textContent=open?'Hide abstracts':'Show abstracts';});
document.addEventListener('keydown',e=>{if(e.key==='/'&&document.activeElement!==q){e.preventDefault();q.focus();}});
"""


def esc(s):
    return html.escape(s or "", quote=True)


def authors_line(authors):
    if not authors:
        return ""
    shown = ", ".join(authors[:4]) + (" et al." if len(authors) > 4 else "")
    return f'<div class="authors" title="{esc(", ".join(authors))}">{esc(shown)}</div>'


def paper_html(p, top_min, is_top):
    level = max(6, min(100, int(100 * p.get("score", 0) / max(top_min, 1))))
    summary = p.get("summary") or key_sentence(p.get("abstract", ""))
    tag = "" if p.get("summary_by") == "ai" else ('<span class="tag">from abstract</span>' if summary else "")
    search = " ".join([p["title_text"], " ".join(p.get("authors", [])), p["source"], p.get("short", ""),
                       summary, " ".join(p.get("tags", []))]).lower()
    parts = [f'<article class="paper{" top" if is_top else ""}" id="{esc(p["id"])}" data-s="{esc(search)}">',
             '<div class="pmeta">'
             f'<span class="src">{esc(p.get("short") or p["source"])}</span><span>{esc(short_date(p.get("date")))}</span>'
             f'<span class="match" title="match score {p.get("score", 0)}"><i style="width:{level}%"></i></span></div>',
             f'<h3><a href="{esc(p["url"])}" target="_blank" rel="noopener">{p["title"]}</a></h3>',
             authors_line(p.get("authors", []))]
    if summary:
        parts.append(f'<p class="summary">{esc(summary)}{tag}</p>')
    else:
        parts.append('<p class="summary empty">No abstract available yet. Open the paper to read more.</p>')
    if is_top and p.get("why"):
        parts.append(f'<p class="why">↳ {esc(p["why"])}</p>')
    if p.get("tags"):
        parts.append('<div class="chips">' + "".join(f"<span>{esc(t)}</span>" for t in p["tags"][:5]) + "</div>")
    if p.get("abstract"):
        parts.append(f'<details class="abs"><summary>Abstract</summary><p>{esc(p["abstract"])}</p></details>')
    parts.append("</article>")
    return "\n".join(parts)


def brief_html(lines):
    out = []
    for line in lines:
        s = re.sub(r"\[(p\d+(?:\s*,\s*p\d+)*)\]",
                   lambda m: "[" + ", ".join(f'<a href="#{i.strip()}">{i.strip()[1:]}</a>'
                                             for i in m.group(1).split(",")) + "]", esc(line))
        out.append(f"<li>{s}</li>")
    return "\n".join(out)


def render(day, cfg, top_ids, earlier_days=()):
    S = cfg["settings"]
    top_min = int(S.get("top_pick_min_score", 12))
    papers = day["papers"]
    date = dt.date.fromisoformat(day["date"])
    checked = day.get("checked", [])
    top = sorted([p for p in papers if p["id"] in top_ids], key=lambda p: -p["score"])
    order = [j["name"] for j in cfg.get("journals", [])] + ["arXiv", "ESSOAr", "EGUsphere"]
    by_src = {}
    for p in papers:
        if p["id"] not in top_ids:
            by_src.setdefault(p["source"], []).append(p)
    nav = " ".join(f'<a href="{d}.html">{dt.date.fromisoformat(d):%a} {dt.date.fromisoformat(d).day} '
                   f'{dt.date.fromisoformat(d):%b}</a>' for d in earlier_days)
    title = S.get("page_title") or "Research news"

    h = ['<!doctype html><html lang="en"><head><meta charset="utf-8">',
         '<meta name="viewport" content="width=device-width,initial-scale=1">',
         f'<title>{esc(title)} · {date.day} {date:%b %Y}</title><style>{CSS}</style></head>',
         '<body><div class="wrap">',
         f'<header><div class="eyebrow">{esc(title)}</div><h1>{long_date(date)}</h1>',
         f'<p class="meta">{len(papers)} new papers · {len(top)} top picks · {len(checked)} sources checked'
         + (f' · since {esc(short_date(day.get("from")))}' if day.get("from") else "") + "</p>"]
    if nav:
        h.append(f'<div class="days">Earlier: {nav}</div>')
    h.append("</header>")
    if day.get("brief"):
        h.append(f'<section class="brief"><h2>Today in brief</h2><ul>{brief_html(day["brief"])}</ul></section>')
    h.append('<div class="toolbar"><input id="q" type="search" placeholder="Filter by word, author or journal  ( / )">'
             '<button data-view="all" class="on">All</button><button data-view="top">Top picks</button>'
             '<button id="abs">Show abstracts</button></div>')
    h.append('<section data-sec="top"><h2>Top picks for you</h2>')
    h += [paper_html(p, top_min, True) for p in top] or ['<p class="empty">Nothing above the top-pick score today.</p>']
    h.append("</section>")
    for group, label in (("journal", "Journals"), ("preprint", "Preprints")):
        srcs = [s for s in order if s in by_src and by_src[s][0]["group"] == group]
        srcs += [s for s in by_src if s not in order and by_src[s][0]["group"] == group]
        if not srcs:
            continue
        h.append(f'<section data-sec="{group}"><h2>{label}</h2>')
        for s in srcs:
            items = sorted(by_src[s], key=lambda p: (-p["score"], p["title_text"]))
            h.append(f'<details class="src" open><summary>{esc(s)}<span class="n">{len(items)}</span></summary>')
            h += [paper_html(p, top_min, False) for p in items]
            h.append("</details>")
        h.append("</section>")
    errors = day.get("errors", [])
    n_ai = sum(1 for p in papers if p.get("summary_by") == "ai")
    h.append("<footer>")
    if errors:
        h.append('<p class="warn">Problems on this run: ' + "; ".join(esc(e) for e in errors[:12]) + "</p>")
    h.append(f"<p>Generated {dt.datetime.now():%H:%M}. Sources: {esc(', '.join(checked))}.</p>")
    if n_ai:
        h.append(f"<p>{n_ai} summaries written by AI; the rest are a key sentence from the abstract "
                 "(marked “from abstract”). Check the abstract before citing.</p>")
    h.append('<p>The bar next to each date shows how well a paper matches the topics in your config.yaml. '
             f'Made with <a href="{__url__}">research-news</a>.</p>')
    h.append(f"</footer></div><script>{JS}</script></body></html>")
    return "\n".join(h)
