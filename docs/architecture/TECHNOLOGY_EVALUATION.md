# Évaluation technologique

| Candidat | Besoin | Alternative | Compatibilité/risque | Validation requise |
|---|---|---|---|---|
| Alembic | migrations versionnées | SQL manuel | faible risque, à aligner SQLAlchemy | migration vide puis schéma |
| pgvector | recherche dans PostgreSQL | Chroma, moteur dédié | simplifie exploitation; index/volume à mesurer | rappel, filtres, reconstruction |
| Docling / PyMuPDF | documents complexes | extracteurs actuels | poids/licences et macOS ARM à vérifier | corpus PDF/DOCX annoté |
| Tesseract | OCR local | moteur cloud | déjà disponible; qualité variable | CER/WER eng/fra |
| BGE-M3 | embeddings locaux | OpenAI/HuggingFace actuel | poids, mémoire, licence à vérifier | benchmark rappel/coût |
| reranking | précision top-k | top-k vectoriel | latence et modèle à mesurer | jeu annoté |
| LangGraph | workflows persistants | orchestration applicative | complexité/état supplémentaire | reprise + validation humaine |
| Celery/Redis | jobs longs | worker léger | exploitation supplémentaire | durée, reprise, charge |
| React TypeScript | contrats UI | React JS actuel | migration progressive | type-check des écrans |
| pytest/Ruff/Playwright/CI | qualité automatisée | runner actuel | outillage à intégrer sans upgrade global | pipeline isolé |

Aucun résultat de benchmark n'est affirmé ici. Les licences exactes et les conditions
de redistribution doivent être vérifiées avant commercialisation; la décision dépend
du corpus, du volume et des contraintes de déploiement Linux/macOS ARM.
