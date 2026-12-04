"""Series chiffrees : bourses (Yahoo Finance), changes, reserves, demographie, energie (Sprint 2 bis).

Lit config/series.csv et config/series_pays.yaml, interroge les API ouvertes
(Yahoo, BCE, FMI, Banque mondiale, Our World in Data, INSEE, FRED, Eurostat, FMI PortWatch), et range tout dans
le jeu de donnees Hugging Face prive : series/donnees.parquet (format long :
serie_id, pays, date, valeur). Sans HF_TOKEN : donnees_locales/series/.

Journal : journal/series_etat.csv (une ligne par serie : statut, derniere date,
derniere valeur, nombre de points, message).
"""
from __future__ import annotations

import io
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests
import yaml

RACINE = Path(__file__).resolve().parents[1]
CONFIG = RACINE / "config"
JOURNAL = RACINE / "journal"
LOCAL = RACINE / "donnees_locales" / "series"
ENTETES = {"User-Agent": "InnovationRadar/2.0 (+https://github.com/GabrielPlassat/tableaubord_innov)"}
DEPUIS = "2015-01-01"
OWID_CODES = {"WLD": "OWID_WRL"}


def get(url, essais=4, **kw):
    """GET avec nouvel essai sur les erreurs passageres (503, coupure)."""
    kw.setdefault("timeout", 60)
    kw.setdefault("headers", ENTETES)
    for i in range(essais):
        try:
            r = requests.get(url, **kw)
            if r.status_code in (429, 500, 502, 503, 504) and i < essais - 1:
                time.sleep(10 * (i + 1))
                continue
            r.raise_for_status()
            return r
        except (requests.ConnectionError, requests.Timeout):
            if i == essais - 1:
                raise
            time.sleep(10 * (i + 1))


# ---------------------------------------------------------------- une fonction par source
# Chacune renvoie un tableau (pays, date, valeur). pays = "" pour une serie unique.

def stooq(code, _pays):
    cle = os.environ.get("STOOQ_API_KEY", "").strip()
    if not cle:
        raise RuntimeError("secret STOOQ_API_KEY absent")
    r = get("https://stooq.com/q/d/l/", params={"s": code, "i": "d", "d1": DEPUIS.replace("-", ""), "apikey": cle})
    if not r.text.startswith("Date"):
        raise RuntimeError(f"reponse inattendue : {r.text[:80]!r}")
    df = pd.read_csv(io.StringIO(r.text))
    return pd.DataFrame({"pays": "", "date": df["Date"], "valeur": df["Close"]})


def ecb(code, _pays):
    r = get(f"https://data-api.ecb.europa.eu/service/data/EXR/D.{code}.EUR.SP00.A",
            params={"format": "csvdata", "startPeriod": DEPUIS})
    df = pd.read_csv(io.StringIO(r.text))
    return pd.DataFrame({"pays": "", "date": df["TIME_PERIOD"], "valeur": df["OBS_VALUE"]})


def imf(code, _pays):
    flux, cle = code.split("/", 1)
    r = get(f"https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.STA/{flux}/+/{cle}",
            headers={**ENTETES, "Accept": "application/vnd.sdmx.data+csv;version=2.0.0"})
    df = pd.read_csv(io.StringIO(r.text))
    if "TIME_PERIOD" not in df or "OBS_VALUE" not in df:
        raise RuntimeError(f"colonnes inattendues : {list(df.columns)[:8]}")
    return pd.DataFrame({"pays": "", "date": df["TIME_PERIOD"], "valeur": df["OBS_VALUE"]})


def worldbank(code, pays):
    lignes = []
    for i in range(0, len(pays), 8):          # par paquets : l'API refuse parfois les longues listes
        r = get(f"https://api.worldbank.org/v2/country/{';'.join(pays[i:i + 8])}/indicator/{code}",
                essais=2, timeout=30, params={"format": "json", "per_page": 5000, "date": f"{DEPUIS[:4]}:2030"})
        donnees = r.json()
        if len(donnees) < 2 or not donnees[1]:
            continue
        lignes += [(d["countryiso3code"] or d["country"]["id"], d["date"], d["value"])
                   for d in donnees[1] if d["value"] is not None]
    if not lignes:
        raise RuntimeError("aucune donnee")
    return pd.DataFrame(lignes, columns=["pays", "date", "valeur"])


def owid(code, pays):
    r = get(f"https://ourworldindata.org/grapher/{code}.csv", params={"v": 1, "csvType": "full", "useColumnShortNames": "true"})
    df = pd.read_csv(io.StringIO(r.text))
    df.columns = [c.lower() for c in df.columns]
    col = [c for c in df.columns if c not in ("entity", "code", "year")][0]
    codes = {OWID_CODES.get(p, p): p for p in pays}
    df = df[df["code"].isin(codes) & (df["year"] >= int(DEPUIS[:4]))]
    return pd.DataFrame({"pays": df["code"].map(codes), "date": df["year"].astype(str), "valeur": df[col]})


def insee(code, _pays):
    r = get(f"https://bdm.insee.fr/series/sdmx/data/SERIES_BDM/{code}", params={"startPeriod": DEPUIS[:4]})
    import xml.etree.ElementTree as ET
    racine = ET.fromstring(r.content)
    obs = [(o.get("TIME_PERIOD"), o.get("OBS_VALUE")) for o in racine.iter() if o.tag.endswith("Obs")]
    if not obs:
        raise RuntimeError("aucune observation")
    return pd.DataFrame({"pays": "", "date": [o[0] for o in obs], "valeur": [o[1] for o in obs]})


def yahoo(code, _pays):
    """Cours de cloture quotidiens via Yahoo Finance (bibliotheque yfinance, sans cle)."""
    import yfinance as yf
    df = yf.download(code, start=DEPUIS, progress=False, auto_adjust=False, threads=False)
    if df is None or df.empty:
        raise RuntimeError("aucune donnee renvoyee par Yahoo")
    cloture = df["Close"]
    if isinstance(cloture, pd.DataFrame):      # colonnes a deux niveaux selon les versions
        cloture = cloture.iloc[:, 0]
    cloture = cloture.dropna()
    return pd.DataFrame({"pays": "", "date": cloture.index.strftime("%Y-%m-%d"), "valeur": cloture.values})


def fred(code, _pays):
    """Banque federale de Saint-Louis (FRED) : fichier CSV public, sans cle."""
    r = get("https://fred.stlouisfed.org/graph/fredgraph.csv", params={"id": code, "cosd": DEPUIS})
    df = pd.read_csv(io.StringIO(r.text))
    return pd.DataFrame({"pays": "", "date": df.iloc[:, 0].astype(str), "valeur": df.iloc[:, 1]})


def eurostat(code, _pays):
    """Eurostat (JSON-stat). code = jeu?dimension=valeur&... ; toutes les dimensions sauf le temps filtrees a une valeur."""
    jeu, _, filtres = code.partition("?")
    params = dict(p.split("=", 1) for p in filtres.split("&") if p)
    params["sinceTimePeriod"] = DEPUIS[:4]
    r = get(f"https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/{jeu}", params=params)
    j = r.json()
    if "value" not in j:
        raise RuntimeError(f"reponse inattendue : {str(j)[:150]}")
    tailles = dict(zip(j["id"], j["size"]))
    trop = {d: n for d, n in tailles.items() if d != "time" and n > 1}
    if trop:
        raise RuntimeError(f"dimensions a filtrer : {trop}")
    temps = {v: k for k, v in j["dimension"]["time"]["category"]["index"].items()}
    for k, t in temps.items():                 # 2026-Q1 -> 2026-01 (debut du trimestre), pour les graphiques
        if "-Q" in t:
            a, q = t.split("-Q")
            temps[k] = f"{a}-{3 * int(q) - 2:02d}"
    lignes = [(temps[int(i)], v) for i, v in j["value"].items() if v is not None]
    if not lignes:
        raise RuntimeError(f"aucune donnee ; dimensions : {tailles}")
    return pd.DataFrame(lignes, columns=["date", "valeur"]).assign(pays="")[["pays", "date", "valeur"]]


def portwatch(code, _pays):
    """FMI PortWatch : passages quotidiens de navires dans un detroit ou canal (code = nom ou partie du nom)."""
    url = ("https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/"
           "Daily_Chokepoints_Data/FeatureServer/0/query")
    lignes, debut, essai = [], 0, 0
    while True:
        r = get(url, essais=2, timeout=90, params={"where": f"portname LIKE '%{code}%' AND year >= {datetime.now(timezone.utc).year - 1}", "outFields": "date,year,month,day,n_total",
                             "orderByFields": "year,month,day", "resultOffset": debut, "resultRecordCount": 2000, "f": "json"})
        j = r.json()
        if "error" in j and essai < 3:            # le service renvoie parfois une erreur passagere
            essai += 1
            time.sleep(15 * essai)
            continue
        if "error" in j:
            raise RuntimeError(str(j["error"])[:150])
        essai = 0
        f = [x["attributes"] for x in j.get("features", [])]
        lignes += f
        if not f or not j.get("exceededTransferLimit"):
            break
        debut += len(f)
    if not lignes:
        raise RuntimeError("aucun passage trouve pour ce nom")
    d = pd.DataFrame(lignes)
    d["date"] = pd.to_datetime(dict(year=d["year"], month=d["month"], day=d["day"])).dt.strftime("%Y-%m-%d")
    return d.groupby("date", as_index=False)["n_total"].sum().rename(columns={"n_total": "valeur"}).assign(pays="")[["pays", "date", "valeur"]]


def json_compte(code, _pays):
    """Nombre d'elements d'un catalogue JSON public (ex. logiciels du SILL), note a la date du jour."""
    j = get(code).json()
    if isinstance(j, dict):                    # la plus longue liste du document
        listes = [v for v in j.values() if isinstance(v, list)]
        j = max(listes, key=len) if listes else []
    if not isinstance(j, list) or not j:
        raise RuntimeError("aucune liste trouvee")
    return pd.DataFrame({"pays": [""], "date": [datetime.now(timezone.utc).date().isoformat()], "valeur": [len(j)]})


SOURCES = {"yahoo": yahoo, "stooq": stooq, "ecb": ecb, "imf": imf, "worldbank": worldbank, "owid": owid, "insee": insee,
           "fred": fred, "eurostat": eurostat, "portwatch": portwatch,
           "json_compte": json_compte}


# ---------------------------------------------------------------- stockage

def fusionner(nouveau: pd.DataFrame, ancien: pd.DataFrame) -> pd.DataFrame:
    """Ajoute les nouvelles valeurs a l'historique : une source qui ne renvoie que les derniers
    jours, ou qui est en panne ce jour-la, ne fait rien perdre. A date egale, la valeur du jour l'emporte."""
    ancien = ancien[ancien["serie_id"].isin(SERIES_CONNUES)] if SERIES_CONNUES else ancien
    tout = pd.concat([nouveau, ancien], ignore_index=True)
    return tout.drop_duplicates(subset=["serie_id", "pays", "date"], keep="first")


SERIES_CONNUES: set[str] = set()


def ecrire(df: pd.DataFrame, en_echec: list[str]):
    """Ecrit les series lues, fusionnees avec l'historique deja stocke."""
    jeton = os.environ.get("HF_TOKEN", "").strip()
    if not jeton:
        LOCAL.mkdir(parents=True, exist_ok=True)
        ancien = LOCAL / "donnees.parquet"
        if ancien.exists():
            df = fusionner(df, pd.read_parquet(ancien))
        df.to_parquet(ancien, index=False)
        return "local"
    from huggingface_hub import HfApi, hf_hub_download
    api = HfApi(token=jeton)
    conf = yaml.safe_load(open(CONFIG / "stockage.yaml", encoding="utf-8"))
    depot = conf.get("depot_hf") or f'{api.whoami()["name"]}/{conf["nom_par_defaut"]}'
    api.create_repo(depot, repo_type="dataset", private=True, exist_ok=True)
    try:
        df = fusionner(df, pd.read_parquet(hf_hub_download(depot, "series/donnees.parquet",
                                                            repo_type="dataset", token=jeton)))
    except Exception:  # noqa: BLE001 : premier passage
        pass
    tmp = Path("/tmp/series_donnees.parquet")
    df.to_parquet(tmp, index=False)
    api.upload_file(path_or_fileobj=str(tmp), path_in_repo="series/donnees.parquet", repo_id=depot,
                    repo_type="dataset", commit_message=f"Series du {datetime.now(timezone.utc):%Y-%m-%d}")
    return depot


def main():
    series = pd.read_csv(CONFIG / "series.csv", dtype=str).fillna("")
    SERIES_CONNUES.update(series["id"])      # une serie retiree du fichier disparait du stockage
    series = series[series["actif"] == "oui"]
    pays = list(yaml.safe_load(open(CONFIG / "series_pays.yaml", encoding="utf-8"))["pays"])
    tout, etat = [], []
    limite = time.time() + 22 * 60            # le tout doit tenir en 22 minutes
    for s in series.to_dict("records"):
        debut = time.time()
        print(s["id"], "...", flush=True)
        try:
            if debut > limite:
                raise RuntimeError("temps total depasse, serie reportee au prochain passage")
            df = SOURCES[s["source"]](s["code"], pays)
            df["valeur"] = pd.to_numeric(df["valeur"], errors="coerce")
            df = df.dropna(subset=["valeur"])
            if df.empty:
                raise RuntimeError("aucune valeur numerique")
            df["date"] = df["date"].astype(str)
            df.insert(0, "serie_id", s["id"])
            tout.append(df)
            dernier = df.sort_values("date").iloc[-1]
            etat.append({"id": s["id"], "statut": "OK", "points": len(df), "derniere_date": dernier["date"],
                         "derniere_valeur": dernier["valeur"], "message": "", "duree_s": round(time.time() - debut, 1)})
        except Exception as e:  # noqa: BLE001 : une serie en panne ne bloque pas les autres
            etat.append({"id": s["id"], "statut": "ERREUR", "points": 0, "derniere_date": "", "derniere_valeur": "",
                         "message": f"{type(e).__name__} : {e}"[:200], "duree_s": round(time.time() - debut, 1)})
        if s["source"] in ("stooq", "yahoo"):
            time.sleep(1)
    JOURNAL.mkdir(exist_ok=True)
    etat = pd.DataFrame(etat)
    etat.insert(1, "date_controle", datetime.now(timezone.utc).date().isoformat())
    etat.to_csv(JOURNAL / "series_etat.csv", index=False)
    print(etat[["id", "statut", "points", "derniere_date", "message"]].to_string())
    if tout:
        print("stockage :", ecrire(pd.concat(tout, ignore_index=True), etat.loc[etat["statut"] != "OK", "id"].tolist()))
    if (etat["statut"] == "OK").sum() == 0:
        sys.exit("aucune serie lue")


if __name__ == "__main__":
    main()
