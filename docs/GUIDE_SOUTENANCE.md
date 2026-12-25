# Guide de soutenance

Ce guide sert à comprendre le projet et à préparer les questions. Chaque membre doit pouvoir
expliquer chaque partie : 9 points sur 20 sont individuels.

## Le projet en 30 secondes

MarketPulse répond à une question : **ces deux actions ont-elles fait mieux que leur marché, et
avec quel risque ?** L'application télécharge un an de prix sur Yahoo Finance, aligne les dates,
calcule les indicateurs et les affiche dans un dashboard Dash ou dans le terminal.

## Démonstration (5 minutes)

1. `make run`, puis ouvrir <http://127.0.0.1:8050>.
2. Lire la phrase sous le titre : elle est calculée, elle change avec la sélection.
3. Passer sur 6M, puis sur le marché France.
4. Page Analytics : comparer le risque et le rendement des trois séries.
5. Page Data : montrer la source et télécharger le CSV.
6. `make report` : les mêmes chiffres dans le terminal.
7. GitHub : une issue, sa pull request, la CI verte, la release.

**Pas de réseau le jour J ?** Lancer `marketpulse serve --offline`.

## Les quatre parties à présenter

| Partie | Fichiers à relire | À savoir expliquer |
|---|---|---|
| Données | `providers/`, `loader.py` | Cache, repli hors ligne, valeurs manquantes |
| Analyses | `analytics.py`, `comparison.py` | Chaque formule, l'alignement des dates |
| Dashboard | `dashboard/` | Les callbacks Dash, le choix des couleurs |
| Git, Linux et CI | `.github/workflows/`, `Makefile`, `scripts/` | Branches, PR, tests, tag et release |

## Les formules

| Indicateur | Formule | Comment le lire |
|---|---|---|
| Base 100 | prix ÷ premier prix × 100 | 107 veut dire +7 % depuis le départ |
| Performance | dernier prix ÷ premier prix − 1 | Gain ou perte sur la période |
| Volatilité annuelle | écart-type des rendements quotidiens × √252 | Plus elle est haute, plus le prix bouge |
| Ratio de Sharpe | (rendement moyen × 252 − 3 %) ÷ volatilité | Rendement gagné par unité de risque |
| Drawdown | prix ÷ plus haut atteint − 1 | Perte depuis le dernier sommet |
| RSI (14 jours) | gain moyen ÷ (gain moyen + perte moyenne) × 100 | Au-dessus de 70 : suracheté. Sous 30 : survendu |
| VaR 95 % (1 jour) | inf{x : P(perte ≤ x) ≥ 95 %}, sur un an | Perte atteinte environ 1 jour sur 20 |
| ES 95 % (1 jour) | moyenne des pertes supérieures ou égales à la VaR | Gravité moyenne de ces jours-là |
| Bêta | covariance avec l'indice ÷ variance de l'indice | 1,2 : amplifie le marché de 20 % environ |

## Questions probables

**Pourquoi une base 100 ?**
Une action à 460 $ et un indice à 25 000 points ne se comparent pas directement. En partant tous
de 100, on compare des évolutions.

**Pourquoi √252 ?**
Il y a environ 252 jours de bourse par an. Si les rendements quotidiens sont indépendants, leurs
variances s'additionnent, donc l'écart-type grandit avec la racine du temps.

**Que veut dire un Sharpe négatif ?**
Le rendement moyen est inférieur au taux sans risque : le risque pris n'a pas été payé.

**Le Sharpe peut-il être légèrement différent de performance ÷ volatilité ?**
Oui. Il utilise la moyenne des rendements quotidiens, pas la performance totale composée.

**Pourquoi afficher l'ES en plus de la VaR ?**
La VaR est un seuil : elle ne dit rien des pertes au-delà. L'ES mesure cette gravité, et c'est une
mesure cohérente, alors que la VaR n'est pas sous-additive en général.

**Pourquoi 95 % et pas 99 % ?**
Une VaR empirique demande beaucoup plus de 1 ÷ (1 − α) observations. Avec environ 250 rendements,
il reste 13 jours dans la queue à 95 %, mais seulement 3 à 99 %.

**Pourquoi une VaR historique et pas gaussienne ?**
L'histogramme montre des queues plus épaisses que la loi normale. Limite à citer : la VaR
historique donne le même poids à chaque jour et suppose que le passé récent se répète.

**Pourquoi ne pas inclure les dividendes ?**
Le NASDAQ Composite et le CAC 40 sont des indices de prix, sans dividendes. Les ajouter
seulement aux actions fausserait la comparaison. Cela pénalise les actions à fort dividende,
comme TotalEnergies : c'est une limite à citer.

**Que se passe-t-il si Yahoo Finance tombe en panne ?**
`loader.py` utilise les prix enregistrés dans le dépôt et l'interface l'affiche clairement.

**Pourquoi `threads=False` dans `yahoo.py` ?**
En téléchargement parallèle, nous avons mesuré 2 symboles perdus sur 6 et 10 secondes d'attente,
contre environ 1,5 seconde sans perte un par un.

**Quel bug avez-vous rencontré ?**
La page restait parfois vide. Dash efface la valeur d'une liste déroulante si elle ne figure pas
dans ses options, et les nôtres arrivaient après l'affichage. Elles sont maintenant présentes dès
le départ, et un test vérifie que le problème ne revient pas.

**Pourquoi séparer `analytics.py` du dashboard ?**
Les calculs se testent sans navigateur, et le terminal et le dashboard donnent forcément les
mêmes chiffres.

**Que fait la CI ?**
À chaque pull request : Ruff vérifie le style, pytest lance les tests sur Python 3.12 et 3.14,
une installation Linux complète est essayée, puis le paquet est construit. Un tag `v2.0.0`
publie la release.

## Commandes Git et Linux à connaître

```bash
git switch -c feature/ma-branche     # créer une branche
git add . && git commit -m "feat: ..." # enregistrer
git push -u origin feature/ma-branche # publier
git log --oneline --graph --all      # voir les branches et les fusions
git tag v2.0.1 && git push origin v2.0.1 # publier une release (même version dans pyproject.toml)
chmod +x scripts/setup.sh            # rendre un script exécutable
MARKETPULSE_OFFLINE=1 marketpulse report # variable d'environnement
```
