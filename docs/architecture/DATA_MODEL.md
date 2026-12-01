# Modèle conceptuel des données

```mermaid
erDiagram
 DOCUMENT ||--o{ DOCUMENT_VERSION : versions
 MANUFACTURER ||--o{ DOCUMENT : classifies
 MANUFACTURER ||--o{ MANUFACTURER_ALIAS : aliases
 DOCUMENT_VERSION ||--o{ FRAGMENT : contains
 FRAGMENT ||--o{ EVIDENCE : supports
 MANUFACTURER ||--o{ PRODUCT : makes
 PRODUCT_CATEGORY ||--o{ PRODUCT : classifies
 PRODUCT ||--o{ PRODUCT_SPECIFICATION : specifies
 ATTRIBUTE_DEFINITION ||--o{ PRODUCT_SPECIFICATION : defines
 PRODUCT ||--o{ PRODUCT_DOCUMENT : sources
 DOCUMENT_VERSION ||--o{ PRODUCT_DOCUMENT : supports
 PRODUCT_SPECIFICATION ||--o{ SPECIFICATION_EVIDENCE : proves
 DOCUMENT_VERSION ||--o{ SPECIFICATION_EVIDENCE : cites
 STANDARD ||--o{ STANDARD_EDITION : editions
 STANDARD_EDITION ||--o{ STANDARD_CLAUSE : contains
 STANDARD_CLAUSE ||--o{ STANDARD_CLAUSE : hierarchy
 STANDARD_EDITION ||--o{ STANDARD_DOCUMENT : sources
 DOCUMENT_VERSION ||--o{ STANDARD_DOCUMENT : supports
 STANDARD_CLAUSE ||--o{ CLAUSE_EVIDENCE : proves
 DOCUMENT_VERSION ||--o{ CLAUSE_EVIDENCE : cites
 STANDARD_CLAUSE ||--o{ CLAUSE_REFERENCE : references
 STANDARD_CLAUSE }o--o| STANDARD_CLAUSE : target
 STANDARD }o--o| CLAUSE_REFERENCE : target_standard
 PRODUCT ||--o{ PRODUCT_VERSION : versions
 ANALYSIS ||--o{ REQUIREMENT : extracts
 REQUIREMENT ||--o{ MATCH_RESULT : evaluates
 PRODUCT_VERSION ||--o{ MATCH_RESULT : candidate
 MATCH_RESULT ||--o{ COMPLIANCE_EVALUATION : yields
 EVIDENCE ||--o{ COMPLIANCE_EVALUATION : proves
 SOLUTION ||--o{ SOLUTION_ITEM : contains
 OFFER ||--o{ OFFER_VERSION : versions
 OFFER_VERSION }o--|| SOLUTION : uses
 ANALYSIS ||--o{ AUDIT_EVENT : records
```

Les versions sont immuables après validation. Une évaluation porte sur une exigence,
un produit/version, une caractéristique/unité, un statut explicite
(`conforme`, `partiel`, `non_conforme`, `non_applicable`, `sans_preuve`) et au moins
une preuve ou la raison de son absence. Les tâches asynchrones ont état, tentatives,
erreur et idempotency key. Un futur `organization_id` peut être ajouté aux agrégats
et aux index sans implémenter ici la gestion complète des organisations.

Le module Manufacturers persiste un nom d'affichage et son `normalized_name` unique,
des alias normalisés uniques, les domaines ICT/ELV, l'URL officielle, le pays, le
statut et les dates de cycle de vie. `documents.manufacturer_id` est nullable et
référence le fabricant sans supprimer le document lors de son archivage.

Standards Library sépare la norme, ses éditions et les clauses hiérarchiques. Une
édition conserve son statut (`published`, `replaced`, `withdrawn`, `unknown`) et peut
pointer vers l'édition qu'elle remplace; l'archivage de la norme ne supprime pas cet
historique. Les preuves citent une `document_version` précise après association de
l'édition à cette source. Les références croisées peuvent cibler une clause, une
norme ou rester externes et non résolues; elles ne produisent aucune conclusion
d'applicabilité ou d'obligation.

Le pipeline d'ingestion persistant ajoute `ingestion_jobs`, `ingestion_attempts` et
`extraction_runs`. Chaque job et chaque run référence une `document_version` précise;
la configuration et son hash, les tentatives, les leases, les erreurs, les versions
du moteur et les avertissements sont conservés. `document_fragments` conserve le
texte, le type, la page, la bounding box, le payload structuré et la provenance.
`extraction_artifacts` référence dans MinIO le JSON normalisé complet avec checksum,
taille et type MIME. Les statuts d'ingestion restent distincts du statut documentaire.

S2-T05-D3 ajoute `knowledge_extraction_runs`, `knowledge_candidates`,
`knowledge_candidate_revisions`, `knowledge_candidate_evidence`, `knowledge_decisions`
et `knowledge_publications`. Les candidats conservent document, version, run Docling
et fragment; les corrections sont des snapshots supplémentaires. Une publication est
unique par candidat et révision/type de cible et son historique est écrit dans la
même transaction que l'entité métier.
