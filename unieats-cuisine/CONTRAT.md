# Module Cuisine et retrait — ce qu'il attend des autres modules

Le module commence après la commande. Il n'a pas sa propre base : il lit les tables de l'équipe.

## Il lit
| Table | Colonnes |
|---|---|
| `commandes` | `id`, `creneau` (texte `HH:MM`), `statut`, `total` |
| `lignes_commande` | `commande_id`, `plat_id`, `quantite` |
| `plats` | `id`, `nom` |

## Il écrit
Seulement `commandes.statut`, avec ces valeurs : `att` (en attente), `prep` (en préparation),
`prete` (prête), `ret` (retirée). La valeur `annul` (annulée) est posée par le module d'annulation ;
Cuisine ignore ces commandes.

## À confirmer avec l'équipe
1. Pierre (commandes) : la table s'appelle-t-elle `commandes` / `lignes_commande`, avec ces colonnes,
   et le statut initial d'une nouvelle commande est-il `att` ?
2. Théodote (créneaux) : le créneau est-il bien stocké en texte `HH:MM` ?
3. Gwenhaël (plats) : la table `plats` a-t-elle bien `id` et `nom` ?
Si un nom change, seul `cuisine.py` est à adapter (les requêtes SQL).
