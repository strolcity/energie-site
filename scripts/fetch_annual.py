#!/usr/bin/env python3
"""
Télécharge deux petits jeux de données annuels de RTE (via ODRÉ) :

  - prod-national-annuel-filiere : production annuelle par filière (TWh), 2012 ->
  - parc-prod-par-filiere        : parc installé par filière (MW au 31 déc.), 2007 ->

Ils sont enregistrés dans data/raw/ (CSV) et data/processed/ (JSON, tel quel),
et chaque source est notée dans data/sources.json (fiche source).

Le script AFFICHE la structure (colonnes, premières lignes, années couvertes) :
colle-moi cet affichage, j'en tirerai les fichiers normalisés pour le site.

Usage : python scripts/fetch_annual.py
"""
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

BASE = "https://odre.opendatasoft.com/api/explore/v2.1/catalog/datasets"
ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"
SOURCES = ROOT / "data" / "sources.json"

DATASETS = [
    {
        "id": "prod-national-annuel-filiere",
        "title": "Production nationale annuelle par filière (TWh)",
        "page": "https://odre.opendatasoft.com/explore/dataset/prod-national-annuel-filiere/",
        "note": "Le photovoltaïque 2022-2024 a été recalculé (autoconsommation) par RTE.",
    },
    {
        "id": "parc-prod-par-filiere",
        "title": "Parc national annuel de production par filière (MW au 31 décembre)",
        "page": "https://odre.opendatasoft.com/explore/dataset/parc-prod-par-filiere/",
        "note": "Installations raccordées aux réseaux RTE, Enedis, EDF SEI et ELD. Vérifier la dernière année couverte.",
    },
]
LICENCE = "Licence Ouverte / Open Licence version 2.0 (Etalab)"
ATTRIBUTION = "RTE (via ODRÉ, Open Data Réseaux Énergies)"


def download(dataset_id, out_path, retries=3):
    url = f"{BASE}/{dataset_id}/exports/csv"
    params = {"delimiter": ";", "timezone": "UTC"}
    for attempt in range(1, retries + 1):
        try:
            r = requests.get(url, params=params, timeout=(15, 120))
            if r.status_code != 200:
                print(f"   ! HTTP {r.status_code} : {r.text[:300]}")
                r.raise_for_status()
            out_path.write_bytes(r.content)
            return True
        except requests.RequestException as e:
            wait = 5 * attempt
            print(f"   tentative {attempt}/{retries} échouée ({e}). Nouvel essai dans {wait}s")
            time.sleep(wait)
    return False


def describe(df):
    """Affiche la structure du jeu de données."""
    print(f"   {len(df)} lignes, {len(df.columns)} colonnes")
    print(f"   Colonnes : {list(df.columns)}")
    # Cherche une colonne qui ressemble à une année
    for c in df.columns:
        if "ann" in c.lower() or c.lower() in ("date", "year"):
            vals = df[c].astype(str).str[:4]
            nums = pd.to_numeric(vals, errors="coerce").dropna()
            if len(nums):
                print(f"   Couverture ('{c}') : {int(nums.min())} -> {int(nums.max())}")
                break
    with pd.option_context("display.max_columns", 30, "display.width", 200):
        print("   Aperçu (3 premières lignes) :")
        print(df.head(3).to_string(index=False))


def update_sources(entries):
    SOURCES.parent.mkdir(parents=True, exist_ok=True)
    data = {}
    if SOURCES.exists():
        try:
            data = json.loads(SOURCES.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            data = {}
    data.update(entries)
    SOURCES.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nFiche source mise à jour : {SOURCES.relative_to(ROOT)}")


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    entries, ok = {}, True

    for ds in DATASETS:
        print(f"\n[{ds['id']}] {ds['title']}")
        raw_path = RAW / f"{ds['id']}.csv"
        if not download(ds["id"], raw_path):
            print("   ÉCHEC")
            ok = False
            continue
        df = pd.read_csv(raw_path, sep=";")
        describe(df)
        json_path = OUT / f"{ds['id']}.json"
        df.to_json(json_path, orient="records", force_ascii=False, indent=1)
        print(f"   écrit : {json_path.relative_to(ROOT)}")
        entries[ds["id"]] = {
            "titre": ds["title"],
            "url": ds["page"],
            "licence": LICENCE,
            "attribution": ATTRIBUTION,
            "telecharge_le": now,
            "remarque": ds["note"],
        }

    if entries:
        update_sources(entries)
    print("\nTerminé." if ok else "\nTerminé avec des erreurs.")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
