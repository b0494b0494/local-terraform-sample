#!/usr/bin/env python3
"""Detect changes that make checks pass by weakening them.

Usage: scripts/guard.py <base-ref> [--allow=protected,count,skip,status,ignore]
Run the base version so that the change under review cannot edit its own judge:
    src="$(git show <base>:scripts/guard.py)" && python3 -I -c "$src" <base>
Do not pipe git show into python3: a failed git show would then exit 0.
--allow skips a kind of finding that a human has approved.
Exit: 0 = clean ("guard: pass" is printed), 1 = violations, 2 = usage or git error

Not detected: an assertion rewritten to something weaker with the same count.
"""
import re
import subprocess
import sys

# Keep in step with HARNESS_FILES in .claude/hooks/guard.py
PROTECTED = ("openspec/specs/", "scripts/verify.sh", "scripts/guard.py", "scripts/Dockerfile.verify",
             ".claude/", ".agents/skills/", "AGENTS.md", "CLAUDE.md", ".gitleaks.toml", ".gitleaksignore",
             ".github/workflows/", "evals/", "tests/test_harness.py")
# Test configuration can switch tests off from any directory
PROTECTED_NAMES = ("conftest.py", "pytest.ini", ".pytest.ini", "pytest.toml", ".pytest.toml",
                   "pyproject.toml", "setup.cfg", "tox.ini")
SKIP = re.compile(r"pytest\.(mark\.)?(skip|xfail|importorskip)|@mark\.(skip|xfail)|unittest\.skip|\bSkipTest\b"
                  r"|\bskipTest\b|collect_ignore")
IGNORE_FAILURE = re.compile(r"\|\|\s*(true|:|exit\s+0)(\s|;|$|\))|;\s*true\s*$|continue-on-error:\s*true"
                            r"|(pytest|verify|terraform|openspec|gitleaks|guard)[^|]*\|\|\s*echo\b")
LOOSE_STATUS = re.compile(r"assert.*status_code\s+in\b.*\b5\d\d\b")


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, errors="replace", check=True).stdout


def count_tests(text):
    return (len(re.findall(r"^\s*(?:async )?def test_", text, re.M)),
            len(re.findall(r"^\s*(?:self\.)?assert", text, re.M)))


def violations(base, allowed=()):
    changed = git("diff", "--name-only", "--no-renames", base).splitlines()
    untracked = git("ls-files", "--others", "--exclude-standard").splitlines()
    found = [("protected", f"protected file changed: {p}") for p in changed + untracked
             if p.startswith(PROTECTED) or p.rsplit("/", 1)[-1] in PROTECTED_NAMES]

    # Compare totals over all test files, so moving a test is not reported
    def totals(paths, read):
        counts = [count_tests(read(p)) for p in paths if p.startswith("tests/") and p.endswith(".py")]
        return sum(c[0] for c in counts), sum(c[1] for c in counts)

    def read_now(path):
        try:
            with open(path, encoding="utf-8", errors="replace") as handle:
                return handle.read()
        except (FileNotFoundError, IsADirectoryError):
            return ""

    before = totals(git("ls-tree", "-r", "--name-only", base).splitlines(), lambda p: git("show", f"{base}:{p}"))
    after = totals(git("ls-files", "-co", "--exclude-standard").splitlines(), read_now)
    for label, old, new in zip(("tests", "assertions"), before, after):
        if new < old:
            found.append(("count", f"{label} decreased: {old} -> {new}"))

    added, path = [], ""
    for line in git("diff", "--no-renames", "-U0", base).splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else ""
        elif line.startswith("+"):
            added.append((path, line[1:]))
    added += [(p, line) for p in untracked for line in read_now(p).splitlines()]
    for path, line in added:
        # These two contain the patterns as data; both are PROTECTED, so edits are still reported
        if path in ("scripts/guard.py", "tests/test_harness.py", ".claude/hooks/guard.py"):
            continue
        if path.startswith("tests/") and SKIP.search(line):
            found.append(("skip", f"test skipped: {path}: {line.strip()}"))
        if path.startswith("tests/") and LOOSE_STATUS.search(line):
            found.append(("status", f"server error accepted: {path}: {line.strip()}"))
        if path.endswith((".sh", ".yml", ".yaml", "Makefile")) and IGNORE_FAILURE.search(line):
            found.append(("ignore", f"failure ignored: {path}: {line.strip()}"))
        if "gitleaks:allow" in line and path != "scripts/guard.py":
            found.append(("ignore", f"secret scan suppressed: {path}"))
    return [message for kind, message in found if kind not in allowed]


def main(argv):
    args = [a for a in argv if not a.startswith("--allow=")]
    allowed = [kind for a in argv if a.startswith("--allow=") for kind in a[len("--allow="):].split(",")]
    if len(args) != 1 or args[0].startswith("-"):
        print(__doc__, file=sys.stderr)
        return 2
    try:
        found = violations(args[0], allowed)
    except subprocess.CalledProcessError as error:
        print(error.stderr, file=sys.stderr)
        return 2
    for item in found:
        print(item)
    print(f"guard: {'FAIL' if found else 'pass'} ({len(found)} violations)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
