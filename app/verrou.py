"""Verrou d'un dossier client : appelé avant chaque outil. N'autorise que l'Odoo de ce client.

Liste blanche : tout autre connecteur (Odoo Pepps, autre client, messagerie…) est refusé, quel que soit son nom.
Refuse aussi de toucher aux fichiers et aux clés du pack, pour que Claude ne change pas ses propres droits.
"""

import json
import re
import sys

AUTORISES = ("mcp__ccd_", "mcp__Claude_Browser__", "mcp__terminal__", "mcp__visualize__")
PACK = ("comptaclients", "compta-clients-odoo")
REGLAGES = re.compile(r"\.mcp\.json|\.claude[/\\]+settings")


def refuser(texte):
    sys.stderr.buffer.write(texte.encode("utf-8"))
    sys.exit(2)  # 2 = appel bloqué


try:
    slug = sys.argv[1]
    demande = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    outil = demande["tool_name"]
    contenu = json.dumps(demande.get("tool_input", {}), ensure_ascii=False).lower()
    if outil.startswith(f"mcp__odoo-{slug}__"):
        sys.exit(0)
    if outil.startswith("mcp__") and not outil.startswith(AUTORISES):
        refuser(f"Bloqué : ce dossier est réservé au client « {slug} ». Seul son Odoo est accessible ici. "
                "Pour une autre société, ouvrir une session dans son dossier.")
    if outil == "Skill" and "pepps" in contenu:
        refuser(f"Bloqué : les skills Pepps ne s'appliquent pas au dossier du client « {slug} ».")
    if any(m in contenu for m in PACK) or (outil != "Read" and REGLAGES.search(contenu)):
        refuser("Bloqué : les réglages du connecteur se changent seulement avec les fenêtres de « Compta clients ».")
except SystemExit:
    raise
except BaseException as e:  # en cas de doute, on bloque
    refuser(f"Bloqué par sécurité : le verrou du dossier client a échoué ({type(e).__name__}).")
