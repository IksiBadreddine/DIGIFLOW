# Local knowledge extraction benchmark

This experiment is supplier-neutral and writes no business data. `generate_corpus.py`
creates six synthetic documents (three development, three evaluation) and truths that
are stored separately from the model input. `benchmark.py` compares a deterministic
baseline with text, structured-fragment and JSON-Schema Ollama prompts. Only
`127.0.0.1:11434` is contacted; no cloud model is accepted.

```bash
python experiments/knowledge_extraction/scripts/generate_corpus.py
python experiments/knowledge_extraction/scripts/inspect_ollama.py
python experiments/knowledge_extraction/scripts/benchmark.py --models qwen3:8b qwen3:14b-q4_K_M
```

The contract in `schemas.py` rejects unknown fields and the benchmark records parse
and validation failures instead of silently repairing them.
