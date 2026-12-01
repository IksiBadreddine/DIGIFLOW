# Manufacturers

Le module Manufacturers gère les fabricants ICT/ELV indépendamment du catalogue de
produits. Il conserve le nom d'affichage, le nom normalisé, la description, l'URL
officielle, le pays, plusieurs domaines, les alias, le statut et les dates de cycle
de vie.

## API

- `POST /api/v1/manufacturers`
- `GET /api/v1/manufacturers` avec `status`, `domain`, `search`, `limit`, `offset`
- `GET /api/v1/manufacturers/{id}`
- `PATCH /api/v1/manufacturers/{id}`
- `POST /api/v1/manufacturers/{id}/archive`
- `GET /api/v1/manufacturers/{id}/documents`

Les noms et alias sont normalisés avec Unicode NFKC, casse insensible et espaces
réduits. Un nom ne peut pas entrer en collision avec un nom ou un alias existant;
les contraintes PostgreSQL couvrent les valeurs normalisées. L'archivage conserve
les lignes et les événements d'audit.

Les documents peuvent recevoir un `manufacturer_id` facultatif lors de leur upload.
La relation est nullable et n'efface pas les documents si un fabricant est supprimé
dans un futur scénario administratif.

## Validation réalisée

La migration `c4e_manufacturers` a été appliquée à `digiflow_test`. Les tests unitaires
couvrent validation, normalisation, doublons, alias, recherche, pagination, filtres,
modification, association, archivage et audit. Le scénario d'intégration utilise
PostgreSQL et MinIO isolés, vérifie la concurrence d'unicité et nettoie uniquement
les ressources créées par le test. La couverture mesurée du module est de 88,56 %.

Une démonstration HTTP sur `127.0.0.1:8001` a aussi validé la création, consultation,
modification, association d'un PDF, consultation des documents associés, recherche
filtrée et archivage; les ressources de démonstration ont été nettoyées.
