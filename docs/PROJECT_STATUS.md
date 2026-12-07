# État réel du projet

Dernière mise à jour : **28 novembre 2026**.
Branche : **DigiFlow-V1-**.
HEAD de départ : `8afe08dedc2236811de30200a1c5f3884949a79d`.

## Sprint 2 / Task 05-A — Document Extraction Benchmark

Les contraintes officielles de données et de déploiement sont désormais intégrées
dans les instructions, la vision, les exigences et l'architecture : données de
développement fictives/synthétiques/publiques autorisées uniquement, séparation
stricte des environnements, déploiement initial sur Mac Studio local, base de
production vide, alimentation ultérieure par interface graphique, validation humaine
des connaissances et préférence pour une IA locale. Aucun choix de modèle définitif
n'est validé.

L'audit du pipeline historique confirme les responsabilités suivantes : PyPDF2 extrait
le texte PDF page par page sans coordonnées, `python-docx` extrait paragraphes/tableaux,
`pandas`/`openpyxl` lit les feuilles Excel, Pillow charge les images et pytesseract
appelle Tesseract pour l'OCR. Le pipeline historique contient aussi des heuristiques
de détection de datasheets/normes et un chemin LLM optionnel ; ce chemin n'est pas
utilisé par le benchmark. `camelot-py`, `pdfplumber`, `pdf2image` et `easyocr` sont
présents dans les dépendances mais aucun n'est appelé par ces ingestors actifs.
PyMuPDF n'est pas installé et n'est pas appelé par le pipeline actif.

Un corpus synthétique de 10 fixtures (PDF natif, deux colonnes, tableaux et cellules
fusionnées, scan, schéma, PDF de 40 pages, DOCX, XLSX, PNG) est généré par
`experiments/document_extraction/scripts/generate_corpus.py`. Le pipeline historique
a été exécuté sur 10 fichiers, à froid et à chaud (20 cas), plus un PDF invalide :
20 succès et 1 échec attendu (`PdfReadError`). Les résultats détaillés sont dans
`experiments/document_extraction/results/historical.json` et les versions/licences
dans `environment.json`.

L'environnement uv expérimental est isolé dans `experiments/document_extraction/` et
son lockfile résout Docling 2.60.0 sous Python 3.13 après correction de la contrainte
Pillow (`<12`). Le ralentissement initial provenait des téléchargements de gros
artefacts, pas d'un processus uv ou d'un verrou persistant : aucun processus actif,
cache uv de 12 Go, 197 Go libres, PyPI HTTP 200 et Hugging Face HTTP 307. `uv sync
--locked -v` termine avec 123 paquets résolus et 101 contrôlés; les extensions
Docling/torch sont Mach-O arm64.

Les modèles officiels Heron, TableFormer et RapidOCR ont été préchargés dans
`experiments/document_extraction/models` (588,23 MB). Docling CPU a traité 20 cas
sur 20 et rejeté le PDF invalide avec `ConversionError`; cold 18,154315 s, hot
14,286548 s, RSS maximale 4 963,438 MB. MPS a également traité 20 cas sur 20;
cold 14,191698 s, hot 11,528137 s, RSS maximale 1 261,688 MB. Le smoke test
offline CPU a réussi avec `HF_HUB_OFFLINE=1`, `enable_remote_services=False` et
`artifacts_path=models`. Les tableaux normaux sont structurés et exacts; les
cellules fusionnées conservent les valeurs mais fusionnent l'en-tête `Quantity Unit`.
Le choix final du moteur restait ouvert au terme de S2-T05-A ; cette section ne
décrivait pas encore l'intégration réalisée dans S2-T05-B.

## Sprint 2 / Task 05-B — Document Extraction Engine

Docling 2.60.0 est intégré comme moteur principal derrière le contrat indépendant
`backend/app/ai/extraction/`. `DocumentExtractor`, `DoclingExtractor`,
`LegacyExtractor`, `ExtractorFactory` et les schémas Pydantic normalisés isolent les
modules métier des objets Docling. L'adaptateur utilise l'environnement uv local,
`artifacts_path`, `HF_HUB_OFFLINE=1` et les services distants désactivés ; aucun
téléchargement silencieux n'est autorisé. MPS est configurable, avec repli CPU
contrôlé et journalisé. Le pipeline legacy reste disponible pour régression/fallback.

Le contrat conserve texte, hiérarchie, pages, bounding boxes, tableaux/cellules,
images, hash source, provenance, version moteur/modèles, états de disponibilité,
avertissements et erreurs. La persistance des fragments et les jobs asynchrones ne
sont pas ajoutés.

Tests exécutés : 15 tests unitaires extraction réussis, couverture du nouveau
périmètre **83,50 %** (`term-missing`), smoke API réel réussi et 1 test d'intégration
Document Library PostgreSQL/MinIO isolé réussi avec `digiflow_test` et un bucket
`digiflow-test-extraction-engine`. Le test d'intégration est opt-in et est ignoré
sans ces variables explicites. L'ADR-010 formalise la décision Docling et sa réserve
de licence RapidOCR.

## Sprint 2 / Task 05-C — Persistent Ingestion Pipeline

La migration additive `f2_persistent_ingestion` ajoute la file PostgreSQL,
`ingestion_attempts`, `extraction_runs`, les fragments structurés et les références
d'artefacts MinIO. Une table `document_fragments` historique déjà présente dans
`digiflow_test` a été inspectée puis enrichie sans suppression de données ni de
colonnes existantes. Le worker Python indépendant utilise `FOR UPDATE SKIP LOCKED`,
transactions courtes, lease/heartbeat, token anti-écriture tardive, retry backoff,
annulation et compensation MinIO. Exactly-once n'est pas revendiqué.

Routes ajoutées : `POST/GET /api/v1/ingestion/jobs`, consultation d'un job, retry,
annulation, résultat, fragments et artefacts. L'enqueue automatique après upload est
désactivé par défaut (`INGESTION_AUTO_ENQUEUE=false`).

Validation réelle : cycle Alembic upgrade/downgrade/nouvel upgrade réussi sur
`digiflow_ingestion_test`; migration appliquée à `digiflow_test` avec version
`f2_persistent_ingestion`; **11 tests unitaires** du module réussis avec **80,75 %**
de couverture (`term-missing`); test d'intégration PostgreSQL/MinIO et Docling local
réussi (**2/2**). La suite backend hors intégration passe à **73 réussis / 9
désélectionnés**. Les 12 contrôles de référence, Ruff, `uv lock --check`, `uv pip
check` et `git diff --check` passent.

La persistance de fragments est livrée, mais l'indexation et les jobs de recherche
restent hors périmètre. La cohérence PostgreSQL/MinIO repose sur compensation et
réconciliation opérationnelle en cas de panne simultanée.

## Sprint 1 / Task 01 — Environment & Configuration Foundation

La configuration typée est centralisée dans `backend/config/settings.py` et chargée
avant les imports de services. Base de données, MinIO, LLM, embeddings, chemins,
OCR et limites d'ingestion utilisent désormais cette source. Les validations des
clés OpenAI/embeddings et des identifiants MinIO sont conditionnelles et explicites.

Les tests ciblés de configuration, l'interpolation des secrets Compose, `.env.example`,
le guide de démarrage et ADR-001 sont ajoutés. Le `pyproject.toml` racine est la
source de dépendances et `uv.lock` le lockfile. Le Dockerfile backend utilise ce
couple depuis le contexte racine.

Vérification finale : 12 contrôles ciblés passent, dont le vrai OCR Tesseract; `uv sync
--locked`, `uv pip check`, `npm ci` et `npm run build` passent. Les artefacts locaux
préexistants restent préservés.

## Sprint 1 / Task 02 — Architecture & migration

La cible est documentée comme un monolithe modulaire avec workers indépendants,
sans reconstruction du backend ni installation de technologies candidates. Les
documents `docs/architecture/` couvrent couches, frontières, données, pipelines IA,
migration et évaluation. ADR-002 à ADR-008 distinguent propositions, alternatives,
risques et preuves attendues; aucune décision candidate n'est déclarée adoptée.

## Sprint 1 / Task 03 — Backend Foundation

Fondation implémentée dans `backend/app/` : factory FastAPI, erreurs JSON,
middleware de requête corrélée, health checks versionnés, sessions SQLAlchemy lazy
et premier flux PDF documentaire. `/api/v1/documents/extract` valide un PDF,
réutilise `DocumentProcessor`, retourne texte/chunks/métadonnées et nettoie le
temporaire. Le point d'entrée historique reste actif; aucun client LLM ou service
externe n'est initialisé automatiquement par la nouvelle application.

## Sprint 1 / Task 04 — Infrastructure & persistence

Compose inclut maintenant le nouveau backend, PostgreSQL et MinIO sur un réseau
interne, avec ports configurables, volumes, secrets externes, dépendances et health
checks. Le Dockerfile backend utilise le lock racine, Tesseract, un utilisateur non
root et `app.main`. Un adaptateur MinIO privé avec validation de clés et checksum est
ajouté. La configuration Alembic et son ADR sont préparés sans toucher à la base
historique.

Limites d'exécution : le socket Docker est inaccessible dans cet environnement et
Alembic n'est pas présent dans le cache Python; le build Docker, les conteneurs,
les migrations réelles et les tests PostgreSQL/MinIO doivent être exécutés dans un
environnement local autorisé. Le lockfile n'a pas été modifié pour ne pas rendre
`uv sync --locked` incohérent sans téléchargement vérifiable.

Validation finale : build backend réussi, PostgreSQL/MinIO/backend démarrés et
healthy; `/api/v1/health/live` et `/api/v1/health/ready` répondent 200. Alembic
`d2d031f9b8ef` a été exécuté sur `digiflow_test` : 9 tables et leurs contraintes,
upgrade, downgrade et nouvel upgrade validés. Les tests PostgreSQL/MinIO réels
passent (2/2), et la persistance a été confirmée après redémarrage contrôlé des
services de test. L'extraction Docker d'un PDF réel retourne `completed`, 1 286
caractères et 2 chunks. Aucun volume historique n'a été supprimé.

## Sprint 1 / Task 05 — Testing & CI/CD

Ajout de pytest, pytest-cov et Ruff dans le groupe de développement verrouillé,
configuration stricte des marqueurs, exclusion des tests interactifs historiques,
tests unitaires MinIO, couverture et workflow GitHub Actions (qualité backend,
intégration PostgreSQL/MinIO, build frontend et build Docker). Résultat local :
16 tests unitaires passés, 2 tests d'intégration passés, couverture `backend/app`
à 78,19 %, Ruff check/format réussis.

Pytest 8.x est borné pour éviter l'incompatibilité connue du plugin AnyIO avec
Pytest 9; les avertissements restants proviennent des tests historiques et de
PyPDF2/SQLAlchemy legacy, hors nouveau backend.

## Sprint 2 / Task 01 — Document Library : tests automatisés

Les tests unitaires du service et le scénario REST reproductible ont été ajoutés
dans `backend/tests/unit/test_document_service.py` et
`backend/tests/integration/test_document_library.py`. Les tests unitaires couvrent
les formats supportés, validation, déduplication, versionnement, métadonnées,
téléchargement, archivage, rollback et compensation MinIO. L'intégration cible
explicitement `digiflow_test` et un bucket `digiflow-test-*`, puis nettoie ses objets.

Résultats exécutés : 11 tests unitaires passés, couverture du module documentaire
à **89,89 %** (`term-missing`); 3 tests d'intégration PostgreSQL/MinIO passés;
27 tests de non-régression passés et 3 désélectionnés, couverture `backend/app`
à **86,48 %**. Le filtre de domaine PostgreSQL a été corrigé pour fonctionner avec
la colonne JSON (`cast(..., Text)`), défaut révélé par l'intégration. Ruff check et
format check passent sur le code et les nouveaux tests. Des avertissements existants
(AnyIO/Pytest, SQLAlchemy legacy et connexions SQLite de fixture) restent sans échec.

## Sprint 2 / Task 02 — Manufacturers

Le module `backend/app/modules/manufacturers/` est implémenté avec modèles ORM,
schémas Pydantic, repository, service et routes. La migration additive
`c4e_manufacturers` étend la table `manufacturers` existante, crée
`manufacturer_aliases` avec unicité normalisée et ajoute `documents.manufacturer_id`
nullable avec `ON DELETE SET NULL`. Aucun catalogue de produits n'est inclus.

Les noms sont normalisés Unicode/casse/espaces; les collisions nom↔alias sont
refusées, les URL sont validées, les domaines réutilisent l'enum Document Library,
les fabricants sont archivés sans suppression et les événements d'audit sont
enregistrés. L'association documentaire et la liste des documents associés sont
exposées par API.

Validation exécutée sur `digiflow_test` et le bucket MinIO de test : 5 tests unitaires
Manufacturers réussis, couverture module **88,56 %** (`term-missing`), 4 tests
d'intégration réussis (REST Manufacturers, association Document Library, audit,
PostgreSQL/MinIO et concurrence d'unicité), et suite backend hors intégration
**32 réussis / 4 désélectionnés** avec couverture globale **85,78 %**. La migration
est à `c4e_manufacturers (head)` et `SELECT current_database()` a confirmé
`digiflow_test`.

Une démonstration HTTP réelle sur FastAPI local `127.0.0.1:8001` a confirmé les
statuts `201` création fabricant, `200` consultation, `200` modification, `201`
upload documentaire associé, `200` liste des documents, `200` recherche filtrée et
`200` archivage. Les ressources de démonstration ont ensuite été supprimées de
`digiflow_test` et du bucket MinIO de test.

## Sprint 2 / Task 03 — Product Catalogue

Le module `backend/app/modules/products/` est implémenté avec produits, catégories,
définitions d'attributs, spécifications typées, relations documentaires et preuves.
La migration additive `d7_product_catalogue` conserve la table `products` historique,
ajoute la référence normalisée, le cycle de vie et un point d'extension JSONB, puis
crée les cinq tables relationnelles du catalogue. Les valeurs relationnelles restent
la source de vérité; aucune donnée produit réelle n'est générée.

Les références sont uniques par fabricant après normalisation. Les types integer,
decimal, boolean, string, enum et list sont validés, les unités connues sont
normalisées, `unknown=true` est distinct de `0`, `false` et `null`, les catégories
incompatibles sont refusées et les preuves exigent une association documentaire.
L'archivage est logique et toutes les opérations écrivent un audit.

Validation réelle sur `digiflow_test` et MinIO de test : 9 tests unitaires Products
réussis, couverture du module **91,18 %** (`term-missing`) en unité et **91,42 %**
dans le lot mixte, 5 tests d'intégration
réussis (trois catégories fictives, CRUD, contraintes, types, preuves, recherche,
archivage et concurrence), suite backend hors intégration **41 réussis / 5
désélectionnés**, couverture globale **86,74 %**, 12 contrôles de référence réussis,
Ruff, lockfile, dépendances et `git diff --check` validés.

Les fixtures d'intégration réinitialisent explicitement les caches settings/engine
après le ciblage de la base et du bucket de test; le lot unité + intégration est
ainsi reproductible sans dépendre de l'ordre de collecte pytest.

La migration a été vérifiée sur `digiflow_test` avec le cycle downgrade vers
`c4e_manufacturers`, upgrade `d7_product_catalogue`, `current` et contrôle des cinq
nouvelles tables. La démonstration REST réelle sur `127.0.0.1:8001` a ensuite créé
un fabricant fictif et trois catégories (switch, caméra IP, onduleur), trois
définitions d'attributs et trois produits. Les créations ont répondu `201`, la
référence fabricant dupliquée `409`, les trois spécifications typées `201`, la
recherche/pagination et la liste fabricant `200`, l'upload du PDF Hikvision `201`,
l'association documentaire `201`, la preuve `201`, puis l'archivage et le filtre
archivé `200`. La persistance PostgreSQL (3 produits, 3 spécifications, 1 relation
documentaire, 1 preuve, 10 événements d'audit) et l'objet PDF dans le bucket MinIO
`digiflow-test-iksi` ont été vérifiés sans toucher à la base historique.

## Sprint 2 / Task 04 — Standards Library

Le module `backend/app/modules/standards/` est implémenté avec normes, éditions,
clauses hiérarchiques, associations documentaires, preuves de clauses et références
croisées. La migration additive `e8_standards_library` crée six tables sans modifier
les migrations précédentes. Les références normatives et éditions sont normalisées
et uniques dans leur périmètre; les cycles de parenté sont refusés; les éditions
remplacées, retirées et de statut inconnu restent distinctes; une référence externe
non résolue est conservée comme telle.

Validation réelle sur `digiflow_test` et le bucket `digiflow-test-s2-t04` : 6 tests
unitaires Standards réussis, couverture module **82,58 %** (`term-missing`), 1 test
d'intégration REST PostgreSQL/MinIO réussi et lot d'intégration complet **6 réussis**
(Standards, Products, Documents, Manufacturers, transactions PostgreSQL et MinIO).
La suite backend hors intégration compte **47 réussis / 6 désélectionnés**, avec une
couverture globale de **85,19 %**.

La démonstration HTTP sur `127.0.0.1:8001` a créé une norme fictive, deux éditions,
trois clauses hiérarchiques, une référence interne, une référence externe non résolue,
une association PDF et une preuve. Les créations ont répondu `201`, les consultations
et recherches `200`, l'archivage `200`, et les deux éditions historiques sont restées
consultables. La persistance a été vérifiée dans PostgreSQL (2 éditions, 3 clauses,
2 références, 1 document, 1 preuve, 6 audits) ainsi que l'objet MinIO. Le cycle
`downgrade d7_product_catalogue`, `upgrade head` et `current` a été exécuté avec
succès sur `digiflow_test`; les tables Products sont restées présentes.

## État du Sprint 0

**Sprint 0 livré : fondation documentaire, hygiène Git et état de référence réalisés.**
Cette étape ne rend pas le prototype prêt pour la production. Aucun backend/frontend
n'est réécrit, aucun commit/push ni changement d'autre branche n'est effectué.

### Réalisé

- Working tree initial propre, branche vérifiée ; contexte historique consulté depuis
  l'objet Git identifié dans [l'audit](audit/INITIAL_AUDIT.md), sans restauration.
- Inventaire du code, données, dépendances, configurations et tests ; défauts majeurs
  de l'étude précédente vérifiés dans les sources actuelles.
- Vision et périmètre validés distingués des propositions d'architecture et de roadmap.
- `AGENTS.md`, documentation produit/technique, audit et registre ADR créés.
- README historique signalé comme tel et relié à la documentation actuelle.
- `.gitignore` étendu ; `.env.example` fictif et commenté, sans écraser backend/.env.
- `.dockerignore` backend/frontend ajoutés pour exclure secrets, dépendances hôte et état généré.
- Runner limité aux tests existants sans réseau ajouté pour rendre les échecs reproductibles.
- Scan des secrets suivis sans affichage des valeurs ; identifiants de développement
  en clair documentés, leur externalisation restant à réaliser.
- 24 fichiers de démonstration/test vérifiés et préservés ; catalogue, archive et présentation conservés.

### Nettoyage de l'index

2 686 retraits de l'index réalisés : 2 571 fichiers node_modules, 101 ChromaDB, 7 offres JSON,
6 exports DOCX et une sortie de test DOCX. Aucune copie locale supprimée.
La liste complète figure dans [UNTRACKED_ARTIFACTS.txt](audit/UNTRACKED_ARTIFACTS.txt).
La vérification avant/après confirme 2 674 fichiers et 12 cibles de liens inchangés,
ainsi que les 24 fixtures. Les retraits staged correspondent exactement au manifeste.
Les références Git et HEAD sont inchangés. Les nouveaux fichiers et modifications
documentaires ne sont pas stagés ; aucun commit n'a été créé.

### Résultats de vérification

- Syntaxe : 37 sources Python applicatives et 7 fichiers JS/JSX valides ; contrôles Node
  supplémentaires du client API et de la configuration Vite réussis.
- Six fonctions de test existantes exécutées : **5 réussites, 1 échec OCR**. L'ingestion
  image réussit par repli et ne valide pas l'OCR. Voir [les détails](audit/BASELINE_CHECKS.md).
- Build frontend bloqué avant compilation : `vite: command not found`, lien .bin invalide.
- 33 dépendances directes Python satisfaites ; `uv pip check` : 160 paquets compatibles.
- Lockfiles parsables et déclarations racine cohérentes, sans réinstallation.
- Compose valide avec avertissement ; moteur Docker accessible après autorisation du socket.
- Aucun test IA payant, bout en bout, navigateur ou Linux exécuté.
- Runner de référence exécuté : code de sortie 1 attendu pour l'OCR absent ; syntaxe
  du runner vérifiée séparément. Les anciens tests applicatifs n'ont pas été modifiés.
- 23 cas de gitignore vérifiés : secrets/artefacts exclus, exemples/fixtures/lockfiles conservés.
- Liens documentaires locaux valides ; `git diff --check` et `git diff --cached --check`
  réussis. Les résultats n'établissent pas un fonctionnement complet de l'application.

### Livrables

Créés : `AGENTS.md`, `.env.example`, `backend/.dockerignore`, `frontend/.dockerignore`,
`scripts/check_baseline.py`, les cinq documents `docs/PRODUCT_VISION.md`,
`docs/REQUIREMENTS.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, `docs/PROJECT_STATUS.md`,
`docs/decisions/README.md` et quatre pièces d'audit : `INITIAL_AUDIT.md`,
`BASELINE_CHECKS.md`, `FIXTURE_INVENTORY.json`, `UNTRACKED_ARTIFACTS.txt`.

Modifiés : `.gitignore` et `README.md`. Code applicatif et dépendances inchangés.

## État fonctionnel du produit

| Pilier | Réellement présent | Reste à développer/fiabiliser |
| --- | --- | --- |
| Business Management | Fichiers d'offres et logs console | Historique durable, traçabilité des versions et corrections |
| Knowledge Management | Ingestors, stockage, catalogue et index | Bibliothèques administrables, fabricants, qualité, preuves/versionnement et indexation fiable |
| AI Presales Engine | Extraction/matching/rédaction LLM et RAG | Exhaustivité, classification, retrieval dédié, conformité prouvée et validation de solution |
| Offer Management | Sélection, affichage BOQ/matrice, export DOCX | Éditeur, quantités corrigibles, versions, approbation, cohérence de l'export |

## Blocages et dettes encore ouverts

1. Taux global d'offre fixé à 85 %, exigences tronquées et non injectées correctement
   dans le prompt d'offre : aucune conformité fiable garantie.
2. Identifiants et schémas SQL/ORM divergents, liens de preuve fragiles, alternatives
   défectueuses ; pas de persistance complète de session.
3. `backend/requirements.txt` et `backend/pyproject.toml` restent des manifestes
   historiques à supprimer lors d'une tâche packaging dédiée; le chemin Docker actif
   est maintenant racine et verrouillé.
4. Traitement TXT/CSV et repli datasheet à corriger.
5. Contrôles d'accès et d'upload insuffisants, identifiants de développement codés en dur.
6. Moteur RAG, base vectorielle, agents, fournisseurs IA, sources externes et architecture
   cible restent à décider. Aucun ADR accepté.

Ces points bloquent une qualification « prêt pour l'entreprise », mais n'empêchent pas
la livraison de la documentation et de l'hygiène Git du Sprint 0.

## Suite proposée

**Sprint 1 : environnement reproductible, configuration centralisée et tests isolés.**
Voir [ROADMAP.md](ROADMAP.md). La cible de monolithe modulaire reste une proposition,
pas une décision actée ; aucun choix prématuré de moteur vectoriel ou d'agents n'est fait.

## Sprint 2 / Task 05-D1 — Benchmark LLM local de connaissance (2026-11-29)

Le harnais expérimental `experiments/knowledge_extraction/` est créé sans modifier
`pyproject.toml` ni `uv.lock`. Il génère sept fiches synthétiques (3 dev, 4 eval) couvrant
les six domaines ICT/ELV, avec vérités terrain séparées, français/anglais, unités,
tableaux, absences, normes et injections parasites. Le contrat Pydantic fournisseur-
neutre valide les produits, attributs typés, preuves de fragments, conflits et
avertissements, avec champs supplémentaires refusés.

Ollama 0.40.18 est joignable localement. Qwen3 8B (digest `500a1f…8b41`) et
`qwen3:14b-q4_K_M` Q4_K_M (digest `bdbd18…be8`) ont été chargés séquentiellement;
le modèle cloud a été exclu. L'évaluateur corrigé a exécuté 28 mesures (baseline +
trois stratégies) sur les mêmes quatre cas d'évaluation. Résultats : Qwen3 8B
JSON Schema F1 0,500, hybride F1 0,250, progressive F1 0,000; Qwen3 14B JSON
Schema F1 0,000, hybride F1 0,750, progressive F1 0,000. La conformité JSON est
4/4 pour toutes les stratégies 14B et 4/4 pour le 8B direct/progressif; deux sorties
hybrides 8B ont échoué le JSON. Mémoire observée : 5,8 GB (8B) et 9,7 GB (14B),
avec arrêt Ollama entre modèles. Les mesures détaillées sont dans les fichiers JSON/CSV.

Conclusion révisée : le couple brouillon déterministe + Qwen3 14B est le meilleur
résultat expérimental (F1 0,750), mais reste exploratoire et n'est pas intégré au
backend; validation humaine et corpus élargi requis.

Documentation : [KNOWLEDGE_EXTRACTION_BENCHMARK.md](architecture/KNOWLEDGE_EXTRACTION_BENCHMARK.md).

### S2-T05-D1-F — Deterministic First (2026-11-29)

Une expérience indépendante a figé 12 cas synthétiques (deux par domaine ICT/ELV)
et leurs vérités terrain avant inférence. La baseline déterministe obtient F1 0,833,
précision 1,000 et rappel 0,750. L'assistance Qwen3 14B, limitée aux informations
non résolues et interdite d'écrasement, obtient exactement les mêmes scores : zéro
ajout correct, sept propositions erronées/inexploitables rejetées, aucune erreur
introduite dans la sortie finale. Latence moyenne : 10,42 s/cas; mémoire maximale :
10,33 GB. Les preuves restent valides à 100 % et six informations sont abstentionnées.

Le scoreur a été couvert par 4 tests ciblés passés. La recommandation est de garder
le déterministe comme chemin principal et de désactiver l'assistance LLM par défaut.
ADR proposée : [ADR-012](decisions/ADR-012-DETERMINISTIC-FIRST-LLM-ASSISTED.md).

### S2-T05-D2 — Knowledge Extraction Engine

Le module `backend/app/ai/knowledge_extraction/` est implémenté. Il fournit le contrat
Pydantic, context builder, extraction d'entités, interprétation de tableaux Docling,
spécifications, normalisation d'unités, validation des preuves, détection de conflits,
service déterministe et protocole d'assistance LLM facultatif. Le moteur accepte une
base métier vide et ne publie aucun candidat dans les référentiels.

Validation réelle : 15 tests unitaires du module réussis, couverture **90,48 %**;
88 tests backend hors intégration réussis / 10 désélectionnés; 10 tests d'intégration
isolée réussis; intégration MinIO →
worker Docling → fragments PostgreSQL → moteur réussie sur `digiflow_test`. Une
correction de mapping des colonnes Docling (`Marker`, `Equipment`, `Quantity`, `Unit`)
et de coordonnées TOPLEFT a été appliquée après l'échec initial. La persistance des
candidats et la validation humaine sont livrées dans S2-T05-D3 ci-dessous.

### S2-T05-D3 — Knowledge Review & Publication (validation du 2026-12-01)

La reprise a trouvé `DigiFlow-V1-` propre, avec l'implémentation D3 déjà présente.
Le travail a été conservé. Le module persiste runs, candidats, révisions, preuves,
décisions et publications; quinze opérations REST exposent la revue et les lots.
L'extraction déterministe depuis les fragments est explicite et séparée de l'upload.

La validation a révélé et corrigé le routage des endpoints `bulk`, les conflits et
avertissements ignorés à l'import API, la levée implicite d'un conflit par une simple
correction, les collisions de clés d'idempotence, les lignes ORM périmées malgré un
verrou, l'ordre des verrous de lots, ainsi que les contrôles de provenance, preuves,
types/unités et organismes normatifs. Les tests vérifient des transactions concurrentes
réelles et un rollback après écritures, avec annulation des audits correspondants.

`g3_knowledge_review` et `g4_knowledge_standard_fields` sont inchangées. La correction
additive `g5_knowledge_evidence_integrity` protège le fragment de preuve obligatoire
avec `RESTRICT` et ajoute l'index de référence produit manquant. Cycle Alembic complet
réussi sur `digiflow_test_s2t05d3_validation`, ensuite supprimée : history, upgrade
head/current, downgrades vers g4/g3/f2/base avec ré-upgrade à chaque étape. Six tables,
trois champs normatifs, index et FK ont été vérifiés. La base historique est intacte.

Résultats exécutés : **34 tests unitaires Knowledge Review, couverture 88,88 %** avec
`term-missing` et branches. La suite combinée finale réussit **140 tests : 122 hors
intégration et 18 intégrations**, dont **8 intégrations Knowledge Review**; couverture
globale **87,24 %**. Dans ce lot, le module atteint **92,50 %**, et module + routes
**92,87 %**. Les résultats détaillés sont consignés dans
[KNOWLEDGE_REVIEW.md](modules/KNOWLEDGE_REVIEW.md). Les tests utilisent `digiflow_test`,
des schémas jetables et MinIO `digiflow-test-s2t05d3-validation`. Le contrôle SQL final
confirme head g5, aucun schéma `kr_*` ni base de migration jetable résiduel.

Démonstration exécutée : PDF synthétique → upload MinIO → worker Docling → fragments
PostgreSQL → déclenchement REST Knowledge → correction/approbation → publication
fabricant/produit → historique et rejeu. Les scénarios REST PostgreSQL complémentaires
couvrent normes, conflits, rejets, lots, rollback et concurrence. Il s'agit de
FastAPI TestClient avec infrastructures réelles, sans nouvelle démonstration navigateur.

Les **12 contrôles de référence**, `uv lock --check` (191 paquets), `uv pip check`
(168 paquets) et `git diff --check` passent. Ruff check/format passent sur **97 fichiers**
du périmètre actif et D3. Ruff global reste non propre : **40 erreurs dans 13 fichiers
historiques**, et **15 fichiers** à reformater; aucune erreur nouvelle D3 n'est masquée.
Deux tests OCR Docling ont échoué sous sandbox puis réussi hors sandbox avec les
modèles locaux; la suite complète a ensuite réussi dans ce même environnement.

Limites : libellés d'intervenant non authentifiés, absence d'UI/contrôle d'accès,
validation sémantique humaine encore nécessaire, publication normative limitée à
l'identité Standard, contrats de réouverture/remplacement non exposés par routes dédiées.
Le prompt initial exhaustif n'était pas disponible; la matrice de preuves couvre la
demande de reprise et les contrats présents. Aucun appel IA distant, reconstruction
Docker, commit, push ou travail S2-T06.
