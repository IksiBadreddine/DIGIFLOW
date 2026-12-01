# Guide de développement — DIGIFLOW

Ce guide décrit l'état Sprint 1 / Task 01. Il ne prétend pas lancer le parcours
complet sans PostgreSQL, MinIO et une configuration IA appropriée.

## Prérequis vérifiés ou attendus

- macOS Apple Silicon ou Linux compatible.
- Python 3.13 (`.python-version`).
- `uv` récent.
- Node/npm compatibles avec le lockfile frontend.
- Docker Engine et Docker Compose si PostgreSQL/MinIO sont utilisés.
- Tesseract et le pack de langue française pour l'OCR d'images ; Poppler est
  recommandé si des outils PDF l'utilisent.

Les versions observées et les limites de l'hôte sont dans
[`docs/audit/BASELINE_CHECKS.md`](../audit/BASELINE_CHECKS.md). Les installations
système ne sont pas effectuées par ce dépôt.

## Installation Python propre

La source de vérité est le `pyproject.toml` racine et le `uv.lock` racine.
`backend/pyproject.toml` est conservé provisoirement pour les outils dont le contexte
de build est `backend/`, mais sa liste est une copie historique ; ne la modifiez pas
pour une nouvelle dépendance sans mettre à jour la racine et le lockfile.

```sh
uv python pin 3.13
uv sync --locked
uv pip check --python .venv/bin/python
```

`uv lock --check`, `uv sync --locked` et `uv pip check` ont été validés sur macOS
avec 160 paquets compatibles. Ne contournez pas `--locked` dans CI.

## Configuration locale

```sh
cp .env.example backend/.env
```

Remplacez les valeurs fictives dans `backend/.env` sans les committer. Les variables
sont chargées avant la création des clients et moteurs. Un fournisseur OpenAI exige
une clé lorsqu'il est effectivement utilisé ; Ollama ne l'exige pas pour le LLM.
Les embeddings OpenAI ont leur propre validation. MinIO exige ses deux identifiants
au moment où `StorageService` est créé.

Pour une exécution depuis la racine, vérifiez que `DATABASE_URL`, les variables MinIO
et les chemins correspondent au répertoire backend. Le code résout les chemins relatifs
par rapport à `backend/`; les commandes ci-dessous lancent donc le serveur depuis ce dossier.

## Services locaux

Compose expose actuellement PostgreSQL et MinIO uniquement. Les secrets sont injectés
par l'environnement ou un `.env` racine utilisé par Compose :

```sh
POSTGRES_PASSWORD='local-only-change-me' \
MINIO_ROOT_USER='local-minio-user' \
MINIO_ROOT_PASSWORD='local-only-change-me' \
docker compose config --quiet
docker compose up -d postgres minio
```

En pratique, placez ces valeurs dans un fichier `.env` local ignoré par Git, puis
vérifiez la configuration sans afficher ce fichier. Les valeurs du `.env.example`
servent au backend et sont fictives ; elles ne sont pas automatiquement injectées
dans Compose.

## Backend

```sh
cd backend
PYTHONPATH=. ../.venv/bin/python -m uvicorn main:app --reload --port 8000
```

Nouvelle fondation, depuis la racine :

```sh
PYTHONPATH=backend .venv/bin/python -m uvicorn app.main:app --reload --port 8000
```

Routes : `/api/v1/health/live`, `/api/v1/health/ready` et
`/api/v1/documents/extract` (PDF textuel limité). `backend/main.py` reste le point
d'entrée historique et ses routes ne sont pas modifiées.

## Migrations et intégration

Alembic utilise `alembic.ini` et `backend/alembic/`. Sur une base PostgreSQL isolée
uniquement :

```sh
export TEST_POSTGRES_DB=digiflow_test
export TEST_DATABASE_URL="postgresql://${POSTGRES_USER}:${POSTGRES_PASSWORD}@localhost:${POSTGRES_PORT:-5432}/${TEST_POSTGRES_DB}"
./scripts/create_test_database.sh
ALEMBIC_DATABASE_URL="$TEST_DATABASE_URL" uv run alembic history
ALEMBIC_DATABASE_URL="$TEST_DATABASE_URL" uv run alembic upgrade head
ALEMBIC_DATABASE_URL="$TEST_DATABASE_URL" uv run alembic current
ALEMBIC_DATABASE_URL="$TEST_DATABASE_URL" uv run alembic downgrade base
ALEMBIC_DATABASE_URL="$TEST_DATABASE_URL" uv run alembic upgrade head
```

Les tests PostgreSQL/MinIO sont opt-in et ne doivent jamais recevoir l'URL de la base
historique :

```sh
DIGIFLOW_INTEGRATION=1 TEST_DATABASE_URL="$TEST_DATABASE_URL" \
MINIO_TEST_BUCKET="digiflow-test-$USER" PYTHONPATH=backend \
uv run --with pytest pytest backend/tests/integration -m integration -q
```

Extraction depuis le conteneur backend avec un PDF de démonstration existant :

```sh
curl -fsS -X POST http://localhost:${BACKEND_PORT:-8000}/api/v1/documents/extract \
  -F "file=@backend/data/knowledge_base/documents_techniques/01_cahier_des_charges_client.pdf;type=application/pdf"
```

Les volumes Docker ne doivent pas être supprimés avec `down -v`.

Health et documentation : `http://localhost:8000/api/v1/health/live` et `/docs`.
Le démarrage crée le watcher MinIO ; il ne réindexe pas automatiquement les objets
déjà présents. Lancez un script d'indexation seulement après avoir vérifié la cible,
les credentials et l'idempotence attendue.

## Frontend

Dans un environnement avec réseau/registre disponible :

```sh
cd frontend
npm ci
npm run build
npm run dev
```

`npm ci` doit être utilisé avec `frontend/package-lock.json`. Ne copiez pas un
`node_modules` d'une autre architecture. Dans l'environnement audité, `npm ci`
était bloqué par un paquet non présent dans le cache local (`postcss`) ; le build
Vite n'a donc pas été déclaré réussi. La copie locale historique des dépendances
a été restaurée après cette tentative.

## Vérifications offline

```sh
PYTHONPATH=backend .venv/bin/python scripts/check_baseline.py
```

Le runner interdit les connexions réseau et n'appelle pas l'IA. Il exécute les tests
PDF/Excel/image/norme/DOCX et le contrat de configuration. Le test OCR échoue si
Tesseract n'est pas installé ; un test image en repli ne prouve jamais l'OCR.

Les tests LLM, matching HTTP, watcher, indexation et fichiers interactifs sont
volontairement séparés : ils peuvent appeler des services, écrire des données ou
engager un coût. Voir l'audit avant de les lancer.

## Installation système macOS ARM — commandes à exécuter par l'utilisateur

Le dépôt ne lance aucune installation système. Avec Homebrew déjà installé, les
commandes généralement adaptées sont :

```sh
brew install tesseract-lang poppler
tesseract --version
tesseract --list-langs
pdftoppm -v
```

Vérifiez que `fra` apparaît dans les langues Tesseract. Si l'entreprise impose un
gestionnaire différent, utilisez sa procédure approuvée. Une image Docker Debian
prévoit `tesseract-ocr`, `tesseract-ocr-fra` et `poppler-utils`, mais sa construction
reste à valider dans une tâche de packaging.

## Dépannage courant

- **Clé OpenAI manquante** : choisir Ollama pour le LLM, ou définir la clé dans le
  fichier local ; une clé est toujours nécessaire si les embeddings restent OpenAI.
- **Erreur MinIO credentials** : définir `MINIO_ACCESS_KEY` et `MINIO_SECRET_KEY`,
  puis vérifier que leurs équivalents Compose correspondent.
- **`vite: command not found`** : ne pas réparer le lien manuellement ; supprimer
  l'installation locale puis relancer `npm ci` avec accès au registre et le lockfile.
- **`uv sync --locked` bloqué** : vérifier réseau/cache et la cohérence de `uv.lock`;
  ne pas contourner `--locked`
  avec une autre version de Python sans décision.
- **OCR absent** : installer Tesseract et `fra` selon la politique de la machine ;
  ne pas interpréter le texte de repli comme une extraction réussie.
