"""Diagnostic des fiches : quels modeles d'Albert les ont redigees, et sous quelle forme sont ecrites les lentilles.
Lance par .github/workflows/diagnostic.yml ; resultat dans journal/diagnostic.md. Secrets : HF_TOKEN, ALBERT_API_KEY."""
import os
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import collecte as C  # noqa: E402

l = ["# Diagnostic des fiches", ""]
try:
    from openai import OpenAI
    cli = OpenAI(base_url=C.lire_yaml("modeles.yaml")["albert"]["adresse"], api_key=os.environ["ALBERT_API_KEY"])
    noms = sorted(m.id for m in cli.models.list().data)
    l += ["## Modèles proposés par Albert aujourd'hui", "", ", ".join(noms), ""]
except Exception as e:  # noqa: BLE001
    l += [f"Liste des modèles indisponible : {e}", ""]

stock = C.Stockage()
f = pd.concat([stock.lire("2026-11"), stock.lire("2026-12")], ignore_index=True)
f = f[f["resume"].fillna("").astype(str).str.len() > 0].copy()
f["semaine"] = pd.to_datetime(f["date_classement"], errors="coerce", utc=True).dt.strftime("%G-S%V")
f["modele"] = f["modele"].fillna("?")
l += ["## Fiches par semaine et par modèle", "", f.pivot_table(index="semaine", columns="modele", values="id",
                                                                 aggfunc="count", fill_value=0).to_markdown(), ""]
l += ["## Valeurs écrites dans « lentille principale » (30 plus fréquentes)", "",
      f["lentille_principale"].fillna("(vide)").value_counts().head(30).to_markdown(), ""]
f["sol"] = (f["lentille_principale"] == "SOL") | (f["lentille_secondaire"] == "SOL")
f["sol_large"] = f[["lentille_principale", "lentille_secondaire"]].fillna("").astype(str).apply(
    lambda r: any(x.strip().upper().startswith("SOL") for x in r), axis=1)
l += ["## Part de fiches « Solutions » par semaine", "",
      f.groupby("semaine").agg(fiches=("id", "count"), sol_exact=("sol", "sum"), sol_toutes_formes=("sol_large", "sum"))
      .to_markdown(), ""]
l += ["## Part « Solutions » par modèle", "",
      f.groupby("modele").agg(fiches=("id", "count"), sol=("sol", "mean")).to_markdown(floatfmt=".2f"), ""]
texte = "\n".join(l)
(C.RACINE / "journal" / "diagnostic.md").write_text(texte, encoding="utf-8")
print(texte)
