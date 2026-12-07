# Pipelines IA

```mermaid
flowchart LR
  D[Document] --> X[DocumentExtractor: Docling principal / legacy fallback]
  X --> R[Exigences exhaustives]
  X --> I[Indexation versionnée]
  R --> Q[Recherche hybride]
  I --> Q
  Q --> C[Candidats produits]
  C --> E[Conformité déterministe]
  E --> V[Validation humaine]
  V --> S[Solution + BOQ]
  S --> G[Rédaction d'offre encadrée]
```

LLM autorisé : classification ambiguë, extraction assistée avec sortie structurée,
résumé et rédaction. Déterministe : hash/version, découpage et provenance, filtres,
unités, comparaison de caractéristiques, couverture de solution, statuts et BOQ.
Une preuve vient toujours d'un fragment source, jamais du texte généré. Les étapes
critiques (exigence ambiguë, absence de preuve, incompatibilité, approbation) sont
révisables par un humain. Aucun enrichissement Internet n'est inclus.

## Extraction documentaire retenue

Docling 2.60.0 est le moteur principal derrière un contrat indépendant. Les sorties
normalisées conservent texte, hiérarchie, pages, coordonnées, tableaux, images,
provenance, version du moteur, configuration matérielle, avertissements et erreurs.
Les services distants sont désactivés et les modèles sont préchargés via
`artifacts_path`. CPU et MPS sont configurables ; un repli CPU contrôlé est journalisé.
Le pipeline historique reste un adaptateur de régression/fallback et ses objets ne
sont pas exposés aux modules métier. La persistance des fragments est assurée par le
pipeline d'ingestion asynchrone S2-T05-C. Un worker Python indépendant réclame les
jobs PostgreSQL avec lease, appelle le contrat d'extraction, publie le JSON complet
dans MinIO puis persiste les fragments et leur provenance. L'indexation et les jobs
de recherche restent des étapes ultérieures.

## Knowledge Extraction Engine — S2-T05-D2/D3

Après persistance, `KnowledgeExtractionService` consomme les `DocumentFragment` et
produit des `KnowledgeCandidate` avec preuve, méthode et statut. Le chemin est
**Deterministic First** : tableaux, libellés, unités, entités et contradictions sont
traités localement; les référentiels fabricants/catégories/attributs sont facultatifs
et en lecture seule. L'assistance `LLMKnowledgeAssistant` est un protocole facultatif,
désactivé par défaut, soumis à validation des preuves et à une fusion qui ne peut pas
écraser une valeur déterministe. S2-T05-D3 persiste les runs, candidats, preuves et
révisions, impose la validation humaine et publie transactionnellement les propositions
approuvées dans Manufacturers, Products ou Standards. Le déclenchement est explicite
depuis les fragments d'ingestion et ne bloque pas l'upload; aucune seconde queue n'est
introduite.


### Contrat de revue et publication D3 vérifié le 2026-12-01

Le déclenchement REST vérifie version et run source, lit les fragments persistés et
appelle `KnowledgeExtractionService(assistant_enabled=False)`. L'import manuel de
résultats conserve également avertissements et conflits. Un identifiant de provenance
incohérent est refusé; aucune troncature de candidats n'est introduite.

La revue est une étape indépendante : correction versionnée et motivée, résolution
explicite d'un conflit, approbation ou rejet. La résolution ne publie rien; une
correction d'un candidat approuvé impose une nouvelle approbation. Les statuts de revue
ne sont pas des statuts de conformité métier. `changed_by`/`decided_by` ne sont pas des
identités authentifiées.

La publication exige une approbation, une preuve textuelle dans un fragment de la bonne
version, des références métier résolues et des types/unités acceptés par le catalogue.
Le contenu d'un passage ne garantit pas à lui seul la validité sémantique de la valeur
corrigée; le contrôle humain reste indispensable. Une norme peut être créée/réutilisée
par identité explicite, sans inférence de certification ou d'applicabilité, et sans
création implicite d'édition ou de clause.

Les lots publient dans une transaction PostgreSQL unique, avec verrous ordonnés,
état ORM rechargé, unicité et idempotence. Une erreur après une première écriture annule
aussi bien les données métier que les publications et audits du lot. La concurrence
est testée avec deux connexions réelles, y compris les lots inversés et les collisions
de clé entre candidats différents. Le document source n'est pas réextrait lors d'un
rejeu de publication.

La démonstration synthétique MinIO → worker Docling → fragments → extraction → revue
→ publication et les tests REST sont décrits dans
[KNOWLEDGE_REVIEW.md](../modules/KNOWLEDGE_REVIEW.md). Aucun modèle distant, fournisseur
nouveau ou mécanisme S2-T06 n'est ajouté. Les champs d'identité normative complets
restent à fournir explicitement : D3 ne prétend pas les extraire tous automatiquement.
