"""Cleaning titles and abstracts that arrive as JATS/HTML markup."""

import html
import re
import unicodedata

INLINE_TAG = re.compile(
    r"</?(?:jats:|mml:)?(?:sub|sup|italic|i|bold|b|sc|u|underline|inline-formula|named-content|"
    r"styled-content|monospace|ext-link|xref|math|mi|mo|mn|ms|mrow|msub|msup|msubsup|mtext|mfrac|"
    r"mover|munder|mspace|mstyle|semantics|annotation)\b[^>]*>", re.I)

SECONDARY = re.compile(r"plain language|key points?|significance|graphical abstract|highlights|"
                       r"teaser|editor|one.sentence|impact statement", re.I)

SKIP_TITLE = re.compile(
    r"^\s*(correction|corrigendum|erratum|errata|retraction|retracted|publisher correction|author correction|"
    r"editorial expression|expression of concern|issue information|front matter|back matter|cover image|"
    r"masthead|in this issue|supplement(ary material)?( to)?|table of contents|reviewer|thanks to our reviewers|"
    r"acknowledg?ment to reviewers)\b", re.I)

CUES = re.compile(r"\b(we (find|found|show|demonstrate|reveal|identify|conclude)|(results|findings|analys[ie]s) "
                  r"(show|shows|indicate|suggest|reveal|demonstrate)|our (results|findings)|suggest(s)? that|"
                  r"indicate(s)? that|is found|are found)\b", re.I)


def tidy_subsup(s):
    s = re.sub(r"\s+(?=<(?:jats:)?su[bp]\b)", "", s)
    s = re.sub(r"(<(?:jats:)?su[bp][^>]*>)\s+", r"\1", s)
    return re.sub(r"\s+(</(?:jats:)?su[bp]>)", r"\1", s)


def plain(s):
    """Markup -> plain text."""
    if not s:
        return ""
    s = INLINE_TAG.sub("", tidy_subsup(s))
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def title_html(raw):
    """Title markup -> safe HTML keeping only <sub>, <sup> and <i>."""
    out = []
    for part in re.split(r"(<[^>]+>)", tidy_subsup(raw or "")):
        m = re.fullmatch(r"<(/?)(?:jats:)?(sub|sup|italic|i)\b[^>]*>", part, re.I)
        if m:
            tag = "i" if m.group(2).lower() in ("italic", "i") else m.group(2).lower()
            out.append(f"<{m.group(1)}{tag}>")
        elif part.startswith("<") and part.endswith(">"):
            continue
        else:
            out.append(html.escape(html.unescape(part), quote=False))
    return re.sub(r"\s+", " ", "".join(out)).strip()


def clean_abstract(raw):
    """Crossref JATS abstract -> plain text of the main abstract only."""
    if not raw:
        return ""
    parts = re.split(r"<jats:title[^>]*>(.*?)</jats:title>", raw, flags=re.S)
    if len(parts) > 1:
        sections = [("", parts[0])] + [(plain(parts[i]), parts[i + 1]) for i in range(1, len(parts) - 1, 2)]
        main = [b for t, b in sections if t.lower() == "abstract"]
        if not main:
            main = [(t + ": " if t and not re.fullmatch(r"summary", t, re.I) else "") + b
                    for t, b in sections if not SECONDARY.search(t)]
        text = " ".join(plain(b) for b in main)
    else:
        text = plain(raw)
    text = re.sub(r"^(abstract|summary)[\s:.]+", "", text, flags=re.I)
    return text.strip()


def fold(s):
    """Remove accents so 'Niño' matches 'Nino'."""
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def key_sentence(abstract, limit=320):
    """The sentence of an abstract most likely to state the finding."""
    sents = re.split(r"(?<=[.!?])\s+(?=[A-Z])", abstract or "")
    pick = next((s for s in sents[1:] if CUES.search(s)), sents[0] if sents else "")
    return pick if len(pick) <= limit else pick[:limit].rsplit(" ", 1)[0] + "…"
