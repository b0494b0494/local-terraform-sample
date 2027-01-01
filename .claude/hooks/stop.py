#!/usr/bin/env python3
"""Stop hook: do not finish a turn that leaves broken syntax or specs behind.

Runs only the fast checks (no Docker) and blocks at most once per stop.
"""
import json
import os
import subprocess
import sys


def main():
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    if event.get("stop_hook_active"):
        return 0
    root = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    try:
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=root, capture_output=True,
                               text=True, timeout=10, check=True).stdout.strip()
        if not dirty:
            return 0
        result = subprocess.run(["scripts/verify.sh", "fast"], cwd=root, capture_output=True,
                                text=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as error:
        print(f"stop hook skipped: {type(error).__name__}", file=sys.stderr)
        return 0
    if result.returncode == 1:  # 2 means a tool is missing, which the agent cannot fix
        tail = (result.stdout + result.stderr)[-2000:]
        print(json.dumps({"decision": "block",
                          "reason": f"scripts/verify.sh fast failed. Fix it or report why you cannot:\n{tail}"}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
