"""Écritures comptables, par niveau. Chaque outil contrôle, agit, puis relit Odoo pour vérifier.

Niveau 1 : préparer (brouillons, notes). Niveau 2 : + valider. Niveau 3 : + lettrer.
"""

import noyau
from noyau import Erreur

FACTURES = ("in_invoice", "in_refund", "out_invoice", "out_refund")
CHAMPS_LIGNE = {"name", "quantity", "price_unit", "discount", "account_id", "tax_ids", "product_id", "analytic_distribution"}
CHAMPS_ENTETE = {"partner_id", "invoice_date", "date", "invoice_date_due", "ref", "payment_reference"}
VERROUS = ("fiscalyear_lock_date", "hard_lock_date", "tax_lock_date", "purchase_lock_date", "sale_lock_date")


def _nom(m2o):
    return m2o[1] if m2o else ""


def _egal(a, b):
    return abs(a - b) < 0.005


def _periode(o, jour, sorte):
    """sorte : 'achat', 'vente' ou 'banque'. Odoo décalerait la date sans le dire, donc on refuse avant."""
    existants = o.appeler("res.company", "fields_get", [list(VERROUS)], {"attributes": ["type"]})
    ignores = {"achat": {"sale_lock_date"}, "vente": {"purchase_lock_date"},
               "banque": {"sale_lock_date", "purchase_lock_date", "tax_lock_date"}}[sorte]
    champs = [c for c in VERROUS if c in existants and c not in ignores]
    s = o.appeler("res.company", "read", [[o.societe_id]], {"fields": champs})[0]
    limite = max((s[c] for c in champs if s[c]), default=None)
    if limite and jour and jour <= limite:
        raise Erreur(f"Date du {jour} dans une période verrouillée (jusqu'au {limite}). Rien n'a été écrit.")


def _facture(o, id):
    p = o.appeler("account.move", "read", [[id]], {"fields": [
        "name", "state", "move_type", "partner_id", "ref", "invoice_date", "date", "amount_total",
        "amount_untaxed", "amount_tax", "currency_id", "journal_id"]})
    if not p or p[0]["move_type"] not in FACTURES:
        raise Erreur(f"Facture {id} introuvable (ou ce n'est pas une facture ni une note de crédit).")
    return p[0]


def _brouillon(p):
    if p["state"] != "draft":
        raise Erreur(f"La facture {p['name']} n'est pas en brouillon (état : {p['state']}). Rien n'a été écrit.")


def _sorte(p):
    return "achat" if p["move_type"].startswith("in_") else "vente"


def _resume(p):
    return {"id": p["id"], "numero": p["name"], "etat": p["state"], "partenaire": _nom(p["partner_id"]),
            "reference": p["ref"], "date_facture": p["invoice_date"], "date_comptable": p["date"],
            "htva": p["amount_untaxed"], "tva": p["amount_tax"], "total": p["amount_total"],
            "devise": _nom(p["currency_id"])}


def _filtrer(valeurs, permis, quoi):
    inconnus = set(valeurs) - permis
    if inconnus:
        raise Erreur(f"Champs non autorisés sur {quoi} : {', '.join(sorted(inconnus))}. "
                     f"Autorisés : {', '.join(sorted(permis))}.")
    return dict(valeurs)


def _ligne(l):
    v = _filtrer(l, CHAMPS_LIGNE, "une ligne")
    if "tax_ids" in v:
        v["tax_ids"] = [[6, 0, list(v["tax_ids"])]]
    return v


def _doublons(o, type_, partenaire_id, ref, sauf=0):
    if not ref:
        return []
    return o.appeler("account.move", "search_read", [[
        ["id", "!=", sauf], ["partner_id", "=", partenaire_id], ["ref", "=", ref],
        ["move_type", "=", type_], ["state", "!=", "cancel"]]], {"fields": ["name", "state", "amount_total"], "limit": 3})


# ---- Niveau 1 : préparer ----

def creer_brouillon(o, type_, partenaire_id, date_facture, lignes, reference=None, echeance=None):
    if type_ not in FACTURES:
        raise Erreur(f"Type inconnu. Possibles : {', '.join(FACTURES)}.")
    if not lignes:
        raise Erreur("Il faut au moins une ligne.")
    d = _doublons(o, type_, partenaire_id, reference)
    if d:
        raise Erreur(f"Doublon probable : la référence « {reference} » existe déjà pour ce partenaire "
                     f"(pièce {d[0]['id']}, {d[0]['state']}, {d[0]['amount_total']:.2f}). Rien n'a été créé.")
    v = {"move_type": type_, "partner_id": partenaire_id, "invoice_date": date_facture,
         "invoice_line_ids": [[0, 0, _ligne(l)] for l in lignes]}
    if reference:
        v["ref"] = reference
    if echeance:
        v["invoice_date_due"] = echeance
    r = o.ecrire(1, "account.move", "create", [v])
    return _resume(_facture(o, r[0] if isinstance(r, list) else r))


def modifier_brouillon(o, id, entete=None, lignes=None, nouvelles_lignes=None):
    _brouillon(_facture(o, id))
    v = _filtrer(entete or {}, CHAMPS_ENTETE, "la facture")
    commandes = []
    if lignes:
        miennes = {l["id"] for l in o.appeler("account.move.line", "search_read", [[
            ["move_id", "=", id], ["display_type", "=", "product"]]], {"fields": ["id"]})}
        for l in lignes:
            l = dict(l)
            lid = l.pop("id", None)
            if lid not in miennes:
                raise Erreur(f"La ligne {lid} n'appartient pas à la facture {id}. Rien n'a été modifié.")
            commandes.append([1, lid, _ligne(l)])
    commandes += [[0, 0, _ligne(l)] for l in nouvelles_lignes or []]
    if commandes:
        v["invoice_line_ids"] = commandes
    if not v:
        raise Erreur("Rien à modifier.")
    o.ecrire(1, "account.move", "write", [[id], v])
    return _resume(_facture(o, id))


def note(o, modele, id, texte):
    if modele not in ("account.move", "res.partner"):
        raise Erreur("Notes possibles seulement sur une facture (account.move) ou un contact (res.partner).")
    if not texte.strip():
        raise Erreur("La note est vide.")
    o.ecrire(1, modele, "message_post", [[id]],
             {"body": texte.strip(), "message_type": "comment", "subtype_xmlid": "mail.mt_note"})
    return {"note_ajoutee_sur": f"{modele} {id}"}


# ---- Niveau 2 : valider ----

def controler(o, id):
    """Lecture seule : ce qui bloque la validation, et ce qui mérite un regard."""
    p = _facture(o, id)
    _brouillon(p)
    bloquants, a_verifier = [], []
    if not p["partner_id"]:
        bloquants.append("Pas de fournisseur ou de client.")
    if not p["invoice_date"]:
        bloquants.append("Pas de date de facture.")
    if _egal(p["amount_total"], 0):
        bloquants.append("Total à zéro.")
    lignes = o.appeler("account.move.line", "search_read", [[["move_id", "=", id], ["display_type", "=", "product"]]],
                       {"fields": ["name", "account_id", "tax_ids"]})
    if not lignes:
        bloquants.append("Aucune ligne.")
    if p["partner_id"]:
        for d in _doublons(o, p["move_type"], p["partner_id"][0], p["ref"], sauf=id):
            bloquants.append(f"Doublon probable avec la pièce {d['name']} ({d['id']}), même référence.")
    if _sorte(p) == "achat":
        if not p["ref"]:
            a_verifier.append("Pas de référence fournisseur : le contrôle des doublons est impossible.")
        if not o.appeler("ir.attachment", "search_count", [[["res_model", "=", "account.move"], ["res_id", "=", id]]]):
            a_verifier.append("Aucun justificatif joint.")
    for l in lignes:
        titre = (l["name"] or "sans libellé")[:40]
        if not l["account_id"]:
            bloquants.append(f"Ligne « {titre} » sans compte.")
        elif _nom(l["account_id"]).startswith("2"):
            a_verifier.append(f"Ligne « {titre} » sur un compte de classe 2 ({_nom(l['account_id'])}).")
        if not l["tax_ids"]:
            a_verifier.append(f"Ligne « {titre} » sans code TVA.")
    try:
        _periode(o, p["date"], _sorte(p))
    except Erreur as e:
        bloquants.append(str(e))
    return {**_resume(p), "bloquants": bloquants, "a_verifier": a_verifier}


def valider(o, id, partenaire, total, points_verifies=False):
    c = controler(o, id)
    if c["partenaire"].strip().lower() != partenaire.strip().lower() or not _egal(c["total"], total):
        raise Erreur(f"Ne correspond pas : la facture {id} est de « {c['partenaire']} » pour {c['total']:.2f}. "
                     "Rien n'a été validé.")
    if c["bloquants"]:
        raise Erreur("Validation refusée. " + " ".join(c["bloquants"]))
    if c["a_verifier"] and not points_verifies:
        raise Erreur("À montrer à l'utilisateur avant de valider : " + " ".join(c["a_verifier"]) +
                     " S'il confirme, rappeler avec points_verifies=true.")
    o.ecrire(2, "account.move", "action_post", [[id]])
    p = _facture(o, id)
    if p["state"] != "posted":
        raise Erreur(f"Odoo n'a pas validé la facture {id} (état : {p['state']}). À regarder dans Odoo.")
    return _resume(p)


# ---- Niveau 3 : lettrer ----

def _transaction(o, id):
    t = o.appeler("account.bank.statement.line", "read", [[id]], {"fields": [
        "date", "amount", "payment_ref", "partner_id", "is_reconciled", "move_id", "foreign_currency_id", "currency_id"]})
    if not t:
        raise Erreur(f"Transaction bancaire {id} introuvable.")
    return t[0]


def _lignes_ouvertes(o, ids):
    ids = sorted(set(ids))
    ls = o.appeler("account.move.line", "read", [ids], {"fields": [
        "move_id", "partner_id", "account_id", "amount_residual", "reconciled", "parent_state", "currency_id",
        "company_currency_id", "date"]}) if ids else []
    if not ids or len(ls) != len(ids):
        raise Erreur("Une des lignes comptables est introuvable.")
    for l in ls:
        if l["parent_state"] != "posted":
            raise Erreur(f"{_nom(l['move_id'])} n'est pas validée.")
        if l["reconciled"]:
            raise Erreur(f"{_nom(l['move_id'])} est déjà lettrée (double paiement possible).")
        if l["currency_id"] != l["company_currency_id"]:
            raise Erreur(f"{_nom(l['move_id'])} est en devise étrangère : à lettrer dans Odoo.")
    if len({l["account_id"][0] for l in ls}) != 1:
        raise Erreur("Les lignes ne sont pas sur le même compte.")
    if not all(l["partner_id"] for l in ls) or len({l["partner_id"][0] for l in ls}) != 1:
        raise Erreur("Les lignes n'ont pas toutes le même partenaire.")
    compte = o.appeler("account.account", "read", [[ls[0]["account_id"][0]]], {"fields": ["account_type"]})[0]
    if compte["account_type"] not in ("liability_payable", "asset_receivable"):
        raise Erreur("Seuls les comptes clients et fournisseurs peuvent être lettrés ici.")
    return ls


def lettrer_banque(o, transaction_id, lignes_ids, partenaire, montant):
    t = _transaction(o, transaction_id)
    if t["is_reconciled"]:
        raise Erreur("Cette transaction est déjà lettrée.")
    ls = _lignes_ouvertes(o, lignes_ids)
    if _nom(ls[0]["partner_id"]).strip().lower() != partenaire.strip().lower() or not _egal(t["amount"], montant):
        raise Erreur(f"Ne correspond pas : transaction de {t['amount']:.2f}, partenaire « {_nom(ls[0]['partner_id'])} ». "
                     "Rien n'a été lettré.")
    if t["foreign_currency_id"] or t["currency_id"] != ls[0]["company_currency_id"]:
        raise Erreur("Transaction en devise étrangère : à lettrer dans Odoo.")
    _periode(o, t["date"], "banque")
    ouvert = round(sum(l["amount_residual"] for l in ls), 2)
    partiel = False
    if not _egal(ouvert, t["amount"]):
        partiel = len(ls) == 1 and ouvert * t["amount"] > 0 and abs(t["amount"]) < abs(ouvert)
        if not partiel:
            raise Erreur(f"Les montants ne correspondent pas : transaction {t['amount']:.2f}, ouvert {ouvert:.2f}. "
                         "Rien n'a été lettré.")
    ids = [l["id"] for l in ls]
    try:  # Odoo 19 Enterprise
        o.ecrire(3, "account.bank.statement.line", "set_line_bank_statement_line", [[transaction_id], ids])
    except noyau.MethodeAbsente:  # autres versions : le compte d'attente devient le compte du tiers, puis on lettre
        internes = o.appeler("account.move.line", "search_read", [[["move_id", "=", t["move_id"][0]]]],
                             {"fields": ["account_id", "balance"]})
        journal = o.appeler("account.move", "read", [[t["move_id"][0]]], {"fields": ["journal_id"]})[0]["journal_id"][0]
        attente = o.appeler("account.journal", "read", [[journal]], {"fields": ["suspense_account_id"]})[0]["suspense_account_id"]
        candidates = [l for l in internes if attente and l["account_id"][0] == attente[0]]
        if len(candidates) != 1 or not _egal(candidates[0]["balance"], -t["amount"]):
            raise Erreur("Transaction déjà traitée en partie : à lettrer dans Odoo.") from None
        contre = candidates[0]["id"]
        o.ecrire(3, "account.move.line", "write", [[contre], {
            "account_id": ls[0]["account_id"][0], "partner_id": ls[0]["partner_id"][0]}])
        try:
            o.ecrire(3, "account.move.line", "reconcile", [[contre] + ids])
        except Erreur:
            o.ecrire(3, "account.move.line", "write", [[contre], {
                "account_id": attente[0], "partner_id": t["partner_id"][0] if t["partner_id"] else False}])
            raise
    apres = _transaction(o, transaction_id)
    restes = o.appeler("account.move.line", "read", [ids], {"fields": ["move_id", "amount_residual"]})
    reste = round(sum(l["amount_residual"] for l in restes), 2)
    if not apres["is_reconciled"] or not _egal(reste, ouvert - t["amount"]):
        raise Erreur("Résultat inattendu après le lettrage : ouvrir cette transaction dans Odoo pour vérifier.")
    return {"transaction": transaction_id, "date": t["date"], "montant": t["amount"], "partenaire": partenaire,
            "pieces": [_nom(l["move_id"]) for l in ls], "paiement_partiel": partiel, "reste_ouvert": reste}


def lettrer_lignes(o, lignes_ids, partenaire):
    ls = _lignes_ouvertes(o, lignes_ids)
    if len(ls) < 2:
        raise Erreur("Il faut au moins deux lignes.")
    if _nom(ls[0]["partner_id"]).strip().lower() != partenaire.strip().lower():
        raise Erreur(f"Ne correspond pas : le partenaire est « {_nom(ls[0]['partner_id'])} ».")
    solde = round(sum(l["amount_residual"] for l in ls), 2)
    if solde:
        raise Erreur(f"Les lignes ne s'annulent pas (reste {solde:.2f}). Rien n'a été lettré.")
    _periode(o, max(l["date"] for l in ls), "banque")
    ids = [l["id"] for l in ls]
    o.ecrire(3, "account.move.line", "reconcile", [ids])
    if not all(l["reconciled"] for l in o.appeler("account.move.line", "read", [ids], {"fields": ["reconciled"]})):
        raise Erreur("Odoo n'a pas tout lettré : à vérifier dans Odoo.")
    return {"partenaire": partenaire, "pieces": [_nom(l["move_id"]) for l in ls]}


def delettrer_banque(o, transaction_id, montant):
    t = _transaction(o, transaction_id)
    if not t["is_reconciled"]:
        raise Erreur("Cette transaction n'est pas lettrée.")
    if not _egal(t["amount"], montant):
        raise Erreur(f"Ne correspond pas : la transaction est de {t['amount']:.2f}.")
    _periode(o, t["date"], "banque")
    o.ecrire(3, "account.bank.statement.line", "action_undo_reconciliation", [[transaction_id]])
    if _transaction(o, transaction_id)["is_reconciled"]:
        raise Erreur("Odoo n'a pas annulé le lettrage : à vérifier dans Odoo.")
    return {"transaction": transaction_id, "montant": t["amount"], "lettrage": "annulé"}
