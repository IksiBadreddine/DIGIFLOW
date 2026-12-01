# Frontières des modules

Structure cible sous `backend/app/` :

```text
app/
  core/            # configuration, erreurs, identifiants, observabilité
  api/v1/          # routes et schémas HTTP
  modules/
    documents/ manufacturers/ products/ standards/
    requirements/ compliance/ solutions/ offers/ history/
  ai/              # ports et pipelines IA
  infrastructure/  # DB, MinIO, recherche, fournisseurs
  workers/         # tâches longues et reprise
```

Les modules métier dépendent de `core` et de contrats partagés, jamais d'un routeur
ou d'un client externe. `documents` fournit les versions et fragments; `manufacturers`
fournit les fabricants, alias et filtres de domaines; `requirements`
les exigences extraites; `compliance` produit les décisions; `solutions` assemble les
équipements; `offers` versionne BOQ, rédaction et export; `history` journalise les
événements. `ai` consomme ces contrats sans devenir la source de vérité métier.

Le code prototype reste en place pendant la migration. Chaque déplacement doit avoir
un adaptateur, des tests de contrat et un critère de retrait explicite.
