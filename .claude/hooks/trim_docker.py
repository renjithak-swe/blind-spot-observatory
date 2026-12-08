"""PreToolUse: cap docker compose/logs/build output to the last 50 lines, keeping docker's exit code."""
import json
import re
import sys

data = json.load(sys.stdin)
tool_input = data.get("tool_input", {})
cmd = tool_input.get("command", "")

follow_logs = re.search(r"\blogs\b.*(\s-[a-z]*f[a-z]*\b|--follow)", cmd)  # piping a follow stream to tail would hang
if re.match(r"^docker(\s+compose|\s+logs|\s+build)", cmd.strip()) and not follow_logs and not re.search(
    r"(--tail|--format|\|\s*(Select-Object|tail|head|findstr|grep))", cmd
):
    # tail is POSIX and ships with Git Bash on Windows; pipefail keeps docker's exit status.
    # newline before ")" so a trailing comment or heredoc terminator cannot swallow the closing paren
    tool_input["command"] = f"(set -o pipefail; ({cmd}\n) 2>&1 | tail -n 50)"
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "updatedInput": tool_input}}))
