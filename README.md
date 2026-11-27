# Énergie pour les nuls — données

Scripts qui récupèrent les données éCO2mix (RTE, via ODRÉ) et produisent
de petits fichiers JSON dans `data/processed/` pour le site.

## Utilisation
```
pip install -r requirements.txt
python scripts/fetch_eco2mix.py      # télécharge dans data/raw/
python scripts/build_stats.py        # produit data/processed/*.json
```

## Sources
- RTE, éCO2mix national — https://opendata.reseaux-energies.fr (jeux `eco2mix-national-cons-def` et `eco2mix-national-tr`)
- Vérifier la licence et l'attribution sur la page de chaque jeu de données avant publication.

## Limites connues
- Les données récentes sont « temps réel » et seront remplacées par des données consolidées.
- L'écrêtement et la modulation ne figurent pas dans éCO2mix (voir les bilans RTE).
