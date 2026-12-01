# Knowledge Extraction Engine — S2-T05-D2

## Rôle

Le moteur transforme les fragments normalisés produits par l'Ingestion Pipeline en
candidats de connaissances traçables. Il fonctionne avec une base métier vide et ne
publie aucun candidat dans Manufacturers, Products ou Standards.

## Flux

`Document Library → MinIO → Ingestion Job → Docling → DocumentFragment PostgreSQL → KnowledgeExtractionService`

Le moteur ne lance pas Docling lui-même : il consomme `ExtractionFragment`, adaptateur
direct de `DocumentFragment`. Les identifiants document, version et run sont propagés
à chaque candidat et à chaque preuve.

## Composants

- `context.py` : ordre stable et adaptation ORM des fragments.
- `entities.py` : fabricants, références, noms, catégories et variantes par règles
  génériques et en-têtes de tableaux.
- `tables.py` : tableaux Docling, en-têtes, lignes, alias de colonnes et cellules
  fusionnées sans perte de valeur héritée.
- `specifications.py` : attributs, valeurs et preuves.
- `units.py` : valeurs numériques, booléens, zéro/false et conversions sûres (par
  exemple `kW → W`).
- `evidence.py` : existence du fragment, document/version/run concordants, quote et
  présence de la valeur et de l'unité dans la source.
- `conflicts.py` : conservation des valeurs concurrentes avec statut `conflict`.
- `service.py` : orchestration déterministe et fusion facultative non destructive.

## Contrat de sortie

`KnowledgeCandidate` contient les identifiants document/version/run/fragment, produit,
variante, attribut original et normalisé, valeur originale et normalisée, type, unités,
page, localisation de tableau, preuve, méthode, avertissements et statut. Les statuts
sont `present`, `unknown`, `unsupported`, `ambiguous` et `conflict`.

Les référentiels (`ReferenceData`) sont optionnels et en lecture seule. Un référentiel
vide est valide; un attribut inconnu reste une proposition non résolue.

## Assistance LLM

Le protocole `LLMKnowledgeAssistant` est indépendant d'Ollama. Le service est
déterministe par défaut (`assistant_enabled=False`). Si une assistance est explicitement
activée, chaque proposition doit passer la validation de preuve et ne peut ni remplacer
ni modifier un candidat déterministe. Les propositions rejetées deviennent des
avertissements traçables. Aucun adaptateur Ollama n'est activé dans cette tâche.

## Tests et limites

La couverture du nouveau module est de **90,48 %** avec 15 tests unitaires. Le test
d'intégration réel `test_knowledge_extraction_engine.py` a validé le flux MinIO →
worker Docling → fragments PostgreSQL → moteur sur `digiflow_test`, avec nettoyage
des seules ressources de test. La suite d'intégration complète compte 10 tests
réussis; la suite backend hors intégration compte 88 tests réussis et 10 désélections.

La persistance des candidats, le workflow de validation humaine et la publication sont
décrits dans [KNOWLEDGE_REVIEW.md](KNOWLEDGE_REVIEW.md) et validés par S2-T05-D3.
