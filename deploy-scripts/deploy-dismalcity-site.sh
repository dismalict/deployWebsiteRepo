#!/usr/bin/env bash
# Deploy the dismalCity static site to DSM-WEB (192.168.1.53).
# Run this FROM your admin machine (Solaris / DSM-CMDR), with the site/
# directory (index.html, style.css, assets/, data/, notes/, *-topology.html,
# generate_site.py, robots.txt, llms.txt) sitting locally next to this script.
#
# Usage: ./deploy-dismalcity-site.sh [path-to-site-dir]

set -euo pipefail

SITE_DIR="${1:-./site}"
WEB_HOST="dsm-web.dismalcity.local"   # 192.168.1.53
WEB_USER="ubuntu"
REMOTE_ROOT="/var/www/dismalcity"

if [ ! -d "$SITE_DIR" ]; then
  echo "Site directory not found: $SITE_DIR" >&2
  exit 1
fi

echo "== 1. Ensuring remote docroot exists =="
ssh "${WEB_USER}@${WEB_HOST}" "sudo mkdir -p ${REMOTE_ROOT} && sudo chown -R ${WEB_USER}:${WEB_USER} ${REMOTE_ROOT}"

echo "== 2. Syncing site files (preserves notes/ already on the server) =="
rsync -avz --exclude 'notes/*' \
  "${SITE_DIR}/" "${WEB_USER}@${WEB_HOST}:${REMOTE_ROOT}/"

# make sure notes/ exists even on first deploy
ssh "${WEB_USER}@${WEB_HOST}" "mkdir -p ${REMOTE_ROOT}/notes"

echo "== 3. Installing regeneration dependencies on DSM-WEB =="
ssh "${WEB_USER}@${WEB_HOST}" "sudo apt update -qq && sudo apt install -y python3-pip >/dev/null && pip3 install --break-system-packages --quiet jinja2 markdown"

echo "== 4. Running first-time site generation on the server =="
ssh "${WEB_USER}@${WEB_HOST}" "cd ${REMOTE_ROOT} && python3 generate_site.py --root ${REMOTE_ROOT}"

echo "== 5. Permissions =="
ssh "${WEB_USER}@${WEB_HOST}" "sudo chown -R www-data:www-data ${REMOTE_ROOT} && sudo find ${REMOTE_ROOT} -type d -exec chmod 755 {} \; && sudo find ${REMOTE_ROOT} -type f -exec chmod 644 {} \;"

echo "Deployed. Visit http://${WEB_HOST}/ (add a DNS entry on DSM-DNS-01 if dsm-web isn't resolving yet)."
