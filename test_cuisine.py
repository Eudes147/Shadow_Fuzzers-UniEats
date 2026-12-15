"""Tests du module Cuisine et retrait. Lancer : pytest -v"""
import os
import tempfile
import unittest

from flask import Flask

import cuisine
from cuisine import ErreurCuisine
from cuisine_routes import cuisine_bp
from donnees_test import ajouter_commande, base_vide


class Base(unittest.TestCase):
    def setUp(self):
        self.conn = base_vide()

    def code(self, f, *a):
        with self.assertRaises(ErreurCuisine) as ctx:
            f(self.conn, *a)
        return ctx.exception.code


class TestCommandesParCreneau(Base):
    def test_regroupees_par_creneau_dans_l_ordre_de_l_heure(self):
        ajouter_commande(self.conn, "13:30")
        ajouter_commande(self.conn, "12:15")
        ajouter_commande(self.conn, "12:15")
        g = cuisine.commandes_par_creneau(self.conn)
        self.assertEqual([x["creneau"] for x in g], ["12:15", "13:30"])
        self.assertEqual([x["nombre"] for x in g], [2, 1])

    def test_chaque_commande_porte_son_etat(self):
        ajouter_commande(self.conn)
        c = cuisine.commandes_par_creneau(self.conn)[0]["commandes"][0]
        self.assertEqual((c["statut"], c["etat"]), ("att", "En attente"))

    def test_les_trois_etats_sont_visibles(self):
        for s in ("att", "prep", "prete"):
            ajouter_commande(self.conn, statut=s)
        etats = {c["etat"] for c in cuisine.commandes_par_creneau(self.conn)[0]["commandes"]}
        self.assertEqual(etats, {"En attente", "En préparation", "Prête"})

    def test_commandes_annulees_exclues(self):
        ajouter_commande(self.conn, statut="annul")
        ajouter_commande(self.conn)
        self.assertEqual(cuisine.commandes_par_creneau(self.conn)[0]["nombre"], 1)

    def test_filtre_par_etat_et_par_creneau(self):
        a = ajouter_commande(self.conn, "12:00", statut="prep")
        ajouter_commande(self.conn, "12:00")
        ajouter_commande(self.conn, "12:15", statut="prep")
        g = cuisine.commandes_par_creneau(self.conn, statut="prep", creneau="12:00")
        self.assertEqual([c["id"] for c in g[0]["commandes"]], [a])

    def test_etat_inconnu(self):
        self.assertEqual(self.code(cuisine.commandes_par_creneau, "n_importe_quoi"), 400)

    def test_aucune_commande(self):
        self.assertEqual(cuisine.commandes_par_creneau(self.conn), [])


class TestAPreparer(Base):
    def test_quantites_additionnees_par_plat(self):
        ajouter_commande(self.conn, lignes=((1, 2), (3, 1)))
        ajouter_commande(self.conn, lignes=((1, 1),))
        res = {p["plat_id"]: p["quantite"] for p in cuisine.a_preparer(self.conn, "13:00")}
        self.assertEqual(res, {1: 3, 3: 1})

    def test_seul_le_creneau_demande_compte(self):
        ajouter_commande(self.conn, "13:00")
        ajouter_commande(self.conn, "13:15", lignes=((2, 4),))
        self.assertEqual(cuisine.a_preparer(self.conn, "13:15")[0]["quantite"], 4)

    def test_commandes_pretes_retirees_annulees_ne_comptent_pas(self):
        ajouter_commande(self.conn)                       # compte
        ajouter_commande(self.conn, statut="prep")        # compte
        for s in ("prete", "ret", "annul"):
            ajouter_commande(self.conn, statut=s)
        self.assertEqual(cuisine.a_preparer(self.conn, "13:00")[0]["quantite"], 2)

    def test_rien_a_preparer(self):
        self.assertEqual(cuisine.a_preparer(self.conn, "13:00"), [])

    def test_creneau_invalide(self):
        self.assertEqual(self.code(cuisine.a_preparer, None), 400)
        self.assertEqual(self.code(cuisine.a_preparer, "midi"), 400)


class TestStatuts(Base):
    def setUp(self):
        super().setUp()
        self.id = ajouter_commande(self.conn)

    def test_parcours(self):
        self.assertEqual(cuisine.changer_statut(self.conn, self.id, "prep")["statut"], "prep")
        self.assertEqual(cuisine.changer_statut(self.conn, self.id, "prete")["statut"], "prete")

    def test_on_ne_saute_pas_d_etape(self):
        self.assertEqual(self.code(cuisine.changer_statut, self.id, "prete"), 409)

    def test_on_ne_revient_pas_en_arriere(self):
        cuisine.changer_statut(self.conn, self.id, "prep")
        self.assertEqual(self.code(cuisine.changer_statut, self.id, "prep"), 409)

    def test_statut_demande_invalide(self):
        self.assertEqual(self.code(cuisine.changer_statut, self.id, "ret"), 400)
        self.assertEqual(self.code(cuisine.changer_statut, self.id, None), 400)

    def test_commande_annulee(self):
        a = ajouter_commande(self.conn, statut="annul")
        self.assertEqual(self.code(cuisine.changer_statut, a, "prep"), 409)

    def test_commande_inconnue(self):
        self.assertEqual(self.code(cuisine.changer_statut, 999, "prep"), 404)


class TestRecherche(Base):
    def setUp(self):
        super().setUp()
        ajouter_commande(self.conn, lignes=((1, 2),))

    def test_formes_de_numero(self):
        for v in ("001", "#001", "1", " 1 ", 1):
            self.assertEqual(cuisine.rechercher(self.conn, v)["numero"], "#001")

    def test_la_commande_trouvee_contient_ses_plats(self):
        c = cuisine.rechercher(self.conn, "001")
        self.assertEqual(c["lignes"], [{"plat_id": 1, "nom": "Riz au poulet", "quantite": 2}])

    def test_numero_invalide(self):
        for v in ("abc", "", None, "0", "-1"):
            self.assertEqual(self.code(cuisine.rechercher, v), 400)

    def test_numero_inconnu(self):
        self.assertEqual(self.code(cuisine.rechercher, "042"), 404)


class TestRetrait(Base):
    def test_retrait_d_une_commande_prete(self):
        a = ajouter_commande(self.conn, statut="prete")
        self.assertEqual(cuisine.valider_retrait(self.conn, a)["statut"], "ret")

    def test_pas_de_retrait_si_pas_prete(self):
        for s in ("att", "prep"):
            self.assertEqual(self.code(cuisine.valider_retrait, ajouter_commande(self.conn, statut=s)), 409)

    def test_double_retrait_refuse(self):
        a = ajouter_commande(self.conn, statut="prete")
        cuisine.valider_retrait(self.conn, a)
        self.assertEqual(self.code(cuisine.valider_retrait, a), 409)

    def test_commande_annulee(self):
        self.assertEqual(self.code(cuisine.valider_retrait, ajouter_commande(self.conn, statut="annul")), 409)

    def test_commande_inconnue(self):
        self.assertEqual(self.code(cuisine.valider_retrait, 999), 404)

    def test_le_retrait_ne_change_rien_d_autre(self):
        a = ajouter_commande(self.conn, statut="prete", total=3000, lignes=((1, 2),))
        cuisine.valider_retrait(self.conn, a)
        c = cuisine.lire_commande(self.conn, a)
        self.assertEqual((c["total"], c["lignes"][0]["quantite"]), (3000, 2))


class TestAPI(unittest.TestCase):
    def setUp(self):
        f = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        f.close()
        self.chemin = f.name
        conn = base_vide(self.chemin)
        self.id = ajouter_commande(conn, "13:00", lignes=((1, 2),))
        conn.close()
        app = Flask(__name__)
        app.config["DB"] = self.chemin
        app.register_blueprint(cuisine_bp)
        self.c = app.test_client()

    def tearDown(self):
        os.unlink(self.chemin)

    def test_parcours_de_bout_en_bout(self):
        self.assertEqual(self.c.get("/api/cuisine/commandes").get_json()[0]["creneau"], "13:00")
        self.assertEqual(self.c.get("/api/cuisine/a-preparer?creneau=13:00").get_json()["plats"][0]["quantite"], 2)
        for s in ("prep", "prete"):
            r = self.c.post(f"/api/cuisine/commandes/{self.id}/statut", json={"statut": s})
            self.assertEqual(r.status_code, 200)
        self.assertEqual(self.c.get("/api/cuisine/recherche?numero=001").get_json()["statut"], "prete")
        r = self.c.post(f"/api/cuisine/commandes/{self.id}/retrait")
        self.assertEqual((r.status_code, r.get_json()["statut"]), (200, "ret"))
        self.assertEqual(self.c.post(f"/api/cuisine/commandes/{self.id}/retrait").status_code, 409)

    def test_erreurs_http(self):
        self.assertEqual(self.c.get("/api/cuisine/a-preparer").status_code, 400)
        self.assertEqual(self.c.get("/api/cuisine/recherche?numero=abc").status_code, 400)
        self.assertEqual(self.c.get("/api/cuisine/recherche?numero=99").status_code, 404)
        self.assertEqual(self.c.post(f"/api/cuisine/commandes/{self.id}/retrait").status_code, 409)
        self.assertIn("erreur", self.c.post(f"/api/cuisine/commandes/{self.id}/retrait").get_json())


if __name__ == "__main__":
    unittest.main()
