"""Partie commune : emplacements, fiches clients, coffre-fort, accès Odoo."""

import json
import os
import re
import socket
import ssl
import sys
import unicodedata
import xmlrpc.client
from pathlib import Path
from urllib.parse import urlparse

import certifi
import keyring

SERVICE = "compta-clients-odoo"
DELAI = 60

# Seules ces méthodes de lecture peuvent partir vers Odoo.
METHODES = {"search_read", "read", "search_count", "read_group", "fields_get"}

NIVEAUX = ["Lecture seule", "Préparer (brouillons et notes)", "Valider les factures", "Lettrer la banque"]
# Écritures possibles et niveau minimum. Ni suppression, ni paiement : ils n'existent pas ici.
ECRITURES = {
    ("account.move", "create"): 1, ("account.move", "write"): 1,
    ("account.move", "message_post"): 1, ("res.partner", "message_post"): 1,
    ("account.move", "action_post"): 2,
    ("account.move.line", "write"): 3, ("account.move.line", "reconcile"): 3,
    ("account.bank.statement.line", "set_line_bank_statement_line"): 3,
    ("account.bank.statement.line", "action_undo_reconciliation"): 3,
}

# Réglages techniques et secrets : jamais lus, même si l'utilisateur Odoo y a droit.
MODELES_INTERDITS = {
    "ir.config_parameter", "res.users.apikeys", "res.users.apikeys.description",
    "ir.mail_server", "fetchmail.server", "auth_totp.device", "res.users.identitycheck",
}


class Erreur(Exception):
    """Erreur à montrer telle quelle, en français."""


class MethodeAbsente(Erreur):
    """Cette version d'Odoo n'a pas la méthode demandée."""


def dossier_app() -> Path:
    if os.environ.get("COMPTA_CLIENTS_APP"):
        return Path(os.environ["COMPTA_CLIENTS_APP"])
    if sys.platform == "win32":
        return Path(os.environ["LOCALAPPDATA"]) / "ComptaClients"
    return Path.home() / "Library" / "Application Support" / "ComptaClients"


def dossier_clients() -> Path:
    if os.environ.get("COMPTA_CLIENTS_DOSSIERS"):
        return Path(os.environ["COMPTA_CLIENTS_DOSSIERS"])
    return Path.home() / "Compta clients"


def identifiant(nom: str) -> str:
    ascii_ = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_.lower()).strip("-")[:40].strip("-")
    if not slug:
        raise Erreur("Le nom du client doit contenir des lettres ou des chiffres.")
    return slug


def fiche_chemin(slug: str) -> Path:
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug):
        raise Erreur("Identifiant de client invalide.")
    return dossier_app() / "clients" / f"{slug}.json"


def lire_fiche(slug: str) -> dict:
    chemin = fiche_chemin(slug)
    if not chemin.exists():
        raise Erreur(f"Client « {slug} » inconnu sur cet ordinateur. L'ajouter avec « Ajouter un client ».")
    return json.loads(chemin.read_text(encoding="utf-8"))


def lister_fiches() -> list[dict]:
    d = dossier_app() / "clients"
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(d.glob("*.json"))] if d.exists() else []


def lire_cle(slug: str) -> str:
    cle = keyring.get_password(SERVICE, slug)
    if not cle:
        raise Erreur("Clé API absente du coffre-fort de cet ordinateur. Refaire « Ajouter un client ».")
    return cle


def normaliser_url(url: str) -> str:
    url = url.strip()
    if "://" not in url:
        url = "https://" + url
    p = urlparse(url)
    if p.scheme != "https" or not p.hostname:
        raise Erreur("L'adresse Odoo doit commencer par https://")
    return f"https://{p.hostname}" + (f":{p.port}" if p.port else "")


class _Transport(xmlrpc.client.SafeTransport):
    def make_connection(self, host):
        c = super().make_connection(host)
        c.timeout = DELAI
        return c


class Odoo:
    """Connexion à UNE base et UNE société, fixées à la création."""

    def __init__(self, url, base, login, cle, societe_id=None, societe_nom=None, niveau=lambda: 0):
        self.url, self.base, self.login, self._cle = url, base, login, cle
        self.societe_id, self.societe_nom = societe_id, societe_nom
        self.uid = None
        self._verifie = False
        self._langue = "en_US"  # remplacée par celle de l'utilisateur Odoo
        self._niveau = niveau  # relu à chaque écriture

    def _proxy(self, service):
        ctx = ssl.create_default_context()
        ctx.load_verify_locations(certifi.where())
        return xmlrpc.client.ServerProxy(
            f"{self.url}/xmlrpc/2/{service}", transport=_Transport(context=ctx), allow_none=True)

    def _executer(self, f):
        try:
            return f()
        except xmlrpc.client.Fault as e:
            texte = str(e.faultString).strip()
            ligne = texte.splitlines()[-1] if texte else "erreur inconnue"
            if "cannot marshal None" in texte:
                return None  # l'action est faite, Odoo n'a juste rien à renvoyer
            if "set_line_bank_statement_line" in ligne and ("does not exist" in ligne or "has no attribute" in ligne):
                raise MethodeAbsente(ligne) from None
            raise Erreur(f"Odoo a refusé la demande : {ligne[:400]}") from None
        except xmlrpc.client.ProtocolError as e:
            raise Erreur(f"Odoo a répondu par une erreur {e.errcode}. Vérifier l'adresse, et sur "
                         "Odoo Online que l'abonnement ouvre l'accès API (formule Personnalisée).") from None
        except (OSError, socket.timeout) as e:
            raise Erreur(f"Impossible de joindre {self.url} ({type(e).__name__}).") from None

    def connecter(self):
        uid = self._executer(lambda: self._proxy("common").authenticate(self.base, self.login, self._cle, {}))
        if not uid:
            raise Erreur("Connexion refusée : base, identifiant ou clé API incorrects (ou clé expirée).")
        self.uid = uid

    def _brut(self, modele, methode, args, kwargs=None):
        if self.uid is None:
            self.connecter()
        return self._executer(lambda: self._proxy("object").execute_kw(
            self.base, self.uid, self._cle, modele, methode, args, kwargs or {}))

    def societes(self) -> list[dict]:
        """Sociétés auxquelles cet utilisateur Odoo a accès."""
        u = self._brut("res.users", "read", [[self.uid or self._uid()]], {"fields": ["company_ids", "lang"]})
        self._langue = u[0]["lang"] or "en_US"
        return self._brut("res.company", "read", [u[0]["company_ids"]], {"fields": ["name", "vat"]})

    def _uid(self):
        self.connecter()
        return self.uid

    def verifier(self):
        """Refuse de continuer si la société trouvée n'est pas celle de la fiche."""
        if self._verifie:
            return
        trouvee = next((s for s in self.societes() if s["id"] == self.societe_id), None)
        if not trouvee or trouvee["name"] != self.societe_nom:
            vu = trouvee["name"] if trouvee else "aucune"
            raise Erreur(f"ARRÊT : société attendue « {self.societe_nom} », société trouvée « {vu} ». "
                         "Rien n'a été lu. Refaire « Ajouter un client » si le nom a changé dans Odoo.")
        self._verifie = True

    def appeler(self, modele, methode, args, kwargs=None):
        if methode not in METHODES:
            raise Erreur(f"« {methode} » est bloqué dans ce connecteur.")
        return self._appeler(modele, methode, args, kwargs)

    def ecrire(self, niveau, modele, methode, args, kwargs=None):
        requis = ECRITURES.get((modele, methode))
        if requis is None:
            raise Erreur(f"« {methode} » sur {modele} est bloqué dans ce connecteur.")
        actuel = self._niveau()
        if actuel < max(requis, niveau):
            raise Erreur(f"Non autorisé : ce client est au niveau « {NIVEAUX[actuel]} ». Il faut « "
                         f"{NIVEAUX[max(requis, niveau)]} », à régler par l'utilisateur dans « Droits du client ».")
        return self._appeler(modele, methode, args, kwargs)

    def _appeler(self, modele, methode, args, kwargs):
        if modele in MODELES_INTERDITS:
            raise Erreur(f"Le modèle « {modele} » est bloqué dans ce connecteur.")
        self.verifier()
        kwargs = dict(kwargs or {})
        # Odoo limite alors les résultats à cette société, même si la base en contient d'autres.
        kwargs["context"] = {"allowed_company_ids": [self.societe_id], "lang": self._langue}
        return self._brut(modele, methode, args, kwargs)
