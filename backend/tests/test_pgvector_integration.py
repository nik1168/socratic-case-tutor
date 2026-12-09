"""Index and retrieve against a real Postgres with the pgvector extension.

Only the embedding model is faked (deterministic vectors, no OpenAI call).
"""

import hashlib
import os
import uuid
from unittest.mock import patch

import pytest
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

import src.rag_service as rag


class HashEmbeddings(Embeddings):
    """Deterministic bag-of-words vectors: texts sharing words land close together."""

    dims = 64

    def _embed(self, text: str) -> list[float]:
        vec = [0.0] * self.dims
        for word in text.lower().split():
            vec[int(hashlib.md5(word.encode()).hexdigest(), 16) % self.dims] += 1.0
        return vec

    def embed_documents(self, texts):
        return [self._embed(t) for t in texts]

    def embed_query(self, text):
        return self._embed(text)


@pytest.fixture
def fake_embeddings():
    if "DATABASE_URL" not in os.environ:
        pytest.skip("DATABASE_URL not set")
    rag.get_engine.cache_clear()
    with patch("src.rag_service._embeddings", return_value=HashEmbeddings()):
        yield
    rag.get_engine().dispose()
    rag.get_engine.cache_clear()


def test_index_then_retrieve_stays_inside_one_file(tmp_path, fake_embeddings):
    file_a, file_b = str(uuid.uuid4()), str(uuid.uuid4())
    pages = {
        file_a: [Document(page_content="Netflix pricing strategy and subscriber churn", metadata={"page": 0})],
        file_b: [Document(page_content="Toyota lean manufacturing and supply chain", metadata={"page": 0})],
    }
    pdf = tmp_path / "x.pdf"
    pdf.write_bytes(b"%PDF-1.4\n")

    for file_id, docs in pages.items():
        with patch("src.rag_service.PyPDFLoader") as loader:
            loader.return_value.load.return_value = docs
            rag.index_pdf(file_id, pdf)

    results = rag.get_retriever(file_a).invoke("supply chain manufacturing")

    assert len(results) == 1
    assert "Netflix" in results[0].page_content
    assert results[0].metadata["file_id"] == file_a
