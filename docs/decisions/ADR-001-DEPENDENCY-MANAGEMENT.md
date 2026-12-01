# ADR-001 — Gestion des dépendances Python

Statut : **accepté pour Sprint 1 / Task 01**
Date : 2026-11-26
Décideur / preuve : instruction utilisateur Sprint 1 / Task 01
Exigences : ENG-01, ENG-02, ENG-03, ENG-05

## Contexte

Le dépôt contenait deux `pyproject.toml` identiques, un `uv.lock` racine et un
`backend/requirements.txt` avec des versions anciennes et des dépendances absentes
du code actuel. Le code actif utilise FastAPI, LangChain, Chroma, SQLAlchemy, MinIO,
les ingestors documentaires et `pydantic-settings`. Les dépendances installées du
venv satisfaisaient les contraintes du pyproject au début de la tâche, mais pytest
était absent.

Le projet doit rester en Python 3.13 pendant la fondation et éviter une mise à niveau
générale non justifiée. La portabilité macOS ARM/Linux et une installation répétable
sont prioritaires.

## Options examinées

1. Conserver `backend/requirements.txt` comme source principale.
2. Conserver deux sources `pyproject.toml` et choisir selon le répertoire lancé.
3. Utiliser le `pyproject.toml` racine avec `uv.lock` comme source de référence, et
   conserver temporairement le fichier backend pour les contextes de build historiques.

## Décision

L'option 3 est retenue. Le `pyproject.toml` racine décrit les dépendances directes
de l'application, dont `pydantic-settings`. `uv.lock` est le lockfile de résolution.
Les environnements doivent utiliser `uv sync --locked` puis `uv pip check`.
Le groupe pytest n'est pas ajouté sans résolution réseau ; les tests Sprint 0/Sprint 1
restent exécutables sans pytest via le runner ciblé.

`backend/requirements.txt` est explicitement historique et ne doit pas être utilisé
pour une installation reproductible. `backend/pyproject.toml` est également transitoire
pour les outils historiques ayant `backend/` comme contexte. Le Dockerfile backend
utilise désormais le contexte racine, `pyproject.toml` et `uv.lock`; il n'installe
plus depuis le manifeste backend. La suppression physique du duplicat reste une
étape de packaging séparée.

## Configuration de la décision

- Python 3.13 reste la contrainte provisoire.
- Aucun downgrade/upgrade général de bibliothèque n'est fait.
- Les lockfiles npm et uv restent versionnés ; `node_modules` est ignoré.
- Les tests offline ne chargent pas de secrets ni de réseau.
- Une nouvelle dépendance doit être ajoutée à la source racine, verrouillée et justifiée.

## Conséquences

La reproduction est plus claire, mais la suppression physique de la copie backend
reste à traiter avec les outils locaux qui la référencent. Les plateformes Linux
doivent être testées en CI ou environnement disponible;
la présence de wheels ne suffit pas comme preuve.

Le lockfile a été vérifié avec `uv lock --check`, puis `uv sync --locked` et
`uv pip check` ont confirmé 160 paquets compatibles.

## Validation et retour arrière

Validation : `uv lock` puis `uv sync --locked` dans un environnement réseau autorisé,
`uv pip check`, installation propre et vérification des imports actifs. Retour arrière :
retirer la dépendance directe et restaurer le lockfile précédent, sans réécrire l'historique.
