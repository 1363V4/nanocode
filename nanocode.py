"""nanocode - minimal claude code alternative (1363V4 fork)"""

import json
import os
import re
import subprocess
import textwrap
from pathlib import Path

from dotenv import load_dotenv
from openai import APIError, OpenAI

NANOCODE_FOLDER = Path(__file__).resolve().parent
DEFAULT_ENV_PATH = (NANOCODE_FOLDER / ".env").as_posix()

MODEL = os.environ.get("MODEL", "deepseek/deepseek-v4.1-flash-1017")
MAX_TOKENS = 8192
BASH_TIMEOUT = 30
SHOW_COST = SHOW_TOKENS = True
BASE_URL = "https://openrouter.ai/api/v1"

RESET, BOLD, DIM = "\033[0m", "\033[1m", "\033[2m"
BLUE, CYAN, GREEN, RED = "\033[34m", "\033[36m", "\033[32m", "\033[31m"

MARGIN = "  "
GAP = "  "
TEXT_COL = len(MARGIN) + 1 + len(GAP)
INDENT = " " * TEXT_COL
SUB = INDENT + "  "
MAX_WIDTH = 92


def system_prompt():
    return f"Concise coding assistant. OS: {os.name}. cwd: {Path.cwd()}"


def columns():
    return max(30, min(os.get_terminal_size().columns, MAX_WIDTH) - TEXT_COL)


def read(args):
    lines = Path(args["path"]).read_text(encoding="utf-8").splitlines()
    offset = args.get("offset", 0)
    selected = lines[offset : offset + args.get("limit", len(lines))]
    return "".join(f"{offset + i + 1:4}| {line}" for i, line in enumerate(selected))


def write(args):
    Path(args["path"]).write_text(args["content"], encoding="utf-8")
    return "ok"


def edit(args):
    path = Path(args["path"])
    text, old, new = path.read_text(encoding="utf-8"), args["old"], args["new"]
    count = text.count(old)
    if not count:
        return "error: old_string not found"
    if count > 1 and not args.get("all"):
        return f"error: old_string appears {count} times, must be unique (use all=true)"
    path.write_text(
        text.replace(old, new, count if args.get("all") else 1), encoding="utf-8"
    )
    return "ok"


def glob(args):
    pattern = (Path(args.get("path", ".")) / args["pat"]).as_posix()
    files = sorted(
        Path(".").glob(pattern), key=lambda p: p.stat().st_mtime, reverse=True
    )
    return "\n".join(map(str, files)) or "none"


def grep(args):
    pattern = re.compile(args["pat"])
    hits = []
    for filepath in Path(args.get("path", ".")).rglob("*"):
        try:
            text = filepath.read_text(encoding="utf-8")
        except OSError, UnicodeDecodeError:
            continue
        for num, line in enumerate(text.splitlines(), 1):
            if pattern.search(line):
                hits.append(f"{filepath}:{num}:{line.rstrip()}")
    return "\n".join(hits[:50]) or "none"


def bash(args):
    proc = subprocess.Popen(
        args["cmd"],
        shell=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        output, _ = proc.communicate(timeout=BASH_TIMEOUT)
    except subprocess.TimeoutExpired:
        proc.kill()
        output, _ = proc.communicate()
        output += f"\n(timed out after {BASH_TIMEOUT}s)"
    for line in output.splitlines():
        print(f"{SUB}{DIM}│ {line.rstrip()}{RESET}", flush=True)
    return output.strip() or "(empty)"


TOOLS = {
    "read": (
        "Read file with line numbers (file path, not directory)",
        {"path": "string", "offset": "number?", "limit": "number?"},
        read,
    ),
    "write": ("Write content to file", {"path": "string", "content": "string"}, write),
    "edit": (
        "Replace old with new in file (old must be unique unless all=true)",
        {"path": "string", "old": "string", "new": "string", "all": "boolean?"},
        edit,
    ),
    "glob": (
        "Find files by pattern, sorted by mtime",
        {"pat": "string", "path": "string?"},
        glob,
    ),
    "grep": (
        "Search files for regex pattern",
        {"pat": "string", "path": "string?"},
        grep,
    ),
    "bash": ("Run shell command", {"cmd": "string"}, bash),
}


def run_tool(name, args):
    try:
        return TOOLS[name][2](args)
    except Exception as err:
        return f"error: {err}"


def make_schema():
    def params(spec):
        return {
            "type": "object",
            "properties": {
                name: {
                    "type": "integer"
                    if kind.rstrip("?") == "number"
                    else kind.rstrip("?")
                }
                for name, kind in spec.items()
            },
            "required": [name for name, kind in spec.items() if not kind.endswith("?")],
        }

    return [
        {
            "type": "function",
            "function": {"name": name, "description": desc, "parameters": params(spec)},
        }
        for name, (desc, spec, _fn) in TOOLS.items()
    ]


def call_api(messages):
    return client.chat.completions.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        messages=messages,
        tools=make_schema(),
        extra_body={"usage": {"include": True}},
    )


def render_markdown(text):
    return re.sub(r"\*\*(.+?)\*\*", BOLD + r"\1" + RESET, text)


def wrap(text, width):
    lines = []
    for paragraph in text.split("\n"):
        stripped = paragraph.strip()
        if not stripped:
            lines.append("")
            continue
        lead = paragraph[: len(paragraph) - len(paragraph.lstrip())]
        lines.extend(
            textwrap.wrap(stripped, width, initial_indent=lead, subsequent_indent=lead)
            or [lead]
        )
    return lines


def clip(text, limit):
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[: limit - 1].rstrip() + "…"


def block(icon, text, color=""):
    lines = wrap(text, columns())
    if not lines:
        return
    print(f"{MARGIN}{color}{icon}{RESET}{GAP}{render_markdown(lines[0])}")
    for line in lines[1:]:
        print(f"{INDENT}{render_markdown(line)}" if line else "")


def detail(text, color=DIM, icon="⎿"):
    print(f"{SUB}{color}{icon}{GAP}{clip(text, columns())}{RESET}")


def tool_line(name, preview):
    label = f"{GREEN}{name.capitalize()}{RESET}"
    args = f"{DIM}{clip(preview, columns() - len(name) - 4)}{RESET}"
    print(f"{MARGIN}{GREEN}⏺{RESET}{GAP}{label}({args})")


def error(text):
    print(f"{MARGIN}{RED}⏺{RESET}{GAP}{RED}{clip(text, columns() - 12)}{RESET}")


def rule():
    return f"{MARGIN}{DIM}{'─' * (columns() + 1 + len(GAP))}{RESET}"


def print_usage(response, session):
    usage = getattr(response, "usage", None)
    if not usage:
        return
    session["tokens"] += usage.total_tokens
    cost = getattr(usage, "cost", None)
    if cost is not None:
        session["cost"] += cost
    bits = []
    if SHOW_TOKENS:
        bits.append(f"{usage.total_tokens} tokens")
    if SHOW_COST and cost is not None:
        bits.append(f"${cost:.4f}")
    if bits:
        print(f"\n{INDENT}{DIM}{' · '.join(bits)}{RESET}")


def run_turn(messages, session):
    while True:
        try:
            response = call_api(messages)
        except APIError as err:
            error(f"API error: {err}")
            messages.pop()
            return
        print_usage(response, session)
        msg = response.choices[0].message
        tool_calls = msg.tool_calls or []
        if msg.content:
            print()
            block("⏺", msg.content, CYAN)
        entry = {"role": "assistant", "content": msg.content}
        if tool_calls:
            entry["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                }
                for tc in tool_calls
            ]
        messages.append(entry)
        if not tool_calls:
            return
        for tc in tool_calls:
            args = json.loads(tc.function.arguments)
            print()
            tool_line(
                tc.function.name, str(next(iter(args.values())))[:50] if args else ""
            )
            result = run_tool(tc.function.name, args)
            lines = result.split("\n")
            detail(
                lines[0] + (f"  (+{len(lines) - 1} lines)" if len(lines) > 1 else "")
            )
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": result})


def main():
    print(f"\n{MARGIN}{BOLD}{CYAN}nanocode{RESET}{GAP}{DIM}{MODEL} · OpenRouter{RESET}")
    print(f"{MARGIN}{DIM}/q quit  ·  /c clear{RESET}")
    messages = [{"role": "system", "content": system_prompt()}]
    session = {"tokens": 0, "cost": 0.0}
    while True:
        try:
            print(f"\n{rule()}")
            user_input = input(f"{MARGIN}{BOLD}{BLUE}❯{RESET}{GAP}").strip()
            if not user_input:
                continue
            if user_input in ("/q", "exit"):
                break
            if user_input == "/c":
                messages = [{"role": "system", "content": system_prompt()}]
                block("⏺", "Conversation cleared", GREEN)
                continue
            messages.append({"role": "user", "content": user_input})
            print()
            run_turn(messages, session)
        except KeyboardInterrupt, EOFError:
            break
        except Exception as err:
            error(f"Error: {err}")
    print(
        f"\n{MARGIN}{DIM}session: {session['tokens']} tokens · ${session['cost']:.4f}{RESET}"
    )


load_dotenv(DEFAULT_ENV_PATH)
client = OpenAI(base_url=BASE_URL, api_key=os.environ["OPENROUTER_API_KEY"])

if __name__ == "__main__":
    main()
