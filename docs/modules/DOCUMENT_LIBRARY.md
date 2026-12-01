# Document Library

Le module gère les documents logiques, leurs versions, les métadonnées, l'archivage,
les preuves d'audit et le stockage privé MinIO. Il ne réalise ni extraction LLM ni
indexation vectorielle.

Routes : `POST/GET /api/v1/documents`, `GET/PATCH /api/v1/documents/{id}`, téléchargements
de document/version, `POST /api/v1/documents/{id}/versions` et
`POST /api/v1/documents/{id}/archive`.

Les fichiers identiques sont dédupliqués par SHA-256; une nouvelle version est créée
pour un même document logique lorsque le contenu change. Un upload MinIO réussi suivi
d'un échec SQL est compensé uniquement si l'objet courant n'est pas référencé.
L'authentification complète reste hors périmètre et l'accès est réservé au développement
local isolé.

La suite automatisée couvre le service (validation, formats, déduplication, versions,
transactions et compensation) ainsi que le cycle REST sur PostgreSQL `digiflow_test`
et un bucket MinIO de test dédié. La couverture mesurée du module est de 89,89 %.
