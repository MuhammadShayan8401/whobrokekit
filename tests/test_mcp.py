import json
import subprocess
import sys

from test_whobroke import GOOD, make_repo

BAD = GOOD.replace("a + b", "a - b")


def talk(path, *messages):
    lines = "".join(json.dumps({"jsonrpc": "2.0", **m}) + "\n" for m in messages)
    done = subprocess.run([sys.executable, "-m", "whobroke.cli", "mcp", "--repo", str(path),
                           "--python", sys.executable], input=lines, capture_output=True,
                          text=True, encoding="utf-8", timeout=120)
    return [json.loads(line) for line in done.stdout.splitlines()]


def call(number, **arguments):
    return {"id": number, "method": "tools/call", "params": {"name": "analyze", "arguments": arguments}}


def test_session(tmp_path):
    make_repo(tmp_path, BAD)
    replies = talk(tmp_path,
                   {"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
                   {"method": "notifications/initialized"},
                   {"id": 2, "method": "tools/list"},
                   call(3, test="test_app.py::test_total"),
                   call(4, base="--output=x"))
    assert [r["id"] for r in replies] == [1, 2, 3, 4]
    assert [t["name"] for t in replies[1]["result"]["tools"]] == ["analyze", "verify_fix"]
    assert replies[1]["result"]["tools"][0]["name"] == "analyze"
    found = json.loads(replies[2]["result"]["content"][0]["text"])
    assert (found["verdict"], found["responsible_lines"]) == ("related", ["app.py:2"])
    assert replies[3]["result"]["isError"]
