# Standards Library

Standards Library conserve des références normatives et leur historique sans déduire
qu'une norme est applicable ou obligatoire. Elle ne contient ni moteur de conformité,
ni contenu normatif généré.

## Modèle

- `Standard` : référence normalisée, titre, organisme, domaines et statut d'archivage.
- `StandardEdition` : référence d'édition, date de publication, statut (`published`,
  `replaced`, `withdrawn`, `unknown`) et édition remplacée facultative.
- `StandardClause` : numéro, titre, contenu autorisé, parent et édition.
- `StandardDocument` : association entre une édition et une version précise de
  Document Library.
- `ClauseEvidence` : page, localisation et extrait d'une version documentaire.
- `ClauseReference` : cible interne résolue, norme cible ou référence externe non
  résolue.

## API

- `POST/GET /api/v1/standards`
- `GET/PATCH /api/v1/standards/{id}`
- `POST /api/v1/standards/{id}/archive`
- `POST/GET /api/v1/standards/{id}/editions`
- `GET/PATCH /api/v1/standards/editions/{id}`
- `POST/GET /api/v1/standards/editions/{id}/clauses`
- `POST/GET /api/v1/standards/editions/{id}/documents`
- `GET/PATCH /api/v1/standards/clauses/{id}`
- `POST/GET /api/v1/standards/clauses/{id}/evidence`
- `POST/GET /api/v1/standards/clauses/{id}/references`

Les listes de normes prennent en charge statut, domaine, recherche, pagination; les
clauses prennent en charge recherche et pagination.

## Validation

La migration `e8_standards_library` a été appliquée, rétrogradée puis réappliquée
sur `digiflow_test`. Les tests couvrent normalisation, doublons, éditions, hiérarchie
et cycles, références résolues/non résolues, preuves versionnées, archivage,
historique, audit et concurrence. Les scénarios utilisent uniquement des données
fictives et un PDF local autorisé.
