#!/usr/bin/env bash
# Verify the repository inside resource-limited containers. Never applies anything.
# Usage: scripts/verify.sh [all|fast|python|terraform|spec|secrets]
#   fast = syntax and spec checks only, no Docker
# Exit: 0 = every requested check ran and passed, 1 = failure, 2 = bad usage or a check was skipped
# Results are also written to .agent-runs/verify.json (verify-<target>.json for a partial run)
set -euo pipefail
cd "$(dirname "$0")/.."
[ "$#" -le 1 ] || { echo "only one target is accepted" >&2; exit 2; }
target="${1:-all}"
limits=(--cpus "${VERIFY_CPUS:-2}" --memory "${VERIFY_MEMORY:-1g}" --pids-limit 512)
limit_seconds="${VERIFY_TIMEOUT:-600}"

case "$target" in
  all) checks=(syntax python terraform spec secrets) ;;
  fast) checks=(syntax spec) ;;
  python|terraform|spec|secrets) checks=("$target") ;;
  *) echo "unknown target: $target" >&2; exit 2 ;;
esac

SKIPPED=77

# Only files that Git does not ignore are sent to containers, so local secrets stay out.
repo_tar() {
  git ls-files -z -co --exclude-standard \
    | while IFS= read -r -d '' f; do
        case "${f##*/}" in
          .env.example) ;;
          .env|.env.*|*.pem|*.key|*.p12|*.pfx|*.tfstate*|*.tfvars|tfplan|*.tfplan|kubeconfig|.netrc|id_rsa|id_ed25519|id_ecdsa|credentials.json|secrets.yaml|secrets.yml) continue ;;
        esac
        if [ -e "$f" ] || [ -L "$f" ]; then printf '%s\0' "$f"; fi
      done \
    | COPYFILE_DISABLE=1 tar --null -T - -cf -
}

check_syntax() {
  for f in scripts/*.sh; do bash -n "$f"; done
  sh -n docker-entrypoint.sh
  git ls-files -co --exclude-standard '*.py' | python3 -I -c '
import ast, sys
for path in sys.stdin.read().splitlines():
    try:
        ast.parse(open(path, encoding="utf-8").read(), path)
    except FileNotFoundError:
        pass'
}

docker_ready() {
  docker info >/dev/null 2>&1 || { echo "SKIPPED: Docker is not available"; return "$SKIPPED"; }
}

check_python() {
  docker_ready || return "$SKIPPED"
  docker build -q -t sample-verify:local -f scripts/Dockerfile.verify . >/dev/null
  repo_tar | docker run --rm -i "${limits[@]}" --network none -e PYTHONDONTWRITEBYTECODE=1 sample-verify:local \
    sh -c "mkdir /tmp/w && tar -xf - -C /tmp/w && cd /tmp/w && timeout $limit_seconds python -m pytest tests/ -q -c /dev/null --rootdir=. -p no:cacheprovider"
}

check_terraform() {
  docker_ready || return "$SKIPPED"
  repo_tar | docker run --rm -i "${limits[@]}" -v sample-verify-tf-plugins:/plugins \
    -e TF_PLUGIN_CACHE_DIR=/plugins -e CHECKPOINT_DISABLE=1 --entrypoint sh hashicorp/terraform:1.14 -c "
    mkdir /w && tar -xf - -C /w && cd /w/terraform && timeout $limit_seconds sh -ec '
      terraform init -backend=false -input=false >/dev/null
      terraform validate
      terraform fmt -check -recursive .
      terraform fmt -check -recursive ../modules
      # validate misses errors in conditional resources, so plan both modes (no kubeconfig, no cluster)
      for blue_green in false true; do
        for features in true false; do
          terraform plan -input=false -var=enable_blue_green=\$blue_green -var=enable_database=\$features \
            -var=enable_ingress=\$features -var=enable_network_policies=\$features -var=enable_prometheus=\$features \
            -var=enable_grafana=\$features -var=enable_jobs=\$features -var=enable_cronjobs=\$features \
            >/tmp/plan.log 2>&1 || { cat /tmp/plan.log; exit 1; }
        done
        echo \"plan ok (enable_blue_green=\$blue_green)\"
      done'"
}

check_spec() {
  command -v openspec >/dev/null || { echo "SKIPPED: openspec is not installed"; return "$SKIPPED"; }
  OPENSPEC_TELEMETRY=0 openspec validate --all --strict
}

check_secrets() {
  command -v gitleaks >/dev/null || { echo "SKIPPED: gitleaks is not installed"; return "$SKIPPED"; }
  gitleaks git --redact --no-banner .
  # Scan only what Git does not ignore; local .env or state files are left alone
  local tree
  tree="$(mktemp -d)"
  # expand now: "tree" is out of scope when the trap runs
  trap "rm -rf '$tree'" EXIT
  git ls-files -z -co --exclude-standard \
    | while IFS= read -r -d '' f; do if [ -f "$f" ]; then printf '%s\0' "$f"; fi; done \
    | COPYFILE_DISABLE=1 tar --null -T - -cf - | tar -xf - -C "$tree"
  gitleaks dir --redact --no-banner "$tree"
}

results=()
status=0
mkdir -p .agent-runs
report=.agent-runs/verify.json
[ "$target" = all ] || report=".agent-runs/verify-$target.json"  # a partial run is not a full result
rm -f "$report"  # never leave a stale result behind
for check in "${checks[@]}"; do
  echo "== $check"
  set +e
  ( set -e; "check_$check" )
  rc=$?
  set -e
  case "$rc" in
    0) results+=("$check=pass") ;;
    "$SKIPPED") results+=("$check=skip"); [ "$status" -eq 1 ] || status=2 ;;
    *) results+=("$check=fail"); status=1 ;;
  esac
done

python3 -I - "$target" "$status" "$(git rev-parse HEAD)" "${results[@]}" > "$report" <<'PY'
import json, sys
target, status, sha, *results = sys.argv[1:]
print(json.dumps({
    "target": target, "exit_code": int(status), "head": sha,
    "checks": dict(r.split("=", 1) for r in results),
}, indent=2))
PY
echo "verify: ${results[*]} (exit $status)"
exit "$status"
