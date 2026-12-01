"""Engine-independent document extraction contract and adapters.

Imports are lazy so the isolated Docling worker can load normalization without
initializing the legacy LangChain ingestion stack.
"""

from importlib import import_module

_EXPORTS = {
    "DocumentExtractor": ("protocol", "DocumentExtractor"),
    "DoclingExtractor": ("docling", "DoclingExtractor"),
    "ExtractionError": ("protocol", "ExtractionError"),
    "ExtractionResult": ("schemas", "ExtractionResult"),
    "ExtractionStatus": ("schemas", "ExtractionStatus"),
    "ExtractorFactory": ("factory", "ExtractorFactory"),
    "ExtractorUnavailableError": ("protocol", "ExtractorUnavailableError"),
    "LegacyExtractor": ("legacy", "LegacyExtractor"),
}


def __getattr__(name: str):
    if name not in _EXPORTS:
        raise AttributeError(name)
    module_name, attribute = _EXPORTS[name]
    value = getattr(import_module(f"{__name__}.{module_name}"), attribute)
    globals()[name] = value
    return value


__all__ = [
    "DocumentExtractor",
    "DoclingExtractor",
    "ExtractionError",
    "ExtractionResult",
    "ExtractionStatus",
    "ExtractorFactory",
    "ExtractorUnavailableError",
    "LegacyExtractor",
]
