# Docling installation diagnostic

Date: 28 novembre 2026 — branche `DigiFlow-V1-`.

## Cause

La première résolution a échoué avec la contrainte exacte :

```text
docling==2.60.0 depends on pillow>=10.0.0,<12.0.0
project depends on pillow==12.3.0
requirements are unsatisfiable
```

Le manifeste expérimental a donc été corrigé vers `pillow==11.3.0`. Le manifeste
racine et son lockfile n'ont pas été modifiés pour cette expérimentation.

Les premiers téléchargements semblaient silencieux, mais le diagnostic a confirmé
qu'il ne s'agissait pas d'un verrou : aucun processus uv persistant, aucun détenteur
de `.venv/.lock`, 12 Go de cache uv et 197 Go d'espace disque disponible. Les
artefacts Hugging Face ont simplement demandé plusieurs minutes de transfert.

## Commandes et preuves

```text
uv sync --locked -v --no-progress
Resolved 123 packages in 19ms
Checked 101 packages in 13ms

uv pip install --python .venv/bin/python --dry-run docling==2.60.0 pillow==11.3.0
Checked 2 packages in 46ms
Would make no changes
```

PyPI a répondu HTTP 200 pour la métadonnée Docling 2.60.0 et Hugging Face HTTP 307
vers le dépôt de modèle Docling. `uname -m` renvoie `arm64`; les bibliothèques
`docling_parse` et `torch` installées sont des binaires Mach-O arm64.

## État final

`DocumentConverter` s'importe dans Python 3.13.12. Les modèles sont préchargés avec
`docling-tools models download layout tableformer rapidocr` dans `models/`; la taille
mesurée est 588,23 MB. Le smoke test offline CPU passe avec
`HF_HUB_OFFLINE=1`, `DOCLING_ALLOW_REMOTE_SERVICES=0`,
`DOCLING_SERVICES_ENABLED=0` et `artifacts_path=models`.
