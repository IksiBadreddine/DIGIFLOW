# ADR-002 — Monolithe modulaire et workers

Statut : accepté. Date : 2026-11-27.

Le monolithe modulaire est adopté comme architecture d'exécution de DIGIFLOW : il réduit la complexité
opérationnelle tout en séparant les domaines et permet d'extraire un worker si une
mesure de durée/charge le justifie. Microservices et service mesh sont reportés.
La technologie d'exécution des workers reste ouverte. Les tests de contrats et la
mesure de charge restent requis avant d'extraire un worker ou un service.
