#!/usr/bin/env python3
"""
Télécharge le fichier de données du SDES « Chiffres clés de l'énergie - Édition 2026 »
(séries longues : consommation finale par secteur, production d'électricité par filière...)
puis EXPLORE sa structure : liste des feuilles, repérage des tableaux de séries
temporelles, candidats « consommation d'électricité par secteur » et « production
d'électricité par filière ».

Sorties :
  data/raw/sdes_chiffres_cles_2026.xlsx     le fichier téléchargé (non versionné)
  data/processed/sdes_series.json           tous les tableaux détectés, normalisés
  data/processed/sdes_apercu.txt            un résumé lisible : envoie-le moi

Usage :
    python scripts/explore_sdes.py
    python scripts/explore_sdes.py --file chemin/vers/fichier.xlsx   # si le téléchargement automatique échoue
"""
import argparse
import json
import re
import sys
from pathlib import Path

import pandas as pd
import requests

URL = "https://www.statistiques.developpement-durable.gouv.fr/media/9748/download?inline"
ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "sdes_chiffres_cles_2026.xlsx"
OUT = ROOT / "data" / "processed"
YEAR = re.compile(r"^\s*((?:19[5-9]\d|20[0-3]\d))(?:\.0)?\b")


def download(dest):
    print("Téléchargement du fichier SDES...")
    r = requests.get(URL, timeout=(15, 180), headers={"User-Agent": "Mozilla/5.0 (energie-site)"})
    r.raise_for_status()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(r.content)
    print(f"  OK : {dest.name} ({len(r.content) / 1e6:.2f} Mo)")


def as_year(v):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    m = YEAR.match(str(v))
    return int(m.group(1)) if m else None


def as_num(v):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace("\u202f", "").replace("\xa0", "").replace(" ", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def clean(s):
    return re.sub(r"\s+", " ", str(s)).strip()


def title_of(df):
    parts = []
    for r in range(min(4, len(df))):
        for c in range(min(4, df.shape[1])):
            v = df.iat[r, c]
            if isinstance(v, str) and len(v.strip()) > 8 and as_year(v) is None:
                parts.append(clean(v))
                break
        if len(parts) >= 2:
            break
    return " | ".join(parts)[:220]


def tables_in(df, sheet):
    """Repère les tableaux dont les années sont en en-tête de colonnes (cas le plus courant)
    ou en première colonne."""
    out = []
    nr, nc = df.shape
    # années en lignes d'en-tête
    for r in range(nr):
        yrs = {c: as_year(df.iat[r, c]) for c in range(nc)}
        yrs = {c: y for c, y in yrs.items() if y}
        if len(yrs) >= 6:
            label_col = None
            rows = {}
            blank = 0
            for rr in range(r + 1, nr):
                lab = None
                for c in range(0, min(nc, (min(yrs) if yrs else nc))):
                    v = df.iat[rr, c]
                    if isinstance(v, str) and v.strip():
                        lab = clean(v)
                        break
                vals = [as_num(df.iat[rr, c]) for c in sorted(yrs)]
                if lab is None and all(v is None for v in vals):
                    blank += 1
                    if blank >= 2:
                        break
                    continue
                blank = 0
                if lab and any(v is not None for v in vals):
                    rows[lab] = vals
                if rr > r and any(as_year(df.iat[rr, c]) for c in yrs) and sum(1 for c in yrs if as_year(df.iat[rr, c])) >= 6:
                    break
            if rows:
                out.append({"sheet": sheet, "orientation": "annees_en_colonnes", "header_row": r,
                            "years": [yrs[c] for c in sorted(yrs)], "rows": rows})
    # années en première colonne(s)
    for c in range(min(nc, 3)):
        ys = {r: as_year(df.iat[r, c]) for r in range(nr)}
        ys = {r: y for r, y in ys.items() if y}
        if len(ys) >= 6:
            r0 = min(ys)
            hdr = r0 - 1 if r0 > 0 else 0
            cols = {}
            for cc in range(c + 1, nc):
                lab = df.iat[hdr, cc] if hdr >= 0 else None
                if isinstance(lab, str) and lab.strip():
                    cols[clean(lab)] = [as_num(df.iat[r, cc]) for r in sorted(ys)]
            if cols:
                out.append({"sheet": sheet, "orientation": "annees_en_lignes", "header_row": hdr,
                            "years": [ys[r] for r in sorted(ys)], "rows": cols})
            break
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", help="chemin d'un fichier xlsx déjà téléchargé")
    args = ap.parse_args()
    path = Path(args.file) if args.file else RAW
    if not args.file:
        try:
            download(path)
        except Exception as e:  # noqa: BLE001
            if path.exists():
                print(f"  téléchargement impossible ({e}), j'utilise le fichier déjà présent")
            else:
                sys.exit(f"Téléchargement impossible ({e}).\nTélécharge le fichier à la main depuis "
                         f"{URL}\npuis relance avec : python scripts/explore_sdes.py --file <chemin>")
    xl = pd.ExcelFile(path)
    print(f"{len(xl.sheet_names)} feuilles")
    all_tables, lines = [], []
    for sh in xl.sheet_names:
        df = pd.read_excel(xl, sheet_name=sh, header=None)
        ttl = title_of(df)
        tabs = tables_in(df, sh)
        for t in tabs:
            t["title"] = ttl
        all_tables += tabs
        lines.append(f"[{sh}] {df.shape[0]}x{df.shape[1]} | {ttl} | {len(tabs)} tableau(x) de séries")

    def hit(t, *words):
        txt = (t["sheet"] + " " + t["title"] + " " + " ".join(t["rows"].keys())).lower()
        return all(w in txt for w in words)

    cons = [t for t in all_tables if hit(t, "industr") and ("résidentiel" in (t["title"] + " ".join(t["rows"])).lower() or "residentiel" in (t["title"] + " ".join(t["rows"])).lower()) and ("électricit" in (t["sheet"] + t["title"]).lower() or "electricit" in (t["sheet"] + t["title"]).lower())]
    prod = [t for t in all_tables if hit(t, "nucl") and (hit(t, "éolien") or hit(t, "eolien")) and (hit(t, "solaire") or hit(t, "photovolta"))]

    def show(t):
        yrs = t["years"]
        s = [f"  feuille [{t['sheet']}] {t['title']}", f"  années {min(yrs)}-{max(yrs)} ({len(yrs)} colonnes), {len(t['rows'])} séries"]
        for lab, vals in list(t["rows"].items())[:18]:
            ex = [v for v in vals if v is not None]
            s.append(f"    - {lab[:70]:70s} {ex[0] if ex else '':>10} ... {ex[-1] if ex else ''}")
        return "\n".join(s)

    txt = ["=== FEUILLES ===", *lines, "", f"=== CANDIDATS : CONSOMMATION D'ÉLECTRICITÉ PAR SECTEUR ({len(cons)}) ==="]
    txt += [show(t) for t in cons] or ["  (aucun candidat automatique)"]
    txt += ["", f"=== CANDIDATS : PRODUCTION D'ÉLECTRICITÉ PAR FILIÈRE ({len(prod)}) ==="]
    txt += [show(t) for t in prod] or ["  (aucun candidat automatique)"]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "sdes_apercu.txt").write_text("\n".join(txt), encoding="utf-8")
    (OUT / "sdes_series.json").write_text(json.dumps(all_tables, ensure_ascii=False), encoding="utf-8")
    print("\n".join(txt[:60]))
    print(f"\nÉcrit : data/processed/sdes_apercu.txt (envoie-le moi) et sdes_series.json ({len(all_tables)} tableaux)")


if __name__ == "__main__":
    main()
