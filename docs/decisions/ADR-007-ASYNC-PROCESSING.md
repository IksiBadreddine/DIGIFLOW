# ADR-007 — Traitements asynchrones

Statut : proposé. Date : 2026-11-26.

Les uploads, OCR, indexations et exports doivent exposer état, tentatives, erreurs et
idempotence. Celery/Redis est candidat; un worker intégré suffit pour la première
mesure. Le choix dépendra des durées, du débit et de la reprise après panne, non d'une
préférence d'outillage.
