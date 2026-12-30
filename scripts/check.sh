#!/usr/bin/env bash
# Lint, then the tests that need neither macbox nor a display or KVM: ./scripts/check.sh   (PYTHON=... to pick the interpreter)
set -eu
cd "$(dirname "$(readlink -f "$0")")/.."
py=${PYTHON:-python3}
scratch=$(mktemp -d); trap 'rm -rf "$scratch"' EXIT
step() { printf '\n==> %s\n' "$*"; }

step pyflakes; "$py" -m pyflakes vitrine tests
step black; "$py" -m black --check -q .
step bandit; "$py" -m bandit -q -r vitrine -ll
if command -v shellcheck >/dev/null; then step shellcheck; shellcheck -S warning setup.sh packaging/build-deb.sh scripts/check.sh; else echo "shellcheck is not installed: skipped"; fi

for t in sound hints ui_updates ui_theme; do
  step "tests/$t.py"
  out=$("$py" "tests/$t.py" "$scratch" 2>&1) || true
  if ! printf '%s\n' "$out" | grep -q '^FAILED: none'; then printf '%s\n' "$out" | tail -40; exit 1; fi
  echo "ok"
done
printf '\nall checks passed\n'
