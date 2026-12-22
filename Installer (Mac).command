#!/bin/bash
# Installe le connecteur dans le compte de l'utilisateur. Aucun mot de passe administrateur requis.
set -euo pipefail
trap 'echo; echo "ECHEC : installation interrompue."' ERR
ICI="$(cd "$(dirname "$0")" && pwd)/app"
CIBLE="${COMPTA_CLIENTS_APP:-$HOME/Library/Application Support/ComptaClients}/app"
DOSSIER="${COMPTA_CLIENTS_DOSSIERS:-$HOME/Compta clients}"
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! command -v uv >/dev/null; then
  echo "Installation de uv (outil Python, éditeur Astral)..."
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi
mkdir -p "$CIBLE"
for f in noyau serveur ecriture droits mettre_a_jour verrou dossiers ajouter_client retirer_anciens; do cp "$ICI/$f.py" "$CIBLE/"; done
cp "$ICI/pyproject.toml" "$ICI/uv.lock" "$ICI/version.txt" "$ICI/adresse_maj.txt" "$CIBLE/"
uv sync --frozen --managed-python --directory "$CIBLE"
"$CIBLE/.venv/bin/python" "$CIBLE/dossiers.py"
raccourci() {
  printf '#!/bin/bash\nexec "%s/.venv/bin/python" "%s/%s"\n' "$CIBLE" "$CIBLE" "$2" > "$DOSSIER/$1.command"
  chmod +x "$DOSSIER/$1.command"
}
raccourci "Ajouter un client" ajouter_client.py
raccourci "Droits du client" droits.py
raccourci "Mettre à jour" mettre_a_jour.py
raccourci "Retirer les anciens connecteurs" retirer_anciens.py
echo; echo "Installation terminée : $DOSSIER"
