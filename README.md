# Notes Nasdaq-100

App web personnelle (iPhone et Mac) : note de 1 à 5 par titre, à partir de Graham, CANSLIM et de l'analyse technique.
Aucune IA à l'exécution. Le fichier publié est chiffré (AES-256) avec ta phrase secrète.

## Secrets (Settings > Secrets and variables > Actions)

| Nom | Contenu |
|---|---|
| `MOT_DE_PASSE` | Phrase secrète d'au moins 16 caractères, six mots au hasard de préférence |
| `SEC_CONTACT` | Ton e-mail, exigé par la SEC pour lire ses données |
| `IBKR_JETON_1`, `IBKR_REQUETE_1` | Compte 1 (facultatif) |
| `IBKR_JETON_2`, `IBKR_REQUETE_2` | Compte 2, par exemple le PEA (facultatif) |

## Mise en route

1. Settings > Pages > Source : **GitHub Actions**.
2. Actions > Mise à jour quotidienne > **Run workflow**.
3. Ouvrir l'adresse affichée. iPhone : Partager > Sur l'écran d'accueil. Mac (Safari) : Fichier > Ajouter au Dock.

## Requête IBKR

Reporting > Flex Queries > Activity Flex Query, section **Open Positions**, niveau **Summary**, format **XML**, période **Last Business Day**.
Champs : Symbol, Description, Asset Class, Currency, FX Rate to Base, Quantity, Mark Price, Position Value, Cost Basis Price, FIFO Unrealized PnL, Report Date, Level of Detail.
Puis activer Flex Web Service et créer le jeton. Il expire : le renouveler quand l'app signale une erreur.

## Régler les notes

Tout est dans `config.json` : poids des méthodes, paliers, plafond de croissance, marge de sécurité.

## Limites connues

- Yahoo (cours) n'est pas un accès officiel et peut refuser les serveurs de GitHub. Dans ce cas rien n'est publié, l'ancienne version reste en ligne et GitHub envoie un e-mail.
- Les sociétés sans comptes US GAAP en dollars (ASML, PDD, Ferrovial...) ne sont pas notées.
- Barèmes non testés sur le passé.

Tests : `python -m pytest`. Données fictives : `PYTHONPATH=. python tests/demo.py`.
