# Architecture cible — DIGIFLOW

Statut : orientation proposée, non déployée.

DIGIFLOW évolue vers un monolithe modulaire Python/FastAPI, avec workers séparés
pour les traitements longs. Les microservices sont reportés : ils ajouteraient
réseau, déploiement et cohérence distribuée sans besoin mesuré à ce stade.

```mermaid
flowchart TB
  UI[React / Presentation] --> API[FastAPI API v1]
  API --> APP[Application use cases]
  APP --> DOM[Domain modules]
  APP --> AI[AI Engine ports]
  APP --> INF[Infrastructure adapters]
  W[Workers] --> APP
  INF --> PG[(PostgreSQL)]
  INF --> S3[(MinIO / S3)]
  INF --> IDX[(Search index)]
  AI --> LLM[Local model runtime / provider explicitly approved]
```

Règle : le domaine ne connaît ni FastAPI, ni SQLAlchemy, ni un fournisseur IA.
Les routes traduisent HTTP en commandes/queries; les cas d'utilisation coordonnent
les ports; les adaptateurs implémentent les ports. Toute décision de conformité et
toute sortie d'offre conserve ses preuves et sa version.

## Couches

- Presentation : écrans, formulaires et état de consultation.
- API : authentification technique, validation Pydantic, erreurs et pagination.
- Application : workflows transactionnels, idempotence et orchestration.
- Domain : entités, invariants, statuts et règles déterministes.
- AI Engine : extraction, retrieval, génération encadrée et évaluations.
- Infrastructure : PostgreSQL, objet, index, fournisseurs et configuration.
- Workers : ingestion, indexation, exports et reprises asynchrones.

## Données et environnements

Le premier déploiement cible un Mac Studio agissant comme serveur local. Les
environnements développement, test et production disposent de configurations,
ressources et credentials séparés ; les bases de test ne réutilisent jamais la base
historique. La base métier de production est créée vide. L'alimentation réelle de la
base de connaissances intervient après validation de l'application via une interface
graphique sans programmation. Les workers automatisent extraction et indexation, puis
placent les connaissances en attente de validation humaine.

Les documents de développement sont fictifs, synthétiques ou publics autorisés. Le
runtime IA local est privilégié et aucun document professionnel n'est transmis à un
service externe sans décision explicite. Le fournisseur, les modèles et leur matériel
d'exécution restent des choix ouverts jusqu'à une évaluation reproductible ; le schéma
ci-dessus ne constitue pas une décision de modèle.
