"""Informations générales : l'observatoire, ses sources, son fonctionnement."""
import streamlit as st

import importlib

import commun

importlib.reload(commun)  # Streamlit Cloud garde parfois l'ancienne version de commun.py en memoire
from commun import charger_seuils, charger_sources, indicateur_diversite, parts_par_aire



sources = charger_sources()
actives = sources[sources["actif"].str.lower() == "oui"]
seuils = charger_seuils()
texte, *_ = indicateur_diversite(parts_par_aire(actives), seuils["diversite"]["seuil_aire_visible"])

st.title("Informations générales")
st.caption(f"Diversité des sources actives : {texte}")

st.markdown(
    """
**Innovation Radar** est un observatoire des mutations techniques, économiques, sociales,
écologiques et géopolitiques du monde, conçu pour regarder au-delà des grilles de lecture
occidentales.

**Comment il fonctionne**
- **Collecte**, plusieurs fois par jour : environ 90 flux de presse du monde entier et la presse
  traduite de GDELT, avec des plafonds par aire pour qu'aucune région ne domine.
- **Classement** par les modèles d'Albert (l'IA publique française) : tri, puis fiche en français
  (résumé, lentilles, iceberg, nature, aire du sujet). Le texte des articles n'est jamais conservé.
- **Sujets**, chaque nuit : les articles qui parlent de la même chose, en n'importe quelle langue,
  sont réunis.
- **Agents**, chaque lundi : Claude Opus lit les sujets et dit comment chaque aire les raconte,
  ce qu'elle tait, et quelles tensions sont en jeu.
- **Séries**, chaque soir : bourses, matières premières, grandes entreprises, monnaies,
  indicateurs par pays.

Les codes utilisés partout sont expliqués dans le **Lexique**. L'état technique est dans
**État du système**, la provenance des sources dans **Miroir des sources**.
"""
)
c1, c2, c3 = st.columns(3)
c1.metric("Sources actives", len(actives))
c2.metric("Langues", actives["langue"].nunique())
c3.metric("Pays", actives.loc[actives["pays"] != "", "pays"].nunique())
