#!/usr/bin/env python3
"""Génère data/processed/electrification_trajectoires.json à partir des
trajectoires sectorielles de l'annexe technique du plan climat Empreinte 2050
(PCF, 2023). Même logique que le reste du pipeline : un script Python lit les
sources, écrit un JSON statique dans data/processed/, la page le charge via
fetch() avec dégradation gracieuse si le JSON est absent.

Sources (annexe technique V1, 2023) :
  - tableau 19  : ventes de VP électriques (part, %)
  - tableau 30  : ferroviaire
  - tableau 36  : électricité transports
  - tableau 37  : CO2 transports
  - tableaux 60/61 : chauffage + ECS logements (PAC + joule)
  - tableau 62  : climatisation
  - tableau 140 : électricité industrie
  - tableau 160 : hydrogène par électrolyse (TWh_PCI convertis à 70 % de rendement)

Option : si data/raw/pcf_electrification.csv existe (colonnes : secteur,2022,...,2050),
il remplace les valeurs en dur. Sinon on utilise les valeurs de l'annexe ci-dessous.

Usage :  python scripts/build_pcf_electrification.py
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed" / "electrification_trajectoires.json"

ANS = [2022, 2025, 2030, 2035, 2040, 2045, 2050]

# TWh d'électricité par secteur, d'après l'annexe technique Empreinte 2050.
# "Tertiaire (est.)" = estimation par différence avec le total 970 TWh en 2050 :
# elle est marquée "estimation" dans le JSON pour que la page puisse l'afficher en rouge.
TRAJECTOIRES = {
    "Transports":       {"valeurs": [14, 17, 36, 81, 128, 162, 168],  "source": "annexe PCF tab. 36"},
    "Industrie":        {"valeurs": [110, 116, 143, 173, 198, 223, 245], "source": "annexe PCF tab. 140"},
    "Hydrogène (élec)": {"valeurs": [0, 1, 12, 31, 51, 66, 81],       "source": "annexe PCF tab. 160, PCI -> élec à 70 %"},
    "Chauffage + ECS":  {"valeurs": [56, 57, 62, 66, 69, 72, 75],     "source": "annexe PCF tab. 60-61"},
    "Climatisation":    {"valeurs": [2, 2.2, 2.4, 2.7, 3, 3.1, 3.2],  "source": "annexe PCF tab. 62"},
    "Ferroviaire":      {"valeurs": [11.8, 12, 14, 17, 20, 22, 23.8], "source": "annexe PCF tab. 30"},
    "Tertiaire (est.)": {"valeurs": [24, 26, 32, 40, 47, 53, 58],     "source": "estimation par différence (total 970 TWh en 2050)", "estimation": True},
}

# Chiffres annexes pour la calculatrice et le tableau de synthèse.
CHIFFRES = {
    "ventes_vp_electriques_pct": {2022: 13.2, 2030: 80.2, 2035: 100.0, "source": "annexe PCF tab. 19"},
    "co2_transports_mt": {2022: 137.0, 2050: 5.0, "source": "annexe PCF tab. 37"},
    "co2_industrie_mt": {2022: 73.2, 2050: 6.4, "source": "annexe PCF tab. 141"},
    "chauffage_gaz_fioul_twh": {2022: 156.0, 2050: 0.0, "fioul_zero_des": 2031, "source": "annexe PCF tab. 60"},
    "hydrogene_twh_elec_2050": 117.0,  # 81,8 TWh_PCI / 0,70
    "total_twh": {2022: 468.0, 2050: 970.0, "source": "plan PCF Empreinte 2050"},
}

# Facteurs de la calculatrice (identiques à ceux de la page, pour rester cohérents).
FACTEURS = {
    "ve_twh_par_million": 0.00225,        # 15 000 km/an à 15 kWh/100 km
    "ve_fossile_twh_par_million": 0.009,
    "ve_co2_mt_par_million": 0.0021,
    "ve_pointe_kw": 7,
    "ve_simultaneite": 0.5,
    "pac_twh_par_million": 0.0029,
    "pac_fossile_twh_par_million": 0.011,
    "pac_co2_mt_par_million": 0.0029,
    "pac_pointe_kw": 3,
    "pac_simultaneite": 0.5,
}


def lire_csv_optionnel() -> dict | None:
    """Si data/raw/pcf_electrification.csv existe, il prime sur les valeurs en dur.
    Format attendu : en-tete = secteur,2022,2025,2030,2035,2040,2045,2050
    """
    fichier = RAW / "pcf_electrification.csv"
    if not fichier.exists():
        return None
    traj: dict = {}
    with fichier.open(encoding="utf-8-sig") as f:
        for ligne in csv.DictReader(f):
            secteur = (ligne.get("secteur") or "").strip()
            if not secteur:
                continue
            vals = []
            for an in ANS:
                brut = (ligne.get(str(an)) or "").strip().replace(",", ".")
                vals.append(float(brut) if brut else None)
            base = TRAJECTOIRES.get(secteur, {})
            traj[secteur] = {
                "valeurs": vals,
                "source": "data/raw/pcf_electrification.csv",
                "estimation": base.get("estimation", False),
            }
    return traj or None


def main() -> None:
    trajectoires = lire_csv_optionnel() or TRAJECTOIRES
    payload = {
        "annees": ANS,
        "trajectoires": trajectoires,
        "chiffres": CHIFFRES,
        "facteurs": FACTEURS,
        "genere_le": __import__("datetime").date.today().isoformat(),
        "note": "TWh d'électricité par secteur, annexe technique Empreinte 2050 (PCF, 2023).",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OK -> {OUT} ({len(trajectoires)} secteurs)")


if __name__ == "__main__":
    main()