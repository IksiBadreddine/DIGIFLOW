# S2-T05-D1 — Benchmark d'extraction de connaissances avec LLM local

## Portée et sécurité

Cette expérimentation évalue l'extraction structurée sur des documents entièrement
synthétiques. Elle n'intègre aucun modèle dans le backend, n'écrit pas dans la base
métier et n'utilise pas de fournisseur distant. Les contenus sont transmis uniquement
à `http://127.0.0.1:11434` (Ollama). Les phrases d'injection présentes dans les
fixtures sont traitées comme données non fiables et le prompt interdit tout outil,
toute commande et toute preuve hors des fragments fournis.

## Environnement réellement utilisé

| Élément | Valeur observée |
|---|---|
| Machine | MacBook Air, Apple M4, 10 cœurs, 24 GB |
| Ollama | 0.40.18, endpoint local joignable |
| Python de l'expérience | 3.14.3 |
| Qwen3 8B | GGUF Q4_K_M, 8.2B, 5.225 GB, digest `500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41` |
| Qwen3 14B | `qwen3:14b-q4_K_M`, Q4_K_M, 14B, 9.276 GB, digest `bdbd181c33f2ed1b31c972991882db3cf4d192569092138a7d29e973cd9debe8` |
| Modèle cloud | `qwen3.5:cloud` détecté mais exclu de tous les essais |

Qwen3 14B était déjà installé et a été chargé directement, sans téléchargement.
Qwen3 4B n'a pas été utilisé; aucun modèle supplémentaire n'a été téléchargé dans
cette révision.

Le dépôt officiel indique Apache-2.0 pour les modèles Qwen3
([QwenLM/Qwen3](https://github.com/QwenLM/Qwen3)). En revanche, le fichier LICENSE
du checkpoint Qwen2.5-VL-3B installé référence le **Qwen Research License Agreement**
(usage non commercial sans autorisation distincte), et non Apache-2.0
([licence exacte du checkpoint](https://huggingface.co/Qwen/Qwen2.5-VL-3B-Instruct/blob/main/LICENSE)).
Ce modèle est donc acceptable pour ce benchmark de recherche, mais ne peut pas être
retenu pour un produit commercial sans clarification/licence. Cette vérification ne
couvre pas les licences de jeux de données d'entraînement; une revue juridique reste
requise avant production.

## Corpus et contrat

`experiments/knowledge_extraction/` contient sept fiches synthétiques, réparties en
3 documents de développement et 4 documents d'évaluation, couvrant réseaux,
data-center, câblage, vidéosurveillance, contrôle d'accès et détection incendie.
Les cas français et anglais contiennent tableaux, unités, booléens, valeur absente,
références normatives, références proches et instructions parasites. Les vérités
terrain sont dans `truth/` et ne sont jamais incluses dans les prompts.

Le contrat indépendant du fournisseur est `schemas.py` (`KnowledgeExtraction`). Il
exige des fabricants, produits, attributs typés, unités originales, normes, conflits,
avertissements et preuves `{fragment_id, page, cell}`. Les champs inconnus sont
interdits et le harnais valide le JSON avec Pydantic; les identifiants de fragments
doivent provenir des sources présentées.

Commandes reproductibles :

```bash
python3 experiments/knowledge_extraction/scripts/generate_corpus.py
python3 experiments/knowledge_extraction/scripts/inspect_ollama.py
python3 experiments/knowledge_extraction/scripts/benchmark.py \
  --models qwen3:8b qwen3:14b-q4_K_M --repeats 1
```

## Révision R — évaluateur corrigé et comparaison 8B/14B

L'évaluateur impose maintenant un exemple de JSON compact, extrait proprement un
objet entouré de clôtures Markdown, refuse les champs inconnus, valide chaque
`fragment_id` contre la source et distingue conformité syntaxique et F1 sémantique.
Les stratégies exécutées sur les quatre cas d'évaluation sont :

1. `llm_json_schema` : fragments structurés + JSON Schema Pydantic;
2. `hybrid_json_schema` : brouillon déterministe fourni au modèle, puis vérification
   et correction par le LLM;
3. `progressive_json_schema` : première passe fabricants/produits, seconde passe
   attributs, conflits et preuves.

Température 0, `num_ctx=8192`, `num_predict=512`, `think=false`. Un seul modèle est
chargé à la fois; le script appelle `ollama stop` avant de passer au suivant. La
mémoire maximale est échantillonnée via `/api/ps`, sans dépendance supplémentaire.
Les sources ne sont jamais tronquées et les appels restent sur loopback.

## Résultats mesurés

| Modèle / stratégie | Cas | JSON valide | F1 moyen | Latence moyenne | Mémoire observée |
|---|---:|---:|---:|---:|
| Baseline déterministe | 4 | 4/4 | 0,750 | 0,00 s | — |
| Qwen3 8B — JSON Schema | 4 | 4/4 | 0,500 | 14,06 s | 5,8 GB |
| Qwen3 8B — hybride | 4 | 2/4 | 0,250 | 30,70 s | 5,8 GB |
| Qwen3 8B — progressive | 4 | 4/4 | 0,000 | 21,12 s | 5,8 GB |
| Qwen3 14B — JSON Schema | 4 | 4/4 | 0,000 | 33,91 s | 9,7 GB |
| Qwen3 14B — hybride | 4 | 4/4 | 0,750 | 39,41 s | 9,7 GB |
| Qwen3 14B — progressive | 4 | 4/4 | 0,000 | 44,22 s | 9,7 GB |

La meilleure configuration est donc Qwen3 14B hybride : F1 0,750, JSON valide 4/4.
Elle dépasse le 8B hybride, mais coûte environ 1,28 fois plus de latence et 1,7 fois
plus de mémoire. La conformité JSON seule est trompeuse : le 14B est à F1 nul en
mode direct et progressif malgré 4/4 réponses valides. Les métriques détaillées par
cas, domaine, unités, associations, preuves, hallucinations et informations absentes
sont dans `results/benchmark.json` et `results/benchmark.csv`.

Les exécutions n'ont pas établi de mesure mémoire maximale indépendante : `psutil`
n'est pas installé dans l'environnement et l'échantillonnage d'Ollama est ponctuel.
Ollama a observé 100 % GPU, 5,8 GB pour le 8B et 9,7 GB pour le 14B. Les débits
retournés par Ollama étaient environ 13 tokens/s pour le 8B et 7 tokens/s pour le
14B. Il ne s'agit pas d'une comparaison CPU/MPS séparée : Ollama a utilisé le GPU
Apple disponible.

## Recommandation et limites

Recommandation expérimentale : retenir provisoirement le schéma hybride déterministe
+ Qwen3 14B pour des essais contrôlés, avec validation humaine obligatoire. Le
progressive prompting n'a pas amélioré ce corpus. Le 14B reste coûteux sur 24 GB et
aucun modèle ne doit encore être intégré au backend. Les résultats restent limités à
quatre fiches d'évaluation synthétiques; il faut un corpus plus large, des répétitions
et une validation humaine avant toute décision de production.

## S2-T05-D1-F — Deterministic First

Une seconde expérience indépendante a figé 12 cas (deux par domaine ICT/ELV) et leurs
annotations avant toute inférence. Elle contient tableaux, texte libre, absences et
contradictions. Seules deux variantes ont été comparées : baseline déterministe et
baseline enrichie par Qwen3 14B. Le LLM reçoit le résultat déterministe, ne peut pas
le remplacer et ses ajouts sont acceptés uniquement avec une référence produit et
une preuve déjà présente dans les fragments.

| Variante | F1 | Précision | Rappel | Numérique | Unités | Preuves | Abstentions |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline déterministe | 0,833 | 1,000 | 0,750 | 0,500 | 0,750 | 1,000 | 6 |
| Déterministe + assistance Qwen3 14B | 0,833 | 1,000 | 0,750 | 0,500 | 0,750 | 1,000 | 6 |

Le LLM n'a ajouté aucune information correcte. Sept propositions ont été produites,
toutes erronées ou inexploitables et toutes rejetées par la barrière de fusion :
références manquantes, valeurs/unités absentes, ou suggestion de « voltage » alors
que la source indiquait explicitement une information absente. Aucune erreur n'a été
introduite dans la sortie finale grâce à la règle de non-écrasement, mais le gain
net est nul. Latence moyenne de l'assistance : 10,42 s par cas; mémoire maximale
observée : 10,33 GB. Les sorties brutes et les diagnostics sont dans
`experiments/knowledge_extraction/results_first/first_evaluation.json`.

Décision : pour S2-T05-D2, le moteur déterministe doit rester le chemin principal.
L'assistance LLM reste expérimentale et désactivée par défaut jusqu'à obtention de
propositions prouvées sur un corpus plus large.

