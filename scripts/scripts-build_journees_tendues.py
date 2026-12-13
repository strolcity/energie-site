"""Produit data/processed/journees-tendues.json : les journées de pointe
hivernale (replay heure par heure) à partir de l'éCO2mix consolidé ODRÉ.

Usage :
    python scripts/build_journees_tendues.py

Source : https://opendata.reseaux-energies.fr (jeu eco2mix-national-cons-def,
Licence Ouverte 2.0). Vérifier l'attribution sur la page du jeu avant publication.
"""

import json
from pathlib import Path

import pandas as pd

RAW = Path("data/raw")
OUT = Path("data/processed")
# Les grandes pointes hivernales : on prendra les N jours les plus chargés par hiver.
TOP_N_PAR_HIVER = 3
HEURES_TENDUES = (17, 21)  # 17 h à 20 h 30 : la fenêtre critique


def charger() -> pd.DataFrame:
    fichiers = sorted(RAW.glob("eco2mix-national-cons*.csv"))
    if not fichiers:
        raise SystemExit(
            "Aucun fichier éCO2mix dans data/raw/. Lancez d'abord scripts/fetch_eco2mix.py"
        )
    df = pd.concat(
        pd.read_csv(f, sep=";", low_memory=False) for f in fichiers
    )
    df["date_heure"] = pd.to_datetime(df["Date et Heure"], errors="coerce", utc=True)
    df = df.dropna(subset=["date_heure"])
    df = df[~df["Date"].astype(str).str.contains("/")].copy()  # lignes "pas de donnée"
    for c in ["Consommation", "Nucléaire", "Hydraulique", "Éolien",
              "Solaire", "Gaz", "Fioul", "Charbon"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce") / 1000.0  # MW -> GW
    df["thermique"] = df[["Gaz", "Fioul", "Charbon"]].sum(axis=1, min_count=1)
    return df


def jours_tendus(df: pd.DataFrame):
    df["hiver"] = df["date_heure"].dt.year + (df["date_heure"].dt.month >= 7)
    df["jour"] = df["date_heure"].dt.date
    # Pic de consommation par jour (données corrigées indisponibles au pas jour :
    # on utilise la consommation réelle, c'est le pic qui compte pour la pointe).
    pic_jour = df.groupby("jour")["Consommation"].max()
    # On classe les jours par hiver pour éviter de ne garder que des jours de 2012.
    selection = []
    for hiver, grp in pic_jour.groupby(df.groupby("jour")["Consommation"].max().index.map(
            lambda d: d.year + (d.month >= 7))):
        selection += grp.sort_values(ascending=False).head(TOP_N_PAR_HIVER).index.tolist()
    sortie = []
    for jour in sorted(set(selection)):
        j = df[df["jour"] == jour].sort_values("date_heure")
        heures = j[j["date_heure"].dt.hour.between(*HEURES_TENDUES)]
        # Moyenne sur 30 min pour lisser, en gardant la pointe réelle dans le graphique.
        sortie.append({
            "date": str(jour),
            "pointe_gw": round(float(j["Consommation"].max()), 1),
            "eolien_a_la_pointe_gw": round(float(
                j.loc[j["Consommation"].idxmax(), "Éolien"]), 1),
            "solaire_a_la_pointe_gw": round(float(
                j.loc[j["Consommation"].idxmax(), "Solaire"]), 1),
            "heures": [
                {
                    "heure": t.strftime("%H:%M"),
                    "consommation": round(float(r["Consommation"]), 1),
                    "nucleaire": round(float(r["Nucléaire"]), 1) if pd.notna(r["Nucléaire"]) else None,
                    "hydraulique": round(float(r["Hydraulique"]), 1) if pd.notna(r["Hydraulique"]) else None,
                    "eolien": round(float(r["Éolien"]), 1) if pd.notna(r["Éolien"]) else None,
                    "solaire": round(float(r["Solaire"]), 1) if pd.notna(r["Solaire"]) else None,
                    "thermique": round(float(r["thermique"]), 1) if pd.notna(r["thermique"]) else None,
                }
                for t, r in heures.iterrows()
            ],
        })
    return sortie


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    df = charger()
    jours = jours_tendus(df)
    resultat = {
        "source": "RTE, éCO2mix via ODRÉ (Licence Ouverte 2.0), données consolidées",
        "note": "Journées de pointe hivernale : pic de consommation par jour, "
                "les " + str(TOP_N_PAR_HIVER) + " plus élevées par hiver.",
        "jours": jours,
    }
    dest = OUT / "journees-tendues.json"
    dest.write_text(json.dumps(resultat, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{dest} écrit : {len(jours)} journées.")
    for j in jours:
        print(f"  {j['date']} : pointe {j['pointe_gw']} GW, "
              f"éolien {j['eolien_a_la_pointe_gw']} GW, solaire {j['solaire_a_la_pointe_gw']} GW")


if __name__ == "__main__":
    main()