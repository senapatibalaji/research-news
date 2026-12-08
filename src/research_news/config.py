"""Reading, defaulting and writing config.yaml."""

import copy
from importlib import resources

import yaml

DEFAULT_SETTINGS = {
    "page_title": "Research news",
    "lookback_days": 7,
    "first_run_days": 3,
    "broad_min_score": 5,
    "top_pick_min_score": 12,
    "max_top_picks": 25,
    "fetch_missing_abstracts": 60,
    "open_page": True,
    "browser": "",
    "contact_email": "",
    "ai": {
        "provider": "none",
        "model": "opus",
        "effort": "low",
        "claude_command": "",
        "batch_size": 30,
        "parallel": 3,
        "max_papers": 200,
    },
}


def presets():
    text = resources.files("research_news").joinpath("data/presets.yaml").read_text(encoding="utf-8")
    return yaml.safe_load(text)


def default_config(preset_names=None):
    p = presets()
    names = preset_names or list(p["journal_presets"])
    journals, seen = [], set()
    for name in names:
        for j in p["journal_presets"][name]["journals"]:
            if j["issn"] not in seen:
                seen.add(j["issn"])
                journals.append(dict(j))
    return {
        "settings": copy.deepcopy(DEFAULT_SETTINGS),
        "my_research": " ".join(p["default_research"].split()),
        "interests": copy.deepcopy(p["default_interests"]),
        "journals": journals,
        "preprints": copy.deepcopy(p["default_preprints"]),
    }


def _merge(defaults, user):
    out = copy.deepcopy(defaults)
    for k, v in (user or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


class ConfigError(ValueError):
    """config.yaml exists but can't be read."""


def load_config(home):
    if not home.config.exists():
        raise FileNotFoundError(
            f"No config found at {home.config}. Run `research-news init` first.")
    try:
        cfg = yaml.safe_load(home.config.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        where = f" on line {mark.line + 1}, column {mark.column + 1}" if mark else ""
        problem = getattr(e, "problem", None) or str(e).splitlines()[0]
        raise ConfigError(
            f"{home.config} has a mistake{where}: {problem}.\n"
            "Fix that line in a text editor (a common cause is a missing space before a # note), "
            "or run `research-news init --force` to start again.") from None
    if not isinstance(cfg, dict):
        raise ConfigError(f"{home.config} should be a list of settings (key: value). "
                          "Run `research-news init --force` to start again.")
    cfg["settings"] = _merge(DEFAULT_SETTINGS, cfg.get("settings"))
    cfg.setdefault("my_research", "")
    cfg.setdefault("interests", [])
    cfg.setdefault("journals", [])
    cfg.setdefault("preprints", {})
    return cfg


# ----------------------------------------------------------------------------- writing

def _flow(item):
    """One YAML mapping on a single line: {name: Nature, issn: 1476-4687}."""
    return yaml.safe_dump(item, default_flow_style=True, sort_keys=False, width=10_000,
                          allow_unicode=True).strip()


def _scalar(v):
    """A single YAML value: true, '', Research news."""
    text = yaml.safe_dump(v, default_flow_style=True, allow_unicode=True, width=10_000)
    return text.replace("\n...\n", "").strip()


def _line(key, value, comment):
    """'  key: value' padded so the comments line up. value is a number or an already-formatted string.

    A YAML comment needs a space before the #, so a long value still gets one.
    """
    text = f"{key}: {value}"
    return f"{text.ljust(31)} # {comment}"


def render_config(cfg):
    """config dict -> commented YAML text."""
    s = _merge(DEFAULT_SETTINGS, cfg.get("settings"))
    ai = s["ai"]
    out = [
        "# research-news settings. Edit freely: the next run uses the changes.",
        "# Every option is explained in the README.",
        "",
        "settings:",
        f"  page_title: {_scalar(s['page_title'])}",
        _line("  lookback_days", s['lookback_days'], "each run asks for papers from the last N days; ones already shown are skipped"),
        _line("  first_run_days", s['first_run_days'], "the very first run only goes back this far"),
        _line("  broad_min_score", s['broad_min_score'], "papers from broad journals (broad: true) need at least this score to be shown"),
        _line("  top_pick_min_score", s['top_pick_min_score'], "papers with at least this score go into 'Top picks for you'"),
        f"  max_top_picks: {s['max_top_picks']}",
        _line("  fetch_missing_abstracts", s['fetch_missing_abstracts'], "read missing abstracts from publisher pages (max per run, 0 = off)"),
        _line("  open_page", _scalar(s['open_page']), "open the page in the browser after each run"),
        _line("  browser", _scalar(s['browser']), "empty = system default; or chrome, firefox, safari, edge"),
        _line("  contact_email", _scalar(s['contact_email']), "optional: Crossref answers faster when you give an email"),
        "  ai:",
        _line("    provider", _scalar(ai['provider']), "none, claude-code or anthropic-api (see README)"),
        _line("    model", _scalar(ai['model']), "opus, sonnet or haiku (or a full model id for anthropic-api)"),
        f"    effort: {_scalar(ai['effort'])}",
        _line("    claude_command", _scalar(ai['claude_command']), "path to the claude command; empty = find it automatically"),
        _line("    batch_size", ai['batch_size'], "papers per request"),
        _line("    parallel", ai['parallel'], "requests at the same time"),
        _line("    max_papers", ai['max_papers'], "most papers summarised per day (highest scores first)"),
        "",
        "# A few sentences about your research. With AI on, it is used to explain why a top pick matters to you.",
        "my_research: >",
    ]
    research = " ".join(str(cfg.get("my_research") or "").split()) or "Describe your research here."
    words, line = research.split(), ""
    for w in words:
        if len(line) + len(w) + 1 > 88:
            out.append("  " + line)
            line = w
        else:
            line = f"{line} {w}".strip()
    if line:
        out.append("  " + line)
    out += [
        "",
        "# How papers are scored. Each topic counts once per paper:",
        "# weight x2 if a term is in the title, weight x1 if only in the abstract.",
        "# Matching ignores case, except ALL-CAPS acronyms (AMOC, SST), which must match exactly.",
        "# A * at the end matches any ending (monsoon* = monsoon, monsoons, monsoonal).",
        "# Spaces and hyphens are interchangeable (air-sea = air sea = air–sea). Accents are ignored (El Nino = El Niño).",
        "# Topics with weight 3 or more are shown as tags on each paper.",
        "interests:",
    ]
    out += [f"  - {_flow(t)}" for t in cfg.get("interests", [])]
    out += [
        "",
        "# Journals, read through Crossref by online ISSN. Find an ISSN with: research-news journals \"journal name\"",
        "# broad: true = multi-field journal; only papers with score >= broad_min_score are shown.",
        "journals:",
    ]
    out += [f"  - {_flow(j)}" for j in cfg.get("journals", [])]
    pre = cfg.get("preprints", {})
    out += ["", "# Preprint servers", "preprints:"]
    for key, comment in (("arxiv", "arXiv: add categories such as physics.geo-ph or physics.flu-dyn"),
                         ("essoar", "ESSOAr: Earth and Space Science Open Archive (AGU)"),
                         ("egusphere", "EGUsphere: EGU/Copernicus preprints")):
        if key in pre:
            out.append(f"  {key}: {_flow(pre[key])}    # {comment}")
    return "\n".join(out) + "\n"
