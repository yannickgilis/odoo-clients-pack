"""Formulaire « Ajouter un client ». La clé va dans le coffre-fort de l'ordinateur, jamais dans un fichier."""

import threading
import tkinter as tk
from tkinter import messagebox, ttk
from urllib.parse import urlparse

import dossiers
import noyau


class Formulaire:
    CHAMPS = [("nom", "Nom du client"), ("url", "Adresse Odoo"), ("base", "Base de données"),
              ("login", "Identifiant (e-mail)"), ("cle", "Clé API")]

    def __init__(self, racine):
        self.r = racine
        racine.title("Ajouter un client")
        racine.resizable(False, False)
        cadre = ttk.Frame(racine, padding=20)
        cadre.grid()
        self.v = {}
        for i, (code, libelle) in enumerate(self.CHAMPS):
            ttk.Label(cadre, text=libelle).grid(row=i, column=0, sticky="w", pady=4, padx=(0, 12))
            self.v[code] = tk.StringVar()
            e = ttk.Entry(cadre, textvariable=self.v[code], width=46, show="•" if code == "cle" else "")
            e.grid(row=i, column=1, pady=4)
            if code == "nom":
                e.focus()
            if code == "url":
                e.bind("<FocusOut>", self.proposer_base)
        self.b_test = ttk.Button(cadre, text="1. Tester la connexion", command=self.tester)
        self.b_test.grid(row=5, column=1, sticky="w", pady=(12, 4))
        ttk.Label(cadre, text="Société trouvée").grid(row=6, column=0, sticky="w")
        self.choix = ttk.Combobox(cadre, state="disabled", width=44)
        self.choix.grid(row=6, column=1, pady=4)
        self.choix.bind("<<ComboboxSelected>>", lambda _e: self.b_creer.config(state="normal"))
        self.b_creer = ttk.Button(cadre, text="2. C'est la bonne société, créer le dossier",
                                  command=self.creer, state="disabled")
        self.b_creer.grid(row=7, column=1, sticky="w", pady=4)
        self.etat = ttk.Label(cadre, text="Le client démarre en lecture seule.", wraplength=460)
        self.etat.grid(row=8, column=0, columnspan=2, sticky="w", pady=(12, 0))
        self.societes, self.teste = [], None
        # Toute modification après le test oblige à retester.
        for var in self.v.values():
            var.trace_add("write", lambda *_: self.invalider())

    def invalider(self):
        self.teste = None
        self.choix.set("")
        self.choix.config(state="disabled")
        self.b_creer.config(state="disabled")

    def proposer_base(self, _e=None):
        if self.v["base"].get():
            return
        try:
            hote = urlparse(noyau.normaliser_url(self.v["url"].get())).hostname
        except (noyau.Erreur, ValueError):
            return
        if hote.endswith(".odoo.com"):
            self.v["base"].set(hote.removesuffix(".odoo.com"))

    def tester(self):
        s = {k: v.get().strip() for k, v in self.v.items()}
        if not all(s.values()):
            self.etat.config(text="Remplir les cinq champs.")
            return
        try:
            noyau.identifiant(s["nom"])
            s["url"] = noyau.normaliser_url(s["url"])
        except (noyau.Erreur, ValueError) as e:
            self.etat.config(text=str(e))
            return
        self.invalider()
        self.b_test.config(state="disabled")
        self.etat.config(text="Test en cours…")
        self.en_cours = s
        self.resultat = None
        threading.Thread(target=self._tester, args=(s,), daemon=True).start()
        self.r.after(150, self._attendre)

    def _tester(self, s):
        try:
            self.resultat = (True, noyau.Odoo(s["url"], s["base"], s["login"], s["cle"]).societes())
        except Exception as e:  # affiché dans la fenêtre
            self.resultat = (False, str(e) if isinstance(e, noyau.Erreur) else f"Erreur : {type(e).__name__}")

    def _attendre(self):
        if self.resultat is None:
            self.r.after(150, self._attendre)
            return
        self.b_test.config(state="normal")
        ok, r = self.resultat
        if not ok:
            self.etat.config(text=r)
            return
        self.societes, self.teste = r, self.en_cours
        self.choix.config(state="readonly", values=[f"{x['name']}  ({x['vat'] or 'sans n° TVA'})" for x in r])
        if len(r) == 1:
            self.choix.current(0)
            self.b_creer.config(state="normal")
        self.etat.config(text="Connexion réussie. Vérifier la société, puis cliquer sur le bouton 2.")

    def creer(self):
        i = self.choix.current()
        if not self.teste or i < 0:
            return
        s = self.teste
        slug = noyau.identifiant(s["nom"])
        if noyau.fiche_chemin(slug).exists() and not messagebox.askyesno(
                "Client déjà présent", f"« {s['nom']} » existe déjà. Remplacer sa connexion ?"):
            return
        try:
            chemin = dossiers.creer_client(s["nom"], s["url"], s["base"], s["login"], s["cle"],
                                           self.societes[i]["id"], self.societes[i]["name"])
        except Exception as e:
            messagebox.showerror("Création impossible", str(e))
            return
        messagebox.showinfo("Client ajouté", f"Dossier créé :\n{chemin}\n\nDans Claude, onglet Code, "
                            "démarrer une session avec ce dossier.")
        for v in self.v.values():
            v.set("")
        self.etat.config(text="Prêt pour le client suivant.")


if __name__ == "__main__":
    racine = tk.Tk()
    Formulaire(racine)
    racine.mainloop()
