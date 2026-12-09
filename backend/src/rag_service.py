"""Vector indexing and retrieval backed by PostgreSQL + pgvector.

Each uploaded PDF gets its own pgvector *collection* (named after its ``file_id``)
inside the shared ``langchain_pg_collection`` / ``langchain_pg_embedding`` tables.
Keeping vectors in the same Postgres as sessions and messages means the API
container holds no local state, so it can run as several instances or be
replaced on every deploy without losing indexes.
"""

import os
from functools import lru_cache
from pathlib import Path

from langchain_community.document_loaders import PyPDFLoader
from langchain_core.vectorstores import VectorStoreRetriever
from langchain_openai import OpenAIEmbeddings
from langchain_postgres import PGVector
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sqlalchemy import Engine, create_engine

EMBEDDING_MODEL = "text-embedding-3-small"
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200
TOP_K = 4


def _sqlalchemy_url(database_url: str) -> str:
    """Turn a plain ``postgresql://`` URL (as asyncpg uses) into a psycopg 3 URL."""
    for prefix in ("postgresql://", "postgres://"):
        if database_url.startswith(prefix):
            return "postgresql+psycopg://" + database_url[len(prefix):]
    return database_url


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """One pooled engine per process, shared by every request."""
    return create_engine(
        _sqlalchemy_url(os.environ["DATABASE_URL"]),
        pool_pre_ping=True,
        pool_size=5,
    )


def _embeddings() -> OpenAIEmbeddings:
    return OpenAIEmbeddings(model=EMBEDDING_MODEL)


def _vectorstore(file_id: str) -> PGVector:
    return PGVector(
        embeddings=_embeddings(),
        connection=get_engine(),
        collection_name=file_id,
        use_jsonb=True,
    )


def index_pdf(file_id: str, file_path: Path) -> None:
    """Chunk, embed and store a PDF. Blocking: call it via ``asyncio.to_thread``."""
    docs = PyPDFLoader(str(file_path)).load()
    splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)
    chunks = splitter.split_documents(docs)
    for chunk in chunks:
        chunk.metadata["file_id"] = file_id
    _vectorstore(file_id).add_documents(chunks)


def get_retriever(file_id: str) -> VectorStoreRetriever:
    return _vectorstore(file_id).as_retriever(search_kwargs={"k": TOP_K})
