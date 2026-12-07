"""Accueil : l'état des tensions et des marchés, d'un coup d'œil."""
import importlib
import json

import commun

importlib.reload(commun)  # Streamlit Cloud garde parfois l'ancienne version de commun.py en memoire
import pandas as pd  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402

from commun import AXES, NOMS_AIRES, ORDRE_AIRES, charger_fiches, charger_series, lire_hf, lire_texte_hf, lister_hf  # noqa: E402

SCORE = {"A": -1.0, "B": 1.0, "LES_DEUX": 0.0, "DEPASSEMENT": 0.0}
ROUGE, BLEU = "#c0392b", "#2c6fbb"


def axe_md(code):
    """Libellé d'un axe pour Streamlit : pôle A en rouge, pôle B en bleu."""
    a, b = AXES[code]
    return f"{code} · :red[{a}] ↔ :blue[{b}]"


def axe_html(code):
    """Même libellé pour les graphiques plotly."""
    a, b = AXES[code]
    return f"{code} · <span style='color:{ROUGE}'>{a}</span> ↔ <span style='color:{BLEU}'>{b}</span>"

st.title("◈ Radar des tensions")
if st.button("Recharger les données"):
    st.cache_data.clear()          # toutes les données gardées en mémoire, fiches comprises
    st.rerun()


# ------------------------------------------------------------ volume traité
def pays_de(serie: pd.Series) -> set:
    return {x.strip() for v in serie.fillna("") for x in str(v).split(";") if x.strip()}


fichiers = [f for f in lister_hf("sujets/etiquettes_") if f.endswith(".parquet")]
et_t = lire_hf(fichiers[-1]) if fichiers else None
date_t = fichiers[-1].split("_")[-1].removesuffix(".parquet") if fichiers else pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d")
ids = {i for v in et_t.get("ids", pd.Series(dtype=str)).fillna("") for i in str(v).split(";") if i} if et_t is not None else set()
maintenant = pd.Timestamp.now(tz="UTC").tz_localize(None)
d_t = pd.Timestamp(date_t)
morceaux = []
for mois in sorted({f"{maintenant:%Y-%m}", f"{maintenant - pd.Timedelta(days=15):%Y-%m}",
                    f"{d_t:%Y-%m}", f"{d_t - pd.Timedelta(days=15):%Y-%m}"}):
    fi, _ = charger_fiches(mois)
    if fi is not None:
        morceaux.append(fi)
tout = pd.concat(morceaux, ignore_index=True) if morceaux else pd.DataFrame()
pays_sujets = set()
derniere_collecte = None
synthese = lire_texte_hf("synthese/derniere.md")
date_s = ""
if synthese and "synthese du" in synthese.partition("-->")[0]:
    date_s = synthese.partition("-->")[0].split("synthese du ")[-1].split(" ;")[0]
if len(tout):
    dc = pd.to_datetime(tout["date_collecte"], errors="coerce", utc=True).dt.tz_localize(None)
    derniere_collecte = dc.max()
    if "pays" in tout:
        pays_sujets = pays_de(tout.loc[tout["id"].isin(ids), "pays"])
    fin = derniere_collecte.normalize()
    debut = fin - pd.Timedelta(days=13)
    fenetre = tout[(dc >= debut) & (dc < fin + pd.Timedelta(days=1))]
    fiches = fenetre[fenetre.get("resume", pd.Series("", index=fenetre.index)).fillna("").astype(str).str.len() > 0]
    st.markdown(f"**Mises à jour** · collecte : {derniere_collecte:%d/%m %H:%M} UTC · lecture des agents : "
                f"{pd.Timestamp(date_t):%d/%m} · synthèse : {pd.Timestamp(date_s):%d/%m}" if date_s else
                f"**Mises à jour** · collecte : {derniere_collecte:%d/%m %H:%M} UTC · lecture des agents : {pd.Timestamp(date_t):%d/%m}")
    st.caption(f"Volume traité du {debut:%d/%m} au {fin:%d/%m/%Y} (14 derniers jours de collecte)")
    c = st.columns(5)
    c[0].metric("Articles collectés", f"{len(fenetre):,}".replace(",", " "),
                help="Articles lus dans les flux RSS et GDELT, après dédoublonnage.")
    c[1].metric("Journaux et sources", f"{fenetre['source_nom'].nunique():,}".replace(",", " "),
                help="Nombre de journaux, agences, sites et institutions différents.")
    c[2].metric("Aires du monde", fenetre["aire_source"].nunique(), help="Aires d'origine des sources.")
    c[3].metric("Pays cités", len(pays_de(fiches["pays"])) if "pays" in fiches else 0,
                help="Pays dont parlent les articles qui ont reçu une fiche.")
    c[4].metric("Fiches rédigées", f"{len(fiches):,}".replace(",", " "),
                help=f"Articles résumés et classés par Albert. Les agents ont lu {len(et_t) if et_t is not None else 0} "
                     f"sujets regroupant {len(ids):,} articles.".replace(",", " "))

# ------------------------------------------------------------ synthèse
st.header("La semaine vue d'Europe")
if synthese:
    entete, _, corps = synthese.partition("-->")
    date_s = entete.split("synthese du ")[-1].split(" ;")[0] if "synthese du" in entete else ""
    st.caption(f"Synthèse rédigée par Claude Opus le {pd.Timestamp(date_s):%d/%m/%Y}, à partir des tensions, des marchés et des flux "
               "logistiques ci-dessous. Une lecture, pas une vérité : vérifiez les chiffres dans les blocs suivants.")
    with st.container(border=True):
        st.markdown(corps.strip() if corps else synthese)
else:
    st.info("La synthèse apparaîtra après le prochain passage des agents (chaque lundi).")

# ------------------------------------------------------------ tensions
def axes_de(et: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par (sujet, axe, aire, pôle)."""
    lignes = []
    for _, r in et.iterrows():
        if str(r.get("sujet_coherent", "True")).lower() == "false":
            continue
        for a in json.loads(r["axes"] or "[]"):
            code = a.get("code")
            if code not in AXES:
                continue
            par = a.get("par_aire") or []
            if not par:
                lignes.append({"sujet": r["titre"], "axe": code, "aire": "GLO", "pole": a.get("pole")})
            for p in par:
                lignes.append({"sujet": r["titre"], "axe": code, "aire": p.get("aire"), "pole": p.get("pole")})
    return pd.DataFrame(lignes, columns=["sujet", "axe", "aire", "pole"])


st.header("Les tensions du moment")
if not fichiers:
    st.info("Les tensions apparaîtront après le premier passage des agents (chaque lundi).")
else:
    et_p = lire_hf(fichiers[-2]) if len(fichiers) > 1 else None
    date_p = fichiers[-2].split("_")[-1].removesuffix(".parquet") if et_p is not None else None
    ax_t = axes_de(et_t)
    ax_p = axes_de(et_p) if et_p is not None else pd.DataFrame(columns=ax_t.columns)
    base = f"{len(ids):,} articles".replace(",", " ") if ids else "leurs articles"
    if pays_sujets:
        base += f" dans {len(pays_sujets)} pays"
    st.caption(f"Lecture des agents du {date_t} sur {len(et_t)} sujets de la semaine à partir de {base}"
               + (f", comparée à celle du {date_p}." if date_p else ".")
               + " L'analyse de plusieurs tensions est présentée ci-dessous.")

    # 1. Intensité et tendance par axe
    n_t = ax_t.groupby("axe")["sujet"].nunique()
    n_p = ax_p.groupby("axe")["sujet"].nunique() if len(ax_p) else pd.Series(dtype=int)
    ordre = n_t.sort_values(ascending=False).index.tolist()
    if not ordre:
        st.info("Aucun axe de tension relevé dans la dernière lecture.")
    else:
        cols = st.columns(min(4, len(ordre)))
        for i, code in enumerate(ordre[:8]):
            avant = int(n_p.get(code, 0)) if date_p else None
            cols[i % len(cols)].metric(axe_md(code), f"{int(n_t[code])} sujets",
                                       delta=(int(n_t[code]) - avant) if avant is not None else None,
                                       help="Nombre de sujets de la semaine qui mettent cette opposition en jeu, "
                                            "et écart avec la lecture précédente.")

        # 2. Carte : pôle mis en avant par chaque aire, pour chaque axe
        st.subheader("Qui penche de quel côté ?")
        st.caption("Pour chaque axe et chaque aire de source : vers quel pôle les sources de cette aire font pencher "
                   "les sujets de la semaine. :red[Rouge : pôle A] · :blue[Bleu : pôle B] · "
                   "Blanc : partagé ou les deux. Le chiffre est le nombre de sujets. Survolez une case pour le détail.")
        sc = ax_t.assign(score=ax_t["pole"].map(SCORE)).dropna(subset=["score"])
        aires = [a for a in ORDRE_AIRES if a in set(sc["aire"])]
        moy = sc.pivot_table(index="axe", columns="aire", values="score", aggfunc="mean").reindex(index=ordre, columns=aires)
        nb = sc.pivot_table(index="axe", columns="aire", values="sujet", aggfunc="nunique").reindex(index=ordre, columns=aires)
        etiquettes_y = [axe_html(c) for c in ordre]
        survol = [[f"<span style='color:{ROUGE}'>{AXES[c][0]} (A)</span> ↔ <span style='color:{BLEU}'>{AXES[c][1]} (B)</span><br>{NOMS_AIRES.get(a, a)} : "
                   + ("pas de sujet" if pd.isna(nb.at[c, a]) else f"{int(nb.at[c, a])} sujet(s), penche "
                      + ("vers A" if moy.at[c, a] < -0.3 else "vers B" if moy.at[c, a] > 0.3 else "des deux côtés"))
                   for a in aires] for c in ordre]
        fig = go.Figure(go.Heatmap(
            z=moy.values, x=[NOMS_AIRES.get(a, a) for a in aires], y=etiquettes_y, zmin=-1, zmax=1,
            colorscale=[[0, ROUGE], [0.5, "#f4f4f4"], [1, BLEU]], showscale=False,
            text=nb.fillna("").astype(str).replace("nan", "").values, texttemplate="%{text}",
            hovertext=survol, hoverinfo="text"))
        fig.update_layout(height=60 + 42 * len(ordre), margin=dict(l=10, r=10, t=10, b=10),
                          yaxis=dict(autorange="reversed"), xaxis=dict(side="top"))
        st.plotly_chart(fig, width="stretch")

        # 3. Exemples de sujets par axe
        with st.expander("Voir les sujets derrière chaque tension"):
            for code in ordre:
                sujets = ax_t[ax_t["axe"] == code]["sujet"].unique()[:6]
                st.markdown(f"**{axe_md(code)}**")
                for s in sujets:
                    st.markdown(f"- {s}")

# ------------------------------------------------------------ marchés
st.header("Marchés")
donnees, cat, info = charger_series()
if donnees is None:
    st.info(info)
    st.stop()
st.caption("Dernière valeur connue et variation sur 1 semaine et 1 mois. Flèche verte : hausse ; rouge : baisse. "
           "Sources : Yahoo Finance, Banque centrale européenne, FMI. Détail dans « Marchés et séries ».")
noms = cat.set_index("id")["nom"].to_dict()
zones = cat.set_index("id")["zone"].to_dict()


def variation(g: pd.Series, jours: int):
    avant = g[g.index <= g.index[-1] - pd.Timedelta(days=jours)]
    return None if avant.empty or avant.iloc[-1] == 0 else g.iloc[-1] / avant.iloc[-1] - 1


def bloc(prefixe: str, titre: str, par_ligne: int = 5, format_valeur="{:,.0f}", ids=None):
    ids = ids if ids is not None else [i for i in cat["id"] if i.startswith(prefixe)]
    d = donnees[donnees["serie_id"].isin(ids)].copy()
    if d.empty:
        return
    st.subheader(titre)
    d["date"] = pd.to_datetime(d["date"])
    lignes = []
    for sid, g in d.sort_values("date").groupby("serie_id"):
        g = g.set_index("date")["valeur"]
        lignes.append((sid, g, variation(g, 7), variation(g, 30)))
    lignes.sort(key=lambda x: ORDRE_AIRES.index(zones.get(x[0])) if zones.get(x[0]) in ORDRE_AIRES else 99)
    for i in range(0, len(lignes), par_ligne):
        cols = st.columns(par_ligne)
        for c, (sid, g, v7, v30) in zip(cols, lignes[i:i + par_ligne]):
            nom = noms.get(sid, sid)
            c.metric(nom, format_valeur.format(g.iloc[-1]).replace(",", " "),
                     delta=None if v7 is None else f"{v7:+.1%} sur 7 j",
                     help=f"{NOMS_AIRES.get(zones.get(sid), '')} · au {g.index[-1].date()} · "
                          + ("" if v30 is None else f"{v30:+.1%} sur 30 jours"))
            c.plotly_chart(go.Figure(go.Scatter(y=g.tail(90).values, mode="lines",
                                                line=dict(width=1.5, color="#2c6fbb" if (v30 or 0) >= 0 else "#c0392b")))
                           .update_layout(height=60, margin=dict(l=0, r=0, t=0, b=0),
                                          xaxis=dict(visible=False), yaxis=dict(visible=False)),
                           width="stretch", config={"displayModeBar": False}, key=f"spark-{sid}")


bloc("bourse-", "Bourses du monde")
bloc("matiere-", "Matières premières", par_ligne=3, format_valeur="{:,.2f}")
bloc("entreprise-", "Grandes entreprises", format_valeur="{:,.1f}")
r = donnees[donnees["serie_id"].str.startswith("reserves-")]
if len(r):
    st.subheader("Monnaies : part dans les réserves de change mondiales (FMI)")
    cols = st.columns(3)
    for c, (sid, g) in zip(cols, r.sort_values("date").groupby("serie_id")):
        g = g.set_index("date")["valeur"]
        delta = g.iloc[-1] - g.iloc[-5] if len(g) > 4 else None
        c.metric(noms.get(sid, sid).replace("Part du ", "").replace("Part de l'", "").replace(" dans les réserves de change mondiales", ""),
                 f"{g.iloc[-1]:.1f} %", delta=None if delta is None else f"{delta:+.1f} pt sur 1 an",
                 help=f"au {g.index[-1]}")


# ------------------------------------------------------------ flux logistiques
st.header("Flux logistiques")
st.caption("Mer : navires passant chaque jour par les grands détroits et canaux (FMI PortWatch, d'après les balises AIS), "
           "moyenne sur 7 jours comparée à la même semaine un an plus tôt. Air et route : dernières statistiques "
           "publiées (Eurostat, FRED), comparées à un an plus tôt ; elles paraissent avec plusieurs mois de retard. "
           "Les cours des armateurs et des transporteurs express complètent ces chiffres en temps réel.")
source = cat.set_index("id")["source"].to_dict()


def spark(c, valeurs, couleur, cle):
    c.plotly_chart(go.Figure(go.Scatter(y=valeurs, mode="lines", line=dict(width=1.5, color=couleur)))
                   .update_layout(height=60, margin=dict(l=0, r=0, t=0, b=0),
                                  xaxis=dict(visible=False), yaxis=dict(visible=False)),
                   width="stretch", config={"displayModeBar": False}, key=cle)


def serie(sid):
    g = donnees[donnees["serie_id"] == sid].copy()
    if g.empty:
        return None
    g["date"] = pd.to_datetime(g["date"], errors="coerce", format="mixed")
    return g.dropna(subset=["date"]).sort_values("date").set_index("date")["valeur"].astype(float)


def detroits():
    ids = [i for i in cat["id"] if i.startswith("flux-mer-") and source.get(i) == "portwatch"]
    tuiles = []
    for sid in ids:
        g = serie(sid)
        if g is None or len(g) < 14:
            continue
        m = g.rolling(7).mean()
        an = m[m.index <= m.index[-1] - pd.Timedelta(days=364)]
        ref = an.iloc[-1] if len(an) and an.iloc[-1] > 0 else None
        tuiles.append((sid, m, ref))
    if not tuiles:
        st.info("Les passages dans les détroits apparaîtront après le prochain passage « Series ».")
        return
    st.subheader("Mer : détroits et canaux")
    for i in range(0, len(tuiles), 5):
        cols = st.columns(5)
        for c, (sid, m, ref) in zip(cols, tuiles[i:i + 5]):
            v = None if ref is None else m.iloc[-1] / ref - 1
            c.metric(noms.get(sid, sid).replace(" (navires par jour)", ""), f"{m.iloc[-1]:.0f} navires/j",
                     delta=None if v is None else f"{v:+.0%} sur 1 an",
                     help=f"Moyenne des 7 jours au {m.index[-1].date()}"
                          + ("" if ref is None else f" ; un an plus tôt : {ref:.0f} navires par jour"))
            spark(c, m.tail(365).values, BLEU if (v or 0) >= 0 else ROUGE, f"spark-{sid}")


def periodiques(ids, titre):
    tuiles = [(sid, serie(sid)) for sid in ids]
    tuiles = [(sid, g) for sid, g in tuiles if g is not None and len(g) > 1]
    if not tuiles:
        return
    st.subheader(titre)
    cols = st.columns(max(3, len(tuiles)))
    for c, (sid, g) in zip(cols, tuiles):
        v = variation(g, 360)
        c.metric(noms.get(sid, sid), f"{g.iloc[-1]:,.0f}".replace(",", " "),
                 delta=None if v is None else f"{v:+.1%} sur 1 an",
                 help=f"Dernière donnée publiée : {g.index[-1].date()}")
        spark(c, g.tail(36).values, BLEU if (v or 0) >= 0 else ROUGE, f"spark-{sid}")


detroits()
bloc("", "Mer : fret et armateurs (cours en bourse)", par_ligne=4, format_valeur="{:,.1f}",
     ids=[i for i in cat["id"] if i.startswith("flux-mer-") and source.get(i) == "yahoo"])
periodiques([i for i in cat["id"] if i.startswith("flux-air-") and source.get(i) != "yahoo"]
            + [i for i in cat["id"] if i.startswith(("flux-route-", "flux-us-"))], "Air et route : volumes transportés")
bloc("", "Air : fret express (cours en bourse)", par_ligne=4, format_valeur="{:,.1f}",
     ids=[i for i in cat["id"] if i.startswith("flux-air-") and source.get(i) == "yahoo"])
