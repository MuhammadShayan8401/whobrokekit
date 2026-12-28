"""`whobroke mcp`: lets an AI coding assistant run analyses over stdio (Model Context Protocol)."""
import json
import subprocess
import sys

from . import __version__

VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")

TOOL = {
    "name": "analyze",
    "description": (
        "Find out whether a code change broke a failing test, by running it before and after the "
        "change. Returns related, unrelated, flaky or unsure, with the responsible lines. Use it "
        "before blaming or fixing a failure. Set uncommitted to true to check edits that are not "
        "committed yet, including to confirm a fix. It runs the repository's code on this machine."),
    "inputSchema": {
        "type": "object",
        "properties": {
            "test": {"type": "string", "description": "One test, e.g. tests/test_app.py::test_total. "
                                                      "Leave out to check all failing pytest tests."},
            "base": {"type": "string", "description": "Commit or branch before the change, e.g. main"},
            "uncommitted": {"type": "boolean", "description": "Test uncommitted work against HEAD"},
        },
        "additionalProperties": False,
    },
}


VERIFY = {
    "name": "verify_fix",
    "description": ("After fixing failing tests, confirm the fix: the named pytest tests must run and pass, "
                    "and the rest of the suite must have no new failures. Do not report a fix as done "
                    "unless this returns fixed: true. It runs the repository's code on this machine."),
    "inputSchema": {
        "type": "object",
        "properties": {"tests": {"type": "array", "items": {"type": "string"}, "minItems": 1,
                                 "description": "The tests that were failing before the fix"},
                       "base": {"type": "string", "description": "Commit before the fix, if committed"}},
        "required": ["tests"],
        "additionalProperties": False,
    },
}


def verify_command(arguments, repo, python):
    tests = arguments.get("tests")
    values = [*tests, arguments.get("base") or "HEAD"] if isinstance(tests, list) and tests else [None]
    if not all(isinstance(v, str) and v and not v.startswith("-") for v in values):
        raise ValueError("invalid tests or base")
    command = [sys.executable, "-m", "whobroke.cli", "verify", "--json",
               f"--repo={repo}", f"--python={python}", *(f"--test={t}" for t in tests)]
    if arguments.get("base"):
        command.append(f"--base={arguments['base']}")
    return command


def command_for(arguments, repo, python):
    """The CLI call for a tool request. Values cannot be mistaken for options."""
    command = [sys.executable, "-m", "whobroke.cli", "analyze", "--json",
               f"--repo={repo}", f"--python={python}"]
    for name in ("test", "base"):
        value = arguments.get(name)
        if value:
            if not isinstance(value, str) or value.startswith("-"):
                raise ValueError(f"invalid {name}")
            command.append(f"--{name}={value}")
    if arguments.get("uncommitted") is True:
        command.append("--uncommitted")
    return command


def brief(result):
    output = result.get("output", {}).get("head", "")
    return {"test": result["test"], "verdict": result["verdict"], "reason": result["reason"],
            "responsible_lines": result["culprits"], "next_step": result.get("next_step", ""),
            "failure_output": output[-1500:]}


def analyze(arguments, repo, python, build=command_for):
    """(text, is_error)"""
    try:
        command = build(arguments, repo, python)
    except ValueError as e:
        return str(e), True
    # stdin must not be shared: it carries the protocol.
    done = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    try:
        data = json.loads(done.stdout)
    except ValueError:
        return (done.stderr.strip() or done.stdout.strip() or "whobroke failed")[-3000:], True
    if "fixed" in data:
        pass
    elif "results" in data:
        data = {"results": [brief(r) for r in data["results"]], "not_checked": data["not_checked"]}
    else:
        data = brief(data)
    return json.dumps(data, indent=2), False


def reply_to(message, repo, python):
    """The JSON-RPC reply, or None for notifications."""
    if not isinstance(message, dict) or "id" not in message or "method" not in message:
        return None
    method, params = message["method"], message.get("params") or {}
    result = error = None
    if method == "initialize":
        asked = params.get("protocolVersion")
        result = {"protocolVersion": asked if asked in VERSIONS else VERSIONS[0],
                  "capabilities": {"tools": {}},
                  "serverInfo": {"name": "whobroke", "version": __version__}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [TOOL, VERIFY]}
    elif method == "tools/call" and params.get("name") == TOOL["name"]:
        text, failed = analyze(params.get("arguments") or {}, repo, python)
        result = {"content": [{"type": "text", "text": text}], "isError": failed}
    elif method == "tools/call" and params.get("name") == VERIFY["name"]:
        text, failed = analyze(params.get("arguments") or {}, repo, python, verify_command)
        result = {"content": [{"type": "text", "text": text}], "isError": failed}
    elif method == "tools/call":
        error = {"code": -32602, "message": "unknown tool"}
    else:
        error = {"code": -32601, "message": "method not found"}
    reply = {"jsonrpc": "2.0", "id": message["id"]}
    reply.update({"error": error} if error else {"result": result})
    return reply


def serve(repo, python):
    for line in sys.stdin.buffer:
        try:
            message = json.loads(line)
        except ValueError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        else:
            reply = reply_to(message, repo, python)
        if reply:
            sys.stdout.buffer.write((json.dumps(reply) + "\n").encode())
            sys.stdout.buffer.flush()
    return 0
