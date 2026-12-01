# Architecture — existant et propositions

La description détaillée de la cible S1-T02 est répartie dans
[`architecture/TARGET_ARCHITECTURE.md`](architecture/TARGET_ARCHITECTURE.md),
les frontières de modules, le modèle de données, les pipelines IA et le plan de
migration. Les ADR-002 à ADR-008 sont des propositions : aucune technologie
candidate n'est installée ou considérée comme adoptée par leur seule rédaction.

Référence : code de `DigiFlow-V1-`, commit initial
`8afe08dedc2236811de30200a1c5f3884949a79d`, examiné le 26 novembre 2026.
**Aucune architecture cible ni technologie supplémentaire n'est adoptée au Sprint 0.**

## Architecture existante vérifiée

La fondation S1-T03 est ajoutée dans `backend/app/` comme point d'entrée parallèle;
le prototype historique reste préservé.

S1-T04 ajoute les adaptateurs d'infrastructure et la composition Docker; Alembic est
préparé comme mécanisme de migration, sans appliquer de changement au schéma réel.

```mermaid
flowchart LR
    U[Ingénieur] --> UI[React / Vite]
    UI --> API[FastAPI]
    API --> ING[DocumentProcessor / ingestors]
    ING --> LLM[LLM configurable]
    API --> LLM
    API --> PG[(PostgreSQL)]
    API --> S3[(MinIO)]
    API --> VS[(ChromaDB local)]
    API --> OUT[Offres JSON / DOCX sur disque]
    W[Watcher toutes les 30 s] --> S3
    W --> ING
    W --> VS
    W --> PG
```

| Responsabilité | Implémentation actuelle | Limite principale |
| --- | --- | --- |
| Présentation | `frontend/src/App.jsx`, quatre panneaux | État React volatil, pas d'éditeur ni d'historique |
| API | `backend/main.py`, routes analyze/offer | Orchestration et logique métier mêlées, opérations synchrones dans routes async |
| Ingestion | `backend/ingestion/` | Formats incohérents avec l'UI, troncatures, OCR PDF absent |
| IA | `services/llm_service.py` | Réponses JSON peu contraintes, décisions et rédaction dépendantes du prompt |
| Recherche | `services/vector_store.py` | Collection commune, pas de preuves restituées systématiquement ni de gestion de versions |
| Persistance | SQLAlchemy/PostgreSQL + fichiers | SQL/ORM divergents, sessions non persistées, identifiants hétérogènes |
| Stockage | `StorageService` / MinIO | Identifiants de développement par défaut, gestion de chemins à renforcer |
| Surveillance | `MinioWatcher`, thread daemon | Nouveaux chemins seulement, pas de reprise persistante |
| Export | `routers/offer.py`, python-docx | DOCX depuis JSON, pas de liaison à une version approuvée |

### Flux actuel d'analyse

`POST /api/analyze` sauvegarde temporairement le fichier, l'ingère, l'envoie à MinIO,
enregistre le document/fragments dans PostgreSQL et indexe une collection `cdc_<session>`.
Le LLM extrait les exigences ; le catalogue vient de PostgreSQL ; dix passages de
`knowledge_base` enrichissent le matching de tous les produits, par lots de deux.
La réponse contient les exigences et les produits classés. La collection propre au CDC
n'est pas recherchée dans la suite du parcours courant.

### Flux actuel d'offre

L'UI renvoie exigences et identifiants sélectionnés. L'API recharge les produits,
recherche trois passages et demande une offre JSON, puis la sauvegarde sur disque.
Le taux de 85 %, le résumé générique et le délai fixe sont des défauts présents,
pas des règles métier validées. La variable exigences n'est pas insérée dans le prompt
de rédaction. L'export relit le JSON et crée le DOCX.

### Infrastructure et configurations présentes

Compose définit **uniquement PostgreSQL et MinIO**. Le backend/frontend ont chacun un
Dockerfile, sans orchestration correspondante. Nginx attend un service nommé `backend`.
ChromaDB est embarqué, persistant sur disque. Le LLM par défaut est OpenAI/gpt-4o ;
Ollama est une option. Les embeddings par défaut sont OpenAI ; Hugging Face est une
option distincte. Ce sont des faits sur le prototype, pas des décisions pour V1.

Les nouveaux `.dockerignore` limitent l'inclusion de secrets et d'état local dans les
contextes backend/frontend. Ils ne valident ni les Dockerfiles ni l'absence de secrets
dans les valeurs par défaut du code. Le déploiement reste à consolider.

## Éléments réutilisables, sous réserve de corrections et tests

- Les quatre étapes et les composants React constituent une base de parcours.
- Les ingestors spécialisés et leurs objets document/fragment peuvent servir de base
  à des extracteurs sans effets de bord en base.
- Les services stockage/produits/documents fournissent des responsabilités identifiables,
  mais leur gestion de connexion et leurs contrats doivent être fiabilisés.
- Les tableaux BOQ/conformité et l'export DOCX peuvent évoluer vers des sorties versionnées.
- Les exemples standard/incompatible peuvent devenir des fixtures d'évaluation annotées.
- Les adaptateurs LLM/vectoriels donnent des points de comparaison, sans engagement à les conserver.

## Proposition de cible : monolithe modulaire progressif

**Proposition à évaluer**, choisie pour la simplicité de développement et d'exploitation
à cette échelle, sans créer de microservices dès maintenant.

Frontières de modules proposées :

1. **Knowledge** : documents, fabricants, produits, normes, qualité et versions.
2. **Ingestion** : extraction pure, normalisation, provenance, états de traitement.
3. **Presales** : exigences, classification, candidats et matching.
4. **Compliance** : applicabilité, preuves, règles de comparaison, couverture de solution.
5. **Offers** : solution, BOQ, matrice, texte, versions, revue et exports.
6. **History** : événements et liens entre entrées, décisions, corrections et sorties.
7. **Infrastructure** : configuration, base relationnelle, objets, recherche et fournisseurs IA.

Les routes appellent des cas d'utilisation ; les règles métier ne dépendent pas directement
de FastAPI, ChromaDB ou d'un fournisseur LLM. Les interfaces doivent rester petites et
liées à des besoins réels ; ne pas construire un framework générique anticipant tout le SaaS.

### Contrat de preuve proposé

Une décision référence : identifiant/version de l'exigence, produit/version, caractère
applicable ou non, caractéristique et unité comparées, source/version, page ou passage,
règle ou modèle/prompt utilisé, justification, statut et revue humaine éventuelle.
Une citation doit permettre de retrouver le passage original ; un texte généré ne peut
pas constituer sa propre preuve. Les preuves manquantes/contradictoires restent visibles.

La matrice structurée est calculée et validée avant la rédaction. L'offre et le DOCX
consomment la même version de solution et de conformité ; le LLM ne doit pas réinventer
la matrice en rédigeant. La formule exacte de couverture/score et les critères critiques
restent à décider avec le métier ; aucune pondération n'est adoptée ici.

### Historique et données proposés

Réutiliser autant que possible la persistance relationnelle, après inventaire du schéma
réel et migrations explicites. Prévoir identités stables et versions de document,
exigence, produit, solution et offre ; enregistrer l'exécution et ses dépendances.
Le journal d'actions ne doit pas contenir les secrets ni une copie incontrôlée des documents.

La future séparation des organisations doit pouvoir être ajoutée aux frontières d'accès,
sans implémenter maintenant un modèle complet de tenants, de facturation ou de collaboration.
Le mode d'identification et d'autorisation minimal reste une décision obligatoire avant
exposition ; une API sans contrôle d'accès ne convient pas à un usage entreprise.

### Ingestion et traitements longs proposés

Séparer extraction, validation, persistance et indexation. Dédupliquer par contenu/version,
conserver une correspondance fiable document-fragments-vecteurs et rendre les opérations
rejouables. Une erreur ne doit pas marquer un traitement comme définitivement réussi.
Définir d'abord les états et le protocole de reprise ; décider ensuite si un worker ou
une file dédiée est nécessaire selon les durées et charges mesurées.

## Choix ouverts et démarche de décision

| Sujet | Options à comparer, sans adoption | Preuve attendue |
| --- | --- | --- |
| Recherche/RAG | Conserver le moteur actuel ou autre implémentation ; recherche filtrée/hybride/reranking si utile | Jeu annoté, pertinence, preuve restituée, coût, latence, isolation |
| Base vectorielle | ChromaDB actuel ou autre moteur | Persistance, migrations, reconstruction, filtres et exploitation mesurés |
| LLM et embeddings | Fournisseurs existants ou alternatives autorisées | Qualité structurée, confidentialité, coût, déploiement et reproductibilité |
| Agents IA | Pipeline déterministe ou orchestration agentique ciblée | Gain mesurable sur une tâche précise, limites de coût et effets de bord |
| Sources externes | Imports contrôlés ou connecteurs | Autorisation d'usage, provenance, actualité, qualité et contrôle d'accès |
| Architecture d'exécution | Monolithe modulaire proposé ; worker séparé si nécessaire | Charge/durée, reprise après panne, simplicité d'exploitation |
| Accès minimal | Identification/autorisation adaptée au contexte d'entreprise | Menaces concrètes, rôles techniques minimaux et tests de refus d'accès |

Utiliser un ADR au statut **proposé**, comparer les options et expliciter les conséquences.
Ne marquer **accepté** qu'après décision explicite. Voir [decisions/README.md](decisions/README.md).

## Stratégie de transition proposée

1. Rendre les installations, la configuration et les tests locaux reproductibles.
2. Fiabiliser les identités documentaires, versions et preuves ; conserver les fixtures.
3. Corriger extraction complète et contrats de conformité avant de perfectionner les prompts.
4. Comparer les options de recherche sur ce socle, pas sur une démonstration isolée.
5. Introduire solution/BOQ/matrice/offre versionnés et validation humaine.
6. Vérifier la sécurité et la portabilité avant un pilote entreprise.

Chaque étape conserve le comportement utile existant, ajoute ses propres critères
d'acceptation et met à jour [PROJECT_STATUS.md](PROJECT_STATUS.md).
