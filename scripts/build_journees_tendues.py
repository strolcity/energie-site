"""Produit data/processed/journees-tendues.json : les journées de pointe
hivernale à partir de l'éCO2mix consolidé ODRÉ (fichiers eco2mix_def_*.csv).
Usage : python scripts/build_journees_tendues.py
Source : https://opendata.reseaux-energies.fr — Licence Ouverte 2.0.
"""

import json
from pathlib import Path
import pandas as pd

RAW = Path("data/raw")
OUT = Path("data/processed")
TOP_N_PAR_HIVER = 3
HEURES = range(17, 21)  # 17h00 à 20h45


def charger() -> pd.DataFrame:
    fichiers = sorted(RAW.glob("eco2mix_def_*.csv"))
    if not fichiers:
        raise SystemExit("Aucun fichier eco2mix_def_*.csv dans data/raw/. Lancez scripts/fetch_eco2mix.py")
    df = pd.concat(pd.read_csv(f, sep=";", low_memory=False) for f in fichiers)
    for c in ["consommation", "nucleaire", "hydraulique", "eolien", "solaire", "gaz", "fioul", "charbon"]:
        df[c] = pd.to_numeric(df[c].astype(str).str.replace(",", ".").str.replace(" ", ""),
                              errors="coerce") / 1000.0  # MW -> GW
    df["date_heure"] = pd.to_datetime(df["date_heure"], errors="coerce")
    df = df.dropna(subset=["date_heure", "consommation"])
    if "nature" in df.columns:  # ne garder que les données définitives
        df = df[df["nature"].astype(str).str.contains("d[ée]finiti", case=False, regex=True)]
    df["thermique"] = df[["gaz", "fioul", "charbon"]].sum(axis=1, min_count=1)
    return df


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    df = charger()
    df["jour"] = df["date_heure"].dt.date
    df["hiver"] = df["jour"].map(lambda d: d.year + (d.month >= 7))
    pic_jour = df.groupby("jour")["consommation"].max()
    selection = []
    for hiver in sorted(df["hiver"].unique()):
        jours_hiver = [j for j in pic_jour.index if j.year + (j.month >= 7) == hiver]
        selection += pic_jour[jours_hiver].sort_values(ascending=False).head(TOP_N_PAR_HIVER).index.tolist()
    jours = []
    for jour in sorted(set(selection)):
        j = df[df["jour"] == jour].sort_values("date_heure")
        fen = j[j["date_heure"].dt.hour.isin(HEURES)]
        pic = j.loc[j["consommation"].idxmax()]
        jours.append({
            "date": str(jour),
            "pointe_gw": round(float(j["consommation"].max()), 1),
            "eolien_a_la_pointe_gw": round(float(pic["eolien"]), 1),
            "solaire_a_la_pointe_gw": round(float(pic["solaire"]), 1),
            "heures": [
                {"heure": t.strftime("%H:%M"),
                 "consommation": round(float(r["consommation"]), 1),
                 "nucleaire": round(float(r["nucleaire"]), 1) if pd.notna(r["nucleaire"]) else None,
                 "hydraulique": round(float(r["hydraulique"]), 1) if pd.notna(r["hydraulique"]) else None,
                 "eolien": round(float(r["eolien"]), 1) if pd.notna(r["eolien"]) else None,
                 "solaire": round(float(r["solaire"]), 1) if pd.notna(r["solaire"]) else None,
                 "thermique": round(float(r["thermique"]), 1) if pd.notna(r["thermique"]) else None}
                                for t, r in zip(fen["date_heure"], fen.to_dict("records"))
            ],
        })
    dest = OUT / "journees-tendues.json"
    dest.write_text(json.dumps({
        "source": "RTE, éCO2mix consolidé via ODRÉ (Licence Ouverte 2.0)",
        "note": "Journées de pointe hivernale : les 3 jours les plus chargés par hiver.",
        "jours": jours,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{dest} écrit : {len(jours)} journées.")
    for j in jours:
        print(f"  {j['date']} : pointe {j['pointe_gw']} GW, éolien {j['eolien_a_la_pointe_gw']} GW, solaire {j['solaire_a_la_pointe_gw']} GW")


if __name__ == "__main__":
    main()