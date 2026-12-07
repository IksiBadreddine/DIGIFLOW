# Roadmap

Le périmètre V1 est validé ; **le découpage et l'ordre des sprints suivants sont proposés**.
Aucun engagement de calendrier, de fournisseur ou de performance n'est pris ici.
Voir [PROJECT_STATUS.md](PROJECT_STATUS.md) pour les réalisations, distinctes des intentions.

Sprint 1 / Task 01 est partiellement réalisé : centralisation de configuration,
externalisation des secrets, tests ciblés et documentation sont en place. Il reste à
régénérer le lock avec accès au registre, valider une installation npm propre,
installer/vérifier Tesseract et supprimer la copie temporaire du manifeste backend
dans la tâche packaging.

## Sprint 1 / Task 02 — Architecture & migration

Documentation cible créée : monolithe modulaire avec workers indépendants, frontières
de modules, modèle conceptuel traçable, pipelines IA séparant LLM et déterminisme,
évaluation technologique et migration progressive. Les choix technologiques restent
proposés jusqu'aux benchmarks et validations explicites.

### Plan concret pour S1-T03 — Backend Foundation

1. Créer le squelette `backend/app/` et les contrats d'erreur/configuration sans
   déplacer encore le comportement métier.
2. Ajouter la session DB et migrations Alembic minimales, avec test de démarrage.
3. Introduire les premiers ports/adaptateurs documents, stockage et recherche.
4. Migrer un seul flux document derrière un adaptateur, avec tests de non-régression.
5. Ajouter observabilité, identifiant d'exécution et contrôles d'entrée; mesurer avant
   de choisir pgvector, Celery ou LangGraph.

État : fondation initiale réalisée. La migration des autres modules, les migrations
Alembic et les workers persistants restent hors de cette tâche.

S1-T04 prépare Compose, le Dockerfile, MinIO et Alembic. La validation conteneurisée
et les migrations sur PostgreSQL jetable restent à exécuter avec accès au socket
Docker et installation Alembic disponibles.

Le build Docker, les trois services healthy, la migration PostgreSQL isolée, les
opérations MinIO, la persistance après redémarrage et l'extraction PDF Docker sont
validés. S1-T04 est clôturé; aucune donnée historique ni volume historique n'a été
modifié.

S2-T01 Document Library et S2-T02 Manufacturers sont implémentés dans le monolithe
modulaire actif. S2-T02 étend la table de référence `manufacturers` par migration
additive, normalise les noms et alias, associe facultativement les documents et
expose les routes CRUD, recherche, archivage et audit. Les tests unitaires et
PostgreSQL isolés sont les critères de validation effectivement exécutés.

S2-T03 Product Catalogue est implémenté avec catégories extensibles, définitions
d'attributs typées, spécifications distinguant l'inconnu des valeurs falsy, relations
documentaires et preuves localisées. Le catalogue ne génère aucun produit réel et ne
contient ni matching ni conformité.

S2-T04 Standards Library est implémentée avec normes, éditions préservées, clauses
hiérarchiques, preuves versionnées et références croisées résolues ou externes. Les
données de démonstration sont fictives; aucun contenu normatif réel, moteur de
conformité ou applicabilité automatique n'est ajouté.

S2-T05-A a validé Docling 2.60.0 sur le corpus synthétique. S2-T05-B intègre le
moteur derrière `DocumentExtractor`, conserve le fallback legacy et vérifie les
sorties normalisées sur le Document Library isolé. S2-T05-C ajoute la persistance
PostgreSQL, le worker Python, les leases, la reprise, les fragments et les artefacts
MinIO. S2-T05-D2 ajoute le moteur Knowledge Extraction déterministe-first, ses
preuves, unités, conflits et interface d'assistance facultative sans publication.
S2-T05-D3 ajoute la persistance des candidats, le workflow humain et la publication
transactionnelle contrôlée.

| Étape | Résultat attendu | Critère de sortie | Exigences liées |
| --- | --- | --- | --- |
| Sprint 0 — Foundation | Audit, documentation, hygiène Git, exemple de configuration, référence des vérifications | Fichiers demandés présents, artefacts désindexés sans perte locale, limites et résultats réels consignés | ENG-05, SEC-02 (partiel) |
| Sprint 1 — Exécution reproductible | Dépendances unifiées, configuration avant imports, secrets de développement externalisés, tests locaux fiables | Installation depuis lockfiles dans environnements propres, tests offline à exit codes fiables, lancement documenté, aucune valeur sensible par défaut | ENG-01/02/03, SEC-02 |
| Sprint 2 — Socle documentaire | Identités/versions, bibliothèque minimale, ingestion correcte et traçabilité des traitements | Formats annoncés couverts, TXT/CSV/repli corrigés, liens fiables, reprise et déduplication testées | KM-01/05/07, DATA-01/02, BM-01 |
| Sprint 3 — Connaissances structurées | Catalogue/fabricants/normes, qualité et gestion de versions | Caractéristiques avec unités/provenance, absence/contradiction visibles, données corrigibles et tracées | KM-02/03/04/07 |
| Sprint 4 — Exigences et recherche | Extraction exhaustive, classification, index contrôlé et candidats produits | Jeu annoté couvrant les six domaines, aucun milieu de document ignoré, mesures comparatives et ADR recherche | AI-01/02/03/04/05, KM-06 |
| Sprint 5 — Conformité et solution | Matching fondé sur preuves et validation de solution | Statuts uniformes, règles déterministes testées, couverture globale explicable, alternatives fiables et revue des écarts | AI-06/07/08, OM-01/03 |
| Sprint 6 — Offres | BOQ éditable, rédaction fidèle, éditeur, versions, approbation et export cohérent | Export lié à version validée, corrections tracées, références uniques et absence de scores fixes | AI-09, OM-02/04/05/06/07, BM-01 |
| Sprint 7 — Pilote entreprise | Exploitation, sécurité, sauvegarde/restauration et évaluation | Tests d'accès négatifs, suivi des traitements, reprise validée, protocole qualité/coûts, documentation utilisateur | SEC-01/03/04, ENG-03/04 |

Les contrôles de sécurité nécessaires sont transversaux : ils doivent être en place
**avant toute exposition**, même si le pilote arrive plus tard dans le tableau.
Un mécanisme minimal d'accès peut donc devoir être livré plus tôt selon l'environnement.

## S2-T05-D3 — Revue et publication des connaissances

Étape implémentée et validation reprise le 1er décembre 2026, sans redémarrage de
l'implémentation. Runs, candidats, preuves, révisions, décisions et publications
transactionnelles sont présents. Le déclenchement depuis l'ingestion est explicite,
idempotent et séparé de l'upload. Les opérations non résolues restent bloquées.

La validation couvre conflits, identité normative, publications groupées, concurrence
PostgreSQL et rollback, avec **34 tests unitaires / 88,88 %** de couverture du module.
La suite finale réussit **140 tests**, dont **18 intégrations**. Les migrations g3/g4
sont préservées et g5 corrige l'intégrité des preuves. Le rapport
[Knowledge Review](modules/KNOWLEDGE_REVIEW.md) détaille les suites exécutées, la
matrice de critères et les limites. Ruff du périmètre actif passe; les défauts Ruff
historiques restent consignés, sans qualification production.

**S2-T06 n'est pas commencée.** L'authentification des intervenants, l'interface de
revue, la validation sémantique des preuves et l'extension des publications normatives
restent à planifier explicitement. Le texte historique de proposition Sprint 1
ci-dessous ne constitue pas une nouvelle mission.

## Prochaine tâche proposée : Sprint 1

Mission limitée à l'exécution et à la configuration, sans migration de base vectorielle
ni ajout d'agents :

1. Définir une source de dépendances Python et le traitement de `requirements.txt`/
   `backend/pyproject.toml` ; conserver et valider le lockfile retenu.
2. Réinstaller les dépendances frontend depuis son lockfile dans un environnement propre,
   sans réutiliser les liens `node_modules` invalides ; fixer une version Node de référence.
3. Centraliser/valider la configuration avant l'import des clients et remplacer les
   identifiants codés en dur par des variables cohérentes avec Compose.
4. Rendre Tesseract français et les dépendances système reproductibles ; distinguer
   OCR obligatoire et absence d'OCR signalée explicitement.
5. Corriger le packaging Docker, définir les contextes et valider les installations
   macOS ARM et Linux cible, sans confondre disponibilité d'une wheel et test réel.
6. Transformer progressivement les tests locaux existants en suite isolée qui échoue
   vraiment sur régression ; séparer les tests réseau, interactifs et IA.

Critère de sortie proposé : une nouvelle installation démarre avec une configuration
explicite, les contrôles offline sont reproductibles, les échecs sont correctement
signalés et aucun appel IA n'est nécessaire pour valider le socle.

## Hors V1 à ce stade

Gestion métier complète des utilisateurs/organisations/clients/projets/collaborations,
gestion intégrale d'appels d'offres et fonctions commerciales SaaS. Les perspectives
de l'ancienne présentation (CRM/ERP, marketplace, fine-tuning, etc.) ne sont pas des
décisions d'implémentation. Leur priorité devra être revalidée.
