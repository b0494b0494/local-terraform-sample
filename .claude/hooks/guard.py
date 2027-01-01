#!/usr/bin/env python3
"""PreToolUse hook: deny access to secrets, ask before changing a cluster or the harness.

This matches command text and can be bypassed (variables, scripts, recursive
search, encodings). It is a second line of defence; the real protection is not
giving an agent a kubeconfig or real credentials.
"""
import json
import os
import re
import shlex
import sys

SECRET = re.compile(
    r"(^|/)(\.env(\.(?!example$)[\w.*?-]+)?\*?|\.e(nv?)?[*?][\w.*?-]*|[^/]+\.(pem|p12|pfx)"
    r"|[^/]+\.tfstate(\.backup)?\*?|[^/]+\.tfvars|tfplan|[^/]+\.tfplan"
    r"|kubeconfig|\.netrc|id_(rsa|ed25519|ecdsa)|credentials\.json|secrets\.ya?ml)$|(^|/)\.kube/config$"
)
KEY_FILE = re.compile(r"[^/]+\.key$")

# Commands that name a secret file without showing its contents
HARMLESS = [
    r"\bcp\s+(-\w+\s+)*\S*\.env\.example\s+\S*\.env\b",
    r"\bdocker[ -]compose\s+--env-file[ =]\S+\s+(up|down|build|ps|stop)\b",
    r"\bgit\s+check-ignore\b[^;&|\n]*",
    # only a find that is the whole command: "cat $(find ...)" reads the file
    r"^\s*find\b(?![^;&|\n`]*(-exec|\$\())[^;&|\n`]*$",
    # writing or applying a saved plan (apply still asks for confirmation)
    r"-out[= ]\S*tfplan\b",
    r"(?<=\bapply )\S*tfplan\b",
]

START = r"(?:^|[;&|(\n]\s*)"
# Keep in step with PROTECTED in scripts/guard.py. Matched against project-relative paths.
HARNESS_FILES = (
    r"(\.claude/(?!worktrees/)|\.agents/skills/|scripts/(verify\.sh|guard\.py|Dockerfile\.verify)|\.gitleaks(\.toml|ignore)"
    r"|\.github/workflows/|evals/|AGENTS\.md|CLAUDE\.md|openspec/specs/|tests/test_harness\.py"
    r"|([\w./-]*/)?(conftest\.py|\.?pytest\.(ini|toml)))"
)
HARNESS_PATH = re.compile("^" + HARNESS_FILES, re.I)
IN_COMMAND = r"(\.claude/(?!worktrees/)|\.agents/skills/|\bverify\.sh|\bguard\.py|Dockerfile\.verify|\.gitleaks|conftest\.py|pytest\.ini)"
GIT = r"\bgit\b(?:\s+(?:-[Cc]\s+\S+|--?[\w-]+(?:=\S+)?))*\s+"
KUBECTL = r"\bkubectl\b[^;&|\n]*\s"
CONFIRM = {
    "changes infrastructure": r"\bterraform\b(\s+-\S+)*\s+(apply|destroy|import|state)\b",
    "reads Terraform secrets": r"\bterraform\b(\s+-\S+)*\s+(show|console)\b|\bterraform\b[^;&|\n]*\boutput\b[^;&|\n]*-json",
    "changes the cluster": KUBECTL + r"(apply|delete|patch|scale|exec|replace|edit|create|drain|cordon|set|label|annotate|run|cp|taint"
                           r"|rollout(?!\s+(status|history)))\b",
    "reads cluster secrets": KUBECTL + r"[^;&|\n]*\bsecrets?\b",
    "changes a Helm release": r"\bhelm\b[^;&|\n]*\s(install|upgrade|uninstall|rollback)\b",
    "runs a cluster-changing make target": r"\bmake\b[^;&|\n]*\s(k8s-[\w-]+|terraform-apply|terraform-destroy|clean)\b",
    "switches blue-green traffic": START + r"(?:(?:ba)?sh\s+)?\S*blue-green-(switch|rollback)\.sh",
    "publishes commits": GIT + r"push\b",
    "discards local work": GIT + r"reset\b[^;&|\n]*--hard",
    "changes the repository on GitHub": r"\bgh\s+(pr\s+merge|workflow\s+run|release\s+(create|delete)|repo\s+delete)\b",
    "skips git hooks": r"\bgit\b[^;&|\n]*\s--no-verify\b",
    "deletes volumes or images": r"\bdocker[ -]compose\b[^;&|\n]*\bdown\b[^;&|\n]*(\s-v\b|--volumes)"
                                 r"|\bdocker\s+(system|volume|image)\s+(prune|rm)\b",
    "prints environment variables": START + r"(printenv|env)\s*($|[|>;&\n])",
    "writes to the agent harness": (
        r"(>>?\s*[\"']?\S*" + IN_COMMAND + r")"
        r"|(\b(tee|rm|mv|cp|chmod|truncate|ln)\b|\bsed\b[^;&|\n]*\s-i|\bgit\b[^;&|\n]*\s(checkout|restore)\b)"
        r"[^;&|\n]*" + IN_COMMAND
    ),
}
MOUNT = (
    r"(?:\s-v|--volume)[ =]+[\"']?([^:\s\"',]+)[\"']?:",
    r"--mount[ =]+[\"']?[^\s\"']*?(?:src|source)=[\"']?([^,\s\"']+)",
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


def outside_mount(command, cwd):
    """Return a host path mounted into a container from outside the project and temp directories."""
    if not re.search(r"\b(docker|podman)\b", command):
        return None
    text = command.replace("$(pwd)", "$PWD").replace("${PWD}", "$PWD")
    allowed = [p for p in (cwd, "$PWD", "$TMPDIR", "/tmp", "/private/tmp") if p]
    for pattern in MOUNT:
        for source in re.findall(pattern, text):
            if not source.startswith(("/", "~", "$", "..")):
                continue  # named volume or a path below the current directory
            if ".." not in source and any(source == a or source.startswith(a + "/") for a in allowed):
                continue
            return source
    return None


def project_relative(path, root):
    if root and os.path.isabs(path):
        relative = os.path.relpath(path, root)
        return None if relative.startswith("..") else relative
    return os.path.normpath(path)


def decide(tool, tool_input, cwd="", root=""):
    """Return (decision, reason) where decision is "deny", "ask" or None."""
    if tool in ("Read", "Edit", "Write", "NotebookEdit", "Grep"):
        keys = ("file_path", "notebook_path", "path", "glob") if tool == "Grep" else ("file_path", "notebook_path")
        for path in (str(tool_input[key]) for key in keys if tool_input.get(key)):
            if SECRET.search(path) or KEY_FILE.search(path):
                return "deny", f"secret file: {path}"
            if tool in ("Edit", "Write", "NotebookEdit"):
                relative = project_relative(path, root or cwd)
                if relative and HARNESS_PATH.search(relative):
                    return "ask", f"edits the agent harness: {relative}"
    if tool == "Bash":
        command = str(tool_input.get("command", "")).replace("\\\n", " ")
        checked = command
        for pattern in HARMLESS:
            checked = re.sub(pattern, " ", checked)
        for word in words_of(checked):
            if is_secret(word, cwd):
                return "deny", f"command refers to a secret file: {word}"
        source = outside_mount(command, cwd)
        if source:
            return "deny", f"mounts a host path outside the project into a container: {source}"
        for reason, pattern in CONFIRM.items():
            if re.search(pattern, command):
                return "ask", reason
    return None, ""


def main():
    try:
        event = json.load(sys.stdin)
        decision, reason = decide(event["tool_name"], event.get("tool_input") or {}, event.get("cwd") or "",
                                  os.environ.get("CLAUDE_PROJECT_DIR") or "")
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
