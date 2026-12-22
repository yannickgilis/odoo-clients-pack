#!/bin/bash
# Publie la version indiquée dans app/version.txt. Le bouton « Mettre à jour » la proposera ensuite.
set -euo pipefail
cd "$(dirname "$0")"
[ -z "$(git status --porcelain)" ] || { echo "Modifications non enregistrées : faire un commit d'abord."; exit 1; }
V="$(cat app/version.txt)"
rm -f Pack-Odoo-clients.zip
zip -rq Pack-Odoo-clients.zip Guide.md "Installer (Windows).cmd" "Installer (Mac).command" app -x 'app/.venv/*' 'app/__pycache__/*'
printf '{"version": "%s", "sha256": "%s"}\n' "$V" "$(shasum -a 256 Pack-Odoo-clients.zip | cut -d' ' -f1)" > version.json
git push origin main
gh release create "v$V" Pack-Odoo-clients.zip version.json --target main --title "Version $V" --notes "${1:-Mise à jour du pack.}"
