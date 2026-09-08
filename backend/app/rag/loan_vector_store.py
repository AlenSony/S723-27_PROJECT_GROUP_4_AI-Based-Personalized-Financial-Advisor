"""
ChromaDB vector store setup for loan knowledge base.

Uses sentence-transformers/all-MiniLM-L6-v2 embeddings to embed loan products,
RBI guidelines, and policy documentation into ChromaDB.
"""

import os
import logging
from typing import Optional

import chromadb
from chromadb.config import Settings
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

logger = logging.getLogger(__name__)

COLLECTION_NAME = "loan_knowledge_base"
EMBEDDING_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

_chroma_client: Optional[chromadb.ClientAPI] = None
_embedding_function: Optional[SentenceTransformerEmbeddingFunction] = None


def get_chroma_dir() -> str:
    """Get persistent directory path for ChromaDB."""
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    chroma_dir = os.environ.get("CHROMA_PERSIST_DIR", os.path.join(base_dir, "data", "chroma_db"))
    os.makedirs(chroma_dir, exist_ok=True)
    return chroma_dir


def get_chroma_client() -> chromadb.ClientAPI:
    """Get or create singleton ChromaDB persistent client."""
    global _chroma_client
    if _chroma_client is None:
        chroma_dir = get_chroma_dir()
        logger.info("Initializing ChromaDB PersistentClient at: %s", chroma_dir)
        _chroma_client = chromadb.PersistentClient(
            path=chroma_dir,
            settings=Settings(anonymized_telemetry=False)
        )
    return _chroma_client


def get_embedding_function() -> SentenceTransformerEmbeddingFunction:
    """Get or create singleton SentenceTransformerEmbeddingFunction."""
    global _embedding_function
    if _embedding_function is None:
        logger.info("Initializing SentenceTransformerEmbeddingFunction (%s)...", EMBEDDING_MODEL_NAME)
        _embedding_function = SentenceTransformerEmbeddingFunction(model_name=EMBEDDING_MODEL_NAME)
    return _embedding_function


def get_loan_collection():
    """Get or create the 'loan_knowledge_base' collection in ChromaDB."""
    client = get_chroma_client()
    embedding_fn = get_embedding_function()
    
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=embedding_fn,
        metadata={"description": "Vector store for loan products, RBI guidelines, and bank policies"}
    )
