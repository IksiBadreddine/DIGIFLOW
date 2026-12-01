# ADR-004 — Document Intelligence

Statut : proposé. Date : 2026-11-26.

Les extracteurs actuels sont conservés comme baseline. Docling et PyMuPDF sont
candidats pour les documents complexes; Tesseract est le moteur OCR local validé.
Toute adoption doit préserver pages, tableaux, fragments, erreurs et provenance,
avec validation sur un corpus réel sans dépendre d'un service payant.
