# ADR-012 — Deterministic First, LLM Assisted

## Statut

Adopté comme règle d'architecture pour S2-T05-D2; l'assistance reste désactivée par
défaut et sa persistance/publication est reportée à S2-T05-D3.

## Contexte

Les benchmarks Qwen3 8B/14B montrent que la conformité JSON ne garantit pas la
qualité sémantique. Une expérience indépendante de 12 cas, deux par domaine ICT/ELV,
a comparé une extraction déterministe à la même extraction enrichie par Qwen3 14B.

## Décision proposée

1. L'extraction déterministe est la source de vérité opérationnelle.
2. Un LLM local peut proposer uniquement des informations non résolues.
3. Une proposition doit contenir une référence produit correspondante et une preuve
   dont le `fragment_id` existe dans la source.
4. Le LLM ne peut jamais écraser une valeur déterministe.
5. Toute proposition rejetée est journalisée pour revue humaine.
6. L'assistance reste désactivée par défaut tant qu'elle n'améliore pas la précision,
   le rappel et les preuves sur un corpus représentatif.

## Preuve expérimentale

Sur 12 cas figés, la baseline a obtenu F1 0,833, précision 1,000 et rappel 0,750.
L'assistance Qwen3 14B a obtenu exactement les mêmes scores : zéro ajout correct,
sept propositions rejetées et zéro erreur introduite dans la sortie finale grâce au
garde-fou. La mémoire maximale observée était 10,33 GB par modèle chargé.

## Conséquences

Le système reste explicable et sûr face aux hallucinations, mais certaines valeurs
ambiguës restent abstentionnées. Une future activation nécessite un corpus annoté plus
large, des critères d'acceptation par domaine et une validation humaine traçable.

## Implémentation S2-T05-D2

`backend/app/ai/knowledge_extraction/` fournit le contrat Pydantic, le context builder,
l'interpréteur de tableaux, les règles d'entités/spécifications/unités, la validation
des preuves, la détection de conflits et le service déterministe. Le protocole
`LLMKnowledgeAssistant` est facultatif; aucune dépendance Ollama ni écriture métier
n'est initialisée par défaut.
