# ADR-009 — Migrations SQL versionnées

Statut : proposé. Date : 2026-11-27.

Alembic est retenu comme mécanisme cible pour versionner les changements SQLAlchemy;
`create_all` ne doit pas être le mécanisme de production. La configuration et
`env.py` utilisent les settings centralisés et `Base.metadata`. La première révision
doit être générée et examinée sur une base PostgreSQL jetable après installation
d'Alembic; aucune base historique n'est modifiée ici.
