> I forked this tool to make it compatible with OpenRouter (it's cheaper than Claude Code).

# nanocode

Minimal Claude Code alternative. Zero configuration, reads the repo's code
and gets to work.

## Features

- Full agentic loop with tool use
- Tools: `read`, `write`, `edit`, `glob`, `grep`, `bash`
- Conversation history
- Colored terminal output

## Usage

1. `git clone` this repo
2. Add a `.env` file with your OpenRouter API key: `OPENROUTER_API_KEY="your-key"`
3. Run `uv run nanocode.py`

## Configuration

There is no config file. Personalization is a constant at the top of
`nanocode.py` (`MODEL`), which can also be overridden per-run with the `MODEL`
environment variable:

```bash
MODEL=anthropic/claude-sonnet-5 uv run nanocode.py
```

The API key is read from `.env` in the nanocode folder, wherever you run it
from. Display options (`SHOW_COST`, `SHOW_TOKENS`), `MAX_TOKENS` and
`BASH_TIMEOUT` are plain constants in the same block.

## Commands

- `/c` - Clear conversation
- `/q` - Quit

## Tools

| Tool    | Description                               |
| ------- | ----------------------------------------- |
| `read`  | Read file with line numbers, offset/limit |
| `write` | Write content to file                     |
| `edit`  | Replace string in file (must be unique)   |
| `glob`  | Find files by pattern, sorted by mtime    |
| `grep`  | Search files for regex                    |
| `bash`  | Run shell command                         |

## Example

```
────────────────────────────────────────
❯ what files are here?
────────────────────────────────────────

⏺ Glob(**/*.py)
  ⎿  nanocode.py

⏺ There's one Python file: nanocode.py
```

## Using nanocode from another directory

Let's say for example that you cloned nanocode repository on your home folder.

To use it on a project in another folder, simply call:

```bash
uv run --project ~/nanocode/ ~/nanocode/nanocode.py
```

from your folder. The `.env` is always resolved relative to the nanocode
folder, so the same key works everywhere.
