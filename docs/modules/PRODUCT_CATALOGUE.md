# Product Catalogue

Le catalogue décrit des produits rattachés à un fabricant sans constituer un
référentiel exhaustif. Les données de démonstration utilisent des codes `DEMO_*` et
des produits explicitement fictifs.

## Modèle

- `Product` : référence normalisée par fabricant, nom, catégorie, statut et dates.
- `ProductCategory` : code extensible et domaines ICT/ELV.
- `AttributeDefinition` : code, type (`integer`, `decimal`, `boolean`, `string`,
  `enum`, `list`), unité, valeurs autorisées et caractère obligatoire.
- `ProductSpecification` : valeur typée ou état `unknown`, avec distinction des
  valeurs `0`, `false` et chaîne vide.
- `ProductDocument` : lien vers une version de Document Library.
- `SpecificationEvidence` : page, localisation et extrait facultatifs.

Les spécifications relationnelles sont la source de vérité. `products.extra_data` est
un point d'extension JSONB-compatible pour des données brutes complémentaires; il ne
remplace pas les définitions ni les preuves.

## API

- `POST/GET /api/v1/products`
- `GET/PATCH /api/v1/products/{id}`
- `POST /api/v1/products/{id}/archive`
- `GET /api/v1/manufacturers/{id}/products`
- `POST/GET /api/v1/product-categories`
- `GET/PATCH /api/v1/product-categories/{id}`
- `POST /api/v1/product-categories/{id}/archive`
- `POST/GET /api/v1/attribute-definitions`
- `GET/PATCH /api/v1/attribute-definitions/{id}`
- `POST/PATCH /api/v1/products/{id}/specifications/{definition_id|specification_id}`
- `GET /api/v1/products/{id}/specifications`
- `POST/GET /api/v1/products/{id}/documents`
- `POST /api/v1/products/{id}/specifications/{specification_id}/evidence`

Les listes prennent en charge pagination, recherche, fabricant, catégorie, domaine
et statut. Les références concurrentes sont protégées par une contrainte PostgreSQL
sur `(manufacturer_id, normalized_reference)`.

## Validation

La migration `d7_product_catalogue` a été appliquée puis testée par downgrade/upgrade
sur `digiflow_test`. Les tests unitaires et intégration couvrent les trois catégories
fictives switch/caméra IP/onduleur, les types et unités, les inconnues, collisions,
associations documentaires, preuves, audit, archivage et concurrence. Aucun scraping,
appel LLM ou produit réel n'est utilisé.
