#!/usr/bin/env python3
"""
Télécharge les données annuelles d'Ember (« Yearly Electricity Data », licence CC BY 4.0) :
production d'électricité par source (charbon, gaz, nucléaire, hydraulique, éolien, solaire, ...)
pour la France, depuis 2000 environ.

Sorties :
  data/raw/ember_yearly_global.csv           fichier mondial téléchargé (non versionné)
  data/processed/ember_france_apercu.txt     colonnes, sources trouvées, premières lignes : envoie-le moi
  data/processed/ember_france_gen.json       séries France normalisées (si la structure est reconnue)

Usage :
    python scripts/fetch_ember.py
    python scripts/fetch_ember.py --file chemin/vers/fichier.csv    # si le téléchargement échoue
"""
import argparse
import json
import sys
from pathlib import Path

import pandas as pd
import requests

URL = "https://files.ember-energy.org/public-downloads/generation/outputs/release_generation_yearly_global.csv"
ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "ember_yearly_global.csv"
OUT = ROOT / "data" / "processed"
SOURCES = ["Coal", "Gas", "Other Fossil", "Nuclear", "Hydro", "Wind", "Solar", "Bioenergy", "Other Renewables"]


def col(df, *cands):
    low = {c.lower().strip(): c for c in df.columns}
    for c in cands:
        if c in low:
            return low[c]
    for c in cands:
        for k, v in low.items():
            if c in k:
                return v
    return None


def normalise(fr):
    """Renvoie {annees, series} depuis un tableau France, en format long ou large."""
    ycol = col(fr, "year")
    scol = col(fr, "source", "variable", "electricity source")
    vcol = col(fr, "generation_twh", "value", "twh")
    if not (ycol and scol and vcol):
        return None, f"colonnes non reconnues (année={ycol}, source={scol}, valeur={vcol})"
    d = fr.copy()
    ucol = col(d, "unit")
    if ucol:
        d = d[d[ucol].astype(str).str.contains("TWh", case=False, na=False)]
    ccol = col(d, "category")
    if ccol:
        d = d[d[ccol].astype(str).str.contains("generation", case=False, na=False)]
    d = d[d[scol].isin(SOURCES)]
    if d.empty:
        return None, "aucune ligne pour les sources attendues (Coal, Gas, Nuclear, ...)"
    p = d.pivot_table(index=ycol, columns=scol, values=vcol, aggfunc="first").sort_index()
    return {"annees": [int(y) for y in p.index],
            "series": {k: [None if pd.isna(v) else round(float(v), 3) for v in p[k]] for k in p.columns},
            "source": "Ember, Yearly Electricity Data (CC BY 4.0)"}, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file")
    a = ap.parse_args()
    path = Path(a.file) if a.file else RAW
    if not a.file:
        try:
            print("Téléchargement du fichier Ember (quelques Mo)...")
            r = requests.get(URL, timeout=(15, 300), headers={"User-Agent": "Mozilla/5.0 (energie-site)"})
            r.raise_for_status()
            RAW.parent.mkdir(parents=True, exist_ok=True)
            RAW.write_bytes(r.content)
            print(f"  OK ({len(r.content) / 1e6:.1f} Mo)")
        except Exception as e:  # noqa: BLE001
            if not path.exists():
                sys.exit(f"Téléchargement impossible ({e}).\nTélécharge le fichier dans ton navigateur : {URL}\n"
                         "puis : python scripts/fetch_ember.py --file chemin\\du\\fichier.csv")
            print(f"  téléchargement impossible ({e}), j'utilise le fichier présent")
    df = pd.read_csv(path, low_memory=False)
    acol = col(df, "area", "country")
    lines = [f"Colonnes : {list(df.columns)}", f"Lignes : {len(df)}"]
    if not acol:
        lines.append("Colonne 'area' introuvable.")
        txt = "\n".join(lines); print(txt); (OUT / "ember_france_apercu.txt").write_text(txt, encoding="utf-8"); sys.exit(1)
    fr = df[df[acol].astype(str).str.strip().str.lower() == "france"]
    lines.append(f"Lignes France : {len(fr)}")
    for c in df.columns:
        if c.lower() in ("source", "variable", "category", "subcategory", "unit", "electricity source"):
            lines.append(f"  {c} : {sorted(map(str, fr[c].dropna().unique()))[:40]}")
    with pd.option_context("display.max_columns", 30, "display.width", 220):
        lines.append("Aperçu :\n" + fr.head(6).to_string(index=False))
    res, err = normalise(fr)
    OUT.mkdir(parents=True, exist_ok=True)
    if res:
        (OUT / "ember_france_gen.json").write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
        lines.append(f"\nNormalisé : {res['annees'][0]}-{res['annees'][-1]}, sources {list(res['series'])}")
        for y in (2000, 2005, 2010, 2012, 2020, 2022, 2025):
            if y in res["annees"]:
                i = res["annees"].index(y)
                lines.append(f"  {y}: " + ", ".join(f"{k}={v[i]}" for k, v in res["series"].items() if k in ("Gas", "Solar", "Nuclear", "Coal")))
    else:
        lines.append(f"\nNormalisation impossible : {err}. Envoie-moi ce fichier d'aperçu.")
    txt = "\n".join(lines)
    (OUT / "ember_france_apercu.txt").write_text(txt, encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    main()
