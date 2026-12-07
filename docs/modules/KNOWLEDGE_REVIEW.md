# Knowledge Review & Publication — S2-T05-D3

Validation reprise le **1er décembre 2026**, sur `DigiFlow-V1-`. Le working tree était
propre au début de la reprise; l'implémentation existante a été conservée et corrigée,
sans réimplémentation, commit ou push. S2-T06 n'est pas commencée.

Le prompt initial complet D3 n'est pas présent dans le dépôt consulté. La matrice
ci-dessous couvre les critères de la demande de reprise et les contrats existants;
elle ne prétend pas certifier des critères supplémentaires non disponibles.

## Responsabilités et données

`backend/app/modules/knowledge_review/` persiste les propositions de
`KnowledgeExtractionService`, organise leur revue humaine et publie les propositions
approuvées. L'extraction, la revue et la publication restent séparées. Aucun appel
LLM distant, index vectoriel ou nouveau système de queue n'est introduit.

| Table | Rôle et contrainte principale |
| --- | --- |
| `knowledge_extraction_runs` | Document/version/run d'ingestion, moteur, configuration et avertissements; clé d'idempotence unique |
| `knowledge_candidates` | Valeurs originales/normalisées, unité, fabricant/produit/catégorie/norme, passage, localisation, conflit, statut et révision; unicité run/empreinte |
| `knowledge_candidate_revisions` | Snapshot original puis corrections; unicité candidat/révision |
| `knowledge_candidate_evidence` | Version, fragment, page, position et extrait d'origine; conservation du fragment cité |
| `knowledge_decisions` | Avant/après, décision, motif, révision et libellé de l'intervenant; clé d'idempotence facultative unique |
| `knowledge_publications` | Candidat, type/identifiant cible, résultat et clé d'idempotence; unicité candidat/type de cible |

Les identifiants document/version/run/fragment fournis doivent être cohérents. Une
référence fournie mais introuvable est refusée, sans remplacement silencieux par
`null`. Un import manuel peut omettre le run d'ingestion; la publication exige quand
même un fragment persistant de la bonne version et un extrait présent dans ce fragment.
Les corrections des preuves restent dans les snapshots; la table de preuves conserve
la preuve originale. Les avertissements du run et les conflits restent visibles via API.

## Workflow, idempotence et transactions

Les états sont `pending_review`, `needs_correction`, `approved`, `rejected`,
`published`, `superseded`. Une correction exige la révision attendue, un motif non
blanc et des champs autorisés; elle crée un snapshot et remet le candidat en
`needs_correction`, y compris après approbation. Un candidat publié, remplacé ou
rejeté ne peut pas être corrigé directement. Le service prévoit la réouverture d'un
rejet et le remplacement d'un publié; ces deux transitions n'ont pas de route dédiée.

L'approbation refuse un conflit non résolu. Une simple correction ne l'efface plus.
`resolve-conflict` réalise une correction et la levée explicite du conflit dans une
seule transaction, trace `resolve_conflict`, puis laisse le candidat en
`needs_correction` pour approbation humaine. Un rejet exige un motif. La résolution
est locale au candidat : les autres propositions contradictoires sont conservées.

Les verrous PostgreSQL `FOR UPDATE` rechargent l'état courant même si la session
possède déjà une ancienne instance ORM. Les corrections utilisent une révision
optimiste; les décisions individuelles acceptent aussi `expected_revision`.
Les lots verrouillent leurs candidats dans un ordre stable, refusent les doublons
et conservent l'ordre de réponse demandé. Un lot est entièrement validé et écrit
avant commit; toute erreur annule entités métier, preuves, statuts, publications et
audits produits par ce lot. Les audits antérieurs restent conservés.

Le rejeu d'un run utilise sa clé et son document/version. Une clé de décision ne peut
pas désigner un autre candidat ou une autre transition. Une publication est rejouable
avec sa clé, la clé par défaut ou via un lot : elle retrouve la publication du candidat.
Une collision concurrente de clé entre deux candidats ne retourne jamais la publication
de l'autre candidat. Une course sur une contrainte métier peut retourner `409`; la
transaction perdante est annulée et peut être relue puis retentée explicitement.

## Publication métier

- **Manufacturer** : création ou réutilisation par nom normalisé ou alias, sans création
  automatique d'un catalogue complet. Un identifiant fabricant explicite invalide est refusé.
- **Product** : création/réutilisation par fabricant et référence normalisée; catégorie et
  attribut doivent être résolus. La validation des types et unités du catalogue est réutilisée.
  Les caractéristiques existantes contradictoires ne sont pas écrasées. La version source
  est associée au produit et la preuve à la caractéristique, également lors de sa réutilisation.
- **Standard** : référence, titre et organisme explicites pour une création; réutilisation
  par référence normalisée, avec refus d'un titre ou organisme contradictoire. Cette étape
  ne crée ni édition, clause, certification, applicabilité, ni décision de conformité.

Le contrôle du passage vérifie sa présence textuelle après normalisation Unicode,
espaces et casse. Il ne prouve pas que la valeur corrigée est sémantiquement déduite du
passage : cette responsabilité reste à la revue humaine. Une donnée inconnue est
conservée comme telle et ne devient pas une preuve de conformité.

## API REST

Préfixe de toutes les routes : `/api/v1`. Les routes statiques `bulk` sont déclarées
avant les routes individuelles pour éviter leur interception par `{candidate_id}`.

| Méthode | Route | Résultat nominal |
| --- | --- | --- |
| POST | `/knowledge-extraction/runs` | `201`, import de propositions, avertissements et conflits |
| POST | `/knowledge-extraction/runs/trigger` | `201`, extraction déterministe depuis un run d'ingestion existant |
| GET | `/knowledge-extraction/runs/{run_id}` | `200`, résumé et nombre de candidats |
| GET | `/knowledge-candidates` | `200`, pagination et filtres statut/version/run/recherche |
| GET | `/knowledge-candidates/{candidate_id}` | `200`, détail avec `has_conflict` |
| PATCH | `/knowledge-candidates/{candidate_id}` | `200`, correction versionnée |
| POST | `/knowledge-candidates/{candidate_id}/approve` | `200`, approbation |
| POST | `/knowledge-candidates/{candidate_id}/reject` | `200`, rejet motivé |
| POST | `/knowledge-candidates/{candidate_id}/needs-correction` | `200`, demande de correction |
| POST | `/knowledge-candidates/{candidate_id}/resolve-conflict` | `200`, résolution explicite et tracée |
| POST | `/knowledge-candidates/bulk/approve` | `200`, approbation atomique |
| POST | `/knowledge-candidates/bulk/reject` | `200`, rejet atomique motivé |
| POST | `/knowledge-candidates/bulk/publish` | `200`, publication atomique/idempotente |
| POST | `/knowledge-candidates/{candidate_id}/publish` | `200`, publication/idempotence |
| GET | `/knowledge-candidates/{candidate_id}/history` | `200`, révisions, décisions et publications |

Erreurs métier : `404` pour une ressource absente, `409` pour conflit, transition,
révision ou collision concurrente; `422` pour motif, preuve, provenance, catégorie,
attribut, type ou unité invalide. Il n'existe pas de `PATCH` sur la collection.

## Migrations vérifiées

`g3_knowledge_review` et `g4_knowledge_standard_fields` sont conservées sans modification.
La première crée les six tables; la seconde ajoute référence, titre et organisme normatifs.
Le contrôle a relevé dans g3 une preuve `fragment_id NOT NULL` associée à `ON DELETE
SET NULL`, ainsi qu'un index de référence produit présent dans l'ORM mais absent du SQL.

La migration corrective additive **`g5_knowledge_evidence_integrity`** remplace cette
suppression par `RESTRICT` et ajoute `ix_knowledge_candidates_product_reference`.
Son downgrade rétablit le schéma g4; il ne doit pas être confondu avec un rollback métier.

Cycle réellement exécuté sur la base créée pour ce contrôle
`digiflow_test_s2t05d3_validation`, puis supprimée :

```text
history
upgrade head → current
downgrade g4_knowledge_standard_fields → upgrade head
downgrade g3_knowledge_review → upgrade head
downgrade f2_persistent_ingestion → upgrade head
downgrade base → upgrade head → current
```

Assertions SQL : base courante exacte, six tables Knowledge à head, trois colonnes
normatives, index produit, FK `RESTRICT`, aucune table applicative après `downgrade
base`. Head final : `g5_knowledge_evidence_integrity`. `digiflow_test` reçoit seulement
les upgrades nécessaires aux tests. Aucun downgrade n'est effectué sur la base historique
ou sur les données de test préexistantes. Aucun volume Docker n'est supprimé ou reconstruit.

## Matrice de validation

Fichiers : [tests unitaires](../../backend/tests/unit/test_knowledge_review.py),
[intégration documentaire](../../backend/tests/integration/test_knowledge_review.py),
[transactions PostgreSQL et REST](../../backend/tests/integration/test_knowledge_review_transactions.py).

| Critère | Preuve exécutée |
| --- | --- |
| Persistance et original immuable | Run idempotent, révision initiale, snapshots après correction, historique consultable |
| Provenance | Refus document/version/run/fragment incohérents; upload MinIO et fragments Docling réels |
| Conflits | API conserve le conflit; approbation refusée; renommage insuffisant; résolution explicite tracée |
| Rejet et transitions | Motif obligatoire, états interdits refusés, nouvelle validation après correction |
| Normes | Publication humaine, création/réutilisation, métadonnées absentes et organisme contradictoire refusés |
| Publication métier | Fabricant/produit/caractéristique/association/preuve persistés, refus attribut non résolu et caractéristique contradictoire |
| Lots | Routes REST réellement exercées; décisions atomiques; rollback après une première écriture; succès/rejeu de publications |
| Concurrence | Deux corrections sur une même révision préchargée : une réussite et un conflit; runs concurrents idempotents; publication individuelle concurrente unique; lots inversés sans interblocage |
| Collision de clés | Réutilisation inter-candidats refusée, y compris une collision synchronisée pendant deux publications concurrentes |
| Rollback | Vérification des comptes produit/fabricant/caractéristique/publication/audit; panne injectée après écritures métier |
| Conservation des preuves | PostgreSQL refuse réellement la suppression d'un fragment cité |
| Types/unités | Valeur de mauvais type et unité incompatible refusées sans écritures partielles |

Le contrôle SQL final confirme `digiflow_test` à `g5_knowledge_evidence_integrity`,
zéro schéma `kr_*` résiduel et absence de la base de migration jetable.

Les tests de concurrence/REST utilisent des schémas `kr_<uuid>` créés et migrés dans
**`digiflow_test`**, puis supprimés. Ils ne remplacent pas PostgreSQL par SQLite.
SQLite est réservé aux tests unitaires; la démonstration documentaire utilise MinIO
`digiflow-test-s2t05d3-validation`. Son nettoyage cible les identifiants et clés créés
par le test, et non des codes génériques de catégories ou d'attributs.

## Résultats et reproduction

Hôte : macOS ARM, Python 3.13.12, pytest 9.2.0, PostgreSQL 16 en conteneur existant,
Docling local 2.60.0. Date : 2026-12-01. Aucun paquet réinstallé. Les commandes `uv run`
ont utilisé `--offline --no-sync` et `UV_CACHE_DIR=/tmp/digiflow-uv-cache`.
Les secrets sont chargés en mémoire depuis la configuration locale, sans impression.
Le lancement isolé fixe `APP_ENV=test`, `PYTHON_DOTENV_DISABLED=1`, les URL sur
`digiflow_test`, un bucket `digiflow-test-*`, les fournisseurs locaux et
`HF_HUB_OFFLINE=1`; les clés d'IA distante sont retirées du processus.

| Contrôle | Résultat réellement exécuté |
| --- | --- |
| Unité Knowledge Review + `term-missing`, seuil 80 % | **34 passés; 88,88 %** (branches incluses); service seul arrondi à 84 %, modèles/schémas à 100 % |
| Suite hors intégration/évaluation | **122 passés, 17 désélectionnés**, couverture `backend/app` **84,11 %** avant le dernier test de collision concurrente |
| Suite d'intégration avant le dernier cas de collision | **17 passés**, dont 7 Knowledge Review |
| Suite combinée finale, après tous les correctifs | **140 passés = 122 hors intégration + 18 intégrations**, dont **8 intégrations Knowledge Review**; couverture globale **87,24 %** |
| Knowledge Review dans le lot combiné final | Module **92,50 %**; module + routes **92,87 %**; routes seules **98,18 %** |
| `scripts/check_baseline.py` | **12/12**, syntaxe de 145 fichiers et 11 contrôles; réseau interdit par le runner |
| Ruff check + format du périmètre actif/D3 | **Réussis, 97 fichiers** |
| Ruff check global `backend` | **40 erreurs préexistantes dans 13 fichiers**, hors modifications D3 |
| Ruff format global `backend` | **15 fichiers historiques à reformater, 103 déjà conformes** |
| `uv lock --check --offline` | **Réussi**, 191 paquets résolus |
| `uv pip check` | **Réussi**, 168 paquets compatibles |
| `git diff --check` | **Réussi** |

Commandes de tests reproductibles, après configuration **exclusive** des ressources de test :

```sh
uv run --offline --no-sync pytest backend/tests/unit/test_knowledge_review.py \
  --cov=backend/app/modules/knowledge_review --cov-report=term-missing --cov-fail-under=80
uv run --offline --no-sync pytest backend/tests -m 'not integration and not evaluation' \
  --cov=backend/app --cov-report=term-missing
DIGIFLOW_INTEGRATION=1 uv run --offline --no-sync pytest backend/tests/integration -m integration
DIGIFLOW_INTEGRATION=1 uv run --offline --no-sync pytest backend/tests -m 'not evaluation' \
  --cov=backend/app --cov-report=term-missing
.venv/bin/python scripts/check_baseline.py
uv lock --check --offline
uv pip check
git diff --check
```

La première suite sous sandbox a échoué sur deux assertions OCR Docling : scan PDF
sans texte, image ne contenant que le marqueur image. Les mêmes tests ont réussi hors
sandbox (**2/2**), puis la suite complète hors sandbox a réussi, sans modification du
moteur ni affaiblissement d'assertion. Le succès du test historique d'ingestion image
seul ne valide toujours pas l'OCR. Avertissements restants : AnyIO/pytest,
SQLAlchemy legacy, configuration Alembic, PyPDF2, tests historiques retournant un booléen
et connexions SQLite non fermées dans d'autres fixtures.

## Démonstration exécutée et limites

Le scénario synthétique réalise upload PDF (`201`), job d'ingestion (`202`), exécution
du worker Docling, lecture des fragments persistés, déclenchement REST Knowledge
(`201`), correction humaine, approbation, publication produit/fabricant, rejeu sans
doublon et lecture de l'historique. Les scénarios REST complémentaires démontrent
conflit (`409`), motif absent (`422`), lot invalide sans écritures résiduelles,
correction du lot, publication/rejeu (`200`) et norme publiée après approbation.
Les routes sont exercées par **FastAPI TestClient**, avec PostgreSQL/MinIO réels;
aucune nouvelle démonstration navigateur ou serveur Uvicorn séparé n'est revendiquée.
Les corrections de démonstration sont synthétiques, sans validation technique d'un
produit réel.

Limites restantes :

- `changed_by`/`decided_by` sont des libellés non authentifiés; contrôle d'accès et UI
  restent nécessaires avant exposition. Aucune qualification production n'est donnée.
- Le contrôle textuel d'une preuve ne remplace pas une validation sémantique humaine.
- Le modèle D2 ne propose pas encore automatiquement tous les champs d'identité
  normative; ils sont importés/corrigés explicitement pour publication D3.
- Les publications de normes ne créent pas d'édition/clauses ni de certification.
  Leur provenance demeure dans le candidat et son historique.
- Les clés de runs ne comparent pas un hash complet de la charge utile pour une même
  version; un rejeu renvoie le premier run. Un publié n'est pas modifié en place.
- Les lots n'ont pas de révision attendue par candidat dans leur contrat HTTP actuel;
  ils valident les états courants sous verrous. Les champs libres d'import ne constituent
  pas une validation sémantique de toute proposition reçue.
- Les gardes HTTP ne remplacent pas une politique SQL d'accès aux tables. Les cas de
  suppression/versionnement métier ultérieurs restent hors D3.
- Pas de benchmark IA payant, de déploiement, de rebuild Docker ni de travail S2-T06.
