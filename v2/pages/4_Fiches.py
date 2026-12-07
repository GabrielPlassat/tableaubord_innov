"""Fiches classées : filtres par lentille, aire du sujet, iceberg et nature (Sprint 3)."""
from datetime import datetime, timezone

import pandas as pd
import streamlit as st

import importlib

import commun

importlib.reload(commun)  # Streamlit Cloud garde parfois l'ancienne version de commun.py en memoire
from commun import NOMS_AIRES, ORDRE_AIRES, charger_fiches


st.title("Fiches")

LENTILLES = {"TEC": "Techniques", "INF": "Infrastructures", "MON": "Monnaies et flux", "PUI": "Puissance",
             "SOC": "Sociétés", "SOL": "Solutions", "MIL": "Milieux"}
ICEBERG = {"N1": "N1 événement", "N2": "N2 évolution", "N3": "N3 structure", "N4": "N4 croyance"}

c1, c2 = st.columns([3, 1])
mois = c1.text_input("Mois (AAAA-MM)", datetime.now(timezone.utc).strftime("%Y-%m"))
if c2.button("Recharger"):
    st.cache_data.clear()      # vide toute la memoire : les fiches sont relues sur Hugging Face
    st.rerun()
fiches, info = charger_fiches(mois)
if fiches is None:
    st.warning(info)
    st.stop()
if "classe" not in fiches or "lentille_principale" not in fiches:
    st.info("Aucune fiche classée pour l'instant : le classement démarre avec le Sprint 3.")
    st.stop()
classees = fiches[fiches["classe"].astype(str).str.lower() == "true"].copy()
st.caption(f"{len(classees)} fiches classées sur {len(fiches)} articles collectés ce mois-ci · "
           f"tri : {(fiches.get('tri', pd.Series(dtype=str)) == 'NON').sum()} écartés")
if classees.empty:
    st.stop()

f1, f2, f3, f4 = st.columns(4)
nb_lent = {k: int(((classees["lentille_principale"] == k) | (classees["lentille_secondaire"] == k)).sum()) for k in LENTILLES}
lent = f1.multiselect("Lentille", list(LENTILLES), format_func=lambda k: f"{LENTILLES[k]} ({nb_lent[k]})")
aires = f2.multiselect("Aire du sujet", ORDRE_AIRES, format_func=lambda k: f"{k} {NOMS_AIRES[k]}")
ice = f3.multiselect("Iceberg", list(ICEBERG), format_func=ICEBERG.get)
nat = f4.multiselect("Nature", ["FAIT", "ANALYSE", "OPINION", "COMMUNICATION"])
q = st.text_input("Chercher dans le titre et le résumé", "")

v = classees
if lent:
    v = v[v["lentille_principale"].isin(lent) | v["lentille_secondaire"].isin(lent)]
if aires:
    v = v[v["aire_sujet"].fillna("").apply(lambda s: any(a in s.split(";") for a in aires))]
if ice:
    v = v[v["iceberg"].isin(ice)]
if nat:
    v = v[v["nature"].isin(nat)]
if q:
    v = v[(v["titre_fr"].fillna("") + " " + v["resume"].fillna("")).str.contains(q, case=False, regex=False)]
def jour(x) -> str:
    d = pd.to_datetime(x, errors="coerce", utc=True)
    return "" if pd.isna(d) else f"{d:%d/%m/%Y %H:%M}"


v = v.assign(_collecte=pd.to_datetime(v["date_collecte"], errors="coerce", utc=True))
t1, t2 = st.columns([3, 1])
t1.caption(f"{len(v)} fiches correspondent" + (f" (lentilles : {', '.join(LENTILLES[k] for k in lent)})" if lent else "")
           + ". Les 100 premières sont affichées.")
ordre = t2.selectbox("Ordre", ["Plus récentes", "Plus anciennes"], label_visibility="collapsed")
v = v.sort_values("_collecte", ascending=(ordre == "Plus anciennes"))

for _, r in v.head(100).iterrows():
    with st.container(border=True):
        st.markdown(f"**[{r['titre_fr'] or r['titre_original']}]({r['url']})**")
        dates = (f"publié le {jour(r['date_publication'])} · " if jour(r.get("date_publication")) else "") + \
            f"collecté le {jour(r['date_collecte'])}"
        st.caption(f"📅 {dates} · {r['source_nom']} · source {r['aire_source']} · sujet {r['aire_sujet']} · "
                   f"{r['lentille_principale']}{('/' + r['lentille_secondaire']) if r['lentille_secondaire'] else ''} · "
                   f"{r['iceberg']} · {r['nature']} · langue {r['langue']} · confiance {r['confiance']}")
        st.write(r["resume"])
