#!/bin/bash
# Tests everything, then puts out the page and, with --worker, the live agent. Steps that don't need each other run side by side.
set -euo pipefail
cd "$(dirname "$0")"

.venv/bin/python -m harness.publish
.venv/bin/python -m pytest -q & python_tests=$!
(cd web && npx vitest run && npm run build) & page=$!
wait $python_tests
wait $page

live=
if [[ "${1:-}" == "--worker" ]]; then
  .venv/bin/python worker/build.py people/first
  (cd worker && CLOUDFLARE_API_TOKEN="$(cat ~/.config/cloudflare/token)" WRANGLER_HIDE_BANNER=true uv run pywrangler deploy) & live=$!
fi

out="$(mktemp -d)"
cp -R web/dist/. "$out"
touch "$out/.nojekyll"
(
  cd "$out"
  git init -q -b gh-pages
  git add -A
  git commit -q -m "Deploy"
  git push -q --force https://github.com/RobOHt/tap-approve.git gh-pages
)
[[ -z "$live" ]] || wait "$live"
echo "https://roboht.github.io/tap-approve/"
