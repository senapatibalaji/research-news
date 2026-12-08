# research-news

**A morning page of new papers from the journals and preprint servers you follow, ranked for your research.**

Every day, research-news collects the papers published since its last run, scores them against your research topics and builds one web page. The best matches appear at the top as "Top picks for you". Everything else follows, grouped by journal. It can also write short summaries with Claude. It runs on macOS, Windows and Linux.

![A research-news page](docs/screenshot.png)

- **Your journals:** comes with 36 ocean, atmosphere, climate and high-impact journals. You can add any journal by name.
- **Preprints:** arXiv, ESSOAr and EGUsphere.
- **Your topics:** keywords with weights. A match in the title counts double.
- **Broad journals filtered:** for multi-field journals such as Nature, Science, PNAS and GRL, only papers matching your topics are shown.
- **Never repeats a paper.** If your computer is off for a few days, the next run catches up.
- **Optional AI summaries:** a one- or two-sentence summary of each paper, a line on why each top pick matters to you, and a short "Today in brief".
- **Works without AI.** Without it, each paper shows the key sentence from its abstract.
- **One file per day:** the page is a single HTML file on your computer, with a filter box, a "top picks only" view and links to earlier days.

### Don't want to install anything?

Use the **[research-news template](https://github.com/senapatibalaji/research-news-template)**. GitHub runs research-news for you every morning and publishes your page as a website you can open on any device, including your phone. You set it up in about 5 minutes in your web browser, with a free GitHub account. The rest of this README is for running research-news on your own computer.

## What you need

- **Python 3.9 or newer.** On macOS and Linux it is usually already installed: check with `python3 --version`. On Windows, install it from [python.org](https://www.python.org/downloads/) and tick "Add Python to PATH".
- **An internet connection.** Paper information comes from the free [Crossref](https://www.crossref.org) and [arXiv](https://arxiv.org) services. No account or key is needed.
- **Optionally, an AI provider for summaries:**

| AI option | What you need | Cost |
|---|---|---|
| `none` (default) | Nothing | Free |
| `claude-code` | [Claude Code](https://claude.com/claude-code) installed and signed in with a paid Claude plan (Pro, Max, Team or Enterprise). The Free plan doesn't include Claude Code. | No API key needed |
| `anthropic-api` | An Anthropic API account, and Python 3.10+ | Pay per use; there is no free tier (credits from $5). At about 50–80 papers a day: roughly $5 a month with Opus, $2–3 with Sonnet, under $0.20 with Haiku |

**On a free plan, or no Claude account at all?** Choose `none`. Everything works without AI except the summaries: fetching, ranking, top picks, filtering and the daily schedule. Each paper then shows the key sentence from its abstract.

## Install

The easiest way is [pipx](https://pipx.pypa.io), which installs command-line tools in their own environment:

```bash
# macOS (with Homebrew)
brew install pipx && pipx ensurepath

# Linux
python3 -m pip install --user pipx && python3 -m pipx ensurepath

# Windows (in PowerShell or Command Prompt)
py -m pip install --user pipx
py -m pipx ensurepath
```

Close and reopen your terminal, then install research-news:

```bash
pipx install https://github.com/senapatibalaji/research-news/archive/refs/heads/main.zip
```

To use the Anthropic API option, install it with the extra package instead (Python 3.10+):

```bash
pipx install "research-news[api] @ https://github.com/senapatibalaji/research-news/archive/refs/heads/main.zip"
```

<details><summary>Without pipx</summary>

```bash
python3 -m pip install --user https://github.com/senapatibalaji/research-news/archive/refs/heads/main.zip
```

On Windows use `py -m pip install --user …`. If the `research-news` command is not found afterwards, run it as `python3 -m research_news …` (Windows: `py -m research_news …`).
</details>

## Set up

```bash
research-news init
```

`init` asks a few questions:

1. **Your research,** in a few sentences.
2. **AI summaries:** none, Claude Code or the Anthropic API. It tells you if it found Claude Code on your computer.
3. **Topics:** let the AI suggest them from your description, start from the example ocean-and-climate topics, or type your own.
4. **Journals:** pick from the built-in lists, then add any journal by name. research-news looks up its ISSN for you.
5. **Preprints:** arXiv categories, ESSOAr and EGUsphere.
6. **Optional extras:** an email for Crossref (faster service) and which browser to use.
7. **Schedule and first page:** what time to run every morning, and whether to make today's page now.

Everything goes into one folder:

| | Folder |
|---|---|
| macOS / Linux | `~/research-news` |
| Windows | `C:\Users\<you>\research-news` |

To skip the questions and start from the defaults (the ocean and climate example), run `research-news init --defaults`.

## Open it automatically every morning

**1. Schedule it once.** If you gave a time during `research-news init`, this is already done. Otherwise run this, with any 24-hour time:

```bash
research-news schedule 07:20
```

From then on, at that time every day, research-news collects the new papers, builds the page and opens it in your browser. Your computer needs to be on and you need to be logged in; nothing else is needed. The page opens in your default browser, or in the one named in `browser:` in `config.yaml` (for example `chrome`).

**2. Check that it is on:**

```bash
research-news status
```

The `schedule:` line should say `scheduled`.

**3. Try it now instead of waiting for tomorrow.** These commands run the scheduled job once. The page should open within a few minutes.

| System | Command |
|---|---|
| macOS | `launchctl kickstart gui/$(id -u)/io.github.research-news.daily` |
| Windows (PowerShell) | `Start-ScheduledTask -TaskName research-news` |
| Linux | `research-news run` (cron has no "run now" command; this does the same thing) |

If nothing happens, look in the `logs` folder inside your research-news folder.

**What happens if the computer is asleep or off:**

| System | Uses | Asleep or off at that time |
|---|---|---|
| macOS | launchd: `~/Library/LaunchAgents/io.github.research-news.daily.plist` | Asleep: runs when the Mac wakes. Off: skipped that day. |
| Windows | Task Scheduler: task "research-news" | Runs when the PC is next on and you are logged in. |
| Linux | cron | Skipped that day. |

A skipped day isn't lost: the next run looks back 7 days and shows every paper you haven't seen yet.

**On a Mac, two things to know:**

- **Background item notice:** when you schedule it, macOS may show a "Background Items Added" notice. This is expected. Leave the item switched on: if it is turned off in System Settings → General → Login Items (it may be listed as Python), the morning run stops without any warning.
- **Folder location:** keep your research-news folder out of Documents, Desktop, Downloads, iCloud Drive, OneDrive and Dropbox, because macOS blocks background jobs from reading those folders. The default `~/research-news` is fine. If you must use one of them, either give your Python Full Disk Access in System Settings → Privacy & Security, or start `research-news run` from a Shortcuts automation instead.

**On Linux:** the page opens in your desktop session where possible. If it doesn't open on your system, the page is still made, so bookmark `reports/latest.html`.

**To change the time,** run `research-news schedule` again with the new time; it replaces the old one. **To stop,** run `research-news unschedule`.

## Everyday commands

| Command | What it does |
|---|---|
| `research-news run` | Make today's page and open it |
| `research-news run --no-ai` | The same, without AI summaries |
| `research-news run --rerender` | Rebuild today's page after editing `config.yaml`, without downloading again |
| `research-news run --days 7` | Show the last 7 days again, including papers already shown |
| `research-news open` | Open the latest page |
| `research-news schedule 07:20` | Run every day at 07:20 |
| `research-news unschedule` | Stop the daily run |
| `research-news status` | Show the folder, the schedule and whether Claude Code was found |
| `research-news journals "ocean science"` | Find a journal's ISSN |

Use `--home <folder>` with any command to keep the folder somewhere other than the default. Setting `RESEARCH_NEWS_HOME` does the same.

## Your folder

```
research-news/
  config.yaml          your settings: edit this
  reports/             one page per day, plus latest.html (bookmark this)
  data/                papers already shown, and each day's papers and summaries
  logs/                what happened on each run
  secrets.yaml         only if you saved an Anthropic API key during init
```

## Configuration

Open `config.yaml` in any text editor. Every setting has a comment next to it.

### Topics (`interests`)

```yaml
interests:
  - {topic: AMOC / overturning, weight: 5, terms: [AMOC, meridional overturning, overturning circulation]}
  - {topic: Monsoons, weight: 3, terms: [monsoon*]}
  - {topic: Ocean, weight: 1, terms: [ocean*, sea level]}
```

- **Scoring:** a topic adds its weight ×2 if any of its terms is in the title, or ×1 if only in the abstract. Each topic counts once per paper.
- **Suggested weights:** 5 for your core topics, 3 for related ones, 1 for background words.
- **Tags:** topics with weight 3 or more are shown as tags on each paper.
- **Case:** matching ignores case, except words written in ALL CAPS (`AMOC`, `SST`), which must match exactly.
- **Endings:** a `*` at the end matches any ending (`monsoon*` finds monsoons and monsoonal).
- **Spaces, hyphens, accents:** spaces and hyphens are interchangeable (`air-sea` finds air sea and air–sea), and accents are ignored (`El Nino` finds El Niño).

### Thresholds

- `top_pick_min_score` (12): papers scoring at least this are top picks.
- `broad_min_score` (5): papers from journals marked `broad: true` need at least this score to appear at all. Raise it if Nature or GRL bring too much noise; lower it if you miss things.

### Journals

```yaml
journals:
  - {name: Journal of Climate, short: J. Climate, issn: 1520-0442}
  - {name: Nature, short: Nature, issn: 1476-4687, broad: true}
```

Find the ISSN with `research-news journals "journal name"`. Mark multi-field journals `broad: true`.

### Preprints

```yaml
preprints:
  arxiv: {enabled: true, categories: [physics.ao-ph, physics.geo-ph], broad: false}
  essoar: {enabled: true, broad: true}
  egusphere: {enabled: true, broad: true}
```

## AI summaries

Set `ai.provider` in `config.yaml`, or choose during `init`.

### `claude-code`

Uses the `claude` command from [Claude Code](https://claude.com/claude-code), signed in with a paid Claude plan (the Free plan doesn't include Claude Code). No API key is needed. Sign in to Claude Code once (`claude`, then `/login`). After that, research-news runs `claude -p` in the background with all tools turned off.

`ai.model` can be `opus` (default), `sonnet` or `haiku`.

If research-news can't find the command, set its full path in `ai.claude_command`. `research-news status` shows what it found.

### `anthropic-api`

Uses the official `anthropic` Python package (install with the `[api]` extra, Python 3.10+). API use is billed to an Anthropic Console account, separately from a claude.ai subscription. Max, Ultra and Team plans include monthly API credits you can link.

Sign in one of these ways:

1. **`ant auth login`** (recommended), with Anthropic's command-line tool. On macOS: `brew install anthropics/tap/ant`. Other systems: [releases](https://github.com/anthropics/anthropic-cli/releases). The sign-in is saved on your computer, so scheduled runs can use it too.
2. **An API key** from [platform.claude.com/settings/keys](https://platform.claude.com/settings/keys). Either paste it during `init` (saved in `secrets.yaml` in your folder, readable only by you), or set `ANTHROPIC_API_KEY`. Scheduled runs often don't see variables set in your shell, so prefer `secrets.yaml` or `ant auth login`.

If you also use Claude Code: when it warns that its own login is expiring, run `/login` there first. Otherwise Claude Code can switch to this API sign-in and bill your Console account.

`ai.model` can be `opus` (default), `sonnet`, `haiku` or a full model id. If Opus or Sonnet declines a request, the API automatically retries on a fallback model in the same call.

### What is sent to the AI

For each paper: its title, journal and abstract. Also your `my_research` description. Nothing else from your computer is sent.

Summaries can be wrong. Read the abstract (one click away on the page) before citing a paper.

## Sources and limits

- **Journals and preprints:** journals, ESSOAr and EGUsphere come from the Crossref API, arXiv from the arXiv API. A paper appears on the day its DOI is registered, which for some publishers is the accepted-article date.
- **Missing abstracts:** some publishers don't share abstracts with Crossref. research-news then tries the article page, identifying itself honestly (setting `fetch_missing_abstracts`, 0 = off). If a publisher answers with a browser check or refuses, research-news stops asking that publisher for the rest of the run and shows the title only. How often this happens depends on the publisher and on your computer.
- **Run times:** Crossref's free service handles one request at a time, so a run with 36 journals takes 1–3 minutes, plus about a minute for AI summaries.
- **Failures:** anything that fails is listed at the bottom of that day's page and in `logs/research-news.log`.

## Privacy

research-news has no server. It only contacts Crossref and arXiv (with journal ISSNs and dates), publisher pages for missing abstracts, and your chosen AI provider. If you give a contact email, it is sent to Crossref, as Crossref asks. Your settings, pages and history stay in your folder.

## Troubleshooting

- **`research-news: command not found`:** run `pipx ensurepath` and open a new terminal, or use `python3 -m research_news` (Windows: `py -m research_news`).
- **The morning run didn't happen:** run `research-news status` and look in `logs/`. On a Mac, check that the background item is still switched on and that the folder isn't in Documents, iCloud or OneDrive (see [Open it automatically every morning](#open-it-automatically-every-morning)).
- **"AI summaries off: the `claude` command was not found":** set `ai.claude_command` to the output of `which claude` (Windows: `where claude`).
- **"config.yaml has a mistake on line …":** open `config.yaml` in a text editor and fix that line. A note after a setting needs a space before its `#`, and indentation must use spaces, not tabs. Or run `research-news init --force` to start again.
- **Too many or too few papers:** adjust `broad_min_score`, `top_pick_min_score` and your topic weights, then run `research-news run --rerender`.

## Development

```bash
git clone https://github.com/senapatibalaji/research-news
cd research-news
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[test]"
pytest
```

The tests don't use the network. GitHub Actions runs them on macOS, Windows and Linux.

## License

MIT
