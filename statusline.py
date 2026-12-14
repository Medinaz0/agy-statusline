#!/usr/bin/env python3
import json
from pathlib import Path
import math
import ntpath
import os
import sys
import subprocess
import re
import unicodedata

RESET = "\033[0m"
BOLD = "\033[1m"
ROOT = Path(__file__).resolve().parent


def read_config(path):
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (ValueError, OSError):
        return {}


OPTIONS = read_config(ROOT / "config.json") | read_config(ROOT / "local.json")
theme = str(OPTIONS.get("theme", "tokyo-night"))
palette = read_config(ROOT / "themes" / "tokyo-night.json")
if re.fullmatch(r"[\w-]+", theme) and theme != "tokyo-night":
    palette.update(read_config(ROOT / "themes" / (theme + ".json")))


def color(key):
    value = str(palette.get(key, ""))
    if not re.fullmatch("#[0-9a-fA-F]{6}", value):
        return RESET
    rgb = ";".join(str(int(value[i:i+2], 16)) for i in (1, 3, 5))
    return f"\033[38;2;{rgb}m"


MODEL, FOLDER, CYAN, GREEN, YELLOW, RED, GRAY, TIMER = map(
    color, "model folder cyan green yellow red gray timer".split())
ICONS = OPTIONS.get("icons", True)
PROVIDERS = {
    "gemini": ("Gemini", color("gemini")),
    "3p": (str(OPTIONS.get("third_party_label", "Claude")), color("3p")),
}


def obj(value):
    return value if isinstance(value, dict) else {}


def number(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
        return value
    return None


def paint(text, color):
    return f"{color}{text}{RESET}"


def safe_text(value):
    return "".join(c for c in str(value) if c.isprintable())


def meter(percent, color, size):
    filled = min(size, max(0, int(percent * size / 100 + 0.5)))
    return paint("▮" * filled, color) + paint("▯" * (size - filled), GRAY)


def reset_time(seconds):
    seconds = number(seconds)
    if seconds is None or seconds < 0:
        return "—"
    if seconds == 0:
        return "0m"
    if seconds < 60:
        return "<1m"
    days, rest = divmod(int(seconds), 86400)
    hours, minutes = divmod(rest // 60, 60)
    if days:
        return f"{days}d {hours}h"
    if hours:
        return f"{hours}h {minutes:02d}m"
    return f"{minutes}m"


def context_line(context, size):
    pct = number(context.get("used_percentage"))
    if pct is None or context.get("context_window_size") == 0 or ("current_usage" in context and context["current_usage"] is None) or not 0 <= pct <= 100:
        return paint("Context N/D", GRAY)
    color = RED if pct >= 85 else YELLOW if pct >= 65 else GREEN
    return " ".join((paint("Context", CYAN), paint(f"{pct:.0f}%", BOLD + color),
                     meter(pct, CYAN, size)))


def quota_line(label, bucket, size, provider_color):
    prefix = label + " " if label else ""
    if bucket.get("disabled"):
        return paint(prefix + "deshabilitada", GRAY)
    fraction = number(bucket.get("remaining_fraction"))
    if fraction is None or not 0 <= fraction <= 1:
        return paint(prefix + "N/D", GRAY)
    pct = fraction * 100
    color = RED if pct < 20 else YELLOW if pct < 50 else GREEN
    timer = reset_time(bucket.get("reset_in_seconds"))
    return prefix + " ".join((paint(f"{pct:3.0f}%", BOLD + color),
                              meter(pct, provider_color, size),
                              paint("↻ " + timer, TIMER)))


def cells(text):
    return sum(0 if unicodedata.combining(c) else
               2 if unicodedata.east_asian_width(c) in "WF" else 1
               for c in re.sub(r"\033\[[0-9;]*m", "", text))


def shorten(text, limit):
    if cells(text) <= limit:
        return text
    result = ""
    for c in text:
        if cells(result) + cells(c) >= limit:
            break
        result += c
    return result + "…" if limit else ""


SEP = paint(" │ ", GRAY)


def fit(parts, width):
    result = []
    for part in parts:
        if part and cells(SEP.join(result + [part])) <= width:
            result.append(part)
    return SEP.join(result)


def git_info(path):
    if not isinstance(path, str) or not path:
        return ""
    try:
        raw = subprocess.check_output(
            ["git", "--no-optional-locks", "-C", path, "status", "--porcelain=v2",
             "--branch", "-z", "--untracked-files=normal", "--ignore-submodules=dirty"],
            stderr=subprocess.DEVNULL, timeout=0.12)
    except (OSError, ValueError, subprocess.SubprocessError):
        return ""
    records = iter(raw.decode(errors="replace").split("\0"))
    branch = oid = ""
    staged = changed = new = 0
    for row in records:
        if row.startswith("# branch.head "):
            branch = row[14:]
        elif row.startswith("# branch.oid "):
            oid = row[13:20]
        elif row.startswith("? "):
            new += 1
        elif row.startswith(("1 ", "2 ", "u ")):
            staged += row[2] != "."
            changed += row[3] != "."
            if row.startswith("2 "):
                next(records, None)
    if not branch:
        return ""
    label = oid if branch == "(detached)" else safe_text(branch)
    counts = "".join(f" {symbol}{n}" for symbol, n in
                     (("+", staged), ("~", changed), ("?", new)) if n)
    return paint((" " if ICONS else "git ") + shorten(label, 20) + counts, GREEN)


def compact(n):
    for scale, suffix in ((1e9, "B"), (1e6, "M"), (1e3, "k")):
        if n >= scale:
            return f"{n / scale:.1f}".removesuffix(".0") + suffix
    return str(int(n))


def working_directory(data):
    workspace = obj(data.get("workspace"))
    cwd = data.get("cwd")
    path = workspace.get("current_dir") or workspace.get("project_dir") or cwd
    if not isinstance(path, str) or not path:
        return ""
    if ntpath.isabs(path):
        return path
    if isinstance(cwd, str) and ntpath.isabs(cwd):
        paths = ntpath if ntpath.splitdrive(cwd)[0] else os.path
        return paths.normpath(paths.join(cwd, path))
    return os.path.abspath(path)


def shorten_path(path, limit):
    if limit < 2:
        return ""
    if cells(path) <= limit:
        return path
    # Keep the longest suffix starting at a directory boundary.
    start = len(path)
    remaining = limit - 1
    while start and remaining >= cells(path[start - 1]):
        start -= 1
        remaining -= cells(path[start])
    for index in range(start, len(path) - 1):
        if path[index] in "/\\":
            return "…" + path[index:]
    return "…" + path[start:] if start < len(path) else ""


def summary(data, width, title):
    path = working_directory(data)
    vcs = obj(data.get("vcs"))
    git = git_info(path) if OPTIONS.get("git", True) and vcs.get("type", "git") == "git" else ""
    state = {
        "idle": ("Idle", TIMER), "working": ("Working", GREEN),
        "tool_use": ("Tool Use", CYAN), "reviewing": ("Reviewing", MODEL),
        "authenticating": ("Auth", YELLOW), "initializing": ("Starting", TIMER),
        "error": ("Error", RED),
    }.get(str(data.get("agent_state")))
    if data.get("tool_confirmation_pending"):
        state = ("Approval", YELLOW)
    status = paint("● " + state[0], state[1]) if state else ""
    room = width - cells(status) - 3 if status else width
    parts = [paint(shorten(title, room), MODEL)] if room >= 3 else []
    icon = ("󰉋 " if ICONS else "")
    available = room - cells(fit(parts, room)) - cells(SEP)
    if git and cells(git) <= available:
        available -= cells(git) + cells(SEP)
    folder = shorten_path(safe_text(path), available - cells(icon))
    if folder:
        parts.append(paint(icon + folder, FOLDER))
    parts.append(git)
    header = fit(parts, room)
    print(fit([header, status], width) or paint(shorten(title, width), MODEL))

    ctx = obj(data.get("context_window"))
    usage = obj(ctx.get("current_usage"))
    cap = number(ctx.get("context_window_size"))
    pct = number(ctx.get("used_percentage"))
    capacity = ""
    if cap and cap > 0 and pct is not None and "N/D" not in context_line(ctx, 8):
        capacity = paint(f" ≈{compact(round(cap * pct / 100))}/{compact(cap)}", TIMER)
    extras = []
    for symbol, value, color in (
        ("↓", ctx.get("total_input_tokens"), CYAN),
        ("↑", ctx.get("total_output_tokens"), MODEL),
        ("Cache", usage.get("cache_read_input_tokens"), FOLDER)):
        if not OPTIONS.get("cache" if symbol == "Cache" else "tokens", True):
            continue
        if number(value) is not None and value >= 0:
            extras.append(paint(symbol + " " + compact(value), color))
    cost = number(obj(data.get("cost")).get("total_usd"))
    if OPTIONS.get("cost", True) and cost is not None and cost >= 0:
        extras.append(paint(f"≈${cost:.2f}", GREEN))
    prefix = paint("│ ", GRAY)
    for size in range(8, 2, -1):
        base = prefix + context_line(ctx, size)
        if cells(SEP.join([base + capacity] + extras)) <= width:
            break
    if cells(base + capacity) <= width:
        base += capacity
    if cells(base) > width:
        base = paint(shorten(re.sub(r"\033\[[0-9;]*m", "", base), width), CYAN)
    print(fit([base] + extras, width))

    if not OPTIONS.get("activity", True):
        return
    agents = data.get("subagents")
    active = sum(obj(a).get("status") == "running" for a in agents) if isinstance(agents, list) else 0
    activity = []
    for label, n in (("Agents", active), ("Tasks", data.get("task_count")),
                     ("Queue", data.get("pending_input_count")), ("Artifacts", data.get("artifact_count"))):
        if number(n) and n > 0:
            activity.append(paint(f"{label} {n}", CYAN))
    if obj(data.get("sandbox")).get("enabled"):
        activity.append(paint("󰌾 Sandbox" if ICONS else "Sandbox", GREEN))
    line = fit(activity, width - 2)
    if line:
        print(prefix + line)


def main():
    try:
        data = obj(json.load(sys.stdin))
    except (ValueError, OSError):
        data = {}
    model = obj(data.get("model"))
    name = safe_text(model.get("display_name") or model.get("id") or "Sin modelo")
    width = max(1, int(number(data.get("terminal_width")) or 80) - 1)
    summary(data, width, "◆ " + name)

    if not OPTIONS.get("quotas", True):
        return
    quota = obj(data.get("quota"))
    groups = {"gemini": {"5h": {}, "weekly": {}}}
    for key, value in quota.items():
        provider, _, period = key.rpartition("-")
        if not provider or period not in ("5h", "weekly"):
            provider, period = key, ""
        groups.setdefault(provider, {})[period] = obj(value)

    entries = []
    for key, buckets in groups.items():
        label, color = PROVIDERS.get(key, (safe_text(key).upper(), CYAN))
        label = shorten(safe_text(label), min(16, width // 4))
        periods = [(period, buckets[k]) for k, period in
                   (("5h", "5h"), ("weekly", "7d"), ("", "")) if k in buckets]
        entries.append((label, color, periods))

    padding = max(cells(label) for label, _, _ in entries)
    for size in range(8, 2, -1):
        rows = [[quota_line(period, bucket, size, color) for period, bucket in periods]
                for _, color, periods in entries]
        first = max(cells(row[0]) for row in rows)
        lines = []
        for (label, color, _), row in zip(entries, rows):
            line = paint(label, color) + " " * (padding - cells(label) + 2) + row[0]
            if len(row) > 1:
                line += " " * (first - cells(row[0]) + 3) + row[1]
            lines.append(line)
        if all(cells(line) + 3 <= width for line in lines):
            break
    else:
        lines = []
        for label, color, periods in entries:
            for period, bucket in periods:
                for size in range(8, 0, -1):
                    line = paint(label, color) + " " * (padding - cells(label) + 2)
                    line += quota_line(period, bucket, size, color)
                    if cells(line) + 3 <= width:
                        break
                lines.append(line)

    for i, line in enumerate(lines):
        branch = "╰─ " if i == len(lines) - 1 else "├─ "
        line = paint(branch, GRAY) + line
        if cells(line) > width:
            line = shorten(re.sub(r"\033\[[0-9;]*m", "", line), width)
        print(line)


if __name__ == "__main__":
    main()
