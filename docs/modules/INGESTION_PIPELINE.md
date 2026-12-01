# Persistent Ingestion Pipeline

## Périmètre

Le pipeline S2-T05-C transforme une version précise de Document Library en un
résultat d'extraction persistant. Il réutilise `DocumentExtractor` (Docling local,
avec fallback legacy contrôlé), sans LLM, embeddings, téléchargement de modèles ou
appel distant.

Le document original reste dans MinIO et n'est jamais supprimé par un échec
d'extraction.

## Architecture

- PostgreSQL contient la file, les tentatives, les runs, les fragments et les
  références d'artefacts.
- MinIO contient le JSON normalisé complet et les artefacts volumineux.
- `PostgresJobQueue` réclame les tâches avec `FOR UPDATE SKIP LOCKED`.
- `IngestionWorker` ouvre des transactions courtes : la transaction de réclamation
  est terminée avant le téléchargement et l'extraction.
- La factory d'extraction reste la seule porte d'accès au moteur Docling.

Tables additives de la migration `f2_persistent_ingestion` :
`ingestion_jobs`, `ingestion_attempts`, `extraction_runs`, `document_fragments` et
`extraction_artifacts`. Une table `document_fragments` préexistante est enrichie
sans suppression de ses colonnes historiques.

## Cycle de vie

`queued` → `running` → `completed` ou `completed_with_warnings`.
Les erreurs transitoires passent par `retry_scheduled`; les erreurs permanentes ou
le dépassement de tentatives passent à `failed`. Une annulation contrôlée produit
`cancelled`.

Le worker possède un lease et un token. Un ancien worker dont le lease a expiré ne
peut pas publier son résultat. Le système garantit une publication idempotente et
des compensations MinIO en cas d'échec SQL, mais ne revendique pas exactly-once.

## API

- `POST /api/v1/ingestion/jobs` — enfile une version, HTTP 202.
- `GET /api/v1/ingestion/jobs` — liste et filtre les jobs.
- `GET /api/v1/ingestion/jobs/{id}` — état du job.
- `POST /api/v1/ingestion/jobs/{id}/retry` — relance volontaire.
- `POST /api/v1/ingestion/jobs/{id}/cancel` — demande d'annulation.
- `GET /api/v1/ingestion/jobs/{id}/result` — run publié.
- `GET /api/v1/ingestion/jobs/{id}/fragments` — fragments structurés.
- `GET /api/v1/ingestion/jobs/{id}/artifacts` — références MinIO.

`POST /api/v1/documents/extract` reste synchrone et inchangé. L'enqueue automatique
après upload est désactivé par défaut et s'active avec `INGESTION_AUTO_ENQUEUE=true`;
il ne bloque pas la réponse d'upload.

## Démarrage du worker

Depuis la racine du projet, après migration et configuration explicite de la base
de test ou de développement :

```bash
uv run python -m app.ingestion_worker --once
uv run python -m app.ingestion_worker --worker-id macstudio-1
```

`SIGTERM` et `SIGINT` demandent un arrêt propre. La concurrence vaut 1 par défaut.
Les paramètres de lease, backoff, tentatives, polling et préfixe MinIO sont
centralisés dans `backend/config/settings.py`.

## Limites opérationnelles

- Aucun pourcentage de progression n'est inventé : Docling n'en fournit pas de
  mesurable au niveau du contrat.
- L'extraction est locale et peut consommer plusieurs gigaoctets de mémoire CPU.
- MPS est configurable sur macOS natif; sa disponibilité n'est pas supposée dans
  Docker.
- La cohérence PostgreSQL/MinIO repose sur compensation et publication tardive; une
  panne simultanée de compensation doit être surveillée et réconciliée.
- La persistance ne lance pas encore l'indexation ni les jobs de recherche.
