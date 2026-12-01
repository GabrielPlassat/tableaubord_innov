"""Synthese hebdomadaire « vue d'Europe » (apres l'etiquetage des sujets du lundi).

Croise trois sources deja calculees :
- les tensions de la semaine (sujets/etiquettes.parquet, et la lecture precedente datee) ;
- les marches, matieres premieres, entreprises et monnaies (series/donnees.parquet) ;
- les flux logistiques : detroits et canaux (FMI PortWatch), fret aerien et routier (Eurostat, FRED).

Opus redige une synthese courte (consigne : config/consignes/synthese_europe_v1.txt).
Sorties sur Hugging Face : synthese/derniere.md et synthese/synthese_AAAA-MM-JJ.md.
Cout note dans journal/couts.csv. Secrets : HF_TOKEN, ANTHROPIC_API_KEY.
"""
from __future__ import annotations

import ast
import json
import os
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import collecte as C  # noqa: E402
from etiqueter_sujets import MAINTENANT, cout_du_mois, ecrire_bilan, lire_hf, noter_cout, tarifs  # noqa: E402

CONSIGNE = "synthese_europe_v1"


def constantes_commun():
    """AXES et NOMS_AIRES, lus dans v2/commun.py sans importer Streamlit."""
    arbre = ast.parse((C.RACINE / "v2" / "commun.py").read_text(encoding="utf-8"))
    vals = {}
    for n in arbre.body:
        if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id in ("AXES", "NOMS_AIRES"):
            vals[n.targets[0].id] = ast.literal_eval(n.value)
    return vals["AXES"], vals["NOMS_AIRES"]


AXES, NOMS_AIRES = constantes_commun()


def lignes_axes(et: pd.DataFrame) -> pd.DataFrame:
    l = []
    for _, r in et.iterrows():
        if str(r.get("sujet_coherent", "True")).lower() == "false":
            continue
        for a in json.loads(r.get("axes") or "[]"):
            if a.get("code") not in AXES:
                continue
            for p in a.get("par_aire") or [{"aire": "GLO", "pole": a.get("pole")}]:
                l.append({"sujet": r["titre"], "axe": a["code"], "aire": p.get("aire"), "pole": p.get("pole")})
    return pd.DataFrame(l, columns=["sujet", "axe", "aire", "pole"])


def bloc_tensions(stock) -> tuple[str, str]:
    fichiers = sorted(f for f in stock.api.list_repo_files(stock.depot, repo_type="dataset")
                      if f.startswith("sujets/etiquettes_") and f.endswith(".parquet"))
    if not fichiers:
        raise RuntimeError("aucune lecture des agents")
    date = fichiers[-1].split("_")[-1].removesuffix(".parquet")
    et = lire_hf(stock, fichiers[-1])
    ax = lignes_axes(et)
    avant = lignes_axes(lire_hf(stock, fichiers[-2])) if len(fichiers) > 1 else None
    n = ax.groupby("axe")["sujet"].nunique().sort_values(ascending=False)
    t = [f"Lecture du {date} : {len(et)} sujets étiquetés."]
    for code, k in n.items():
        a, b = AXES[code]
        ecart = "" if avant is None else f" (semaine précédente : {avant[avant['axe'] == code]['sujet'].nunique()})"
        t.append(f"\n{code} · A = {a} ↔ B = {b} : {k} sujets{ecart}")
        x = ax[ax["axe"] == code]
        for aire, g in x.groupby("aire"):
            c = g["pole"].value_counts()
            t.append(f"  - {NOMS_AIRES.get(aire, aire)} : " + ", ".join(f"{p} ×{v}" for p, v in c.items()))
        t.append("  Sujets : " + " | ".join(x["sujet"].unique()[:4]))
    libres = [s for s in et.get("tension_libre", pd.Series(dtype=str)).astype(str) if s.strip()]
    if libres:
        t.append("\nTensions hors grille : " + " | ".join(libres[:10]))
    if "precipitation" in et:
        libelles = {"OFFRE": "une solution progresse (coût, disponibilité, fournisseurs) sans demande encore visible",
                    "BESOIN": "un besoin s'exprime sans solution encore disponible ou abordable",
                    "CATALYSEUR": "un événement lève le dernier obstacle entre une solution et un besoin"}
        p = et[et["precipitation"].isin(libelles)]
        t.append(f"\nRENCONTRES ENTRE UNE SOLUTION ET UN BESOIN (« précipitations ») : {len(p)} sujets sur {len(et)} "
                 "en montrent un signe ; les autres n'en montrent aucun.")
        for _, r in p.head(12).iterrows():
            d = json.loads(r.get("precipitation_detail") or "{}")
            quoi = " ; ".join(str(d[k]) for k in ("objet", "zone") if d.get(k))
            t.append(f"  - {r['titre']} : {libelles[r['precipitation']]}" + (f" ({quoi})" if quoi else ""))
    return date, "\n".join(t)


def variation(g: pd.Series, jours: int):
    avant = g[g.index <= g.index[-1] - pd.Timedelta(days=jours)]
    return None if avant.empty or avant.iloc[-1] == 0 else g.iloc[-1] / avant.iloc[-1] - 1


def num(v, dec=0):
    return f"{v:,.{dec}f}".replace(",", " ")


def pct(v):
    return "n.d." if v is None else f"{v:+.1%}"


def bloc_series(stock) -> dict[str, str]:
    d = lire_hf(stock, "series/donnees.parquet")
    cat = pd.read_csv(C.RACINE / "config" / "series.csv", dtype=str).fillna("").set_index("id")
    d = d[d["pays"].fillna("") == ""].copy()
    d["date"] = pd.to_datetime(d["date"], errors="coerce", format="mixed")
    d = d.dropna(subset=["date"])
    blocs = {"MARCHÉS": [], "FLUX LOGISTIQUES": [], "MONNAIES": []}
    for sid, g in d.sort_values("date").groupby("serie_id"):
        if sid not in cat.index:
            continue
        g = g.set_index("date")["valeur"].astype(float)
        nom, zone = cat.at[sid, "nom"], NOMS_AIRES.get(cat.at[sid, "zone"], cat.at[sid, "zone"])
        if sid.startswith("flux-mer-") and cat.at[sid, "source"] == "portwatch":
            m7 = g.tail(7).mean()
            an = g[(g.index > g.index[-1] - pd.Timedelta(days=372)) & (g.index <= g.index[-1] - pd.Timedelta(days=365))]
            ref = an.mean() if len(an) else None
            blocs["FLUX LOGISTIQUES"].append(
                f"- {nom} : {m7:.0f} navires/jour en moyenne sur 7 jours au {g.index[-1].date()}"
                + ("" if not ref else f", contre {ref:.0f} un an plus tôt ({m7 / ref - 1:+.0%})"))
        elif sid.startswith("flux-") and cat.at[sid, "frequence"] in ("mois", "trimestre"):
            blocs["FLUX LOGISTIQUES"].append(f"- {nom} : {num(g.iloc[-1])} au {g.index[-1].date()}, "
                                             f"{pct(variation(g, 360))} sur un an")
        elif sid.startswith(("bourse-", "matiere-", "entreprise-", "flux-")):
            cible = "FLUX LOGISTIQUES" if sid.startswith("flux-") else "MARCHÉS"
            blocs[cible].append(f"- {nom} [{zone}] : {num(g.iloc[-1], 2)} au {g.index[-1].date()} ; "
                                f"7 j {pct(variation(g, 7))}, 30 j {pct(variation(g, 30))}, 1 an {pct(variation(g, 365))}")
        elif sid.startswith("reserves-"):
            blocs["MONNAIES"].append(f"- {nom} : {g.iloc[-1]:.1f} % au {g.index[-1].date()}"
                                     + (f" ({g.iloc[-1] - g.iloc[-5]:+.1f} pt sur 4 trimestres)" if len(g) > 4 else ""))
    return {k: "\n".join(v) or "(aucune donnée)" for k, v in blocs.items()}


def main():
    import anthropic
    from huggingface_hub import CommitOperationAdd
    budget, _, _ = tarifs()
    modele = C.lire_yaml("modeles.yaml")["claude"].get("synthese_hebdo", "claude-opus-5-5")
    bilan = {"tache": "synthese_europe", "debut": MAINTENANT.isoformat(timespec="seconds")}
    if cout_du_mois() > budget.get("arret_dollars", 60) + 5:     # la synthese continue un peu au-dela du plafond
        bilan["erreurs"] = "budget du mois depasse"
        ecrire_bilan(bilan)
        return
    stock = C.Stockage()
    date, tensions = bloc_tensions(stock)
    series = bloc_series(stock)
    message = f"TENSIONS\n{tensions}\n\n" + "\n\n".join(f"{k}\n{v}" for k, v in series.items())
    try:
        cas = lire_hf(stock, "cas/derniers.parquet")
        cas = cas[cas["date"] >= (MAINTENANT - pd.Timedelta(days=3)).date().isoformat()]
        if len(cas):
            message += "\n\nCAS ET PISTES DE LA SEMAINE (acteurs qui changent les règles ou les buts)\n" + "\n".join(
                f"- [{r['niveau']}] {r['titre']} ({r['ou']}) : {r['ce_qui_change']} Levier de Meadows {r['meadows']} : "
                f"{r['pourquoi_ce_levier']} Résultat : {r['resultat'] or 'pas encore établi'}." for _, r in cas.iterrows())
    except Exception:  # noqa: BLE001 : pas encore de cas
        pass
    consigne = (C.CONFIG / "consignes" / f"{CONSIGNE}.txt").read_text(encoding="utf-8")
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    r = client.messages.create(model=modele, max_tokens=8000, system=consigne,
                               messages=[{"role": "user", "content": message}])
    texte = "".join(b.text for b in r.content if b.type == "text").strip()
    if r.stop_reason == "max_tokens":
        texte += "\n\n*(Synthèse coupée : longueur maximale atteinte.)*"
    u = r.usage
    cout = noter_cout("synthese_europe", modele, {"entree": u.input_tokens, "sortie": u.output_tokens,
                                                  "cache_lu": getattr(u, "cache_read_input_tokens", 0) or 0,
                                                  "cache_ecrit": getattr(u, "cache_creation_input_tokens", 0) or 0},
                      batch=False, ref=r.id)
    entete = (f"<!-- synthese du {MAINTENANT:%Y-%m-%d} ; tensions du {date} ; modele {modele} ; consigne {CONSIGNE} -->\n")
    tmp = Path("/tmp/synthese.md")
    tmp.write_text(entete + texte, encoding="utf-8")
    Path("/tmp/synthese_donnees.txt").write_text(message, encoding="utf-8")
    ops = [CommitOperationAdd(path_in_repo="synthese/derniere.md", path_or_fileobj=str(tmp)),
           CommitOperationAdd(path_in_repo=f"synthese/synthese_{MAINTENANT:%Y-%m-%d}.md", path_or_fileobj=str(tmp)),
           CommitOperationAdd(path_in_repo=f"synthese/donnees_{MAINTENANT:%Y-%m-%d}.txt",
                              path_or_fileobj="/tmp/synthese_donnees.txt")]
    stock.api.create_commit(stock.depot, repo_type="dataset", operations=ops,
                            commit_message=f"Synthese vue d'Europe du {MAINTENANT:%Y-%m-%d}")
    bilan.update({"tensions_du": date, "mots": len(texte.split()), "cout_dollars": round(cout, 3),
                  "cout_mois_dollars": round(cout_du_mois(), 2)})
    ecrire_bilan(bilan)
    print(texte)
    print(json.dumps(bilan, ensure_ascii=False))


if __name__ == "__main__":
    main()
