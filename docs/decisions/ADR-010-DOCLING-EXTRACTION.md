# ADR-010 — Moteur principal d'extraction documentaire

Statut : **accepté pour S2-T05-B**  
Date : 2026-11-28  
Décideur / preuve : décision utilisateur S2-T05-B et benchmark S2-T05-A  
Exigences : AI-01, SEC-04, DATA-01, ENG-03, ENG-04

## Contexte

Les ingestors historiques extraient du texte mais exposent peu de coordonnées,
structuration de tableaux et provenance. Le benchmark S2-T05-A a comparé ce pipeline
à Docling 2.60.0 sur dix fixtures synthétiques, sans données confidentielles.

## Options

1. Conserver les ingestors historiques comme moteur principal.
2. Intégrer Docling directement dans le processus backend principal.
3. Utiliser Docling derrière un contrat indépendant, avec un adaptateur d'exécution
   local vers l'environnement uv Docling et un fallback legacy contrôlé.

## Évaluation

Docling a obtenu un rappel de marqueurs de 1,00 contre 0,80 pour la baseline,
conserve pages/coordonnées et structure les tableaux. CPU : 18,154315 s cold et
RSS maximale 4 963,438 MB ; MPS : 14,191698 s cold et RSS maximale 1 261,688 MB.
L'installation Python 3.13 arm64 est reproductible dans l'environnement expérimental.
La table à cellules fusionnées conserve les valeurs mais peut fusionner un en-tête.
Heron déclare Apache-2.0 et les modèles Docling CDLA-Permissive-2.0 ; la licence des
artefacts RapidOCR doit encore être vérifiée avant redistribution.

## Décision

Docling 2.60.0 est le moteur principal. Les modules métier consomment uniquement le
contrat `DocumentExtractor` et les schémas normalisés. `DoclingExtractor` utilise
`artifacts_path` local, désactive les services distants et peut invoquer l'environnement
uv isolé par subprocess local structuré. CPU est configurable ; MPS est tenté lorsqu'il
est disponible et le repli CPU est journalisé. `LegacyExtractor` reste disponible pour
régression et fallback contrôlé.

La persistance définitive des fragments, l'indexation et les jobs asynchrones ne sont
pas inclus dans cette décision. Le choix ne constitue pas une conformité juridique
définitive des modèles OCR.

## Conséquences

- Coût mémoire Docling à dimensionner sur Mac Studio ; pas de supposition MPS dans Docker.
- Aucun téléchargement silencieux pendant l'extraction ; les artefacts manquants sont
  une erreur explicite.
- Les sorties incomplètes, absentes ou incertaines restent visibles dans le contrat.
- Une revue de licence RapidOCR et une validation humaine des tableaux/OCR sont
  nécessaires avant déploiement avec des documents autorisés réels.

## Mise en œuvre et validation

Le contrat, les deux adaptateurs, la factory, le worker local, les tests unitaires et
le test Document Library isolé sont livrés dans S2-T05-B. La couverture du nouveau
périmètre est mesurée à 83,50 % ; le smoke test offline et l'intégration PostgreSQL /
MinIO isolée ont été exécutés avec succès.
