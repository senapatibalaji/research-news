"""Daily scheduling: launchd (macOS), Task Scheduler (Windows), cron (Linux)."""

import os
import re
import shlex
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape

LABEL = "io.github.research-news.daily"   # macOS launchd label
TASK = "research-news"                     # Windows task name / cron marker
CRON_MARK = "# research-news"


def parse_time(text):
    m = re.fullmatch(r"\s*(\d{1,2})[:.](\d{2})\s*", text or "")
    if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
        raise ValueError(f"'{text}' is not a time like 07:20")
    return int(m.group(1)), int(m.group(2))


def run_args(home):
    """The command the scheduler runs."""
    exe = Path(sys.executable)
    if os.name == "nt":  # pythonw.exe runs without a console window
        w = exe.with_name("pythonw.exe")
        exe = w if w.exists() else exe
    args = [str(exe), "-m", "research_news", "run"]
    if not home.is_default():
        args += ["--home", str(home.root)]
    return args


def path_env():
    home = os.path.expanduser("~")
    return os.pathsep.join([f"{home}/.local/bin", "/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin"])


# ----------------------------------------------------------------------------- macOS

def plist_path():
    return Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"


def launchd_plist(home, hour, minute):
    args = "".join(f"<string>{escape(a)}</string>" for a in run_args(home))
    log = escape(str(home.root / "logs" / "scheduler.log"))
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>{LABEL}</string>
  <key>ProgramArguments</key><array>{args}</array>
  <key>EnvironmentVariables</key><dict><key>PATH</key><string>{escape(path_env())}</string></dict>
  <key>StartCalendarInterval</key><dict><key>Hour</key><integer>{hour}</integer><key>Minute</key><integer>{minute}</integer></dict>
  <key>RunAtLoad</key><false/>
  <key>StandardOutPath</key><string>{log}</string>
  <key>StandardErrorPath</key><string>{log}</string>
</dict>
</plist>
"""


def mac_protected(home):
    """Folders macOS does not let background jobs read without extra permission."""
    h = Path.home()
    protected = [h / "Documents", h / "Desktop", h / "Downloads", h / "Library" / "CloudStorage",
                 h / "Library" / "Mobile Documents"]
    return any(home.root == p or p in home.root.parents for p in protected)


def _mac_schedule(home, hour, minute):
    p = plist_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    (home.root / "logs").mkdir(parents=True, exist_ok=True)
    domain = f"gui/{os.getuid()}"
    subprocess.run(["launchctl", "bootout", domain, str(p)], capture_output=True)
    p.write_text(launchd_plist(home, hour, minute), encoding="utf-8")
    r = subprocess.run(["launchctl", "bootstrap", domain, str(p)], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"launchctl failed: {r.stderr.strip()}")
    msg = f"Scheduled with launchd ({p})."
    if mac_protected(home):
        msg += ("\nWarning: your research-news folder is inside Documents, Desktop, Downloads or a cloud folder. "
                "macOS may stop background jobs from reading it. If the morning run does not happen, move the "
                "folder (e.g. to ~/research-news) or see the README section on macOS.")
    return msg


def _mac_unschedule():
    p = plist_path()
    subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}", str(p)], capture_output=True)
    existed = p.exists()
    if existed:
        p.unlink()
    return "Removed the launchd job." if existed else "No launchd job was installed."


def _mac_status():
    r = subprocess.run(["launchctl", "print", f"gui/{os.getuid()}/{LABEL}"], capture_output=True, text=True)
    return "scheduled (launchd)" if r.returncode == 0 else "not scheduled"


# ----------------------------------------------------------------------------- Windows

def _ps_quote(s):
    return "'" + str(s).replace("'", "''") + "'"


def windows_script(home, hour, minute):
    args = run_args(home)
    arg_str = subprocess.list2cmdline(args[1:])
    return (f"$a = New-ScheduledTaskAction -Execute {_ps_quote(args[0])} -Argument {_ps_quote(arg_str)}; "
            f"$t = New-ScheduledTaskTrigger -Daily -At {_ps_quote(f'{hour:02d}:{minute:02d}')}; "
            "$s = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries "
            "-DontStopIfGoingOnBatteries; "
            f"Register-ScheduledTask -TaskName {_ps_quote(TASK)} -Action $a -Trigger $t -Settings $s -Force | Out-Null")


def _powershell(script):
    return subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                          capture_output=True, text=True)


def _win_schedule(home, hour, minute):
    r = _powershell(windows_script(home, hour, minute))
    if r.returncode != 0:
        raise RuntimeError(f"Task Scheduler failed: {(r.stderr or r.stdout).strip()}")
    return f"Scheduled in Windows Task Scheduler as '{TASK}'. If the PC is off at that time, it runs when it is next on."


def _win_unschedule():
    r = _powershell(f"Unregister-ScheduledTask -TaskName {_ps_quote(TASK)} -Confirm:$false")
    return "Removed the scheduled task." if r.returncode == 0 else "No scheduled task was installed."


def _win_status():
    r = _powershell(f"Get-ScheduledTask -TaskName {_ps_quote(TASK)} | Out-Null")
    return "scheduled (Task Scheduler)" if r.returncode == 0 else "not scheduled"


# ----------------------------------------------------------------------------- Linux

def cron_line(home, hour, minute):
    uid = os.getuid()
    env = (f"DISPLAY=:0 XDG_RUNTIME_DIR=/run/user/{uid} "
           f"DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/{uid}/bus PATH={shlex.quote(path_env())}")
    cmd = " ".join(shlex.quote(a) for a in run_args(home))
    return f"{minute} {hour} * * * {env} {cmd} >/dev/null 2>&1 {CRON_MARK}"


def _crontab_lines():
    try:
        r = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
    except FileNotFoundError:
        raise RuntimeError("the `crontab` command was not found. Install cron (e.g. `sudo apt install cron`).")
    lines = r.stdout.splitlines() if r.returncode == 0 else []
    return [line for line in lines if CRON_MARK not in line]


def _write_crontab(lines):
    text = "\n".join(lines) + ("\n" if lines else "")
    r = subprocess.run(["crontab", "-"], input=text, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"crontab failed: {r.stderr.strip()}")


def _linux_schedule(home, hour, minute):
    lines = _crontab_lines() + [cron_line(home, hour, minute)]
    _write_crontab(lines)
    return ("Scheduled with cron. If the page does not open by itself, bookmark reports/latest.html "
            "in your research-news folder.")


def _linux_unschedule():
    before = subprocess.run(["crontab", "-l"], capture_output=True, text=True).stdout
    _write_crontab(_crontab_lines())
    return "Removed the cron job." if CRON_MARK in before else "No cron job was installed."


def _linux_status():
    r = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
    return "scheduled (cron)" if r.returncode == 0 and CRON_MARK in r.stdout else "not scheduled"


# ----------------------------------------------------------------------------- public

def schedule(home, time_text):
    hour, minute = parse_time(time_text)
    if sys.platform == "darwin":
        return _mac_schedule(home, hour, minute)
    if os.name == "nt":
        return _win_schedule(home, hour, minute)
    return _linux_schedule(home, hour, minute)


def unschedule():
    if sys.platform == "darwin":
        return _mac_unschedule()
    if os.name == "nt":
        return _win_unschedule()
    return _linux_unschedule()


def status():
    if sys.platform == "darwin":
        return _mac_status()
    if os.name == "nt":
        return _win_status()
    return _linux_status()
