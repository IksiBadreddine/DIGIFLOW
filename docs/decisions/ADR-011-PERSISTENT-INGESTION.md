# ADR-011 — File PostgreSQL et worker Python pour l'ingestion persistante

Statut : **accepté pour S2-T05-C**  
Date : 2026-11-28  
Décideur / preuve : validation S2-T05-C et tests PostgreSQL/MinIO isolés

## Contexte

S2-T05-B fournit un contrat d'extraction local et normalisé, mais ne persiste pas
les résultats et ne permet pas la reprise d'un traitement interrompu. Le déploiement
cible un Mac Studio local et doit éviter l'ajout prématuré d'un broker distribué.

## Décision

Utiliser PostgreSQL comme file durable et un worker Python indépendant de FastAPI.
La réclamation emploie `FOR UPDATE SKIP LOCKED`, avec transactions courtes, lease,
heartbeat, token de possession et reprise après expiration. Le worker appelle
`ExtractorFactory`, publie d'abord l'artefact JSON dans MinIO, puis persiste le run,
les fragments et la référence d'artefact dans une transaction protégée par le token.

Les erreurs transitoires sont replanifiées avec backoff; les erreurs permanentes
passent à `failed`. Les résultats historiques restent conservés. Une re-exécution
exactly-once n'est pas promise.

## Alternatives écartées

- Celery, Redis, RabbitMQ et Airflow : infrastructure supplémentaire non nécessaire
  pour le déploiement local actuel.
- Une transaction PostgreSQL ouverte pendant Docling : elle bloquerait les ressources
  et ne protège pas contre un worker abandonné.
- Une publication SQL avant MinIO : elle créerait des références sans objet durable.

## Conséquences

- PostgreSQL devient une dépendance opérationnelle du worker.
- PostgreSQL et MinIO peuvent encore subir une panne simultanée; la compensation et
  la réconciliation restent nécessaires.
- Les fragments structurés conservent pages, coordonnées, tableaux et provenance.
- L'indexation, la recherche et les jobs asynchrones métier restent hors périmètre.
