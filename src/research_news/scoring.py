"""Scoring papers against the topics in config.yaml."""

import re

from .text import fold


def term_regex(term):
    """Turn a config term into a regex (see the rules in config.yaml)."""
    t = fold(str(term).strip())
    star = t.endswith("*")
    t = t.rstrip("*")
    acronym = t.upper() == t and any(c.isalpha() for c in t)
    parts = [re.escape(p) for p in re.split(r"[\s\-]+", t) if p]
    pat = r"[\s\-]*".join(parts) + (r"\w*" if star else ("s?" if acronym else ""))
    return re.compile(r"(?<![A-Za-z0-9])" + pat + r"(?![A-Za-z0-9])", 0 if acronym else re.I)


def compile_interests(cfg):
    return [(g["topic"], int(g.get("weight", 1)), [term_regex(t) for t in g.get("terms", [])])
            for g in cfg.get("interests", []) if g.get("topic")]


def score(paper, interests):
    """Set paper['score'] and paper['tags']; return the score."""
    title = fold(paper.get("title_text", ""))
    abstract = fold(paper.get("abstract") or "")
    total, tags = 0, []
    for topic, weight, regexes in interests:
        if any(r.search(title) for r in regexes):
            total += 2 * weight
        elif abstract and any(r.search(abstract) for r in regexes):
            total += weight
        else:
            continue
        if weight >= 3:
            tags.append((weight, topic))
    paper["score"] = total
    paper["tags"] = [t for _, t in sorted(tags, key=lambda x: -x[0])]
    return total
