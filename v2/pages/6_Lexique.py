"""Lexique : les codes de l'observatoire expliqués (grille L1)."""
import importlib

import commun

importlib.reload(commun)  # Streamlit Cloud garde parfois l'ancienne version de commun.py en memoire
import streamlit as st  # noqa: E402

from commun import AXES, NOMS_AIRES  # noqa: E402

st.title("Lexique")
st.caption("Les codes utilisés dans les fiches, les sujets et l'accueil. Ils viennent de la grille de lecture "
           "de l'observatoire (document L1).")

ong = st.tabs(["Lentilles", "Aires", "Iceberg", "Nature", "Tensions", "Précipitation, rebond, leviers"])

with ong[0]:
    st.markdown("""
Une **lentille** est l'angle sous lequel un article ou un sujet est lu. Chaque fiche a une lentille
**principale** (celle sans laquelle l'article n'existerait pas) et parfois une **secondaire**.
Les sept lentilles ont la même importance : la technique ne passe pas avant la société.

| Code | Lentille | Ce qu'elle regarde |
|---|---|---|
| **TEC** | Techniques | Techniques, matériaux, production, industrie, recherche |
| **INF** | Infrastructures | Réseaux (énergie, transport, télécoms), paiements, données, plateformes, normes techniques : les infrastructures souvent invisibles qui structurent les comportements |
| **MON** | Monnaies et flux | Monnaies, dette, budgets, prix, investissements, flux de richesses, y compris informels |
| **PUI** | Puissance | Rapports de force entre pays ou blocs, ou face au pouvoir (grandes entreprises, gouvernance de l'IA, répression) |
| **SOC** | Sociétés | Modes de vie, famille, travail, éducation, santé, valeurs, religion, démographie, migrations, vie politique ordinaire |
| **SOL** | Solutions | Une action déjà engagée (loi, collectif, entreprise, pratique) avec un **résultat observé**. Une annonce ou un plan ne suffit pas |
| **MIL** | Milieux | Eau, sols, climat, pollution, biodiversité, ressources physiques |
""")

with ong[1]:
    st.markdown("""
L'observatoire découpe le monde en **12 aires**, plus **GLO** quand un sujet ne concerne aucune zone en particulier.
Chaque article porte **deux aires, à ne jamais confondre** :

- l'**aire de la source** : d'où vient le média (un journal nigérian est en AF) ;
- l'**aire du sujet** : de qui ou de quoi parle l'article (un journal nigérian qui parle de la Chine : sujet CN).

C'est la comparaison des deux qui permet de voir qui parle de qui, et ce que chaque aire ne voit pas.
""")
    st.table({"Code": list(NOMS_AIRES), "Aire": list(NOMS_AIRES.values())})
    st.caption("Détail : JK = Japon, Corée du Sud, Taïwan · IN = Inde, Pakistan, Bangladesh, Sri Lanka, Népal · "
               "GO = pays du Golfe · MO = Turquie, Iran, Égypte, Maghreb, Levant, Israël, Irak · "
               "RU = Russie, Asie centrale, Caucase · EU inclut le Royaume-Uni, la Suisse et l'Ukraine.")

with ong[2]:
    st.markdown("""
L'**iceberg** dit jusqu'à quelle profondeur un article (ou un sujet) explique ce qui se passe.
On note le niveau le plus profond **explicitement traité** ; en cas de doute, le moins profond.

| Niveau | Ce qu'on voit | Exemple (illustratif) |
|---|---|---|
| **N1** Événement | Un fait, une décision, un incident | « Le Pakistan coupe le gaz aux ménages du Khyber Pakhtunkhwa » |
| **N2** Évolution | Une série, une tendance chiffrée | « Les coupures se multiplient depuis trois hivers » |
| **N3** Structure | La règle, l'infrastructure ou le rapport de force qui produit l'évolution | « Le gaz est réservé aux contrats industriels indexés sur le dollar » |
| **N4** Croyance | Ce qui fait paraître cette structure évidente | « L'industrie d'exportation d'abord, les ménages s'adapteront » |

Plus on descend, plus on approche les leviers de changement profonds (voir les leviers de Meadows).
""")

with ong[3]:
    st.markdown("""
La **nature** d'un article dit quel genre de texte c'est, pour savoir quel poids lui donner.

| Code | Nature | Ce que c'est |
|---|---|---|
| **FAIT** | Fait | Rapporte des événements ou des données, même avec un peu de contexte : la plupart des dépêches |
| **ANALYSE** | Analyse | Construit pour expliquer des causes, des mécanismes ou des conséquences |
| **OPINION** | Opinion | Défend une thèse : tribune, éditorial, chronique. Utile pour lire les croyances (N4) |
| **COMMUNICATION** | Communication | Texte d'une entreprise, d'un gouvernement ou d'une organisation sur elle-même, ou repris sans recul. Ne prouve rien seul |

Le **lien au pouvoir** de chaque source (État, parti, groupe privé, entreprise, indépendant…) est noté à part,
de la même façon pour toutes les aires : une source liée à un État ne suffit jamais seule à établir un fait.
""")

with ong[4]:
    st.markdown("""
Une **tension** est une opposition entre deux pôles, qui traverse les sociétés. L'observatoire en suit 14.
Pour chaque sujet, les agents disent **quel pôle chaque aire met en avant**, sans jamais prendre parti.
« Les deux » veut dire que les sources tiennent les deux pôles ; « dépassement » qu'un acteur prétend sortir
du dilemme. Les axes T12 à T14 sont encore « observés » : on vérifie qu'ils tiennent.
""")
    st.markdown("| Code | :red[Pôle A] | :blue[Pôle B] |\n|---|---|---|\n"
                + "\n".join(f"| {c} | :red[{a}] | :blue[{b}] |" for c, (a, b) in AXES.items()))
    st.caption("Sur l'accueil, le pôle A est toujours en rouge et le pôle B en bleu.")
    st.markdown("""
**Pourquoi ces 14 axes ?** Ils généralisent des débats souvent pensés en termes occidentaux.
Par exemple, T01 élargit « fin du monde / fin du mois » au droit au développement ; T07 reformule
« Occident / Sud global » en « qui écrit les règles, et valent-elles pour tous ? » ; T09 reprend
le passage, décrit par Jérôme Fourquet, d'un régime du devoir à un régime de l'accomplissement de soi.

Quand deux positions s'opposent sans entrer dans ces axes, les agents notent une **tension hors grille** :
si elle revient souvent, elle pourra devenir un nouvel axe.
""")

with ong[5]:
    st.markdown("""
**Précipitation** : une offre (une solution qui progresse) rencontre un besoin (un problème qui s'exprime)
dans une zone. L'offre est notée de O0 (idée) à O5 (abondante et bon marché), le besoin de B0 (latent) à
B5 (solvable). Le **catalyseur** est l'événement qui lève le dernier obstacle : prix, règle, infrastructure
complémentaire, financement, choc, récit, acteur-pont.

**Rebond** : un effet pervers qui reprend tout ou partie du gain (on consomme plus ce qui coûte moins,
la charge se déplace ailleurs…). On distingue la **suffisance** (un besoin de base enfin couvert) de la
**surconsommation**.

**Leviers de Meadows** : où agit une solution, du moins puissant (M12, un prix ou une subvention) au plus
puissant (M1, dépasser les paradigmes). Familles : FA paramètres, FB boucles et information,
FC règles et pouvoir, FD buts et paradigmes. Un levier élevé n'est pas « meilleur » en soi : on note
toujours le levier **et** le rebond.
""")
