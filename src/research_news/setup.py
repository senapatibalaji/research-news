"""`research-news init`: the setup questions."""

import os

import yaml

from . import summarise as ai_mod
from .config import default_config, presets, render_config
from .sources import search_journals
from .util import write_text


def ask(question, default=""):
    hint = f" [{default}]" if default else ""
    try:
        answer = input(f"{question}{hint}: ").strip()
    except EOFError:
        answer = ""
    return answer or default


def yes(question, default=True):
    answer = ask(question + (" (Y/n)" if default else " (y/N)")).lower()
    return default if not answer else answer.startswith("y")


def split_list(text):
    return [t.strip() for t in text.split(",") if t.strip()]


def write_defaults(home):
    cfg = default_config()
    write_text(home.config, render_config(cfg))
    return cfg


def wizard(home):
    p = presets()
    cfg = default_config()
    print(f"\nSetting up research-news in {home.root}\nPress Enter to accept the suggestion in [brackets].\n")

    # 1. research description
    print("1. Your research")
    about = ask("   Describe your research in a few sentences (used to rank papers and explain why they matter)")
    cfg["my_research"] = about

    # 2. AI summaries
    print("\n2. AI summaries (optional)")
    claude = ai_mod.find_claude()
    print("   none           no AI; each paper shows a key sentence from its abstract (free)")
    print("   claude-code    uses Claude Code (needs a paid Claude plan; not the Free plan)"
          + (f"  (found: {claude})" if claude else "  (not found on this computer)"))
    print("   anthropic-api  uses an Anthropic API account (pay per use, no free tier; needs Python 3.10+)")
    provider = ask("   Choose", "claude-code" if claude else "none")
    if provider not in ("none", "claude-code", "anthropic-api"):
        print(f"   '{provider}' is not an option; using none.")
        provider = "none"
    cfg["settings"]["ai"]["provider"] = provider
    if provider == "anthropic-api":
        print("   Sign in with `ant auth login` (recommended), or set ANTHROPIC_API_KEY,")
        print("   or paste a key now to save it in secrets.yaml in your research-news folder.")
        key = ask("   API key (Enter to skip)")
        if key:
            write_text(home.secrets, yaml.safe_dump({"anthropic_api_key": key}))
            if os.name != "nt":
                os.chmod(home.secrets, 0o600)

    # 3. topics
    print("\n3. Topics to look for")
    interests = None
    if provider != "none" and about and yes("   Let AI suggest topics from your description?"):
        try:
            backend = ai_mod.get_backend(cfg, home.secrets)
            interests = ai_mod.suggest_topics(backend, about)
            for t in interests:
                print(f"     [{t['weight']}] {t['topic']}: {', '.join(t['terms'])}")
            if not yes("   Use these topics?"):
                interests = None
        except Exception as e:
            print(f"   Could not get suggestions ({e}).")
            interests = None
    if interests is None:
        if yes("   Start from the example ocean and climate topics?", default=not about):
            interests = p["default_interests"]
        else:
            core = split_list(ask("   Your main topics, comma separated (e.g. AMOC, sea ice, ENSO)"))
            related = split_list(ask("   Related topics, comma separated (Enter to skip)"))
            interests = ([{"topic": t.rstrip("*"), "weight": 5, "terms": [t]} for t in core]
                         + [{"topic": t.rstrip("*"), "weight": 3, "terms": [t]} for t in related])
    cfg["interests"] = interests

    # 4. journals
    print("\n4. Journals")
    names = list(p["journal_presets"])
    for i, n in enumerate(names, 1):
        print(f"   {i}. {p['journal_presets'][n]['label']} ({len(p['journal_presets'][n]['journals'])} journals)")
    picked = ask("   Which lists? Numbers separated by commas, or 'none'", ",".join(str(i) for i in range(1, len(names) + 1)))
    chosen = [] if picked.lower() == "none" else \
        [names[int(x) - 1] for x in split_list(picked) if x.isdigit() and 1 <= int(x) <= len(names)]
    cfg["journals"] = default_config(chosen)["journals"] if chosen else []
    while True:
        query = ask("   Add another journal by name (Enter to finish)")
        if not query:
            break
        try:
            hits = search_journals(query)
        except Exception as e:
            print(f"   Search failed: {e}")
            continue
        if not hits:
            print("   No journal found.")
            continue
        for i, h in enumerate(hits, 1):
            print(f"     {i}. {h['name']} ({h['publisher']}) ISSN {h['issn']}")
        n = ask("   Number to add (Enter to skip)")
        if n.isdigit() and 1 <= int(n) <= len(hits):
            h = hits[int(n) - 1]
            broad = yes("   Is it a multi-field journal (show only matching papers)?", default=False)
            cfg["journals"].append({"name": h["name"], "short": h["name"], "issn": h["issn"], "broad": broad})
            print(f"   Added {h['name']}.")

    # 5. preprints
    print("\n5. Preprints")
    cats = split_list(ask("   arXiv categories, comma separated ('none' to skip)", "physics.ao-ph"))
    cfg["preprints"]["arxiv"] = {"enabled": bool(cats) and cats != ["none"],
                                 "categories": [c for c in cats if c != "none"] or ["physics.ao-ph"], "broad": False}
    cfg["preprints"]["essoar"]["enabled"] = yes("   Include ESSOAr (AGU preprints)?")
    cfg["preprints"]["egusphere"]["enabled"] = yes("   Include EGUsphere (EGU preprints)?")

    # 6. small settings
    print("\n6. Other settings")
    cfg["settings"]["contact_email"] = ask("   Your email for Crossref's faster service (optional, Enter to skip)")
    cfg["settings"]["browser"] = ask("   Browser to open the page (Enter = system default; or chrome, firefox, edge)")

    write_text(home.config, render_config(cfg))
    print(f"\nSaved {home.config}. You can edit it at any time.")
    return cfg
