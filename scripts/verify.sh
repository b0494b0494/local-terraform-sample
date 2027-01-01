#!/usr/bin/env bash
# Verify the repository inside resource-limited containers. Never applies anything.
# Usage: scripts/verify.sh [all|python|terraform|spec|secrets]
set -euo pipefail
cd "$(dirname "$0")/.."
target="${1:-all}"
limits=(--cpus "${VERIFY_CPUS:-2}" --memory "${VERIFY_MEMORY:-1g}")
want() { [ "$target" = all ] || [ "$target" = "$1" ]; }

if want python; then
  echo "== python tests (container)"
  docker run --rm "${limits[@]}" -v "$PWD":/src:ro -w /src -e PYTHONDONTWRITEBYTECODE=1 python:3.12-slim \
    sh -c 'pip install -q --root-user-action=ignore -r requirements-dev.txt && python -m pytest tests/ -q -p no:cacheprovider'
fi

if want terraform; then
  echo "== terraform validate / fmt (container)"
  docker run --rm "${limits[@]}" -v "$PWD":/src:ro -e CHECKPOINT_DISABLE=1 --entrypoint sh hashicorp/terraform:1.14 -c '
    set -e
    mkdir /w && cp -r /src/terraform /src/modules /w/ && cd /w/terraform
    rm -rf .terraform ./*.tfstate* ./*.tfvars
    terraform init -backend=false -input=false >/dev/null
    terraform validate
    terraform fmt -check -recursive . && terraform fmt -check -recursive ../modules'
fi

if want spec; then
  echo "== openspec validate"
  if command -v openspec >/dev/null; then
    OPENSPEC_TELEMETRY=0 openspec validate --all --strict
  else
    echo "SKIPPED: openspec is not installed"
  fi
fi

if want secrets; then
  echo "== secret scan"
  if command -v gitleaks >/dev/null; then
    gitleaks git --redact --no-banner .
    gitleaks dir --redact --no-banner .
  else
    echo "SKIPPED: gitleaks is not installed"
  fi
fi
echo "verify: done"
