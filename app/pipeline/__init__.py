"""Conversation intelligence pipeline stages (UPDATE.md).

Heavy optional stages (e.g. relevance embeddings) are imported from their modules
(``app.pipeline.relevance``) so importing ``clean`` does not load sentence-transformers.
"""

from app.pipeline.cleaner import clean

__all__ = ["clean"]
