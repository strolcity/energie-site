#!/usr/bin/env python3
"""
Lit les CSV éCO2mix de data/raw/ et produit des petits fichiers JSON dans
data/processed/ que le site pourra lire directement :

  annual_mix.json         production/consommation/échanges par année (TWh)
  spring_profile.json     profil journalier moyen avril-juin (GW) par année
                          -> visualise le « creux de midi » (solaire, nucléaire modulé)
  winter_peaks.json       les 5 plus fortes pointes de chaque hiver (GW)
  monthly.json            bilan mensuel (TWh)
  meta.json               date de génération, colonnes détectées, sources

Usage : python scripts/build_stats.py
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"

# Valeurs publiées par RTE (Bilan électrique 2025 / bilan du 1er semestre 2026)
# pour vérifier que nos calculs tombent juste. Tolérance : 5 % (10 % pour les échanges).
REFERENCE = {
    2025: {"nuc_twh": 373.0, "wind_twh": 49.6, "solar_twh": 32.9, "net_export_twh": 92.3},
}


# ---------------------------------------------------------------- lecture ---
def read_csv(path):
    df = pd.read_csv(path, sep=";", low_memory=False)
    if "date_heure" not in df.columns:
        sys.exit(f"Colonne 'date_heure' absente de {path.name}. Colonnes : {list(df.columns)}")
    df["date_heure"] = pd.to_datetime(df["date_heure"], utc=True, errors="coerce")
    df = df.dropna(subset=["date_heure"]).set_index("date_heure").sort_index()
    df = df[~df.index.duplicated(keep="first")]
    return df


def to_30min(df):
    """Le temps réel est au quart d'heure : on le ramène à 30 min (moyenne des MW)."""
    num = df.apply(pd.to_numeric, errors="coerce")
    return num.resample("30min").mean()


def load_all():
    defs = []
    for f in sorted(RAW.glob("eco2mix_def_*.csv")):
        defs.append(to_30min(read_csv(f)))
    if not defs:
        sys.exit("Aucun fichier eco2mix_def_*.csv dans data/raw/. Lance d'abord fetch_eco2mix.py")
    df_def = pd.concat(defs).sort_index()
    df_def = df_def[~df_def.index.duplicated(keep="first")]

    tr_path = RAW / "eco2mix_tr.csv"
    if tr_path.exists():
        df_tr = to_30min(read_csv(tr_path))
        # Le consolidé a priorité ; le temps réel ne comble que les trous.
        df = df_def.combine_first(df_tr)
    else:
        df = df_def
    return df.sort_index()


# ------------------------------------------------- choix des colonnes -------
def first_col(df, names):
    for n in names:
        if n in df.columns:
            return df[n]
    return None


def sum_cols(df, names):
    present = [n for n in names if n in df.columns]
    if not present:
        return None
    return df[present].sum(axis=1, min_count=1)


def tidy(df):
    """Renvoie un tableau simplifié (MW) + la liste des colonnes utilisées."""
    used = {}
    out = pd.DataFrame(index=df.index)

    def put(name, series, label):
        if series is None:
            print(f"  ! colonne introuvable pour '{name}' (cherché : {label})")
            out[name] = np.nan
        else:
            out[name] = series
            used[name] = label

    put("cons", first_col(df, ["consommation"]), "consommation")
    put("nuc", first_col(df, ["nucleaire"]), "nucleaire")
    put("solar", first_col(df, ["solaire"]), "solaire")
    put("hydro", first_col(df, ["hydraulique"]), "hydraulique")
    put("bio", first_col(df, ["bioenergies"]), "bioenergies")
    put("coal", first_col(df, ["charbon"]), "charbon")
    put("oil", first_col(df, ["fioul"]), "fioul")
    put("co2", first_col(df, ["taux_co2"]), "taux_co2")

    wind = first_col(df, ["eolien"])
    if wind is not None:
        put("wind", wind, "eolien")
    else:
        put("wind", sum_cols(df, ["eolien_terrestre", "eolien_offshore"]), "eolien_terrestre+eolien_offshore")

    gas = first_col(df, ["gaz"])
    if gas is not None:
        put("gas", gas, "gaz")
    else:
        gcols = [c for c in df.columns if c.startswith("gaz")]
        put("gas", sum_cols(df, gcols), "+".join(gcols) if gcols else "gaz*")

    pump = first_col(df, ["pompage"])
    put("pump", pump.abs() if pump is not None else None, "pompage (valeur absolue)")

    # Échanges physiques : dans éCO2mix, positif = import, négatif = export.
    exch = first_col(df, ["ech_physiques"])
    put("net_export", -exch if exch is not None else None, "-ech_physiques")
    return out, used


# ------------------------------------------------------------ calculs -------
def twh(series):
    """MW sur des pas de 30 min -> TWh."""
    return float(series.sum(skipna=True) * 0.5 / 1e6)


def coverage(sub, year):
    expected = (366 if pd.Timestamp(year=year, month=1, day=1).is_leap_year else 365) * 48
    return round(float(100 * sub["cons"].notna().sum() / expected), 1)


def annual(d):
    res = {}
    for year, sub in d.groupby(d.index.year):
        cov = coverage(sub, year)
        res[str(year)] = {
            "coverage_pct": cov,
            "partial": bool(cov < 99),
            "cons_twh": round(twh(sub["cons"]), 1),
            "nuc_twh": round(twh(sub["nuc"]), 1),
            "wind_twh": round(twh(sub["wind"]), 1),
            "solar_twh": round(twh(sub["solar"]), 1),
            "hydro_twh": round(twh(sub["hydro"]), 1),
            "bio_twh": round(twh(sub["bio"]), 1),
            "gas_twh": round(twh(sub["gas"]), 1),
            "coal_twh": round(twh(sub["coal"]), 1),
            "oil_twh": round(twh(sub["oil"]), 1),
            "pump_twh": round(twh(sub["pump"]), 1),
            "net_export_twh": round(twh(sub["net_export"]), 1),
            "co2_g_per_kwh_mean": round(float(sub["co2"].mean()), 1) if sub["co2"].notna().any() else None,
        }
    return res


def monthly(d):
    res = []
    for (y, m), sub in d.groupby([d.index.year, d.index.month]):
        res.append({
            "month": f"{y}-{m:02d}",
            "nuc_twh": round(twh(sub["nuc"]), 2),
            "wind_twh": round(twh(sub["wind"]), 2),
            "solar_twh": round(twh(sub["solar"]), 2),
            "cons_twh": round(twh(sub["cons"]), 2),
            "net_export_twh": round(twh(sub["net_export"]), 2),
            "pump_twh": round(twh(sub["pump"]), 2),
        })
    return res


def spring_profile(d):
    local = d.copy()
    local.index = local.index.tz_convert("Europe/Paris")
    sp = local[local.index.month.isin([4, 5, 6])]
    res = {}
    for year, sub in sp.groupby(sp.index.year):
        g = sub.groupby(sub.index.hour).mean(numeric_only=True)
        res[str(year)] = {
            "hours": [int(h) for h in g.index],
            "cons_gw": [round(v / 1000, 2) for v in g["cons"]],
            "nuc_gw": [round(v / 1000, 2) for v in g["nuc"]],
            "solar_gw": [round(v / 1000, 2) for v in g["solar"]],
            "wind_gw": [round(v / 1000, 2) for v in g["wind"]],
            "net_export_gw": [round(v / 1000, 2) for v in g["net_export"]],
        }
    return res


def winter_peaks(d):
    local = d.copy()
    local.index = local.index.tz_convert("Europe/Paris")
    w = local[local.index.month.isin([12, 1, 2])].copy()
    # L'hiver 2022-2023 regroupe déc. 2022 + janv./févr. 2023
    w["winter"] = [
        f"{t.year}-{t.year + 1}" if t.month == 12 else f"{t.year - 1}-{t.year}" for t in w.index
    ]
    res = {}
    for winter, sub in w.groupby("winter"):
        daily = sub["cons"].groupby(sub.index.date).max().dropna()
        top = daily.nlargest(5)
        res[winter] = [{"date": str(k), "peak_gw": round(v / 1000, 1)} for k, v in top.items()]
    return res


# ------------------------------------------------------------- contrôles ----
def check_against_rte(ann):
    print("\nContrôle par rapport aux chiffres publiés par RTE :")
    any_check = False
    for year, ref in REFERENCE.items():
        a = ann.get(str(year))
        if not a or a["partial"]:
            continue
        any_check = True
        for k, v in ref.items():
            mine = a[k]
            tol = 0.10 if k == "net_export_twh" else 0.05
            ok = abs(mine - v) <= tol * abs(v)
            print(f"  {year} {k:15s} calcul={mine:8.1f}  RTE={v:8.1f}  -> {'OK' if ok else 'ÉCART à vérifier'}")
    if not any_check:
        print("  (pas d'année complète comparable : normal si tu n'as pas encore téléchargé 2025)")


def _to_native(o):
    """Convertit les types numpy en types Python pour le JSON."""
    if isinstance(o, np.generic):
        return o.item()
    raise TypeError(f"Type non sérialisable : {type(o)}")


def write(name, obj):
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / name
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1, default=_to_native)
    print(f"  écrit : {path.relative_to(ROOT)}")


def main():
    print("Lecture des CSV...")
    raw = load_all()
    print(f"  {len(raw):,} lignes de {raw.index.min():%Y-%m-%d} à {raw.index.max():%Y-%m-%d}")
    print(f"  Colonnes disponibles : {list(raw.columns)}\n")

    d, used = tidy(raw)

    ann = annual(d)
    print("\nBilan annuel (TWh) :")
    for y, a in ann.items():
        flag = " (année partielle)" if a["partial"] else ""
        print(f"  {y}: nucléaire {a['nuc_twh']:6.1f} | éolien {a['wind_twh']:5.1f} | solaire {a['solar_twh']:5.1f} "
              f"| exports nets {a['net_export_twh']:6.1f} | couverture {a['coverage_pct']}%{flag}")
    check_against_rte(ann)

    print("\nÉcriture des fichiers JSON...")
    write("annual_mix.json", ann)
    write("monthly.json", monthly(d))
    write("spring_profile.json", spring_profile(d))
    write("winter_peaks.json", winter_peaks(d))
    write("meta.json", {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "RTE - éCO2mix national (via ODRÉ, opendata.reseaux-energies.fr)",
        "datasets": ["eco2mix-national-cons-def", "eco2mix-national-tr"],
        "columns_used": used,
        "time_step": "30 min (le temps réel 15 min est moyenné)",
        "notes": [
            "Les données récentes sont 'temps réel' et seront remplacées par des données consolidées.",
            "Les échanges sont les échanges PHYSIQUES (éCO2mix), qui diffèrent légèrement du solde commercial publié par RTE.",
            "L'écrêtement et la modulation ne figurent pas dans éCO2mix : voir les bilans RTE.",
        ],
    })
    print("\nTerminé.")


if __name__ == "__main__":
    main()
