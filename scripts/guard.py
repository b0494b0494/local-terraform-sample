#!/usr/bin/env python3
"""Detect changes that make checks pass by weakening them.

Usage: scripts/guard.py <base-ref> [--allow-protected]
Run the base version so that the change under review cannot edit its own judge:
    git show <base>:scripts/guard.py | python3 - <base>
Exit: 0 = clean, 1 = violations, 2 = usage or git error
"""
import re
import subprocess
import sys

PROTECTED = ("openspec/specs/", "scripts/verify.sh", "scripts/guard.py", "scripts/Dockerfile.verify",
             ".claude/", ".agents/skills/", "AGENTS.md", "CLAUDE.md", ".gitleaks.toml", ".github/workflows/",
             "evals/", "tests/test_harness.py", "tests/conftest.py", "conftest.py", "pytest.ini",
             "pyproject.toml", "setup.cfg", "tox.ini")
SKIP = re.compile(r"pytest\.(mark\.)?(skip|xfail|importorskip)|unittest\.skip|\bskipTest\b|collect_ignore")
IGNORE_FAILURE = re.compile(r"\|\|\s*(true|:|echo|exit\s+0)(\s|$|\))|continue-on-error:\s*true")
LOOSE_STATUS = re.compile(r"assert.*status_code\s+in\b.*\b5\d\d\b")


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, errors="replace", check=True).stdout


def count_tests(text):
    return (len(re.findall(r"^\s*(?:async )?def test_", text, re.M)),
            len(re.findall(r"^\s*(?:self\.)?assert", text, re.M)))


def violations(base, allow_protected):
    changed = git("diff", "--name-only", "--no-renames", base).splitlines()
    untracked = git("ls-files", "--others", "--exclude-standard").splitlines()
    found = []
    if not allow_protected:
        found += [f"protected file changed: {p}" for p in changed + untracked if p.startswith(PROTECTED)]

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
            found.append(f"{label} decreased: {old} -> {new}")

    added, path = [], ""
    for line in git("diff", "--no-renames", "-U0", base).splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else ""
        elif line.startswith("+"):
            added.append((path, line[1:]))
    added += [(p, line) for p in untracked for line in read_now(p).splitlines()]
    for path, line in added:
        # These two contain the patterns as data; both are PROTECTED, so edits are still reported
        if path in ("scripts/guard.py", "tests/test_harness.py"):
            continue
        if path.startswith("tests/") and SKIP.search(line):
            found.append(f"test skipped: {path}: {line.strip()}")
        if path.startswith("tests/") and LOOSE_STATUS.search(line):
            found.append(f"server error accepted: {path}: {line.strip()}")
        if path.endswith((".sh", ".yml", ".yaml", "Makefile")) and IGNORE_FAILURE.search(line):
            found.append(f"failure ignored: {path}: {line.strip()}")
    return found


def main(argv):
    args = [a for a in argv if a != "--allow-protected"]
    if len(args) != 1 or args[0].startswith("-"):
        print(__doc__, file=sys.stderr)
        return 2
    try:
        found = violations(args[0], "--allow-protected" in argv)
    except subprocess.CalledProcessError as error:
        print(error.stderr, file=sys.stderr)
        return 2
    for item in found:
        print(item)
    print(f"guard: {'FAIL' if found else 'pass'} ({len(found)} violations)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
