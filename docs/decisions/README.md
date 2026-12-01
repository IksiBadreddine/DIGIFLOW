# Registre des décisions architecturales

ADR-001 (dépendances) est accepté pour S1-T01. ADR-010 accepte Docling comme moteur
principal d'extraction pour S2-T05-B, avec réserve de licence RapidOCR. Les ADR-002 à ADR-008 de S1-T02
sont proposés uniquement. La vision et les principes utilisateur sont validés ; la
proposition de monolithe modulaire et les choix RAG/vectoriels/LLM/agents/sources
restent ouverts.

ADR-011 accepte PostgreSQL et un worker Python indépendant comme file persistante de
S2-T05-C, avec leases, reprise et compensation MinIO.

Créer un fichier `NNNN-titre-court.md` lorsqu'une décision réelle doit être instruite.
Ne pas attribuer une approbation à l'utilisateur par simple rédaction d'un document.

## Modèle

```markdown
# NNNN — Titre

Statut : proposé | accepté | rejeté | remplacé
Date : YYYY-MM-DD
Décideur / preuve de validation : à renseigner
Exigences concernées : identifiants de REQUIREMENTS.md

## Contexte

Besoin, contraintes, état actuel et mesures disponibles.

## Options

Alternatives raisonnables, dont conserver l'existant lorsque pertinent.

## Évaluation

Critères, essais reproductibles, résultats et limites.

## Décision

Choix explicite ; tant qu'il est proposé, indiquer ce qui reste à valider.

## Conséquences

Coût, sécurité, qualité, exploitation, portabilité et réversibilité.

## Mise en œuvre et validation

Étapes, tests, migration/retour arrière, documents à mettre à jour.
```
