# DIGIFLOW — instructions de contribution

## Contexte à lire

Lire [la vision](docs/PRODUCT_VISION.md), [les exigences](docs/REQUIREMENTS.md),
[l'architecture](docs/ARCHITECTURE.md) et [l'état réel](docs/PROJECT_STATUS.md).
L'[audit initial](docs/audit/INITIAL_AUDIT.md) documente les limites du prototype.
Vérifier les affirmations dans le code actuel avant d'implémenter un changement.
Une proposition documentaire n'est pas une décision validée ; les choix structurants
encore ouverts sont décrits dans [docs/decisions](docs/decisions/README.md).

## Périmètre produit validé

DIGIFLOW V1 est une AI Presales Platform couvrant réseaux/télécoms, data centers,
câblage cuivre/fibre, vidéosurveillance, contrôle d'accès et détection incendie.
Les quatre piliers sont Knowledge Management, AI Presales Engine, Offer Management
et Business Management limité à l'historique et la traçabilité.
La gestion complète des utilisateurs, organisations, clients, projets et collaborations
est reportée. Les contrôles d'accès techniques restent indispensables.
Ne pas développer prématurément les fonctions SaaS reportées.

## Règles de travail

- Vérifier la branche et `git status` avant toute mutation. La mission Sprint 0 cible
  `DigiFlow-V1-` ; respecter la branche explicitement demandée dans les missions suivantes.
- Préserver les modifications de l'utilisateur et les données locales. Ne pas changer
  une autre branche, réécrire l'historique, committer ou pousser sans instruction explicite.
- Ne jamais afficher ni copier les valeurs de secrets. Pour un audit, rapporter uniquement
  fichier, numéro de ligne, nom de variable et catégorie de problème.
- Ne pas versionner `.env`, dépendances installées, bases vectorielles, uploads,
  offres de session ou exports générés. Conserver les lockfiles et les fixtures validées.
- Préférer des changements limités, des interfaces explicites et des règles déterministes
  aux dépendances ou abstractions supplémentaires sans besoin démontré.
- Séparer extraction, stockage, recherche, évaluation de conformité et rédaction.
- Ne pas supprimer de fonctionnalités pour faire passer une vérification.

## Exactitude métier et IA

- Ne jamais inventer une caractéristique technique ou une preuve documentaire.
- Préserver toutes les exigences : aucune troncature silencieuse admise dans la cible.
- Distinguer conformité, conformité partielle, non-conformité, non-applicabilité et
  absence de preuve. Le contrat définitif des statuts doit être explicite et testé.
- Aucun score de conformité métier hardcodé dans les nouvelles implémentations.
- Relier une décision à l'exigence, au produit/version, à la source/version et au passage
  justificatif. Les données manquantes ne sont pas une preuve de conformité.
- Prévoir une validation humaine des résultats critiques et tracer les corrections.
- RAG, fournisseur LLM, moteur vectoriel, agents et sources externes restent ouverts :
  les composants actuels ne constituent pas un choix définitif pour la cible.

## Données, environnements et déploiement local

- Pendant le développement, utiliser exclusivement des données fictives, synthétiques
  ou publiques dont l'utilisation est autorisée. Aucune donnée professionnelle
  confidentielle ne doit entrer dans le dépôt, les fixtures, les journaux ou les outils
  externes de développement.
- Séparer strictement les environnements développement, test et production. La base
  métier de production démarre vide ; la véritable base de connaissances est constituée
  après validation et déploiement de l'application, depuis une interface graphique
  utilisable sans programmation.
- Le déploiement local cible un Mac Studio servant de serveur. L'extraction et
  l'indexation sont automatisées, mais les connaissances et corrections critiques
  restent soumises à une validation humaine traçable.
- Privilégier un traitement IA entièrement local. Aucune donnée professionnelle ne
  quitte l'environnement sans décision explicite, fournisseur, rétention et contrôle
  documentés. Le choix définitif des modèles IA n'est pas encore validé.

## Vérification et documentation

La suite locale de référence est `uv run pytest backend/tests -m 'not integration and
not evaluation'`; la couverture cible `backend/app`. Les tests d'intégration exigent
explicitement `DIGIFLOW_INTEGRATION=1`, `TEST_DATABASE_URL` pointant exactement vers
`digiflow_test` et un bucket `digiflow-test-*`. Ne jamais réutiliser la base historique.

- Exécuter des vérifications adaptées au changement. Distinguer tests unitaires,
  intégration locale, tests nécessitant des services et évaluations IA payantes.
- Ne pas lancer globalement les anciens `test_*.py` : plusieurs appellent un LLM,
  écrivent en base ou demandent une saisie interactive. Voir la sélection sans réseau
  dans [BASELINE_CHECKS.md](docs/audit/BASELINE_CHECKS.md).
- Un test d'ingestion image réussi avec un libellé de repli ne prouve pas que l'OCR marche.
- Documenter commande, environnement, résultat, erreur et contrôle non exécuté.
  Ne jamais annoncer un test réussi s'il n'a pas été exécuté.
- Mettre à jour les documents concernés et `docs/PROJECT_STATUS.md` avec les changements.
- Les instructions explicites de l'utilisateur priment sur ces règles de contribution.
