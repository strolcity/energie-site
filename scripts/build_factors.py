#!/usr/bin/env python3
"""
Croise la production annuelle (TWh) et le parc installé (MW) de RTE pour
calculer les FACTEURS DE CHARGE réels de chaque filière, année par année.

    facteur de charge = énergie produite / (puissance moyenne installée x heures de l'année)

Entrées  (produites par fetch_annual.py) :
    data/processed/prod-national-annuel-filiere.json
    data/processed/parc-prod-par-filiere.json
Sortie :
    data/processed/facteurs_de_charge.json

Usage : python scripts/build_factors.py
"""
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"

PROD = {
    "nucleaire": "production_nucleaire",
    "hydraulique": "production_hydraulique",
    "eolien": "production_eolienne",
    "solaire": "production_solaire",
    "bioenergies": "production_bioenergies",
    "gaz": "production_thermique_gaz",
    "charbon": "production_thermique_charbon",
    "fioul": "production_thermique_fioul",
}
PARC = {
    "nucleaire": "parc_nucleaire",
    "hydraulique": "parc_hydraulique",
    "eolien": "parc_eolien",
    "solaire": "parc_solaire",
    "bioenergies": "parc_bioenergie",
    "gaz": "parc_gaz",
    "charbon": "parc_charbon",
    "fioul": "parc_fioul",
}


def to_num(v):
    """Convertit en nombre, y compris les textes à virgule décimale ('2974,165')."""
    if v is None:
        return None
    if isinstance(v, str):
        v = v.strip().replace(",", ".")
        if v == "":
            return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if pd.isna(f) else f


def load(name):
    path = PROC / name
    if not path.exists():
        sys.exit(f"Fichier absent : {path}. Lance d'abord fetch_annual.py")
    df = pd.DataFrame(json.loads(path.read_text(encoding="utf-8")))
    df["annee"] = df["annee"].astype(int)
    for c in df.columns:
        if c != "annee":
            df[c] = df[c].map(to_num)
    return df.set_index("annee").sort_index()


def hours(year):
    return 8784 if pd.Timestamp(year=year, month=1, day=1).is_leap_year else 8760


def main():
    prod, parc = load("prod-national-annuel-filiere.json"), load("parc-prod-par-filiere.json")
    years = [y for y in prod.index if y in parc.index]

    out_fil, synth = {}, {}
    for fil in PROD:
        d = {"production_twh": {}, "parc_fin_mw": {}, "parc_moyen_mw": {}, "facteur_charge": {}}
        for y in years:
            p, end = prod.at[y, PROD[fil]], parc.at[y, PARC[fil]]
            if p is None or end is None:
                continue
            start = parc.at[y - 1, PARC[fil]] if (y - 1) in parc.index else None
            avg = (start + end) / 2 if start is not None else end
            d["production_twh"][str(y)] = round(p, 2)
            d["parc_fin_mw"][str(y)] = round(end)
            d["parc_moyen_mw"][str(y)] = round(avg)
            if avg > 0:
                d["facteur_charge"][str(y)] = round(p * 1e6 / (avg * hours(y)), 4)
        fcs = d["facteur_charge"]
        if fcs:
            ymin, ymax = min(fcs, key=fcs.get), max(fcs, key=fcs.get)
            synth[fil] = {
                "fc_dernier": fcs[str(max(map(int, fcs)))],
                "fc_moyen": round(sum(fcs.values()) / len(fcs), 4),
                "fc_min": fcs[ymin], "annee_min": int(ymin),
                "fc_max": fcs[ymax], "annee_max": int(ymax),
            }
        out_fil[fil] = d

    result = {
        "annees": [int(y) for y in years],
        "filieres": out_fil,
        "synthese": synth,
        "notes": [
            "Facteur de charge = production / (parc moyen entre le 31/12 de l'année précédente et celui de l'année x heures).",
            "Le parc hydraulique inclut les STEP (stations de transfert d'énergie par pompage) : son facteur de charge est à interpréter avec prudence.",
            "Le photovoltaïque 2022-2024 a été recalculé par RTE pour inclure l'autoconsommation.",
            "Un facteur de charge dépend de l'année (météo, arrêts de réacteurs, prix) : on conserve donc le min, le max et le moyen.",
        ],
        "sources": ["prod-national-annuel-filiere", "parc-prod-par-filiere"],
    }
    (PROC / "facteurs_de_charge.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")

    print("Facteurs de charge (%), par année :")
    show = ["nucleaire", "eolien", "solaire", "hydraulique", "gaz"]
    print("  année " + "".join(f"{f:>13s}" for f in show))
    for y in years:
        row = "".join(
            f"{out_fil[f]['facteur_charge'].get(str(y), float('nan')) * 100:12.1f}%" for f in show
        )
        print(f"  {y}  {row}")
    print("\nSynthèse (moyenne / min / max) :")
    for f in show:
        s = synth.get(f)
        if s:
            print(f"  {f:12s} moyen {s['fc_moyen']*100:5.1f}%  min {s['fc_min']*100:5.1f}% ({s['annee_min']})  "
                  f"max {s['fc_max']*100:5.1f}% ({s['annee_max']})")

    # Recoupement avec éCO2mix (produit par build_stats.py), s'il existe
    ann = PROC / "annual_mix.json"
    if ann.exists():
        eco = json.loads(ann.read_text(encoding="utf-8"))
        print("\nRecoupement RTE annuel / éCO2mix (TWh) :")
        for y in years[-5:]:
            e = eco.get(str(y))
            if not e or e.get("partial"):
                continue
            for fil, key in [("nucleaire", "nuc_twh"), ("eolien", "wind_twh"), ("solaire", "solar_twh")]:
                a = out_fil[fil]["production_twh"].get(str(y))
                if a is not None:
                    print(f"  {y} {fil:10s} annuel={a:7.1f}  eCO2mix={e[key]:7.1f}  écart={e[key]-a:+6.1f}")
    print("\nÉcrit : data/processed/facteurs_de_charge.json")


if __name__ == "__main__":
    main()
