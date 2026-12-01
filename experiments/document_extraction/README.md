# Document extraction benchmark (S2-T05-A)

This directory is an isolated experiment. It is not imported by the backend and
does not change the root `pyproject.toml` or `uv.lock`.

The corpus is generated locally from synthetic French/English content. It contains
no professional or confidential data. Generated outputs, virtual environments and
downloaded model caches are ignored by Git.

## Reproduction

```bash
cd experiments/document_extraction
uv venv --python 3.13 .venv
uv sync --locked
uv run python scripts/generate_corpus.py
uv run python scripts/benchmark.py --engine historical --output results/historical.json
DOCLING_ARTIFACTS_PATH=$PWD/models uv run python scripts/benchmark.py --engine docling --device cpu --output results/docling_cpu.json
DOCLING_ARTIFACTS_PATH=$PWD/models uv run python scripts/benchmark.py --engine docling --device mps --output results/docling_mps.json
```

Préchargement officiel des modèles :

```bash
uv run docling-tools models download layout tableformer rapidocr --output-dir models
```

Après préchargement, les mesures utilisent `HF_HUB_OFFLINE=1`,
`DOCLING_ALLOW_REMOTE_SERVICES=0`, `DOCLING_SERVICES_ENABLED=0` et
`artifacts_path=models`. Cela désactive les téléchargements/services Docling, mais
ne constitue pas une isolation réseau au niveau du système d'exploitation ; cette
limite est explicitement conservée dans le rapport. Si Docling ou un modèle manque,
le résultat est enregistré comme bloqué plutôt que traité comme un succès.
