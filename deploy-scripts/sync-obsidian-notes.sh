#!/usr/bin/env bash
# Runs ON DSM-WEB. Pulls .md files from DSM-NOTES-01's Obsidian vault into the
# site's notes/ directory, then regenerates the HTML for them.
#
# EDIT NOTES_HOST BELOW — dsm-notes-01 isn't yet in the Machine DB CSV; add it
# there (and to DSM-DNS-01's dnsmasq config) once you confirm its static IP.

set -euo pipefail

NOTES_HOST="dsm-notes-01.dismalcity.local"   # <-- confirm/replace with actual IP or hostname
NOTES_USER="ubuntu"
VAULT_PATH="~/obsidian-vault"
SITE_ROOT="/var/www/dismalcity"

echo "[$(date -Is)] Syncing vault from ${NOTES_HOST}:${VAULT_PATH}"

# --delete mirrors the vault exactly: if a note is removed/renamed upstream,
# it disappears here too (this also clears the placeholder sample-welcome.md
# on first real sync, since it doesn't exist in the source vault).
rsync -avz --delete \
  --include='*.md' --include='*/' --exclude='*' \
  "${NOTES_USER}@${NOTES_HOST}:${VAULT_PATH}/" \
  "${SITE_ROOT}/notes/"

echo "[$(date -Is)] Regenerating site"
cd "${SITE_ROOT}"
python3 generate_site.py --root "${SITE_ROOT}"

sudo chown -R www-data:www-data "${SITE_ROOT}/notes"
echo "[$(date -Is)] Done"
