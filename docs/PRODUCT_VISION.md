# Vision produit — DIGIFLOW

Statut : **périmètre validé par la demande Sprint 0 du 26 novembre 2026**.
Les fonctions décrites ici sont la cible ; leur présence réelle est détaillée dans
[REQUIREMENTS.md](REQUIREMENTS.md) et [PROJECT_STATUS.md](PROJECT_STATUS.md).

## Positionnement

DIGIFLOW V1 est une **AI Presales Platform** destinée à assister les ingénieurs
avant-vente dans la préparation et la validation d'offres techniques. La plateforme
doit constituer un portfolio professionnel, être utilisable en entreprise et pouvoir
évoluer vers un SaaS commercialisable, puis vers la gestion complète des appels d'offres.
La valeur recherchée est une préparation plus traçable, cohérente et efficace ; aucun
gain chiffré ni taux de précision n'est actuellement établi par une évaluation reproductible.

## Domaines métier validés

- Réseaux et télécommunications.
- Data Centers.
- Câblage structuré cuivre et fibre optique.
- Vidéosurveillance.
- Contrôle d'accès.
- Détection incendie.

Ces domaines doivent être prévus dans les données et les scénarios. Les exemples du
prototype portent surtout sur réseau, vidéo, câblage, baie et onduleur ; ils ne valident
pas à eux seuls les six domaines.

## Utilisateur et parcours de valeur

L'ingénieur constitue une bibliothèque de documents fiables, importe un cahier des
charges, vérifie les exigences extraites/classifiées, recherche les produits, examine
les preuves de conformité, compose une solution, ajuste le BOQ et l'offre, fait valider
la version pertinente puis exporte un livrable cohérent avec cette version.

Une recommandation IA constitue une aide à la décision. Les choix techniques critiques
et les informations non vérifiées restent soumis à une validation humaine explicite.

## Les quatre piliers

| Pilier | Périmètre validé |
| --- | --- |
| Business Management | Historique et traçabilité uniquement |
| Knowledge Management | Document Library, Manufacturers, Product Catalogue, Standards Library, Data Ingestion, Knowledge Index, Data Quality |
| AI Presales Engine | Document Intelligence, Requirement Extraction, Requirement Classification, RAG Engine, Product Retrieval, Product Matching, Compliance Engine, Solution Validation, Offer Generation |
| Offer Management | Technical Solution, BOQ Management, Compliance Matrix, Offer Editor, Version Control, Approval Workflow, Export |

## Reporté, sans suppression de la sécurité

La gestion métier complète des utilisateurs, organisations, clients, projets et
collaborations est reportée. Les contrôles d'accès, la protection des documents et la
traçabilité des actions nécessaires à un usage sûr ne sont pas reportés.
Le mode d'identification minimal devra être décidé avant une ouverture à des utilisateurs.

L'architecture doit permettre l'extension SaaS sans créer dès maintenant un portail
multi-organisations, une facturation ou un système complet de collaboration.

## Principes validés

1. Modularité et responsabilités séparées ; complexité justifiée par un besoin.
2. Règles déterministes quand les données permettent une comparaison fiable.
3. Aucune caractéristique inventée ; décisions de conformité étayées par des preuves.
4. Distinction entre non-conformité, non-applicabilité et absence de preuve.
5. Conservation de toutes les exigences ; aucune couverture prétendue exhaustive
   si des pages ou passages n'ont pas été traités.
6. Scores calculés et explicables, jamais valeurs fixes de démonstration.
7. Validation humaine des résultats critiques.
8. Configuration centralisée, secrets protégés, tests et documentation maintenus.

## Décisions encore ouvertes

Architecture cible, implémentation RAG, base vectorielle, recours éventuel aux agents,
fournisseurs LLM/embeddings et sources externes. Les propositions sont consignées dans
[ARCHITECTURE.md](ARCHITECTURE.md) ; leur adoption exige une décision distincte.

## Données et déploiement cible

Le développement et les évaluations utilisent uniquement des données fictives,
synthétiques ou publiques autorisées ; aucune donnée professionnelle confidentielle
n'est déposée dans GitHub ou dans un outil externe. La cible de déploiement initiale
est un Mac Studio utilisé comme serveur local, avec des environnements développement,
test et production strictement séparés. La base métier de production est initialement
vide. Après validation et déploiement, la base de connaissances est alimentée par une
interface graphique accessible sans programmation. L'extraction et l'indexation sont
automatisées, avec validation humaine des connaissances. Le traitement IA local est
privilégié et aucune transmission externe n'est autorisée sans décision explicite ;
les modèles définitifs restent à choisir et à valider.

## Indicateurs proposés, non encore mesurés

Couverture des exigences annotées, proportion de décisions accompagnées de preuves
vérifiables, faux « conforme », erreurs de quantité, taux de correction humaine, durée
et coût par dossier, capacité à reproduire l'offre d'une version donnée. Les jeux de
référence, seuils d'acceptation et budgets restent à définir avant toute communication
de performance.
