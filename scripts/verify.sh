#!/usr/bin/env bash
# Verify the repository inside resource-limited containers. Never applies anything.
# Usage: scripts/verify.sh [all|python|terraform|spec|secrets]
# Exit: 0 = every requested check ran and passed, 1 = failure, 2 = bad usage or a check was skipped
set -euo pipefail
cd "$(dirname "$0")/.."
target="${1:-all}"
case "$target" in
  all|python|terraform|spec|secrets) ;;
  *) echo "unknown target: $target" >&2; exit 2 ;;
esac
skipped=0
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
    terraform fmt -check -recursive . && terraform fmt -check -recursive ../modules
    # validate misses errors in conditional resources, so plan both modes (no kubeconfig, no cluster)
    for blue_green in false true; do
      terraform plan -input=false -var="enable_blue_green=$blue_green" -var=enable_database=true \
        -var=enable_ingress=true -var=enable_network_policies=true -var=enable_prometheus=true \
        -var=enable_grafana=true -var=enable_jobs=true -var=enable_cronjobs=true >/tmp/plan.log 2>&1 \
        || { cat /tmp/plan.log; exit 1; }
      terraform plan -input=false -var="enable_blue_green=$blue_green" >/tmp/plan.log 2>&1 \
        || { cat /tmp/plan.log; exit 1; }
      echo "plan ok (enable_blue_green=$blue_green)"
    done'
fi

if want spec; then
  echo "== openspec validate"
  if command -v openspec >/dev/null; then
    OPENSPEC_TELEMETRY=0 openspec validate --all --strict
  else
    echo "SKIPPED: openspec is not installed"
    skipped=1
  fi
fi

if want secrets; then
  echo "== secret scan"
  if command -v gitleaks >/dev/null; then
    gitleaks git --redact --no-banner .
    gitleaks dir --redact --no-banner .
  else
    echo "SKIPPED: gitleaks is not installed"
    skipped=1
  fi
fi
if [ "$skipped" -ne 0 ]; then
  echo "verify: incomplete (some checks were skipped)"
  exit 2
fi
echo "verify: passed"
