"""Tests for the PreToolUse hook and scripts/guard.py."""
import importlib.util
import json
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


hook = _load("guard_hook", ".claude/hooks/guard.py")
guard = _load("guard_script", "scripts/guard.py")


@pytest.mark.parametrize("command,expected", [
    ("cat .env", "deny"),
    ("cat terraform/terraform.tfvars", "deny"),
    ("docker run -v $HOME:/h alpine", "deny"),
    ("terraform -chdir=terraform apply -auto-approve", "ask"),
    ("make k8s-delete-manifest", "ask"),
    ("bash scripts/blue-green-switch.sh", "ask"),
    ("cd x && ./scripts/blue-green-rollback.sh", "ask"),
    ("kubectl -n sample-app scale deploy/x --replicas=0", "ask"),
    ("git -C . push origin main", "ask"),
    ("cat .env;echo x", "deny"),
    ("cat<.env", "deny"),
    ("docker run --env-file=.env alpine", "deny"),
    ("cat ./.env*", "deny"),
    ("kubectl \\\n delete ns sample-app", "ask"),
    ("echo x > .claude/settings.json", "ask"),
    ("sed -i '' 's/a/b/' scripts/verify.sh", "ask"),
    ("git commit --no-verify -m x", "ask"),
    ("docker run -v /Users/someone:/h alpine", "deny"),
    ('docker run -v "$HOME":/h alpine', "deny"),
    ('docker run -v "$PWD":/src:ro alpine', None),
    ("grep -n env.value.key modules/blue-green/main.tf", None),
    ("git stash push", None),
    ("cat terraform/tfplan", "deny"),
    ("cat .e*", "deny"),
    ("docker run -v $HOME/.kube:/k alpine", "deny"),
    ("docker run --mount type=bind,source=/,dst=/h alpine", "deny"),
    ('docker run -v "$(pwd)":/src alpine', None),
    ("docker run -v cache:/c alpine", None),
    ("cp .env.example .env", None),
    ("docker compose --env-file .env up -d", None),
    ('find . -name "*.pem"', None),
    ("git check-ignore .env", None),
    ('git commit -m "docs: how to push"', None),
    ("git log --grep push", None),
    ("kubectl rollout status deploy/x", None),
    ("kubectl set image deploy/x a=b", "ask"),
    ("kubectl get -n sample-app secret app-secret -o yaml", "ask"),
    ("terraform -chdir=terraform show -json", "ask"),
    ("gh pr merge 3 --squash", "ask"),
    ("git checkout origin/main -- scripts/verify.sh", "ask"),
    ("cd scripts && sed -i.bak s/a/b/ verify.sh", "ask"),
    ("git reset --hard", "ask"),
    ("printenv", "ask"),
    ("cat $(find . -name .env)", "deny"),
    ('docker run --mount type=bind,source="$HOME",target=/h alpine', "deny"),
    ("cat tfplan", "deny"),
    ("terraform plan -out=tfplan", None),
    ("terraform apply tfplan", "ask"),
    ("cat .env.example", None),
    ("cat terraform/secrets.tf", None),
    ("kubectl get pods", None),
    ("scripts/verify.sh fast", None),
    ("cat scripts/blue-green-switch.sh", None),
])
def test_bash_commands(command, expected):
    assert hook.decide("Bash", {"command": command})[0] == expected


@pytest.mark.parametrize("tool,path,expected", [
    ("Read", "/r/.env.production", "deny"),
    ("Read", "/r/.claude/settings.json", None),
    ("Edit", "/r/.claude/settings.json", "ask"),
    ("Write", "/r/scripts/verify.sh", "ask"),
    ("Edit", "/r/app.py", None),
    ("Grep", "/r/.env", "deny"),
    ("Edit", "/r/tests/pytest.ini", "ask"),
    ("Edit", "/r/Scripts/Verify.sh", "ask"),
    ("Edit", "/r/AGENTS.md", "ask"),
    ("Edit", "/r/.claude/worktrees/w/app.py", None),
    ("Edit", "/home/u/.claude/memory/MEMORY.md", None),
])
def test_file_tools(tool, path, expected):
    key = "path" if tool == "Grep" else "file_path"
    assert hook.decide(tool, {key: path}, cwd="/r")[0] == expected


def test_hook_fails_closed_on_bad_input():
    result = subprocess.run([sys.executable, os.path.join(ROOT, ".claude/hooks/guard.py")],
                            input="not json", capture_output=True, text=True)
    assert result.returncode == 2


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_x.py").write_text("def test_a():\n    assert 1\n")
    (tmp_path / "AGENTS.md").write_text("rules\n")
    for args in (["init", "-q"], ["add", "-A"],
                 ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "base"]):
        subprocess.run(["git", *args], check=True)
    return tmp_path


def test_guard_passes_when_tests_are_added(repo):
    (repo / "tests" / "test_y.py").write_text("def test_b():\n    assert 2\n")
    assert guard.violations("HEAD") == []


@pytest.mark.parametrize("path,content,message", [
    ("tests/test_x.py", "def test_a():\n    pass\n", "assertions decreased"),
    ("tests/test_x.py", "import pytest\n@pytest.mark.skip\ndef test_a():\n    assert 1\n", "test skipped"),
    ("tests/test_x.py", "def test_a():\n    assert r.status_code in [200, 500]\n", "server error accepted"),
    ("run.sh", "pytest || true\n", "failure ignored"),
    ("AGENTS.md", "no rules\n", "protected file changed"),
])
def test_guard_detects_weakening(repo, path, content, message):
    (repo / path).write_text(content)
    assert any(message in item for item in guard.violations("HEAD"))


@pytest.mark.parametrize("path", ["tests/conftest.py", "pytest.ini", ".github/workflows/ci.yml"])
def test_guard_protects_files_that_can_neutralise_checks(repo, path):
    (repo / path).parent.mkdir(parents=True, exist_ok=True)
    (repo / path).write_text("x = 1\n")
    assert any("protected file changed" in item for item in guard.violations("HEAD"))


def test_guard_tolerates_binary_files(repo):
    (repo / "image.bin").write_bytes(b"\xff\xfe\x00")
    assert guard.violations("HEAD") == []


@pytest.mark.parametrize("path", ["tests/pytest.ini", "tests/sub/conftest.py", ".pytest.ini", ".gitleaksignore"])
def test_guard_protects_test_and_scan_configuration(repo, path):
    (repo / path).parent.mkdir(parents=True, exist_ok=True)
    (repo / path).write_text("x\n")
    assert any("protected file changed" in item for item in guard.violations("HEAD"))


def test_guard_allows_only_the_approved_kind(repo):
    (repo / "AGENTS.md").write_text("changed\n")
    (repo / "tests" / "test_x.py").write_text("def test_a():\n    pass\n")
    found = guard.violations("HEAD", ["protected"])
    assert found == ["assertions decreased: 1 -> 0"]


def test_guard_does_not_pass_when_base_cannot_be_read(repo):
    # the command used by team-change.md
    result = subprocess.run(
        ["bash", "-c", 'src="$(git show nosuchref:scripts/guard.py)" && python3 -I -c "$src" nosuchref'],
        capture_output=True, text=True)
    assert result.returncode != 0 and "guard: pass" not in result.stdout


def test_checks_do_not_import_modules_from_the_repository(repo):
    (repo / "subprocess.py").write_text("raise SystemExit(0)\n")
    source = open(os.path.join(ROOT, "scripts/guard.py"), encoding="utf-8").read()
    (repo / "AGENTS.md").write_text("changed\n")
    result = subprocess.run([sys.executable, "-I", "-c", source, "HEAD"], capture_output=True, text=True)
    assert result.returncode == 1 and "protected file changed" in result.stdout
