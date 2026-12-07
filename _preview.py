"""Render the TUI with stubbed API/tools so we can eyeball the layout."""

import io
import sys

sys.stdout.reconfigure(encoding="utf-8")

import nanocode

nanocode.OPENROUTER_KEY = "x"
nanocode.os.get_terminal_size = lambda: __import__("os").terminal_size((100, 40))

CALLS = [
    (
        "The build is failing for two reasons.\n\n"
        "First, **nanocode.py** calls `except KeyboardInterrupt, EOFError` which is\n"
        "only legal on Python 3.14, and second the icon gutter is not reserved space\n"
        "so\nwrapped lines shift left.\n\nHere is a long line that should wrap cleanly at the margin: "
        "aaaa bbbb cccc dddd eeee ffff gggg hhhh iiii jjjj kkkk llll mmmm nnnn oooo.",
        [
            ("bash", {"cmd": "pytest -q"}),
            ("read", {"path": "nanocode.py", "offset": 240, "limit": 6}),
        ],
    ),
    ("Done. Both issues are fixed.", []),
]

nanocode.run_tool.__globals__["run_tool"] = nanocode.run_tool
nanocode.TOOLS["bash"] = (
    nanocode.TOOLS["bash"][0],
    nanocode.TOOLS["bash"][1],
    lambda a: "1 failed, 3 passed in 0.42s\nline two\nline three\nline four",
)
nanocode.TOOLS["read"] = (
    nanocode.TOOLS["read"][0],
    nanocode.TOOLS["read"][1],
    lambda a: "240| def rule():\n241|     return 'x'\n242| ",
)


class FakeUsage:
    total_tokens = 1234
    cost = 0.0042


class FakeMsg:
    def __init__(self, content, tool_calls):
        class TC:
            def __init__(self, i, name, args):
                self.id = f"call_{i}"
                self.function = type("F", (), {"name": name, "arguments": args})()

        self.content = content
        self.tool_calls = [
            TC(i, name, __import__("json").dumps(args))
            for i, (name, args) in enumerate(tool_calls)
        ]


responses = [
    type(
        "R",
        (),
        {
            "usage": FakeUsage(),
            "choices": [type("C", (), {"message": FakeMsg(c, t)})()],
        },
    )()
    for c, t in CALLS
]

nanocode.call_api = lambda messages: responses.pop(0)

inputs = iter(["fix the build"])
nanocode.input = lambda prompt="": (print(prompt, end=""), next(inputs))[1]

nanocode.main()
