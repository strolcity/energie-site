#!/usr/bin/env python3
"""
Prépare le fichier compact pour le simulateur heure par heure :
    data/processed/hourly.json

Pour chaque année complète (2021-2025 par défaut) et pour chaque heure :
  - cons  : consommation réelle (en 0,1 GW)
  - fixed : hydraulique + bioénergies réelles (en 0,1 GW), profil conservé tel quel
  - nuc   : production nucléaire réelle, en millièmes de la puissance moyenne installée
  - wind  : production éolienne réelle, en millièmes de la puissance moyenne installée (= facteur de charge)
  - solar : idem pour le solaire

Rapporter éolien/solaire/nucléaire à la puissance installée permet au simulateur
de rejouer la MÊME météo avec un autre parc.

Prérequis : avoir lancé fetch_eco2mix.py, build_stats.py, fetch_annual.py, build_factors.py.
Usage : python scripts/build_hourly.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_stats import load_all, tidy  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
YEARS = [2021, 2022, 2023, 2024, 2025]


def main():
    fc_path = PROC / "facteurs_de_charge.json"
    if not fc_path.exists():
        sys.exit("facteurs_de_charge.json absent : lance d'abord fetch_annual.py puis build_factors.py")
    fc = json.loads(fc_path.read_text(encoding="utf-8"))["filieres"]

    print("Lecture éCO2mix...")
    d, _ = tidy(load_all())
    hourly = d.resample("1h").mean()

    out = {"years": {}, "units": {
        "cons": "0,1 GW", "fixed": "0,1 GW (hydraulique + bioénergies)",
        "nuc": "millièmes de la puissance moyenne installée",
        "wind": "millièmes de la puissance moyenne installée",
        "solar": "millièmes de la puissance moyenne installée"},
        "notes": [
            "Source : RTE éCO2mix national (ODRÉ), pas horaire = moyenne de 2 pas de 30 min.",
            "Éolien/solaire/nucléaire : production réelle, donc déjà nette de l'écrêtement et de la modulation.",
            "Hydraulique et bioénergies : profil réel conservé tel quel (non redimensionnable).",
        ]}

    for y in YEARS:
        h = hourly[(hourly.index.year == y)]
        n_exp = 8784 if pd.Timestamp(year=y, month=1, day=1).is_leap_year else 8760
        missing = h[["cons", "nuc", "wind", "solar", "hydro"]].isna().any(axis=1).sum() + (n_exp - len(h))
        if missing > 0.01 * n_exp:
            print(f"  {y} ignorée : {missing} heures manquantes (> 1 %)")
            continue
        h = h.reindex(pd.date_range(f"{y}-01-01", periods=n_exp, freq="1h", tz="UTC"))
        h = h.ffill().bfill()
        parc = {k: fc[k]["parc_moyen_mw"][str(y)] for k in ("nucleaire", "eolien", "solaire")}
        fixed = (h["hydro"].fillna(0) + h["bio"].fillna(0)).clip(lower=0)

        def milli(series, cap):
            return [int(v) for v in np.clip(np.round(series / cap * 1000), 0, 2000)]

        out["years"][str(y)] = {
            "start": f"{y}-01-01T00:00:00Z",
            "cons_twh": round(float(h["cons"].sum() / 1e6), 1),
            "parc_mw": {"nuc": parc["nucleaire"], "wind": parc["eolien"], "solar": parc["solaire"]},
            "cons": [int(v) for v in np.round(h["cons"] / 100)],
            "fixed": [int(v) for v in np.round(fixed / 100)],
            "nuc": milli(h["nuc"], parc["nucleaire"]),
            "wind": milli(h["wind"], parc["eolien"]),
            "solar": milli(h["solar"], parc["solaire"]),
        }
        print(f"  {y}: {n_exp} h, conso {out['years'][str(y)]['cons_twh']} TWh, "
              f"manquantes {missing}, parc moyen {parc}")

    if not out["years"]:
        sys.exit("Aucune année exploitable.")
    path = PROC / "hourly.json"
    path.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    print(f"\nÉcrit : {path.relative_to(ROOT)} ({path.stat().st_size / 1e6:.2f} Mo)")


if __name__ == "__main__":
    main()
