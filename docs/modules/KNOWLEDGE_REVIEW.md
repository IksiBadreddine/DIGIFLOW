# Knowledge Review & Publication — S2-T05-D3

Ce module transforme les sorties de `KnowledgeExtractionService` en propositions
persistantes, révisables et publiables. Il ne fournit pas d'interface graphique et
l'assistance LLM reste désactivée par défaut.

## Persistance et provenance

Les migrations additives `g3_knowledge_review` et `g4_knowledge_standard_fields`
créent `knowledge_extraction_runs`, `knowledge_candidates`,
`knowledge_candidate_revisions`, `knowledge_candidate_evidence`,
`knowledge_decisions` et `knowledge_publications`. Chaque proposition conserve le
document, sa version, le run Docling et le fragment source. La révision originale est
conservée; toute correction ajoute un snapshot et une décision.

## Workflow et concurrence

Les statuts sont `pending_review`, `needs_correction`, `approved`, `rejected`,
`published` et `superseded`. Une publication exige `approved`; une correction d'une
proposition approuvée impose une nouvelle validation. Les décisions et corrections
utilisent un verrou PostgreSQL et une révision optimiste. Les décisions groupées sont
validées puis écrites dans une transaction unique. Les conflits restent bloquants
jusqu'à correction explicite.

Les runs, décisions et publications sont idempotents. Une publication répétée avec la
même révision retourne l'historique existant et ne crée pas de doublon.

## Publication métier

La publication transactionnelle peut créer ou retrouver un fabricant, un produit ou
une norme. Elle associe la version documentaire au produit et la preuve à la
caractéristique lorsque l'`AttributeDefinition` et la catégorie sont résolues. Une
catégorie ou un attribut non résolu, une contradiction de valeur ou une preuve
invalide provoque un rollback; aucune donnée partielle n'est conservée. Les normes
requièrent référence, titre et organisme explicites et ne produisent aucune conclusion
d'applicabilité.

Le déclenchement `POST /api/v1/knowledge-extraction/runs/trigger` lit les fragments
du run d'ingestion existant. Il est séparé de l'upload et ne crée pas une seconde
infrastructure de queue.

## API REST

- `POST /api/v1/knowledge-extraction/runs`
- `POST /api/v1/knowledge-extraction/runs/trigger`
- `GET /api/v1/knowledge-extraction/runs/{run_id}`
- `GET/PATCH /api/v1/knowledge-candidates` et `/{candidate_id}`
- `POST /api/v1/knowledge-candidates/{id}/approve`, `/reject`, `/needs-correction`, `/resolve-conflict`
- `POST /api/v1/knowledge-candidates/bulk/approve`, `/bulk/reject`, `/bulk/publish`
- `POST /api/v1/knowledge-candidates/{id}/publish`
- `GET /api/v1/knowledge-candidates/{id}/history`

## Traçabilité et limites

Avant l'ajout d'une authentification, `changed_by` est un libellé fourni par l'appelant
et ne constitue ni identité vérifiée ni autorisation. Les tests utilisent uniquement
des documents synthétiques, PostgreSQL `digiflow_test` et un bucket MinIO de test.
La protection d'accès et le frontend restent à traiter avant une base de production.
