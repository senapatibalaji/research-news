"""Command line: research-news init | run | schedule | unschedule | status | journals | open."""

import argparse
import sys

from . import __version__
from .util import Home


def cmd_init(args, home):
    from . import setup
    from .schedule import schedule

    if home.config.exists() and not args.force:
        print(f"{home.config} already exists. Edit it directly, or run `research-news init --force` to start again.")
        return 1
    if args.defaults:
        setup.write_defaults(home)
        print(f"Wrote the default settings to {home.config}")
        return 0
    setup.wizard(home)
    when = setup.ask("\nRun every morning at what time? (e.g. 07:20; Enter to skip)")
    if when:
        try:
            print(schedule(home, when))
        except Exception as e:
            print(f"Could not schedule: {e}")
    if setup.yes("Make today's page now?"):
        return cmd_run(argparse.Namespace(no_open=False, no_ai=False, days=None, rerender=False), home)
    print("Done. Run `research-news run` whenever you like.")
    return 0


def cmd_run(args, home):
    from .config import ConfigError
    from .digest import run

    try:
        run(home, no_open=args.no_open, no_ai=args.no_ai, days=args.days, rerender=args.rerender)
    except (FileNotFoundError, ConfigError) as e:
        print(e)
        return 1
    return 0


def cmd_schedule(args, home):
    from .schedule import schedule

    if not home.config.exists():
        print(f"No config at {home.config}. Run `research-news init` first.")
        return 1
    try:
        print(schedule(home, args.time))
    except (ValueError, RuntimeError) as e:
        print(f"Could not schedule: {e}")
        return 1
    return 0


def cmd_unschedule(args, home):
    from .schedule import unschedule

    print(unschedule())
    return 0


def cmd_status(args, home):
    from .schedule import status
    from .summarise import find_claude

    print(f"research-news {__version__}")
    print(f"folder:    {home.root}")
    print(f"config:    {home.config} ({'found' if home.config.exists() else 'missing: run research-news init'})")
    latest = home.reports / "latest.html"
    print(f"latest:    {latest if latest.exists() else 'no page yet'}")
    print(f"schedule:  {status()}")
    print(f"claude:    {find_claude() or 'not found'}")
    return 0


def cmd_journals(args, home):
    from .sources import search_journals

    hits = search_journals(" ".join(args.query))
    if not hits:
        print("No journal found.")
    for h in hits:
        print(f"{h['issn']}  {h['name']}  ({h['publisher']})")
        print(f"    config line:  - {{name: \"{h['name']}\", issn: {h['issn']}}}")
    return 0


def cmd_open(args, home):
    from .digest import open_page

    latest = home.reports / "latest.html"
    if not latest.exists():
        print("No page yet. Run `research-news run` first.")
        return 1
    open_page(latest)
    return 0


def main(argv=None):
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--home", default=argparse.SUPPRESS,
                        help="research-news folder (default: ~/research-news or $RESEARCH_NEWS_HOME)")

    ap = argparse.ArgumentParser(prog="research-news", parents=[common],
                                 description="A daily page of new papers from the journals and preprint servers you follow.")
    ap.add_argument("--version", action="version", version=f"research-news {__version__}")
    sub = ap.add_subparsers(dest="command")

    p = sub.add_parser("init", parents=[common], help="set up: research topics, journals, AI, schedule")
    p.add_argument("--defaults", action="store_true", help="write the default settings without asking questions")
    p.add_argument("--force", action="store_true", help="overwrite an existing config.yaml")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("run", parents=[common], help="make today's page and open it")
    p.add_argument("--no-open", action="store_true", help="don't open the page in the browser")
    p.add_argument("--no-ai", action="store_true", help="skip AI summaries")
    p.add_argument("--days", type=int, help="look back N days, including papers already shown")
    p.add_argument("--rerender", action="store_true", help="rebuild today's page from saved data, without fetching")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("schedule", parents=[common], help="run every day at a set time, e.g. 07:20")
    p.add_argument("time", help="time of day, 24-hour, e.g. 07:20")
    p.set_defaults(func=cmd_schedule)

    p = sub.add_parser("unschedule", parents=[common], help="stop the daily run")
    p.set_defaults(func=cmd_unschedule)

    p = sub.add_parser("status", parents=[common], help="show folder, schedule and settings status")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("journals", parents=[common], help="find a journal's ISSN by name")
    p.add_argument("query", nargs="+", help="journal name, e.g. ocean science")
    p.set_defaults(func=cmd_journals)

    p = sub.add_parser("open", parents=[common], help="open the latest page")
    p.set_defaults(func=cmd_open)

    args = ap.parse_args(argv)
    if not args.command:
        ap.print_help()
        return 0
    return args.func(args, Home(getattr(args, "home", None))) or 0


if __name__ == "__main__":
    sys.exit(main())
