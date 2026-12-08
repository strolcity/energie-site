#!/usr/bin/env python3
"""
Extrait de sdes_series.json (produit par explore_sdes.py) les deux tableaux utiles
à la page « bilan » et les écrit dans data/processed/bilan.json :

  - feuille P3-75 : consommation finale d'électricité par secteur (TWh, corrigée du climat)
  - feuille p3-71 : production d'électricité par filière (TWh)

Affiche un contrôle (quelques valeurs clés) à relire.
Usage : python scripts/build_bilan.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "processed" / "sdes_series.json"
OUT = ROOT / "data" / "processed" / "bilan.json"


def clean_label(s):
    return re.sub(r"\s*\d$", "", s).strip()   # retire un numéro de note collé au libellé ("Hydraulique 2")


def find(tables, sheet):
    for t in tables:
        if t["sheet"].lower().replace("_", "-") == sheet.lower():
            return t
    sys.exit(f"Feuille {sheet} introuvable dans {SRC.name}. Relance explore_sdes.py.")


def pack(t, titre, note):
    return {"feuille": t["sheet"], "titre": titre, "annees": t["years"],
            "series": {clean_label(k): v for k, v in t["rows"].items()}, "note": note}


def main():
    if not SRC.exists():
        sys.exit("sdes_series.json absent : lance d'abord explore_sdes.py")
    tables = json.loads(SRC.read_text(encoding="utf-8"))
    cons = pack(find(tables, "P3-75"), "Consommation finale d'électricité par secteur (TWh)",
                "Données corrigées des variations climatiques (SDES, Chiffres clés de l'énergie, édition 2026).")
    prod = pack(find(tables, "p3-71"), "Production d'électricité par filière (TWh)",
                "SDES, Chiffres clés de l'énergie, édition 2026. « Thermique classique » regroupe charbon, pétrole et gaz.")
    OUT.write_text(json.dumps({"conso_secteur": cons, "production_sdes": prod}, ensure_ascii=False), encoding="utf-8")

    print("Consommation par secteur :", cons["annees"][0], "->", cons["annees"][-1], list(cons["series"]))
    for k, v in cons["series"].items():
        ys = cons["annees"]
        pick = {y: v[ys.index(y)] for y in (1990, 2000, 2007, 2008, 2009, 2010, 2019, 2025) if y in ys and v[ys.index(y)] is not None}
        print(f"  {k:14s}", {y: round(x, 1) for y, x in pick.items()})
    print("Production par filière :", prod["annees"], list(prod["series"]))
    print("\nÉcrit : data/processed/bilan.json")


if __name__ == "__main__":
    main()
