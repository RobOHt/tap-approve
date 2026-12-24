#!/bin/bash
# Tests everything, then puts out the page and, with --worker, the live agent.
set -euo pipefail
cd "$(dirname "$0")"

.venv/bin/python -m pytest -q
.venv/bin/python -m harness.publish --set test
(cd web && npx vitest run && npm run build)

if [[ "${1:-}" == "--worker" ]]; then
  .venv/bin/python worker/build.py people/test
  (cd worker && CLOUDFLARE_API_TOKEN="$(cat ~/.config/cloudflare/token)" WRANGLER_HIDE_BANNER=true uv run pywrangler deploy)
fi

out="$(mktemp -d)"
cp -R web/dist/. "$out"
touch "$out/.nojekyll"
cd "$out"
git init -q -b gh-pages
git add -A
git commit -q -m "Deploy"
git push -q --force https://github.com/RobOHt/tap-approve.git gh-pages
echo "https://roboht.github.io/tap-approve/"
