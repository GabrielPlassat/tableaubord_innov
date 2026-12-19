# Évaluation du classement (Sprint 3)

*19/12/2026 15:50 UTC · jeu de référence de 100 articles · pages lues : 91% · appels à Albert : 305*

Modèle de tri : `ministral-3-8b-instruct-2512` · modèle de fiche : `ministral-3-8b-instruct-2512` · consignes : passe1 v1, v2, lot v2 ; passe2 v5.

## Tri (passe 1)

|                                     | article par article, v1   | article par article, v2   | par lots de 20, v2   |
|:------------------------------------|:--------------------------|:--------------------------|:---------------------|
| accord (cas ouverts comptés justes) | 86 %                      | 80 %                      | 90 %                 |
| OUI retrouvés (rappel)              | 100 %                     | 100 %                     | 96 %                 |
| NON écartés                         | 36 %                      | 9 %                       | 68 %                 |
| réponses illisibles                 | 0 %                       | 0 %                       | 0 %                  |


Durée moyenne : 0.5 s par article et par consigne ; par lots : 6 s pour les 100 articles.

## Fiche (passe 2), sur les 85 articles étiquetés

|                                   | accord   |
|:----------------------------------|:---------|
| JSON valide                       | 100 %    |
| lentille principale               | 79 %     |
| lentille principale ou secondaire | 88 %     |
| iceberg                           | 54 %     |
| aire du sujet                     | 88 %     |
| nature                            | 74 %     |


Durée moyenne : 3.4 s par fiche. Seuils visés (L2) : lentille 80 %, iceberg 65 %, aire 90 %, nature 80 %, JSON 98 %.

Répartition des lentilles principales proposées : SOC 29, MON 19, PUI 16, INF 11, MIL 11, TEC 8, SOL 6

Détail article par article : `journal/evaluation_sprint3.csv`.
