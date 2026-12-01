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
