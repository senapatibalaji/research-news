"""One daily run: fetch -> skip already-shown -> score -> summarise -> render -> open."""

import datetime as dt
import time
import webbrowser

from . import summarise as ai_mod
from .config import load_config
from .render import render
from .scoring import compile_interests, score
from .sources import Blocked, fetch_all, fetch_landing_abstract
from .util import load_json, log, save_json, set_logfile, write_text


def open_page(path, browser=""):
    url = path.resolve().as_uri()
    if browser:
        try:
            if webbrowser.get(browser).open(url):
                return
        except webbrowser.Error:
            log(f"Browser '{browser}' not found; using the default browser")
    webbrowser.open(url)


def run(home, no_open=False, no_ai=False, days=None, rerender=False, today=None, fetch=fetch_all):
    """Make today's page. Returns its path."""
    set_logfile(home.logfile)
    cfg = load_config(home)
    S = cfg["settings"]
    interests = compile_interests(cfg)
    today = today or dt.date.today()
    tstr = today.isoformat()
    state = load_json(home.seen, {"start_date": None, "seen": {}})
    day_file = home.days / f"{tstr}.json"
    day = load_json(day_file, {"date": tstr, "papers": [], "brief": [], "errors": [], "checked": [], "from": ""})
    new = []

    if not rerender:
        if not state.get("start_date"):
            state["start_date"] = (today - dt.timedelta(days=int(S["first_run_days"]))).isoformat()
        if days:
            from_date = today - dt.timedelta(days=days)
        else:
            from_date = max(today - dt.timedelta(days=int(S["lookback_days"])),
                            dt.date.fromisoformat(state["start_date"]))
        log(f"Fetching papers registered since {from_date}")
        candidates, errors, checked = fetch(cfg, from_date.isoformat())

        have = {p["key"] for p in day["papers"]}
        seen_now = set()
        for p in candidates:
            k = p["key"]
            if k in seen_now or k in have:
                continue
            seen_now.add(k)
            if days or k not in state["seen"]:
                new.append(p)
        log(f"{len(candidates)} papers found, {len(new)} not shown before")

        for p in new:
            score(p, interests)
        limit = int(S.get("fetch_missing_abstracts") or 0)
        missing = sorted([p for p in new if not p["abstract"] and p["group"] == "journal"],
                         key=lambda p: (p["broad"], -p["score"]))[:limit]
        if missing:
            log(f"Looking up {len(missing)} missing abstracts on publisher pages")
            found, blocked = 0, set()
            email = (S.get("contact_email") or "").strip()
            for p in missing:
                publisher = p["doi"].split("/")[0]   # DOI prefix, e.g. 10.1038 = Springer Nature
                if publisher in blocked:
                    continue
                try:
                    p["abstract"] = fetch_landing_abstract(p["url"], email)
                    found += bool(p["abstract"])
                except Blocked:
                    blocked.add(publisher)  # respect the bot check: stop asking this publisher today
                except Exception:
                    pass
                score(p, interests)
                time.sleep(1)
            log(f"  found {found}" + (f"; skipped publishers that ask for a browser check: {', '.join(sorted(blocked))}"
                                      if blocked else ""))

        broad_min = int(S["broad_min_score"])
        kept = [p for p in new if not p["broad"] or p["score"] >= broad_min]
        log(f"{len(kept)} kept after filtering broad sources")
        start = len(day["papers"])
        for i, p in enumerate(sorted(kept, key=lambda p: -p["score"])):
            p["id"] = f"p{start + i + 1}"
            day["papers"].append(p)
        for k in seen_now:
            state["seen"].setdefault(k, tstr)
        day["errors"], day["checked"] = errors, checked
        day["from"] = day.get("from") or from_date.isoformat()

    for p in day["papers"]:  # rescore, so config changes show up on --rerender too
        score(p, interests)
    top_min = int(S["top_pick_min_score"])
    top = sorted([p for p in day["papers"] if p["score"] >= top_min],
                 key=lambda p: -p["score"])[: int(S["max_top_picks"])]
    top_ids = {p["id"] for p in top}

    if not no_ai and day["papers"]:
        try:
            backend = ai_mod.get_backend(cfg, home.secrets)
        except RuntimeError as e:
            backend = None
            day["errors"].append(f"AI summaries off: {e}")
            log(f"AI summaries off: {e}")
        if backend:
            ai_mod.summarise(backend, day["papers"], top_ids, cfg, day["errors"])
            if new or not day.get("brief"):
                day["brief"] = ai_mod.brief(backend, top[:15], cfg, day["errors"])

    save_json(day_file, day)
    if not rerender:
        cutoff = (today - dt.timedelta(days=int(S["lookback_days"]) + 90)).isoformat()
        state["seen"] = {k: v for k, v in state["seen"].items() if v >= cutoff}
        save_json(home.seen, state)

    earlier = sorted((f.stem for f in home.reports.glob("20??-??-??.html") if f.stem != tstr), reverse=True)[:10]
    out = home.reports / f"{tstr}.html"
    write_text(out, render(day, cfg, top_ids, earlier))
    write_text(home.reports / "latest.html",
               f'<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0; url={tstr}.html">'
               f'<a href="{tstr}.html">Today\'s papers</a>')
    log(f"Saved {out} ({len(day['papers'])} papers, {len(top)} top picks)")

    if S.get("open_page", True) and not no_open:
        open_page(out, S.get("browser") or "")
    return out
