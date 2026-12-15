"""Routes Flask du module Cuisine et retrait, sous forme de Blueprint.

Branchement dans l'application commune :
    from cuisine_routes import cuisine_bp
    app.register_blueprint(cuisine_bp)
La base est celle de l'application : app.config["DB"] (chemin SQLite), ou une fonction
app.config["OUVRIR_DB"]() qui renvoie une connexion.
"""
import sqlite3
from contextlib import contextmanager

from flask import Blueprint, current_app, jsonify, request

import cuisine

cuisine_bp = Blueprint("cuisine", __name__, url_prefix="/api/cuisine")


@contextmanager
def _base():
    ouvrir = current_app.config.get("OUVRIR_DB")
    conn = ouvrir() if callable(ouvrir) else sqlite3.connect(current_app.config["DB"])
    try:
        yield conn
    finally:
        conn.close()


@cuisine_bp.errorhandler(cuisine.ErreurCuisine)
def erreur_metier(e):
    return jsonify({"erreur": e.message}), e.code


@cuisine_bp.get("/commandes")
def commandes():
    with _base() as conn:
        return jsonify(cuisine.commandes_par_creneau(
            conn, request.args.get("statut"), request.args.get("creneau")))


@cuisine_bp.get("/a-preparer")
def a_preparer():
    creneau = request.args.get("creneau")
    with _base() as conn:
        return jsonify({"creneau": creneau, "plats": cuisine.a_preparer(conn, creneau)})


@cuisine_bp.get("/recherche")
def recherche():
    with _base() as conn:
        return jsonify(cuisine.rechercher(conn, request.args.get("numero")))


@cuisine_bp.post("/commandes/<int:cid>/statut")
def statut(cid):
    d = request.get_json(silent=True) or {}
    with _base() as conn:
        return jsonify(cuisine.changer_statut(conn, cid, d.get("statut")))


@cuisine_bp.post("/commandes/<int:cid>/retrait")
def retrait(cid):
    with _base() as conn:
        return jsonify(cuisine.valider_retrait(conn, cid))
