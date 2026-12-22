"""Fenêtre « Droits du client » : ce que Claude peut écrire dans l'Odoo de chaque client."""

import tkinter as tk
from tkinter import messagebox, ttk

import noyau
from dossiers import ecrire_json

DETAILS = [
    "Claude lit et analyse. Il ne change rien.",
    "Claude crée et corrige des brouillons, et ajoute des notes. Rien n'est comptabilisé.",
    "En plus : Claude comptabilise des factures, avec une confirmation à chaque fois.",
    "En plus : Claude lettre la banque et les comptes clients et fournisseurs, avec une confirmation à chaque fois.",
]


class Droits:
    def __init__(self, r):
        r.title("Droits du client")
        r.resizable(False, False)
        c = ttk.Frame(r, padding=20)
        c.grid()
        self.fiches = noyau.lister_fiches()
        if not self.fiches:
            ttk.Label(c, text="Aucun client. Commencer par « Ajouter un client ».").grid()
            return
        ttk.Label(c, text="Client").grid(sticky="w")
        self.client = ttk.Combobox(c, state="readonly", width=60,
                                   values=[f"{f['nom']}  ({f['societe_nom']})" for f in self.fiches])
        self.client.grid(sticky="w", pady=(2, 12))
        self.client.bind("<<ComboboxSelected>>", lambda _e: self.montrer())
        self.niveau = tk.IntVar()
        for i, n in enumerate(noyau.NIVEAUX):
            ttk.Radiobutton(c, text=n, value=i, variable=self.niveau).grid(sticky="w")
            ttk.Label(c, text=DETAILS[i], wraplength=480, foreground="#555").grid(sticky="w", padx=(24, 0), pady=(0, 8))
        ttk.Label(c, text="Suppressions et paiements restent toujours bloqués.").grid(sticky="w", pady=(4, 8))
        ttk.Button(c, text="Enregistrer", command=self.enregistrer).grid(sticky="w")
        self.client.current(0)
        self.montrer()

    def montrer(self):
        self.niveau.set(self.fiches[self.client.current()].get("niveau", 0))

    def enregistrer(self):
        f, n = self.fiches[self.client.current()], self.niveau.get()
        if n > f.get("niveau", 0) and not messagebox.askyesno(
                "Confirmer", f"Autoriser « {noyau.NIVEAUX[n]} » dans l'Odoo de {f['societe_nom']} ?"):
            return
        f["niveau"] = n
        ecrire_json(noyau.fiche_chemin(f["slug"]), f)
        messagebox.showinfo("Enregistré", f"{f['nom']} : {noyau.NIVEAUX[n]}.\nC'est actif tout de suite.")


if __name__ == "__main__":
    racine = tk.Tk()
    Droits(racine)
    racine.mainloop()
