"""Fausses données pour tester le module seul. Ce n'est PAS le schéma officiel de l'équipe :
c'est le minimum que le module Cuisine lit (voir CONTRAT.md)."""
import sqlite3


def base_vide(chemin=":memory:"):
    conn = sqlite3.connect(chemin)
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE plats (id INTEGER PRIMARY KEY, nom TEXT NOT NULL);
        CREATE TABLE commandes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            creneau TEXT NOT NULL,
            statut TEXT NOT NULL DEFAULT 'att',
            total INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE lignes_commande (
            commande_id INTEGER NOT NULL, plat_id INTEGER NOT NULL, quantite INTEGER NOT NULL,
            PRIMARY KEY (commande_id, plat_id));
        INSERT INTO plats VALUES (1, 'Riz au poulet'), (2, 'Spaghetti à la viande'), (3, 'Pâte avec sauce');
    """)
    conn.commit()
    return conn


def ajouter_commande(conn, creneau="13:00", lignes=((1, 1),), statut="att", total=1500):
    cur = conn.execute("INSERT INTO commandes (creneau, statut, total) VALUES (?, ?, ?)",
                       (creneau, statut, total))
    for plat, q in lignes:
        conn.execute("INSERT INTO lignes_commande VALUES (?, ?, ?)", (cur.lastrowid, plat, q))
    conn.commit()
    return cur.lastrowid
