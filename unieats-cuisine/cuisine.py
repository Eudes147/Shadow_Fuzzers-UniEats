"""Module 5 — Cuisine et retrait (John).

Ce que dit la diapositive :
  - commandes classées par créneau et par état
  - états : en attente, en préparation, prête
  - liste des plats et quantités à préparer
  - recherche par numéro et validation du retrait

Ce module commence APRÈS la commande : il lit les commandes déjà enregistrées par les autres
modules et ne modifie qu'une seule colonne, `commandes.statut` (voir CONTRAT.md).
"""
import re
import sqlite3

ETATS = {"att": "En attente", "prep": "En préparation", "prete": "Prête",
         "ret": "Retirée", "annul": "Annulée"}
SUIVANT = {"prep": "att", "prete": "prep"}      # nouvel état -> état dont on doit venir
FORMAT_CRENEAU = re.compile(r"^\d{1,2}:\d{2}$")


class ErreurCuisine(Exception):
    """Erreur métier. `code` = statut HTTP (400, 404 ou 409)."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def _prep(conn):
    conn.row_factory = sqlite3.Row
    return conn


def _minutes(creneau):
    h, m = creneau.split(":")
    return int(h) * 60 + int(m)


def normaliser_numero(valeur):
    """'001', '#001', ' 1 ' -> 1. Erreur 400 si ce n'est pas un numéro."""
    texte = str(valeur if valeur is not None else "").strip().lstrip("#")
    if not texte.isdigit() or int(texte) == 0:
        raise ErreurCuisine(400, "Numéro de commande invalide.")
    return int(texte)


def lire_commande(conn, cid):
    _prep(conn)
    c = conn.execute("SELECT id, creneau, statut, total FROM commandes WHERE id = ?", (cid,)).fetchone()
    if c is None:
        raise ErreurCuisine(404, "Commande introuvable.")
    lignes = conn.execute(
        """SELECT l.plat_id, p.nom, l.quantite FROM lignes_commande l
           JOIN plats p ON p.id = l.plat_id WHERE l.commande_id = ? ORDER BY l.plat_id""", (cid,)
    ).fetchall()
    return {"id": c["id"], "numero": f"#{c['id']:03d}", "creneau": c["creneau"],
            "statut": c["statut"], "etat": ETATS[c["statut"]], "total": c["total"],
            "lignes": [dict(l) for l in lignes]}


def commandes_par_creneau(conn, statut=None, creneau=None):
    """Commandes non annulées, regroupées par heure de retrait, chacune avec son état."""
    _prep(conn)
    if statut is not None and statut not in ETATS:
        raise ErreurCuisine(400, "État inconnu.")
    sql, args = "SELECT id, creneau FROM commandes WHERE statut != 'annul'", []
    if statut:
        sql += " AND statut = ?"
        args.append(statut)
    if creneau:
        sql += " AND creneau = ?"
        args.append(creneau)
    groupes = {}
    for r in sorted(conn.execute(sql, args).fetchall(), key=lambda r: (_minutes(r["creneau"]), r["id"])):
        groupes.setdefault(r["creneau"], []).append(lire_commande(conn, r["id"]))
    return [{"creneau": k, "nombre": len(v), "commandes": v} for k, v in groupes.items()]


def a_preparer(conn, creneau):
    """Plats et quantités à cuisiner pour un créneau (commandes en attente ou en préparation)."""
    _prep(conn)
    if not FORMAT_CRENEAU.match(str(creneau or "")):
        raise ErreurCuisine(400, "Indiquez un créneau, par exemple 12:30.")
    rows = conn.execute(
        """SELECT p.id AS plat_id, p.nom, SUM(l.quantite) AS quantite
           FROM lignes_commande l
           JOIN commandes c ON c.id = l.commande_id
           JOIN plats p ON p.id = l.plat_id
           WHERE c.creneau = ? AND c.statut IN ('att', 'prep')
           GROUP BY p.id, p.nom ORDER BY quantite DESC, p.nom""", (creneau,)).fetchall()
    return [dict(r) for r in rows]


def changer_statut(conn, cid, nouveau):
    """att -> prep -> prete, une étape à la fois."""
    _prep(conn)
    if nouveau not in SUIVANT:
        raise ErreurCuisine(400, "Statut demandé invalide : 'prep' ou 'prete'.")
    cur = conn.execute("UPDATE commandes SET statut = ? WHERE id = ? AND statut = ?",
                       (nouveau, cid, SUIVANT[nouveau]))
    conn.commit()
    if cur.rowcount == 0:
        c = conn.execute("SELECT statut FROM commandes WHERE id = ?", (cid,)).fetchone()
        if c is None:
            raise ErreurCuisine(404, "Commande introuvable.")
        raise ErreurCuisine(409, f"Transition impossible : la commande est « {ETATS[c['statut']]} ».")
    return lire_commande(conn, cid)


def rechercher(conn, numero):
    """Le caissier retrouve une commande par son numéro."""
    return lire_commande(conn, normaliser_numero(numero))


def valider_retrait(conn, cid):
    """Le caissier confirme la remise du repas : prete -> ret (une seule fois)."""
    _prep(conn)
    cur = conn.execute("UPDATE commandes SET statut = 'ret' WHERE id = ? AND statut = 'prete'", (cid,))
    conn.commit()
    if cur.rowcount == 0:
        c = conn.execute("SELECT statut FROM commandes WHERE id = ?", (cid,)).fetchone()
        if c is None:
            raise ErreurCuisine(404, "Commande introuvable.")
        raisons = {"ret": "Commande déjà retirée.", "annul": "Commande annulée.",
                   "att": "Commande pas encore prête.", "prep": "Commande pas encore prête."}
        raise ErreurCuisine(409, raisons[c["statut"]])
    return lire_commande(conn, cid)
