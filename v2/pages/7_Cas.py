"""Cas exemplaires : des acteurs qui changent les règles ou les buts d'un système."""
import importlib

import commun

importlib.reload(commun)  # Streamlit Cloud garde parfois l'ancienne version de commun.py en memoire
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from commun import NOMS_AIRES, lire_hf, lire_texte_hf  # noqa: E402

FAMILLES = {"FB": "rendre visible une information", "FC": "changer les règles et le pouvoir d'agir",
            "FD": "changer le but ou la vision du monde"}

st.title("Cas exemplaires")
st.caption("Chaque lundi, Claude Opus relit les articles de la semaine lus sous l'angle « Solutions » et retient "
           "les individus ou collectifs qui traitent un problème complexe en changeant les règles, les buts ou "
           "l'information d'un système, sans effet rebond signalé. **Cas** : résultat observé. "
           "**Piste** : action engagée, résultat pas encore établi. Le levier de Meadows va de 1 (le plus "
           "puissant : le but, la vision du monde) à 12 (le plus faible : un paramètre, un prix).")

reg = lire_hf("cas/registre.parquet")
if reg is None or reg.empty:
    st.info("Les premiers cas apparaîtront après le prochain passage du lundi.")
    st.stop()
remarque = lire_texte_hf("cas/remarque.txt")
dates = sorted(reg["date"].unique(), reverse=True)
c1, c2, c3 = st.columns(3)
date = c1.selectbox("Semaine du", dates)
niveau = c2.multiselect("Niveau", ["CAS", "PISTE"], default=["CAS", "PISTE"])
aires = c3.multiselect("Aire", sorted(reg["aire"].unique()), format_func=lambda a: NOMS_AIRES.get(a, a))
x = reg[(reg["date"] == date) & reg["niveau"].isin(niveau)]
if aires:
    x = x[x["aire"].isin(aires)]
if remarque and date == dates[0]:
    st.markdown(f"*{remarque}*")
x = x.assign(m=pd.to_numeric(x["meadows"], errors="coerce")).sort_values(["niveau", "m"])
for _, r in x.iterrows():
    with st.container(border=True):
        st.markdown(f"### {'✅' if r['niveau'] == 'CAS' else '🌱'} {r['titre']}")
        st.caption(f"{r['qui']} · {r['ou']} · {NOMS_AIRES.get(r['aire'], r['aire'])}")
        st.markdown(f"**Problème** : {r['probleme']}\n\n**Ce qui change** : {r['ce_qui_change']}")
        st.markdown(f"**Levier** : {FAMILLES.get(r['famille'], r['famille'])} · Meadows {r['meadows']} — "
                    f"{r['pourquoi_ce_levier']}")
        if r.get("resultat"):
            st.markdown(f"**Résultat observé** : {r['resultat']}")
        st.markdown(f"**Ce qui pourrait mal tourner** : {r['rebond']}\n\n"
                    f"**Transposable en Europe ?** {r['transposable_en_europe']}")
        liens = [u for u in str(r.get("urls", "")).split() if u.startswith("http")]
        if liens:
            st.markdown("Sources : " + " · ".join(f"[article {i + 1}]({u})" for i, u in enumerate(liens)))
st.caption(f"{len(reg)} cas et pistes depuis le début de la chasse, sur {len(dates)} semaine(s).")
