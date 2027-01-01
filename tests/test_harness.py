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
])
def test_file_tools(tool, path, expected):
    key = "path" if tool == "Grep" else "file_path"
    assert hook.decide(tool, {key: path})[0] == expected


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
    assert guard.violations("HEAD", False) == []


@pytest.mark.parametrize("path,content,message", [
    ("tests/test_x.py", "def test_a():\n    pass\n", "assertions decreased"),
    ("tests/test_x.py", "import pytest\n@pytest.mark.skip\ndef test_a():\n    assert 1\n", "test skipped"),
    ("tests/test_x.py", "def test_a():\n    assert r.status_code in [200, 500]\n", "server error accepted"),
    ("run.sh", "pytest || true\n", "failure ignored"),
    ("AGENTS.md", "no rules\n", "protected file changed"),
])
def test_guard_detects_weakening(repo, path, content, message):
    (repo / path).write_text(content)
    assert any(message in item for item in guard.violations("HEAD", False))


@pytest.mark.parametrize("path", ["tests/conftest.py", "pytest.ini", ".github/workflows/ci.yml"])
def test_guard_protects_files_that_can_neutralise_checks(repo, path):
    (repo / path).parent.mkdir(parents=True, exist_ok=True)
    (repo / path).write_text("x = 1\n")
    assert any("protected file changed" in item for item in guard.violations("HEAD", False))


def test_guard_tolerates_binary_files(repo):
    (repo / "image.bin").write_bytes(b"\xff\xfe\x00")
    assert guard.violations("HEAD", False) == []
