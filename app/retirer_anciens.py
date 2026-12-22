"""Retire les anciens connecteurs faits maison. Rien n'est coché d'avance, tout est sauvegardé avant.

Le connecteur Odoo Pepps est rattaché au compte Claude, pas à ces fichiers : il n'apparaît donc pas ici.
"""

import json
import os
import shutil
import sys
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, ttk

import noyau
from dossiers import ecrire_json

MAISON = Path.home()


def configs_bureau() -> list[Path]:
    if sys.platform == "win32":
        c = [Path(os.environ["APPDATA"]) / "Claude" / "claude_desktop_config.json"]
        c += Path(os.environ["LOCALAPPDATA"]).glob(
            "Packages/Claude_*/LocalCache/Roaming/Claude/claude_desktop_config.json")
    else:
        c = [MAISON / "Library/Application Support/Claude/claude_desktop_config.json"]
    return [p for p in c if p.exists()]


def _lire(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return {}


def _adresse(conf: dict) -> str:
    """Adresse Odoo si elle est visible, pour reconnaître le connecteur. Jamais la clé."""
    for k, v in (conf.get("env") or {}).items():
        if "URL" in k.upper():
            return f" ({v})"
    return ""


def lister() -> list[dict]:
    """Chaque élément : libellé, fichier, chemin de clés à retirer (ou extension à désactiver)."""
    trouves = []
    for p in configs_bureau():
        for n, c in _lire(p).get("mcpServers", {}).items():
            trouves.append({"libelle": f"{n}{_adresse(c)} : app Claude", "fichier": p, "cles": ["mcpServers", n]})
    p = MAISON / ".claude.json"
    d = _lire(p)
    for n, c in d.get("mcpServers", {}).items():
        trouves.append({"libelle": f"{n}{_adresse(c)} : Claude Code, tous les dossiers", "fichier": p,
                        "cles": ["mcpServers", n]})
    for proj, conf in d.get("projects", {}).items():
        for n, c in (conf.get("mcpServers") or {}).items():
            trouves.append({"libelle": f"{n}{_adresse(c)} : Claude Code, dossier {proj}", "fichier": p,
                            "cles": ["projects", proj, "mcpServers", n]})
    reglages = MAISON / ".claude" / "settings.json"
    actifs = _lire(reglages).get("enabledPlugins", {})
    installes = _lire(MAISON / ".claude" / "plugins" / "installed_plugins.json").get("plugins", {})
    for ident, versions in installes.items():
        if actifs.get(ident) is False:
            continue
        for v in versions if isinstance(versions, list) else [versions]:
            dossier = Path(v.get("installPath", ""))
            serveurs = _lire(dossier / ".mcp.json")
            serveurs = serveurs.get("mcpServers", serveurs)
            # Un connecteur maison lance un programme local ; les connecteurs en ligne n'ont pas de « command ».
            if any(isinstance(s, dict) and s.get("command") for s in serveurs.values()):
                trouves.append({"libelle": f"{ident} : plugin, {dossier}", "fichier": reglages, "plugin": ident})
                break
    return trouves


def retirer(choisis: list[dict]) -> Path:
    sauvegarde = noyau.dossier_app() / "sauvegardes" / datetime.now().strftime("%Y-%m-%d %Hh%Mm%S")
    sauvegarde.mkdir(parents=True)
    fichiers = {c["fichier"] for c in choisis}
    for i, f in enumerate(sorted(fichiers)):
        if f.exists():
            shutil.copy2(f, sauvegarde / f"{i} {f.name}")
            (sauvegarde / f"{i} emplacement.txt").write_text(str(f), encoding="utf-8")
    for f in fichiers:
        d = _lire(f)
        for c in (x for x in choisis if x["fichier"] == f):
            if "plugin" in c:
                d.setdefault("enabledPlugins", {})[c["plugin"]] = False
            else:
                cible = d
                for k in c["cles"][:-1]:
                    cible = cible[k]
                cible.pop(c["cles"][-1], None)
        ecrire_json(f, d)
    return sauvegarde


def fenetre():
    r = tk.Tk()
    r.title("Retirer les anciens connecteurs")
    cadre = ttk.Frame(r, padding=20)
    cadre.grid()
    ttk.Label(cadre, wraplength=620, text="Quitter complètement Claude avant de continuer. Cocher les anciens "
              "connecteurs à retirer. Le connecteur Odoo Pepps n'est pas dans cette liste et n'est pas touché.").grid(sticky="w")
    try:
        elements = lister()
    except (OSError, ValueError) as e:
        messagebox.showerror("Lecture impossible", str(e))
        return
    cases = []
    for e in elements:
        v = tk.BooleanVar(value=False)
        ttk.Checkbutton(cadre, text=e["libelle"], variable=v).grid(sticky="w", pady=2)
        cases.append((v, e))
    if not elements:
        ttk.Label(cadre, text="Aucun ancien connecteur trouvé.").grid(sticky="w", pady=8)

    def go():
        choisis = [e for v, e in cases if v.get()]
        if not choisis or not messagebox.askyesno(
                "Confirmer", "Retirer :\n\n" + "\n".join("- " + c["libelle"] for c in choisis)):
            return
        try:
            s = retirer(choisis)
        except Exception as e:
            messagebox.showerror("Échec", f"{type(e).__name__} : {e}")
            return
        messagebox.showinfo("Terminé", f"Sauvegarde :\n{s}\n\nElle peut contenir les anciennes clés : une fois "
                            "tout vérifié, supprimer ces clés dans Odoo, puis cette sauvegarde.")
        r.destroy()

    if elements:
        ttk.Button(cadre, text="Retirer les connecteurs cochés", command=go).grid(sticky="w", pady=(12, 0))
    r.mainloop()


if __name__ == "__main__":
    fenetre()
