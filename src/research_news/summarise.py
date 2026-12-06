"""Short AI summaries. Three providers:

  none           no AI; the page shows a key sentence from each abstract
  claude-code    the `claude` command (Claude Code), using the user's Claude subscription login
  anthropic-api  the Anthropic API through the official `anthropic` Python SDK
                 (credentials: `ant auth login`, ANTHROPIC_API_KEY, or secrets.yaml)
"""

import concurrent.futures as cf
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import yaml

from .text import key_sentence
from .util import log

API_MODELS = {"opus": "claude-opus-5-5", "sonnet": "claude-sonnet-5-5", "haiku": "claude-haiku-5-5"}

SYSTEM_PROMPT = ("You summarise new scientific papers for one reader. About the reader: {about}\n"
                 "Write plain, precise scientific English. Use only what the title and abstract say; never invent results.")

BATCH_PROMPT = """Below are {n} new papers as JSON. For each paper write:
- "summary": one or two sentences, at most 45 words: what was done and the main finding. Keep concrete regions, periods, numbers and mechanisms from the abstract. Do not start with "This study", "This paper" or "The authors".
- "why": only when "top" is true, one sentence of at most 25 words on how the paper connects to the reader's research, speaking to the reader as "you/your". Use "" if the link is weak. For all other papers use "".
Reply with only a JSON array, one object per paper: [{{"id": "...", "summary": "...", "why": "..."}}]

Papers:
{papers}"""

BRIEF_PROMPT = """These are today's best-matching new papers for the reader, with short summaries.
Write 3 to 5 bullet points (each at most 30 words) on what is most worth the reader's attention today: striking findings, papers close to their own work, or a theme shared by several papers. Cite papers by id in square brackets, like [p3].
Reply with only a JSON array of strings.

Papers:
{papers}"""

TOPICS_PROMPT = """Suggest keyword topics for ranking new journal papers for this researcher:

{about}

Reply with only a JSON array of 10 to 18 objects: {{"topic": short label, "weight": 5, 3 or 1, "terms": [3 to 7 search terms]}}.
Weight 5 = the researcher's core topics, 3 = closely related topics, 1 = broad background words for the field (2 to 4 of these).
Terms are words or short phrases as they appear in titles and abstracts. Write acronyms in capitals (AMOC, SST); end a term with * to match any ending (monsoon*)."""


def find_claude(configured=""):
    if configured:
        p = Path(os.path.expanduser(configured))
        return str(p) if p.exists() else None
    found = shutil.which("claude")
    if found:
        return found
    home = Path.home()
    for p in (home / ".local/bin/claude", home / ".local/bin/claude.exe", home / ".claude/local/claude",
              Path("/opt/homebrew/bin/claude"), Path("/usr/local/bin/claude"),
              Path(os.environ.get("APPDATA", "")) / "npm/claude.cmd"):
        if p.exists():
            return str(p)
    return None


class ClaudeCode:
    """Runs `claude -p` (headless Claude Code). Uses the user's Claude Code login."""

    def __init__(self, ai):
        self.exe = find_claude(ai.get("claude_command") or "")
        if not self.exe:
            raise RuntimeError("the `claude` command was not found. Install Claude Code or set ai.claude_command")
        self.model = str(ai.get("model") or "opus")
        self.effort = str(ai.get("effort") or "low")

    def complete(self, system, prompt):
        cmd = [self.exe, "-p", "--model", self.model, "--effort", self.effort, "--tools", "",
               "--strict-mcp-config", "--no-session-persistence", "--output-format", "json",
               "--system-prompt", system]
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")}
        home = os.path.expanduser("~")
        extra = [f"{home}/.local/bin", "/opt/homebrew/bin", "/usr/local/bin"]
        env["PATH"] = os.pathsep.join(extra + [env.get("PATH", "")])
        r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=900, env=env, cwd=tempfile.gettempdir())
        if r.returncode != 0:
            raise RuntimeError(f"claude exited {r.returncode}: {(r.stderr or r.stdout).strip()[-400:]}")
        out = json.loads(r.stdout)
        if out.get("is_error"):
            raise RuntimeError(str(out.get("result"))[:400])
        return out.get("result", "")


class AnthropicAPI:
    """Calls the Messages API with the official SDK (pip install "research-news[api]")."""

    def __init__(self, ai, secrets_file=None):
        try:
            import anthropic
        except ImportError:
            raise RuntimeError('the anthropic package is not installed. Run: pip install "research-news[api]" '
                               "(needs Python 3.10 or newer)")
        self.anthropic = anthropic
        key = None
        if secrets_file and Path(secrets_file).exists():
            key = (yaml.safe_load(Path(secrets_file).read_text(encoding="utf-8")) or {}).get("anthropic_api_key")
        # Without a key here the SDK uses ANTHROPIC_API_KEY or an `ant auth login` profile.
        self.client = anthropic.Anthropic(api_key=key) if key else anthropic.Anthropic()
        model = str(ai.get("model") or "opus")
        self.model = API_MODELS.get(model, model)
        self.effort = str(ai.get("effort") or "low")

    def complete(self, system, prompt):
        kwargs = dict(model=self.model, max_tokens=16000, system=system,
                      output_config={"effort": self.effort},
                      messages=[{"role": "user", "content": prompt}])
        a = self.anthropic
        try:
            if "haiku" in self.model:  # no server-side fallback for Haiku
                response = self.client.messages.create(**kwargs)
            else:  # if the model declines, the API retries on a fallback model in the same call
                response = self.client.beta.messages.create(
                    betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kwargs)
        except a.AuthenticationError:
            raise RuntimeError("Anthropic API: not signed in. Run `ant auth login` or set ANTHROPIC_API_KEY")
        except a.RateLimitError:
            raise RuntimeError("Anthropic API: rate limited, try again later")
        except a.APIStatusError as e:
            raise RuntimeError(f"Anthropic API error {e.status_code}: {e.message}")
        except a.APIConnectionError:
            raise RuntimeError("Anthropic API: network error")
        if response.stop_reason == "refusal":
            raise RuntimeError("Anthropic API: the model declined this request")
        return "".join(b.text for b in response.content if b.type == "text")


def get_backend(cfg, secrets_file=None):
    ai = cfg["settings"]["ai"]
    provider = str(ai.get("provider") or "none").lower()
    if provider in ("", "none", "off", "false"):
        return None
    if provider == "claude-code":
        return ClaudeCode(ai)
    if provider == "anthropic-api":
        return AnthropicAPI(ai, secrets_file)
    raise RuntimeError(f"unknown ai.provider '{provider}' (use none, claude-code or anthropic-api)")


def parse_json_reply(text, opener="["):
    closer = "]" if opener == "[" else "}"
    start, end = text.find(opener), text.rfind(closer)
    if start < 0 or end < start:
        raise ValueError("no JSON in the reply")
    return json.loads(text[start:end + 1])


def _system(cfg):
    return SYSTEM_PROMPT.format(about=" ".join(str(cfg.get("my_research") or "a scientist").split()))


def summarise(backend, papers, top_ids, cfg, errors):
    """Fill paper['summary'] (and 'why' for top picks) in place."""
    ai = cfg["settings"]["ai"]
    todo = [p for p in papers if p.get("abstract") and (p.get("summary_by") != "ai" or
                                                         (p["id"] in top_ids and "why" not in p))]
    todo = sorted(todo, key=lambda p: -p["score"])[: int(ai.get("max_papers", 200))]
    if not todo:
        return
    size = max(1, int(ai.get("batch_size", 30)))
    batches = [todo[i:i + size] for i in range(0, len(todo), size)]
    system = _system(cfg)
    log(f"Writing AI summaries for {len(todo)} papers in {len(batches)} batch(es)")

    def work(batch):
        payload = [{"id": p["id"], "top": p["id"] in top_ids, "title": p["title_text"],
                    "journal": p["source"], "abstract": p["abstract"]} for p in batch]
        prompt = BATCH_PROMPT.format(n=len(batch), papers=json.dumps(payload, ensure_ascii=False))
        return parse_json_reply(backend.complete(system, prompt))

    with cf.ThreadPoolExecutor(max(1, int(ai.get("parallel", 3)))) as ex:
        futures = {ex.submit(work, b): b for b in batches}
        for f in cf.as_completed(futures):
            try:
                rows = f.result()
            except Exception as e:
                errors.append(f"AI summaries (one batch): {e}")
                log(f"  AI batch failed: {e}")
                continue
            by_id = {p["id"]: p for p in futures[f]}
            for row in rows if isinstance(rows, list) else []:
                p = by_id.get(str(row.get("id")))
                if p and row.get("summary"):
                    p["summary"] = str(row["summary"]).strip()
                    p["summary_by"] = "ai"
                    if p["id"] in top_ids:
                        p["why"] = str(row.get("why") or "").strip()


def brief(backend, top, cfg, errors):
    items = [{"id": p["id"], "title": p["title_text"], "journal": p["source"],
              "summary": p.get("summary") or key_sentence(p.get("abstract", ""))} for p in top]
    if not items:
        return []
    try:
        reply = backend.complete(_system(cfg), BRIEF_PROMPT.format(papers=json.dumps(items, ensure_ascii=False)))
        return [str(r).strip() for r in parse_json_reply(reply) if str(r).strip()]
    except Exception as e:
        errors.append(f"AI brief: {e}")
        log(f"  AI brief failed: {e}")
        return []


def suggest_topics(backend, about):
    rows = parse_json_reply(backend.complete(
        "You help researchers set up keyword alerts for new papers.", TOPICS_PROMPT.format(about=about)))
    out = []
    for r in rows:
        terms = [str(t).strip() for t in r.get("terms", []) if str(t).strip()]
        if r.get("topic") and terms:
            w = int(r.get("weight", 3))
            out.append({"topic": str(r["topic"]).strip(), "weight": w if w in (1, 3, 5) else 3, "terms": terms})
    return out
