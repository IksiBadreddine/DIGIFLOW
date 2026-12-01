# Benchmark d'extraction documentaire — S2-T05-A

Statut : benchmark validé, servant de référence à l'intégration modulaire S2-T05-B.
Branche : `DigiFlow-V1-`. Toutes les fixtures sont synthétiques.

## Périmètre et environnement

Le pipeline historique audité est celui de `backend/ingestion/` : PyPDF2 pour le
texte PDF page par page, `python-docx` pour paragraphes et tableaux DOCX,
`pandas`/`openpyxl` pour les feuilles Excel, Pillow pour le chargement d'images et
`pytesseract` pour l'appel OCR Tesseract. Les ingestors de datasheet et de normes
ajoutent des heuristiques ; l'ingestor datasheet possède un chemin LLM optionnel,
désactivé pour ce benchmark. PyMuPDF (`fitz`) n'est ni installé ni utilisé par le
pipeline actif.

Mesure locale : Python 3.13.12, macOS 27.0.1 arm64, Tesseract 5.5.4, langues `eng`
et `fra` disponibles, torch 2.13.0 avec MPS construit et disponible. Les versions
et métadonnées de licence observées sont dans
`experiments/document_extraction/results/environment.json` ; elles ne remplacent
pas une revue juridique des licences des modèles. Les paquets mesurés incluent
PyPDF2 3.0.1 (BSD), pypdf 6.10.2 (BSD-3-Clause), pytesseract 0.3.13 (Apache),
Pillow 12.3.0 (MIT-CMU), openpyxl 3.1.5 (MIT), python-docx 1.2.0 (MIT), pandas
3.0.3 (BSD), reportlab 5.0.0 (BSD), easyocr 1.7.2 (Apache) et torch 2.13.0
(licence composite déclarée par le paquet), ainsi que camelot-py 2.0.0 (MIT),
pdfplumber 0.11.10 (MIT) et pdf2image 1.17.0 (MIT). Camelot, pdfplumber, pdf2image
et easyocr sont déclarés dans les dépendances, mais ne sont pas appelés par les
ingestors historiques exécutés ici. Toute licence de modèle doit être vérifiée
séparément avant redistribution.

## Corpus et méthode

`experiments/document_extraction/scripts/generate_corpus.py` crée dix documents :
PDF natif, PDF deux colonnes, tableau technique, cellules fusionnées, PDF scanné,
schéma, PDF de 40 pages, DOCX, XLSX et PNG. Les marqueurs, valeurs techniques,
langues et nombre de pages attendus sont dans `corpus/expected.json`. Un PDF
invalide est créé temporairement pour le contrôle d'échec puis supprimé.

Chaque fichier est exécuté deux fois par moteur (premier passage « cold », second
« hot »). Le script mesure le temps mur, le pic RSS du processus, les marqueurs et
valeurs attendus, l'ordre des marqueurs, les pages, tableaux, images et la présence
de coordonnées. Ces indicateurs complètent le texte extrait ; le nombre de
caractères seul n'est pas utilisé.

Reproduction :

```bash
cd experiments/document_extraction
uv lock
uv sync --locked
uv run python scripts/generate_corpus.py
uv run python scripts/benchmark.py --engine historical --output results/historical.json
uv run python scripts/benchmark.py --engine docling --output results/docling.json
```

`uv.lock` ici est celui de l'expérimentation et ne modifie pas le lockfile racine.

## Résultats observés

### Pipeline historique

Exécution réelle : 20 cas réussis (10 fichiers × cold/hot) et un échec attendu sur
le PDF invalide (`PdfReadError: EOF marker not found`). Temps total des dix cold :
0,342194 s (moyenne 34,219 ms, médiane 4,332 ms, maximum 234,183 ms) ; temps
total hot : 0,149932 s (moyenne 14,993 ms, médiane 0,600 ms, maximum 135,387 ms).
Le pic RSS enregistré par le processus n'est pas une isolation mémoire par document.

Les marqueurs attendus ont été retrouvés sur 8/10 fichiers (rappel moyen 0,80).
Les PDF natifs et le PDF long conservent le texte et les 40 pages, mais aucune
coordonnée n'est produite. Le PDF scanné ne fournit aucun texte au chemin PyPDF2
(rappel 0), et le schéma image n'est pas interprété sémantiquement. Le tableau PDF
est aplati en texte : il n'est pas retourné comme tableau structuré. DOCX retourne
un tableau et XLSX deux feuilles/tableaux. Le PNG passe par Tesseract et conserve
une image ; les coordonnées OCR ne sont pas exposées par cet adaptateur.

Exemples issus du JSON produit : `03_datasheet_table.pdf` a un rappel de marqueurs
et de valeurs de `1.0`, tandis que `05_scanned.pdf` a un rappel de `0.0` ; le cas
`invalid.pdf` est enregistré avec `status=failed` et `PdfReadError`.

### Docling — installation récupérée

Le diagnostic a séparé deux problèmes. La première résolution était réellement
incompatible : Pillow 12.3.0 ne satisfaisait pas la contrainte de Docling 2.60.0
(`pillow>=10,<12`). Le manifeste expérimental a été corrigé vers Pillow 11.3.0,
sans toucher au manifeste racine. Les premiers `uv sync` semblaient bloqués parce
qu'ils transféraient silencieusement plusieurs gros artefacts ; il n'y avait ni
processus uv persistant ni verrou détenu. Le cache uv faisait 12 Go, le disque
disposait de 197 Go libres et l'environnement faisait 1,1 Go. Après achèvement des
transferts, `uv sync --locked -v` termine avec `Resolved 123 packages` et
`Checked 101 packages`; `uv pip install --dry-run docling==2.60.0 pillow==11.3.0`
ne propose aucun changement.

PyPI répond HTTP 200, Hugging Face répond HTTP 307 vers le dépôt Docling, et les
extensions installées sont bien Mach-O arm64 pour Python 3.13.12. Docling 2.60.0,
`DocumentConverter`, `docling-parse` 4.7.3 et torch 2.15.0 sont importables.

Les modèles officiels ont été préchargés avec `docling-tools models download` dans
`experiments/document_extraction/models` : layout Heron, TableFormer accurate/fast
et RapidOCR. Taille mesurée : 588,23 MB. Les README déclarent Heron Apache-2.0 et
Docling Models CDLA-Permissive-2.0 ; les artefacts RapidOCR téléchargés ne portent
pas de fichier de licence local et doivent faire l'objet d'une vérification avant
redistribution. L'inventaire complet est dans `results/environment.json`.

### Mesures Docling

Le benchmark a été exécuté avec `artifacts_path=models`, `enable_remote_services=False`,
`HF_HUB_OFFLINE=1`, sur les mêmes 10 fixtures. CPU : 20 succès et 1 échec attendu
sur le PDF invalide ; temps cold total 18,154315 s (moyenne 1,815431 s), hot
14,286548 s (moyenne 1,428655 s), RSS maximale observée 4 963,438 MB. MPS :
20 succès et 1 échec attendu ; cold 14,191698 s (moyenne 1,419170 s), hot
11,528137 s (moyenne 1,152814 s), RSS maximale 1 261,688 MB. Le smoke test
offline CPU a réussi (exit 0, 234 caractères). La disponibilité MPS et l'allocation
d'un tenseur ont été vérifiées dans le même runtime autorisé ; les exécutions non
autorisées peuvent signaler MPS indisponible, ce qui est une différence de permission
du sandbox et non une mesure Docling.

Par type : les 10 fichiers réussissent avec un rappel de marqueurs de 1,0 ; le scan
français est OCRisé avec ses coordonnées de page, le PNG conserve une image et les
PDF natifs/multicolonnes/contenant le schéma conservent les pages et coordonnées.
Le tableau technique restitue exactement les cellules TAB-001 à TAB-003, quantités,
unités et débits. La table à cellules fusionnées conserve les valeurs, mais fusionne
la ligne d'en-tête `Quantity Unit` : cette limite est enregistrée, pas masquée. Le
PDF de 40 pages restitue 40 pages. Le PDF invalide produit
`ConversionError: Input document invalid.pdf is not valid.`

### Comparaison synthétique

| Critère (10 fichiers, hors invalide) | Historique | Docling CPU | Docling MPS |
| --- | ---: | ---: | ---: |
| Rappel moyen des marqueurs | 0,80 | 1,00 | 1,00 |
| Temps cold total | 0,342194 s | 18,154315 s | 14,191698 s |
| Temps hot total | 0,149932 s | 14,286548 s | 11,528137 s |
| Coordonnées/pages structurées | Non | Oui | Oui |
| Table PDF structurée | Non | Oui | Oui |
| RSS maximale observée | non isolée | 4 963,438 MB | 1 261,688 MB |

Les temps historiques sont ceux déjà enregistrés dans `historical.json` et n'ont
pas été recalculés dans cette récupération. Docling est donc plus coûteux sur ce
petit corpus, mais apporte une structure de sortie et une couverture OCR/tableaux
que les adaptateurs historiques n'exposent pas.

## Contrat de sortie commun proposé

Indépendamment du moteur retenu, l'adaptateur devrait retourner un objet versionné :

```json
{
  "engine": "name@version",
  "status": "completed|partial|failed",
  "source": {"path": "logical-name", "sha256": "...", "media_type": "..."},
  "metadata": {"title": null, "language": null, "page_count": 0},
  "pages": [{"number": 1, "text": "...", "blocks": [], "bbox": null}],
  "tables": [{"page": 1, "headers": [], "rows": [], "bbox": null}],
  "images": [{"page": 1, "mime_type": "image/png", "sha256": "...", "bbox": null}],
  "provenance": {"extractor_config": {}, "model_ids": [], "created_at": "..."},
  "warnings": [],
  "error": null
}
```

`partial` est obligatoire lorsqu'une page, un tableau, une image ou une couche OCR
n'a pas pu être traitée. Les coordonnées et la provenance doivent être optionnelles
mais explicites, et les versions de fichier et de moteur doivent être conservées.

## Recommandation et limites

Docling est désormais un candidat techniquement viable sur Mac Studio arm64 :
installation Python 3.13 réussie, extraction locale CPU/MPS, OCR, tableaux,
coordonnées, provenance de page et fonctionnement offline vérifiés. Il améliore
nettement la couverture structurée du pipeline historique, mais la table fusionnée
montre qu'une validation métier des sorties reste nécessaire. La consommation CPU
mesurée est élevée (RSS maximale proche de 5 Go) ; le dimensionnement mémoire doit
être confirmé sur le Mac Studio cible et sur un corpus plus large.

Recommandation mise en œuvre en S2-T05-B : conserver l'adaptateur historique comme
baseline de régression et utiliser Docling derrière le contrat commun, via un
adaptateur local vers l'environnement uv isolé. Cette intégration reste soumise à
la revue des licences RapidOCR, aux tests de documents réels autorisés et à la
validation humaine des tableaux/OCR. La persistance des fragments, l'indexation et
les jobs asynchrones restent hors périmètre ; le choix de redistribution des
artefacts RapidOCR n'est pas encore juridiquement validé.
