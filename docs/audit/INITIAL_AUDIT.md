# Audit initial — Sprint 0

Date : **26 novembre 2026**, contexte utilisateur Africa/Casablanca.
Branche examinée : **DigiFlow-V1-**.
Commit initial : `8afe08dedc2236811de30200a1c5f3884949a79d`.
Working tree initial : propre ; aucune modification utilisateur à écraser.

## Méthode et limites

Inspection du code, des configurations, du suivi Git, des dépendances et des tests.
Les sources applicatives examinées sont identiques au commit de l'étude précédente
(comparaison Git sans différences sur backend, frontend/src et configurations concernées).
Les constats importants ont été revérifiés dans le code actif, en distinguant les
implémentations utilisées des anciennes versions commentées et helpers non appelés.

`CONTEXTE_PROJET_CHATGPT.txt` est absent du working tree de cette branche. Son contenu
complet a été consulté en lecture seule depuis l'objet Git
`44b4685049672356a844c3bae4f1d51b1f20229f:CONTEXTE_PROJET_CHATGPT.txt`.
Cet objet porte le libellé `index on Main` ; aucune restauration de stash, changement
de branche ou modification de cette référence n'a été effectué. La documentation
nouvelle ne dépend pas de la disponibilité future de cet objet.

Le contrôle ne constitue pas un test bout en bout, une certification de sécurité ou
un benchmark IA. Aucun document n'a été envoyé à un fournisseur IA. Aucun service de
l'application n'a été démarré, aucune migration ni réindexation n'a été exécutée.
Les instructions d'installation du README restent historiques, non validées telles quelles.

## Inventaire

| Élément | État initial |
| --- | --- |
| Fichiers suivis | 2 776 |
| Sources Python | 36 dans backend + main.py racine |
| Sources frontend | 7 fichiers JS/JSX dans src + configuration Vite |
| Tests existants | 7 fichiers : ingestion, OCR, fichiers interactifs, DOCX, LLM, matching HTTP, parallélisme LLM |
| Backend | FastAPI/Uvicorn, LangChain, SQLAlchemy, services et ingestors |
| Frontend | React 18, Vite 5, Axios, lucide-react |
| Données | PostgreSQL relationnel, MinIO objets, ChromaDB embarqué, offres JSON et DOCX locaux |
| Infrastructure | Compose : PostgreSQL et MinIO seulement ; deux Dockerfiles, Nginx |
| Dépendances | Deux pyproject.toml identiques, requirements.txt divergent, uv.lock, lockfile npm frontend et lockfile racine vide |

### Modules et réutilisation

| Module | Réutilisable | Travail nécessaire |
| --- | --- | --- |
| Parcours React et panneaux | Oui, comme base d'interface | Persistance, historique, édition, gestion uniforme des statuts |
| Schémas documentaires et ingestors | Oui, comme base de contrats/extracteurs | Suppression des effets de bord, provenance, identifiants, formats, OCR et troncatures |
| Services documents/produits/stockage | Oui, responsabilités déjà identifiables | Configuration, transactions, connexions, accès et cohérence des liens |
| RAG et adaptateurs LLM | Base expérimentale seulement | Mesures comparatives et décisions ouvertes ; preuves absentes des sorties |
| Prompts et moyenne de conformité | À revoir | Préserver exigences, validation structurée, règles déterministes et données inconnues |
| Export DOCX | Oui, après fiabilisation du contrat d'offre | Références uniques, types, version approuvée, fidélité de la matrice |
| Fixtures métier | Oui, conservées | Annotation métier et représentativité des six domaines à compléter |

## Dette métier et fonctionnelle vérifiée

Les priorités ci-dessous expriment le risque pour une future utilisation réelle,
pas une affirmation de corrections livrées pendant le Sprint 0.

| ID | Priorité | Constat dans le code | Conséquence |
| --- | --- | --- | --- |
| F-01 | Critique | `routers/offer.py:94` impose `compliance_rate = 0.85` | Taux global non issu de la solution ; contradiction avec le principe de conformité calculée |
| F-02 | Critique | `llm_service.py:220-222` conserve début 6 000 + fin 2 000 caractères | Perte silencieuse des exigences au milieu des documents longs |
| F-03 | Critique | `generate_offer` prépare requirements mais OFFER_PROMPT n'a pas de variable correspondante | La liste des exigences n'est pas explicitement soumise au rédacteur |
| F-04 | Haute | Résumé et contraintes fixes ; cinq produits et 3 000 caractères au maximum | Offre générique, contexte technique tronqué, chaîne produit potentiellement coupée |
| F-05 | Haute | `analyze.py:187` utilise product_id, alors que `ProductService._to_dict` expose id | Aucun autre produit retenu dans le calcul normal des alternatives |
| F-06 | Haute | Moyenne recalculée depuis des scores numériques LLM, pas de contrôle exhaustif des lignes | Un score élevé ne prouve ni couverture complète ni conformité exacte |
| F-07 | Haute | Matrice régénérée pendant la rédaction, non reprise du matching validé | Divergence possible entre analyse et offre |
| F-08 | Moyenne | `session_id[:8]` donne le préfixe commun `session_` | Références d'offres et noms de téléchargement non distinctifs |
| F-09 | Haute | Schémas historiques sans NON_APPLICABLE ; UI et repli « À vérifier » hétérogènes | Statuts ambigus, absence de preuve non normalisée |
| F-10 | Haute | Sessions/projets/logs ORM présents mais parcours non connecté | Perte du contexte React au rechargement ; historique et traçabilité incomplets |
| F-11 | Haute | Pas de solution validée, éditeur, versions ou workflow d'approbation | Offre non rattachée à une validation humaine formalisée |

## Dette d'ingestion, données et infrastructure

| ID | Priorité | Constat vérifié | Conséquence |
| --- | --- | --- | --- |
| D-01 | Haute | UI accepte TXT, aucun ingestor TXT actif ; CSV traité comme feuilles Excel | Formats annoncés et traités incohérents |
| D-02 | Haute | `_extract_fallback` appelée mais absente dans DatasheetIngestor | Échec du repli après erreur LLM |
| D-03 | Haute | Identité d'ingestion par chemin, UUID documentaire distinct, vector_id non égal à l'ID Chroma | Collisions/liens cassés, traçabilité non fiable |
| D-04 | Haute | SQL initialise UUID/JSONB ; ORM décrit String/JSON et d'autres contraintes | Comportement dépendant de l'origine du schéma ; migrations nécessaires |
| D-05 | Haute | Ajout produit pendant ingestion avant sauvegarde documentaire ; lien avec ancien ID | Référence documentaire incohérente, contrainte possible selon schéma |
| D-06 | Haute | Watcher marque les chemins existants comme vus ; ne suit ni contenu modifié ni suppression | Index initial incomplet ou périmé, pas de réessai durable après échec |
| D-07 | Haute | Script index_from_minio utilise un temporaire sans extension ni nom original | Sélection des ingestors empêchée |
| D-08 | Moyenne | PDF standard sans OCR ; image peut réussir avec libellé générique | Statut « completed » insuffisant pour affirmer la qualité du contenu |
| D-09 | Haute | Fermetures DB après return/raise dans analyze ; opérations synchrones dans async | Connexions non fermées de manière fiable, concurrence limitée |
| D-10 | Haute | `load_dotenv()` après imports des routes et création de l'engine | Configuration DATABASE_URL lue trop tôt |
| D-11 | Moyenne | Normes découpées avec document_id non renseigné et sections tronquées | Identifiants génériques répétés et preuve incomplète |
| D-12 | Moyenne | Indexation avec IDs aléatoires, certaines erreurs ignorées | Doublons à la relance, succès partiel non clairement exposé |
| D-13 | Moyenne | `/health` ne vérifie pas toutes les dépendances et annonce un défaut LLM divergent | Readiness non fiable |

## Sécurité : contrôle sans exposition de valeurs

Scan des **2 667 blobs texte UTF-8 sans octet NUL** suivis dans l'index initial,
y compris les textes de node_modules. Recherche de signatures de clés API connues,
en-têtes de clés privées, URL avec identifiants et valeurs de configuration sensibles.
Les valeurs n'ont pas été affichées ni reproduites dans les rapports.

- Aucun fichier `.env` suivi dans l'index initial.
- `.env` racine absent sur disque malgré un onglet IDE ; `backend/.env` présent et ignoré.
  Seuls les noms de variables ont été examinés pour l'inventaire.
- Aucune signature de clé API ou de clé privée détectée par ces règles.
- Identifiants/mots de passe de développement en clair détectés aux emplacements suivants :

| Fichier | Lignes initiales | Type |
| --- | --- | --- |
| `backend/models/database.py` | 12 | URL PostgreSQL avec identifiants par défaut |
| `backend/services/storage_service.py` | 19, 20 | Identifiants MinIO par défaut |
| `docker-compose.yml` | 16, 43 | Mots de passe de développement en clair |

Ces valeurs restent dans le code/configuration au terme du Sprint 0 ; leur externalisation
cohérente relève de la configuration du Sprint 1. Le nouveau `.env.example` est fictif
et ne remplace pas automatiquement les valeurs Compose. Les `.dockerignore` ajoutés
empêchent notamment la copie directe des `.env` locaux via `COPY . .` avec les contextes
backend/frontend, mais n'éliminent pas des identifiants inscrits dans les sources.

Le scan est heuristique : il ne prouve pas l'absence de secrets dans des formats binaires,
archives, contenus arbitraires ou l'historique complet. Aucun historique n'a été réécrit.
Si ces identifiants ont été utilisés sur une instance exposée, leur remplacement doit
être traité avec l'inventaire de cette instance, sans publier leurs valeurs.

Autres constats : absence de contrôle d'accès API ; validation de taille uniquement
côté navigateur ; utilisation directe de noms/identifiants reçus pour construire des
chemins ; erreurs techniques retournées au client ; logs détaillés de données métier ;
données envoyées à OpenAI dans le mode par défaut. Ces points sont des dettes à résoudre
avant exposition entreprise, pas des contrôles déjà fournis par la documentation.

## Dépendances et configuration

| Contrôle | Observation |
| --- | --- |
| Deux pyproject.toml | Identiques, 33 dépendances directes ; duplication à supprimer ou formaliser |
| uv.lock | Format 1 / révision 3, Python >=3.13, 183 entrées ; contraintes racine égales au pyproject |
| Environnement Python local | Les 33 dépendances directes satisfont les contraintes ; `uv pip check` : 160 paquets compatibles |
| requirements.txt | Anciennes versions FastAPI/LangChain/Chroma, bibliothèques actives manquantes ; incompatible avec une reproduction du code actuel |
| pytest | Non installé dans le venv ; tests sélectionnés exécutés comme fonctions Python |
| Lockfile frontend | npm v3, 138 entrées ; dépendances racine conformes à package.json |
| Lockfile racine | npm v3, zéro package ; aucun package.json racine |
| Installation frontend | 12 liens symboliques suivis dans .bin ; lien Vite pointe vers le texte d'un lanceur shell au lieu d'un fichier |
| Docker backend | pip install . avant copie du code ; README.md déclaré absent dans backend ; uv.lock non utilisé ; packaging à valider |
| Docker frontend | npm install sans copier/utiliser d'abord le lockfile ; risque de non-reproductibilité |
| Compose | Deux services seulement, mot-clé version obsolète ; `config --quiet` valide le fichier avec avertissement |
| Variables | Code lit LLM_MODEL, README parle d'OPENAI_MODEL ; plusieurs réglages présents dans .env ne sont pas lus dans le flux actif |

La compatibilité locale des paquets n'est pas une validation d'une installation neuve,
des API de chaque bibliothèque ou de l'exécution complète. Aucun lockfile n'a été régénéré.

## Portabilité macOS ARM / Linux

- Hôte observé : Darwin arm64, Python venv 3.13.12 ; Python système 3.14.3.
  `.python-version` fixe 3.13 ; éviter de confondre les deux interpréteurs.
- Les lanceurs suivis dans node_modules sont invalides sur cet hôte ; présence de
  lanceurs `.cmd`/`.ps1` et de modules natifs dépendants de la plateforme. Les installations
  locales doivent être régénérées depuis le lockfile, pas copiées entre machines.
- Le lockfile comporte des wheels macOS ARM et Linux ARM/x86_64 pour torch,
  opencv-python, psycopg2-binary et chromadb. Cela n'atteste pas leur installation
  sur toutes les variantes Python/libc ; aucun test Linux n'a été effectué.
- Tesseract et Poppler (`pdftoppm`) ne sont pas disponibles dans le PATH local. Le
  Dockerfile Debian prévoit Tesseract français et Poppler, mais l'image n'a pas été construite.
- `/usr/bin/java` existe sur macOS ; présence d'une JVM utilisable non vérifiée. Java
  n'est pas installé dans le Dockerfile pour les usages éventuels de Tabula.
- Docker frontend utilise Node 20 Alpine, alors que l'hôte a Node 24 ; musl/glibc,
  architecture et différences de versions doivent être testées en environnement propre.
- Les chemins relatifs au backend, la casse des fichiers et le nom d'image MinIO `latest`
  sont des points de reproductibilité à traiter.

## Fixtures et nettoyage Git

Les 19 fichiers de `backend/data/knowledge_base` et les 5 de
`backend/tests/mes_documents` sont lisibles. Vérifications : extraction PDF,
parsing des parties XML des DOCX/XLSX, JSON et intégrité des PNG.
Deux avertissements PyPDF sur des objets mal pointés ont été émis, sans empêcher la lecture.
`files.zip` : 20 entrées, contrôle CRC réussi. La vérification ne constitue pas une
validation technique des fiches, une autorisation de redistribution ou une anonymisation.

Conservation volontaire :

- Tous ces documents, y compris les fichiers `outputs/` et offres d'exemple de la
  base de connaissances : entrées du script d'indexation et références de démonstration.
- Les cinq fichiers de tests manuels, même si les tests automatisés sélectionnés génèrent
  leurs propres fichiers temporaires. `IEEE.pdf` et `datasheets.pdf` ont le même contenu,
  ce qui ne démontre pas deux types documentaires distincts ; aucun des deux n'est supprimé.
- Le catalogue JSON, les deux lockfiles npm, uv.lock, la présentation et l'archive.

Artefacts retirés du seul index :

| Chemin | Nombre | Motif |
| --- | --- | --- |
| `frontend/node_modules/` | 2 571 | Dépendances installées, lanceurs et caches générés |
| `backend/chroma_db/` | 101 | Base/vectorisation générée, potentiellement données de sessions |
| `backend/data/offers/` | 7 | Offres de sessions produites par l'API |
| `backend/data/exports/` | 6 | Exports produits par l'API |
| `backend/test_output.docx` | 1 | Sortie régénérable de test_docx.py |
| **Total** | **2 686** | Copies locales conservées |

Le test DOCX a été exécuté dans un répertoire temporaire pour ne pas écraser l'ancienne
sortie. Le manifeste des chemins est conservé dans
[UNTRACKED_ARTIFACTS.txt](UNTRACKED_ARTIFACTS.txt). Le contrôle avant/après compare les
SHA-256 de 2 674 fichiers et les cibles de 12 liens symboliques (même invalides).
État d'exécution de la désindexation : **effectuée et vérifiée**. Les 2 686 suppressions
staged correspondent exactement au manifeste. Les 2 674 fichiers et 12 liens sont
inchangés localement, ainsi que les 24 fixtures contrôlées. Les références Git et HEAD
sont inchangés ; 90 fichiers préexistants restent suivis après désindexation, avant
l'ajout futur des nouveaux livrables. Aucun commit, push ou changement d'autre branche.

Le retrait du suivi n'efface pas les anciennes versions des artefacts dans l'historique.
Les suppressions apparaissent dans l'index prêtes pour une revue puis un éventuel commit
par l'utilisateur ; les nouveaux livrables et modifications documentaires restent non stagés.

## Résultats et travaux non effectués

Voir [BASELINE_CHECKS.md](BASELINE_CHECKS.md) pour les versions, commandes, résultats,
limites des assertions et tests volontairement exclus. Les défauts applicatifs restent
ouverts ; aucune réécriture backend/frontend n'est effectuée dans ce sprint.

Recommandation : commencer par le Sprint 1 reproductibilité/configuration, puis les
identifiants/provenances et la conformité. Le monolithe modulaire est une proposition
documentée dans [ARCHITECTURE.md](../ARCHITECTURE.md), sans choix final de moteur RAG,
base vectorielle, agents ou fournisseur IA.
