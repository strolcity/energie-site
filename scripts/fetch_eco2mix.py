#!/usr/bin/env python3
"""
Télécharge les données éCO2mix NATIONALES de RTE depuis le portail ODRÉ
(Open Data Réseaux Énergies) et les range dans data/raw/.

Deux jeux de données :
  - eco2mix-national-cons-def : données consolidées/définitives (pas 30 min)
  - eco2mix-national-tr       : données « temps réel » (pas 15 min), pour
                                la période pas encore consolidée

Usage (depuis la racine du projet) :
    python scripts/fetch_eco2mix.py                 # 2021 -> année en cours
    python scripts/fetch_eco2mix.py --from 2015     # historique plus long
    python scripts/fetch_eco2mix.py --force         # retélécharge tout

Rappel : ODRÉ limite à 50 000 appels API par utilisateur et par mois.
Ce script fait UN appel par année + un pour le temps réel : on est très loin.
"""
import argparse
import sys
import time
from datetime import date
from pathlib import Path

import requests

BASE = "https://odre.opendatasoft.com/api/explore/v2.1/catalog/datasets"
DS_DEF = "eco2mix-national-cons-def"
DS_TR = "eco2mix-national-tr"
RAW = Path(__file__).resolve().parent.parent / "data" / "raw"


def download(dataset, out_path, where=None, retries=3):
    """Télécharge un export CSV complet (filtré par `where`) vers out_path."""
    url = f"{BASE}/{dataset}/exports/csv"
    params = {"delimiter": ";", "timezone": "UTC"}
    if where:
        params["where"] = where

    for attempt in range(1, retries + 1):
        try:
            with requests.get(url, params=params, stream=True, timeout=(15, 600)) as r:
                if r.status_code != 200:
                    # On affiche le message d'erreur du serveur : très utile pour déboguer
                    print(f"   ! HTTP {r.status_code} : {r.text[:300]}")
                    r.raise_for_status()
                tmp = out_path.with_suffix(".part")
                with open(tmp, "wb") as f:
                    for chunk in r.iter_content(chunk_size=1 << 16):
                        f.write(chunk)
                tmp.replace(out_path)
                return True
        except requests.RequestException as e:
            wait = 5 * attempt
            print(f"   tentative {attempt}/{retries} échouée ({e}). Nouvel essai dans {wait}s")
            time.sleep(wait)
    return False


def fetch_year(year, force):
    out = RAW / f"eco2mix_def_{year}.csv"
    current = date.today().year
    # On ne retélécharge pas une année passée déjà présente, sauf --force.
    if out.exists() and not force and year < current:
        print(f"[{year}] déjà présent -> ignoré")
        return True

    print(f"[{year}] téléchargement (consolidé/définitif)...")
    # Deux écritures possibles du filtre ODSQL ; on essaie la 2e si la 1re est refusée.
    wheres = [
        f"date_heure >= date'{year}-01-01' AND date_heure < date'{year + 1}-01-01'",
        f"date >= date'{year}-01-01' AND date < date'{year + 1}-01-01'",
    ]
    for w in wheres:
        if download(DS_DEF, out, where=w):
            size_mb = out.stat().st_size / 1e6
            print(f"   OK -> {out.name} ({size_mb:.1f} Mo)")
            return True
    print(f"   ÉCHEC pour {year}")
    return False


def fetch_tr(force):
    out = RAW / "eco2mix_tr.csv"
    print("[temps réel] téléchargement...")
    if download(DS_TR, out):
        print(f"   OK -> {out.name} ({out.stat().st_size / 1e6:.1f} Mo)")
        return True
    print("   ÉCHEC temps réel")
    return False


def main():
    p = argparse.ArgumentParser(description="Télécharge éCO2mix national (RTE/ODRÉ)")
    p.add_argument("--from", dest="y0", type=int, default=2021, help="première année (défaut 2021)")
    p.add_argument("--to", dest="y1", type=int, default=date.today().year, help="dernière année")
    p.add_argument("--no-tr", action="store_true", help="ne pas télécharger le temps réel")
    p.add_argument("--force", action="store_true", help="retélécharger même si le fichier existe")
    args = p.parse_args()

    RAW.mkdir(parents=True, exist_ok=True)
    ok = True
    for y in range(args.y0, args.y1 + 1):
        ok &= fetch_year(y, args.force)
    if not args.no_tr:
        ok &= fetch_tr(args.force)

    print("\nTerminé." if ok else "\nTerminé avec des erreurs (voir messages ci-dessus).")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
