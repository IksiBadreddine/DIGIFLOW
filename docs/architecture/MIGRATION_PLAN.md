# Plan de migration progressive

| Existant | Conserver | Refactoriser | Remplacer/supprimer ensuite | Pré-requis |
|---|---|---|---|---|
| `backend/main.py`, routers | contrats HTTP utiles | routes minces, dépendances | supprimer orchestration métier | tests API |
| `backend/ingestion/` | extracteurs et fixtures | provenance, états, idempotence | doublons/troncatures | tests formats |
| `services/llm_service.py` | providers interchangeables | ports, sorties structurées | prompts couplés aux routes | jeux annotés |
| `vector_store.py` / Chroma | fixtures et interface | versions, filtres, citations | Chroma si benchmark favorable | benchmark RAG |
| modèles/services SQL | données lisibles | migrations, identifiants | schémas divergents | inventaire DB |
| `routers/offer.py`, DOCX | export utile | offre versionnée et revue | fichiers session seuls | tests cohérence |
| `minio_watcher.py` | idée de reprise | worker durable | thread daemon | protocole jobs |

Ordre : contrats et observabilité, documents/preuves, exigences/conformité,
solution/BOQ/offres, puis workers et recherche. Aucun ancien module n'est supprimé
pendant S1-T02; chaque bascule reste réversible.
