# ADR-003 — Persistance relationnelle et index vectoriel

Statut : proposé. Date : 2026-11-26.

PostgreSQL reste la source transactionnelle. pgvector est candidat pour rapprocher
données, filtres et preuves; Chroma reste l'adaptateur actuel durant la transition.
Aucun remplacement n'est décidé sans benchmark de rappel, filtrage, reconstruction,
latence et exploitation sur un corpus annoté.
