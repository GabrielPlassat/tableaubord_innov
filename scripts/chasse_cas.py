"""Chasse aux cas exemplaires (chaque lundi, avant la synthese).

Prend les fiches des 7 derniers jours lues sous l'angle « Solutions » (lentille SOL),
en priorite celles qui touchent les regles (FC), les buts (FD) ou l'information (FB),
en variant les aires ; Opus y repere jusqu'a 10 cas ou pistes
(consigne : config/consignes/cas_v1.txt).

Sorties sur Hugging Face : cas/cas_AAAA-MM-JJ.parquet, cas/derniers.parquet et
cas/registre.parquet (tous les cas depuis le debut). Cout dans journal/couts.csv.
Secrets : HF_TOKEN, ANTHROPIC_API_KEY.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import collecte as C  # noqa: E402
from classement import extraire_json  # noqa: E402
from etiqueter_sujets import MAINTENANT, cout_du_mois, ecrire_bilan, lire_hf, noter_cout, tarifs  # noqa: E402

CONSIGNE = "cas_v1"
MAX_FICHES = int(os.environ.get("MAX_FICHES", "70"))
POIDS_LEVIER = {"FD": 0, "FC": 0, "FB": 1, "FA": 2}
OCCIDENT = {"EU", "US", "OC"}


def choisir(f: pd.DataFrame) -> pd.DataFrame:
    """Les fiches SOL de la semaine, leviers forts d'abord, aires alternees, Sud global avant."""
    sol = f[(f["lentille_principale"] == "SOL") | (f["lentille_secondaire"] == "SOL")].copy()
    sol["rang_levier"] = sol["levier_famille"].map(POIDS_LEVIER).fillna(3)
    sol["occident"] = sol["aire_source"].isin(OCCIDENT).astype(int)
    sol = sol.sort_values(["rang_levier", "occident"])
    sol["tour"] = sol.groupby("aire_source").cumcount()   # une fiche par aire, puis la suivante...
    return sol.sort_values(["tour", "rang_levier", "occident"]).head(MAX_FICHES)


def message(x: pd.DataFrame) -> str:
    l = []
    for _, r in x.iterrows():
        l.append(f"[{r['id']}] {r.get('titre_fr') or r.get('titre_original')}\n"
                 f"aire source : {r['aire_source']} · pays : {r.get('pays') or '?'} · levier proposé : {r.get('levier_famille') if isinstance(r.get('levier_famille'), str) and r.get('levier_famille') else '?'}"
                 f" · source : {r.get('source_nom')}\n"
                 f"acteurs : {str(r.get('entites') or '')[:300]}\n"
                 f"{r.get('resume') or r.get('extrait') or ''}")
    return "FICHES DE LA SEMAINE (angle Solutions)\n\n" + "\n\n".join(l)


def main():
    import anthropic
    from huggingface_hub import CommitOperationAdd
    budget, _, _ = tarifs()
    bilan = {"tache": "chasse_cas", "debut": MAINTENANT.isoformat(timespec="seconds")}
    if cout_du_mois() > budget.get("arret_dollars", 60):
        bilan["erreurs"] = "budget du mois depasse"
        ecrire_bilan(bilan)
        return
    modele = C.lire_yaml("modeles.yaml")["claude"].get("synthese_hebdo", "claude-opus-5-5")
    stock = C.Stockage()
    debut = MAINTENANT - pd.Timedelta(days=7)
    f = pd.concat([stock.lire(m) for m in sorted({f"{debut:%Y-%m}", f"{MAINTENANT:%Y-%m}"})], ignore_index=True)
    dc = pd.to_datetime(f["date_collecte"], errors="coerce", utc=True)
    f = f[(dc >= debut) & f["resume"].fillna("").astype(str).str.len().gt(0)]
    x = choisir(f)
    bilan["fiches_sol"] = int(((f["lentille_principale"] == "SOL") | (f["lentille_secondaire"] == "SOL")).sum())
    bilan["fiches_lues"] = len(x)
    if x.empty:
        bilan["erreurs"] = "aucune fiche Solutions cette semaine"
        ecrire_bilan(bilan)
        return
    consigne = (C.CONFIG / "consignes" / f"{CONSIGNE}.txt").read_text(encoding="utf-8")
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    r = client.messages.create(model=modele, max_tokens=16000, system=consigne,
                               messages=[{"role": "user", "content": message(x)}])
    texte = "".join(b.text for b in r.content if b.type == "text")
    u = r.usage
    cout = noter_cout("chasse_cas", modele, {"entree": u.input_tokens, "sortie": u.output_tokens,
                                             "cache_lu": 0, "cache_ecrit": 0}, batch=False, ref=r.id)
    rep = extraire_json(texte)
    print("arret :", r.stop_reason, "· mots-jetons en sortie :", u.output_tokens)
    if rep is None:
        print("REPONSE ILLISIBLE, debut :", texte[:800], "\n...\nfin :", texte[-400:])
        bilan["erreurs"] = f"reponse illisible ({r.stop_reason})"
        rep = {}
    connus = set(x["id"])
    urls = x.set_index("id")["url"].to_dict()
    lignes = []
    for c in rep.get("cas") or []:
        ids = [i for i in (c.get("fiches") or []) if i in connus]
        if not ids:                                  # un cas sans fiche verifiable est ecarte
            continue
        lignes.append({**{k: ("" if v is None else str(v)) for k, v in c.items() if k != "fiches"},
                       "fiches": ";".join(ids), "urls": " ".join(urls.get(i, "") for i in ids),
                       "date": MAINTENANT.date().isoformat(), "modele": modele, "consigne": CONSIGNE})
    cas = pd.DataFrame(lignes)
    tmp = Path("/tmp/cas.parquet")
    cas.to_parquet(tmp, index=False)
    try:
        registre = pd.concat([lire_hf(stock, "cas/registre.parquet"), cas], ignore_index=True)
    except Exception:  # noqa: BLE001 : premier passage
        registre = cas
    registre = registre.drop_duplicates(subset=["date", "titre"], keep="last")
    reg = Path("/tmp/registre.parquet")
    registre.to_parquet(reg, index=False)
    Path("/tmp/cas_remarque.txt").write_text(str(rep.get("remarque") or ""), encoding="utf-8")
    ops = [CommitOperationAdd(path_in_repo="cas/derniers.parquet", path_or_fileobj=str(tmp)),
           CommitOperationAdd(path_in_repo=f"cas/cas_{MAINTENANT:%Y-%m-%d}.parquet", path_or_fileobj=str(tmp)),
           CommitOperationAdd(path_in_repo="cas/registre.parquet", path_or_fileobj=str(reg)),
           CommitOperationAdd(path_in_repo="cas/remarque.txt", path_or_fileobj="/tmp/cas_remarque.txt")]
    stock.api.create_commit(stock.depot, repo_type="dataset", operations=ops,
                            commit_message=f"Chasse aux cas du {MAINTENANT:%Y-%m-%d} : {len(cas)} cas ou pistes")
    bilan.update({"cas": int((cas.get("niveau", pd.Series(dtype=str)) == "CAS").sum()) if len(cas) else 0,
                  "pistes": int((cas.get("niveau", pd.Series(dtype=str)) == "PISTE").sum()) if len(cas) else 0,
                  "cout_dollars": round(cout, 3), "cout_mois_dollars": round(cout_du_mois(), 2)})
    ecrire_bilan(bilan)
    print(json.dumps(bilan, ensure_ascii=False))
    print(cas[["niveau", "aire", "titre", "meadows"]].to_string() if len(cas) else "aucun cas")
    print(rep.get("remarque"))


if __name__ == "__main__":
    main()
