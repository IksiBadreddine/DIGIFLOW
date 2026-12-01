# ADR-005 — RAG et embeddings

Statut : proposé. Date : 2026-11-26.

Le pipeline cible combine filtres lexicaux et vectoriels, puis reranking si le gain
est mesuré. OpenAI et Ollama restent interchangeables; BGE-M3 est candidat local.
Chaque résultat doit retourner version et passage source. Décision après benchmark
qualité/coût/confidentialité/latence; aucun appel IA payant n'est requis ici.
