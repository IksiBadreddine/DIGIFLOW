"""Deterministic-first knowledge extraction from persisted document fragments."""

from .protocol import KnowledgeExtractor
from .service import KnowledgeExtractionService

__all__ = ["KnowledgeExtractor", "KnowledgeExtractionService"]
