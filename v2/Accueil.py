"""Innovation Radar v2 : point d'entrée de l'application (menu et ordre des écrans)."""
import streamlit as st

st.set_page_config(page_title="Radar des tensions", page_icon="◈", layout="wide")

pages = {
    "Lire": [
        st.Page("pages/0_Tableau_de_bord.py", title="Accueil", icon="🧭", default=True),
        st.Page("pages/4_Fiches.py", title="Fiches", icon="🗂️"),
        st.Page("pages/5_Sujets.py", title="Sujets", icon="🌐"),
                         st.Page("pages/7_Cas.py", title="Cas exemplaires", icon="🌱"),
        st.Page("pages/3_Marches_et_series.py", title="Marchés et séries", icon="📈"),
    ],
    "Comprendre": [
        st.Page("pages/6_Lexique.py", title="Lexique", icon="📖"),
        st.Page("pages/8_Informations_generales.py", title="Informations générales", icon="ℹ️"),
    ],
    "Coulisses": [
        st.Page("pages/1_Miroir.py", title="Miroir des sources", icon="🪞"),
        st.Page("pages/2_Etat_du_systeme.py", title="État du système", icon="⚙️"),
    ],
}
st.navigation(pages, position="sidebar").run()
