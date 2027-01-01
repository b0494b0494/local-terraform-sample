#!/usr/bin/env python3
"""PreToolUse hook: deny access to secrets, ask before changing a cluster or the harness.

This matches command text and can be bypassed (variables, scripts, encodings).
It is a second line of defence; the real protection is not giving an agent a
kubeconfig or real credentials.
"""
import json
import os
import re
import shlex
import sys

SECRET = re.compile(
    r"(^|/)(\.env(\.(?!example$)[\w.*?-]+)?\*?|[^/]+\.(pem|p12|pfx)|[^/]+\.tfstate(\.backup)?\*?|[^/]+\.tfvars"
    r"|kubeconfig|\.netrc|id_(rsa|ed25519|ecdsa)|credentials\.json|secrets\.ya?ml)$|(^|/)\.kube/config$"
)
KEY_FILE = re.compile(r"[^/]+\.key$")
START = r"(?:^|[;&|(\n]\s*)"
HARNESS_PATH = r"(\.claude/|scripts/(verify\.sh|guard\.py|Dockerfile\.verify)|\.gitleaks\.toml)"
CONFIRM = {
    "changes infrastructure": r"\bterraform\b(\s+-\S+)*\s+(apply|destroy|import|state)\b",
    "reads Terraform secrets": r"\bterraform\b[^;&|\n]*\boutput\b[^;&|\n]*-json",
    "changes the cluster": r"\bkubectl\b[^;&|\n]*\s(apply|delete|patch|scale|exec|replace|edit|create|rollout|drain|cordon)\b",
    "reads cluster secrets": r"\bkubectl\b[^;&|\n]*\bget\s+secrets?\b",
    "changes a Helm release": r"\bhelm\b[^;&|\n]*\s(install|upgrade|uninstall|rollback)\b",
    "runs a cluster-changing make target": r"\bmake\b[^;&|\n]*\s(k8s-[\w-]+|terraform-apply|terraform-destroy|clean)\b",
    "switches blue-green traffic": START + r"(?:(?:ba)?sh\s+)?\S*blue-green-(switch|rollback)\.sh",
    "publishes commits": r"\bgit\b(?![^;&|\n]*\bstash\b)[^;&|\n]*\spush\b",
    "skips git hooks": r"\bgit\b[^;&|\n]*\s--no-verify\b",
    "deletes volumes": r"\bdocker[ -]compose\b[^;&|\n]*\bdown\b[^;&|\n]*(\s-v\b|--volumes)",
    "writes to the agent harness": (
        r"(>>?\s*[\"']?\S*" + HARNESS_PATH + r")"
        r"|(\b(tee|rm|mv|cp|chmod|truncate|ln)\b|\bsed\b[^;&|\n]*\s-i)[^;&|\n]*" + HARNESS_PATH
    ),
}
# Mounting the filesystem root, a whole home directory or the Docker socket
HOST_MOUNT = re.compile(
    r"\bdocker\b[^;&|\n]*(?:-v|--volume)[ =]+[\"']?"
    r"(?:/|~/?|\$HOME/?|\$\{HOME\}/?|/(?:Users|home)/[^/:\s\"']+/?|/var/run/docker\.sock)[\"']?:"
)


def words_of(command):
    """Split into shell words, treating ; | & < > ( ) as separators."""
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        words = list(lexer)
    except ValueError:
        words = re.split(r"[\s;&|<>()]+", command)
    # --env-file=.env and VAR=.env
    return [part for word in words for part in word.split("=")]


def is_secret(path, cwd=""):
    if SECRET.search(path):
        return True
    # "env.value.key" in a grep pattern is not a file; require a path or an existing file
    return bool(KEY_FILE.search(path)) and ("/" in path or os.path.exists(os.path.join(cwd, path)))


def decide(tool, tool_input, cwd=""):
    """Return (decision, reason) where decision is "deny", "ask" or None."""
    if tool in ("Read", "Edit", "Write", "NotebookEdit", "Grep"):
        keys = ("file_path", "notebook_path", "path", "glob") if tool == "Grep" else ("file_path", "notebook_path")
        for path in (str(tool_input[key]) for key in keys if tool_input.get(key)):
            if SECRET.search(path) or KEY_FILE.search(path):
                return "deny", f"secret file: {path}"
            if tool in ("Edit", "Write", "NotebookEdit") and re.search(HARNESS_PATH, path):
                return "ask", f"edits the agent harness: {path}"
    if tool == "Bash":
        command = str(tool_input.get("command", "")).replace("\\\n", " ")
        for word in words_of(command):
            if is_secret(word, cwd):
                return "deny", f"command refers to a secret file: {word}"
        if HOST_MOUNT.search(command):
            return "deny", "mounts the home directory, root or the Docker socket into a container"
        for reason, pattern in CONFIRM.items():
            if re.search(pattern, command):
                return "ask", reason
    return None, ""


def main():
    try:
        event = json.load(sys.stdin)
        decision, reason = decide(event["tool_name"], event.get("tool_input") or {}, event.get("cwd") or "")
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        print(f"guard hook could not read its input: {type(error).__name__}", file=sys.stderr)
        return 2  # fail closed
    if decision:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision,
            "permissionDecisionReason": reason,
        }}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
