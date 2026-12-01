# Exigences produit et techniques

Date de référence : 26 novembre 2026. Le **périmètre** vient de la demande validée.
Les critères ci-dessous sont une **proposition vérifiable de traduction de ce périmètre**,
à affiner avec le métier ; ils ne signifient pas que les fonctionnalités sont livrées.

Légende : **partiel** = code présent avec limites ; **à développer** = pas de parcours
opérationnel identifié ; **fondation** = documentation/hygiène réalisées au Sprint 0.

## Business Management — périmètre limité

| ID | Fonction validée | État observé | Critère d'acceptation proposé |
| --- | --- | --- | --- |
| BM-01 | Historique et traçabilité | Partiel : offres JSON, logs console ; table sessions non alimentée | Retrouver une exécution et ses entrées, versions, événements, erreurs et sorties après redémarrage ; tracer auteur et date des corrections |

La gestion complète des utilisateurs, organisations, clients, projets et collaborations
est reportée. Ne pas déduire son implémentation de tables ORM déjà présentes.

## Knowledge Management

| ID | Fonction validée | État observé | Critère d'acceptation proposé |
| --- | --- | --- | --- |
| KM-01 | Document Library | Partiel : stockage/services, sans UI bibliothèque | Lister, consulter et versionner les documents autorisés, leurs sources, statuts et erreurs |
| KM-02 | Manufacturers | À développer : fabricant stocké comme texte produit | Gérer une identité fabricant cohérente et rattacher ses produits sans doublons de nom |
| KM-03 | Product Catalogue | Partiel : PostgreSQL, service CRUD, lecture API | Consulter et corriger les produits, unités, caractéristiques, versions et preuves ; empêcher une valeur non sourcée d'être validée automatiquement |
| KM-04 | Standards Library | Partiel : ingestor dédié, sans gestion métier | Identifier norme, édition, source et clauses ; une référence extraite ne doit pas être présentée comme une certification |
| KM-05 | Data Ingestion | Partiel : PDF/DOCX/Excel/JSON/image/datasheet/norme | Formats réellement supportés documentés, rejet explicite des autres, états d'échec observables et réessais sans doublons |
| KM-06 | Knowledge Index | Partiel : ChromaDB, scripts et watcher | Indexer par version, reconstruire sans doublons, traiter remplacement/suppression et identifier l'index utilisé par une exécution |
| KM-07 | Data Quality | À développer : quelques contrôles épars | Détecter valeurs absentes/contradictoires, unités incohérentes, documents illisibles, doublons et liens de preuve cassés ; proposer une correction traçable |

## AI Presales Engine

| ID | Fonction validée | État observé | Critère d'acceptation proposé |
| --- | --- | --- | --- |
| AI-01 | Document Intelligence | Partiel : extraction texte/tableaux, OCR image de repli | Préserver page/section/table, signaler une extraction incomplète ; tester les documents scannés séparément |
| AI-02 | Requirement Extraction | Partiel : début/fin seulement au-delà de 8 000 caractères | Traiter le document complet, consolider les doublons sans perdre les exigences et conserver leurs passages source |
| AI-03 | Requirement Classification | Partiel : section libre et applicabilité LLM | Catégoriser les exigences pour les six domaines ; conserver les ambiguïtés pour examen plutôt qu'imposer une catégorie arbitraire |
| AI-04 | RAG Engine | Partiel : recherche cosinus, Top 10/3 | Retrouver des passages identifiables, autorisés et versionnés ; évaluer la pertinence sur un jeu annoté |
| AI-05 | Product Retrieval | À développer comme étape dédiée : tous les produits sont évalués | Présélectionner des candidats pertinents avec filtres explicites et mesurer le risque d'écarter le bon produit |
| AI-06 | Product Matching | Partiel : prompt, moyenne, alternatives défectueuses | Comparer les caractéristiques normalisées aux exigences applicables ; conserver les données inconnues et justifier chaque association |
| AI-07 | Compliance Engine | Partiel : calcul de moyenne sur scores LLM ; offre à 85 % fixe | Contrat de statuts uniforme, comparaison déterministe si possible, score calculé et détail des critères exclus/inconnus/critiques |
| AI-08 | Solution Validation | À développer | Vérifier la couverture de l'ensemble des exigences, les dépendances et incompatibilités entre équipements ; revue humaine des écarts critiques |
| AI-09 | Offer Generation | Partiel : résumé/contraintes fixes, exigences non injectées | Rédiger à partir des exigences, preuves, sélection et conformité validées ; signaler toute hypothèse ; ne pas recalculer librement des faits validés |

## Offer Management

| ID | Fonction validée | État observé | Critère d'acceptation proposé |
| --- | --- | --- | --- |
| OM-01 | Technical Solution | Partiel : sélection de produits | Conserver une solution structurée, ses justifications, hypothèses et dépendances |
| OM-02 | BOQ Management | Partiel : tableau généré et lecture seule | Modifier quantités/unités avec justification, validation et synchronisation avec solution/export ; le chiffrage financier n'est pas implicitement ajouté |
| OM-03 | Compliance Matrix | Partiel : tableaux produits/offre non unifiés | Une décision traçable par exigence et version de solution ; distinguer absence de preuve et non-conformité |
| OM-04 | Offer Editor | À développer : affichage uniquement | Modifier le texte sans altérer silencieusement les données techniques validées ; tracer les changements |
| OM-05 | Version Control | À développer : fichiers par session sans versions | Restaurer/comparer des versions identifiées ; conserver les entrées, corrections et exports associés |
| OM-06 | Approval Workflow | À développer | Soumettre, revoir, approuver ou rejeter une version ; modification après approbation créant une nouvelle version à réexaminer |
| OM-07 | Export | Partiel : DOCX | Exporter exactement la version choisie avec identifiant unique, BOQ et matrice cohérents ; formats supplémentaires à décider |

## Exigences transversales validées et critères proposés

| ID | Principe | Critère de vérification proposé |
| --- | --- | --- |
| SEC-01 | Contrôles d'accès nécessaires | Définir puis tester les autorisations lecture/écriture/export avant exposition ; l'absence de gestion métier des comptes ne justifie pas une API ouverte |
| SEC-02 | Secrets protégés | Pas de secret dans Git, image Docker, logs ou résultats ; modèles fictifs versionnés ; rotation des secrets réellement exposés selon inventaire |
| SEC-03 | Entrées et documents protégés | Taille/type/nom/chemin validés côté serveur, erreurs publiques sans détails sensibles, accès aux documents contrôlé |
| SEC-04 | Traitement IA explicite | Documenter ce qui quitte l'environnement, rétention et fournisseur autorisé ; éviter l'envoi de données réelles pendant les tests de fondation |
| DATA-01 | Preuves documentaires | Relier décision à source/version, passage, exigence et produit/version ; preuve manquante rendue visible |
| DATA-02 | Intégrité et historique | Identifiants cohérents entre objets, base et index ; versions immuables après validation ; opérations rejouables sans doublons |
| ENG-01 | Configuration centralisée | Validation au démarrage avant création des clients ; mêmes variables utilisées et documentées ; échec explicite pour configuration invalide |
| ENG-02 | Tests automatisés | Suite sans réseau/secret par défaut, séparation intégration/IA, assertions réelles et exit code non nul en cas d'échec |
| ENG-03 | Reproductibilité | Installation depuis lockfiles dans un environnement propre macOS ARM et Linux cible, sans dépendances hôte embarquées |
| ENG-04 | Observabilité | Identifiant d'exécution, état et erreurs récupérables ; aucun « succès » si une étape obligatoire a échoué |
| ENG-05 | Documentation maintenue | Vision/exigences/architecture/statut synchronisés ; décisions structurantes avec statut et conséquences |
| ENG-06 | Extensibilité sobre | Modules remplaçables via interfaces ; pas de microservices ou agents ajoutés sans besoin évalué |

## Cas de référence à formaliser

## Données, sécurité opérationnelle et déploiement

| ID | Exigence | Critère de vérification proposé |
| --- | --- | --- |
| DATA-03 | Données de développement autorisées | Fixtures fictives, synthétiques ou publiques autorisées ; aucun document professionnel confidentiel dans le dépôt ou un outil externe |
| OPS-01 | Environnements séparés | Configurations et ressources développement/test/production distinctes ; aucune migration de test sur la base historique |
| OPS-02 | Déploiement initial local | Installation cible sur Mac Studio serveur local ; base de production vide au premier démarrage |
| OPS-03 | Constitution de la connaissance | Import après validation de l'application depuis une interface graphique sans programmation, avec provenance et validation humaine |
| AI-10 | Traitement local privilégié | Extraction/indexation locale par défaut ; toute sortie de données professionnelle vers un service externe exige une décision explicite et traçable |
| AI-11 | Choix des modèles | Aucun modèle IA définitif ne doit être présenté comme validé avant benchmark et décision documentée |

1. CDC standard et variante incompatible conservés dans `backend/data/knowledge_base`.
2. Document long avec exigence au milieu : aucune disparition silencieuse.
3. Caractéristique absente : ne pas annoncer « conforme » sans preuve.
4. Critère d'une autre catégorie : non-applicable explicite.
5. Une solution composée de plusieurs produits : couverture globale, pas moyenne
   trompeuse de scores individuels.
6. Document remplacé, index rejoué, reprise après erreur : pas de doublons ni de source périmée.
7. Correction/approbation/export : toutes les sorties référencent la bonne version.

Ces cas sont un backlog de validation, pas des tests déjà implémentés. Les seuils de
précision, coûts, latences et volumes seront définis à partir de mesures et besoins réels.
