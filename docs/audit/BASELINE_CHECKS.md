# Référence des vérifications — Sprint 0

Date : 26 novembre 2026. Hôte : Darwin arm64. Aucun appel IA payant, aucune
installation de paquet, aucun changement de configuration locale secrète.

## Versions observées

| Outil | Version / état |
| --- | --- |
| `python3 --version` | Python 3.14.3 système |
| `.venv/bin/python --version` | Python 3.13.12, interpréteur utilisé pour les tests |
| `.python-version` | 3.13 |
| `uv --version` | 0.10.10 |
| `node --version` | v24.15.0 |
| `npm --version` | 11.12.1 |
| `docker --version` | 29.4.0 |
| `docker compose version` | v5.1.2 |
| `docker info --format '{{.ServerVersion}}'` | Moteur 29.4.0 accessible après autorisation du socket |
| `tesseract`, `pdftoppm` | Absents du PATH |
| pytest | Absent du venv |

Les versions sont observées localement ; il ne s'agit pas d'une recommandation de versions.

## Vérifications exécutées

| Vérification | Résultat | Limite |
| --- | --- | --- |
| Branche et working tree initiaux | DigiFlow-V1-, propre | HEAD conservé ; aucun commit/push |
| AST des sources Python applicatives | 37 fichiers, aucune erreur | Syntaxe seulement, pas validation de tous les imports |
| `node --check frontend/src/services/api.js` | Réussi | Syntaxe JS seulement |
| `node --check frontend/vite.config.js` | Réussi | Pas de démarrage Vite |
| Parsing Babel des 7 JS/JSX de frontend/src | Réussi avec le parseur déjà installé | Pas de bundling, de test navigateur ou de vérification de résolution complète des imports |
| `npm run build` depuis frontend | Échec, code 127 : `vite: command not found` | Lien .bin/vite invalide ; compilation non commencée |
| `docker compose config --quiet` | Réussi, avertissement version obsolète | Aucune construction ni démarrage de service |
| `docker compose config --services` | minio, postgres | Confirme l'absence backend/frontend dans Compose |
| `docker info` | Réussi après autorisation | Première tentative sandbox refusée ; ce n'était pas la preuve d'un moteur arrêté |
| `uv pip check --python .venv/bin/python` | 160 paquets vérifiés, compatibles | Première tentative bloquée par le cache uv hors sandbox, puis autorisée ; aucune installation |
| Comparaison des 33 contraintes pyproject avec paquets installés | Toutes satisfaites | Ne vérifie pas toutes les intégrations |
| Parsing TOML/JSON et cohérence des dépendances racine des lockfiles | Réussi | Pas de résolution réseau ou nouvelle installation ; uv.lock : 183 entrées, npm frontend : 138 |
| Scan des secrets dans les textes suivis | Pas de signature de clé API/privée ; valeurs de développement dans 3 fichiers | Scan heuristique, pas audit de tout l'historique/binaire ; voir INITIAL_AUDIT |
| Fixtures | 24 lisibles ; archive 20 entrées CRC OK | Pas certification métier, OCR visuel ou validation de licence |

## Tests existants exécutés sans réseau

Le runner [scripts/check_baseline.py](../../scripts/check_baseline.py) sélectionne
des fonctions existantes, désactive le chargement dotenv, remplace DATABASE_URL par
une valeur fictive, retire les clés OpenAI du processus et interdit `socket.connect`
dans le processus Python. Les fichiers produits sont écrits dans un temporaire.
Les tests n'utilisent pas de faux LLM pour faire passer une intégration réelle.

```sh
.venv/bin/python scripts/check_baseline.py
```

| Test existant | Résultat constaté | Ce qui est réellement vérifié |
| --- | --- | --- |
| `test_ingestion.py::test_pdf` | Réussi | PDF synthétique avec texte et au moins un fragment |
| `test_ingestion.py::test_excel` | Réussi | Classeur synthétique, type BOQ et présence d'un tableau |
| `test_ingestion.py::test_image` | Réussi avec repli | Type image et objet retourné ; le log signale l'absence de Tesseract ; aucune preuve de qualité OCR |
| `test_ingestion.py::test_standard` | Réussi | Norme synthétique reconnue, extraction de métadonnées |
| `test_ocr.py::test_ocr` | Échec | Tesseract non installé ou absent du PATH |
| `test_docx.py::test_docx_generation` | Réussi | Création puis réouverture du DOCX et vérification du titre de test |

Bilan : **5 fonctions réussies, 1 échouée**, dont un succès image dégradé. Le runner
doit sortir avec **code 1** dans cet environnement à cause de l'OCR. Les anciens scripts
capturent souvent les exceptions et retournent False sans code de sortie d'échec ; le
runner rend ce résultat visible au shell. Il ne remplace pas une future suite de régression.

## Contrôles volontairement non exécutés

| Contrôle | Motif |
| --- | --- |
| `test_ingestion.py::test_datasheet` | Appelle le LLM et tente une écriture catalogue ; pas un test sans effets externes |
| `test_llm.py`, `test_parallel.py` | Appels LLM ; le test « parallèle » utilise en outre invoke synchrone dans les coroutines |
| `test_match_only.py` | Requiert API locale et matching LLM |
| `test_any_files.py`, `test_with_your_image` | Interactifs ; peuvent déclencher IA/persistance selon fichiers |
| pytest global | Runner absent et découverte actuelle non isolée des appels IA/interactions |
| API complète / watcher / scripts d'indexation | Mutations MinIO/PostgreSQL/Chroma et embeddings potentiellement payants |
| Installation propre `uv sync`, `npm ci` | Non requise pour établir l'état initial ; modifierait les dépendances locales ; à effectuer au Sprint 1 dans un environnement propre |
| Build Docker / exécution Linux | Pas d'image construite ni de services démarrés ; disponibilité de wheels inspectée uniquement |
| Tests navigateur | Frontend non démarré ; build bloqué avant compilation |
| Benchmark IA / qualité et temps de traitement | Pas de jeu annoté ni de protocole défini ; aucune métrique inventée |

## Contrôles d'hygiène finaux exécutés

- 23 cas `git check-ignore --no-index` : tous conformes (incluant exception `.env.example`,
  conservation de fixtures et lockfiles).
- 2 686 suppressions d'index exactement conformes au manifeste ; SHA-256 de 2 674 fichiers
  et cibles de 12 liens inchangés sur disque.
- SHA-256 des 24 fixtures inchangés après nettoyage.
- HEAD et références Git identiques avant/après ; branche toujours DigiFlow-V1-.
- Liens Markdown locaux vérifiés, aucune cible manquante.
- Syntaxe du runner ajoutée au contrôle, aucune erreur.
- `git diff --check` et `git diff --cached --check` réussis.

Le statut final et la liste des livrables figurent dans
[PROJECT_STATUS.md](../PROJECT_STATUS.md).
