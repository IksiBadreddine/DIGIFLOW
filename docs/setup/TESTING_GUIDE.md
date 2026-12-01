# DIGIFLOW — Testing Guide

```sh
uv sync --locked --group dev
uv run ruff check backend/app backend/tests/unit backend/tests/test_backend_foundation.py
uv run ruff format --check backend/app backend/tests/unit backend/tests/test_backend_foundation.py
uv run pytest backend/tests -m 'not integration and not evaluation' --cov=backend/app --cov-report=term-missing
```

Le seuil initial est 60 %; la dernière mesure de `backend/app` est 78,19 %. Les
tests historiques interactifs sont exclus de la collecte automatique.

Les tests d'intégration utilisent uniquement `digiflow_test` et un bucket
`digiflow-test-*`; les commandes sont dans `DEVELOPMENT_SETUP.md`. Aucun secret de
production ni appel LLM n'est utilisé par CI. Avant un commit, exécuter aussi les
12 contrôles de référence, le build frontend et `git diff --check`.
