from unittest.mock import MagicMock, patch

from langchain_core.documents import Document

from src.rag_service import _sqlalchemy_url, get_retriever, index_pdf


def test_sqlalchemy_url_uses_psycopg_driver():
    assert _sqlalchemy_url("postgresql://u:p@h:5432/db") == "postgresql+psycopg://u:p@h:5432/db"
    assert _sqlalchemy_url("postgres://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert _sqlalchemy_url("postgresql+psycopg://x") == "postgresql+psycopg://x"


def test_index_pdf_adds_chunks_to_the_file_collection(tmp_path):
    fake_pdf = tmp_path / "test.pdf"
    fake_pdf.write_bytes(b"%PDF-1.4\n")
    mock_store = MagicMock()

    with patch("src.rag_service.PyPDFLoader") as mock_loader, \
         patch("src.rag_service._vectorstore", return_value=mock_store) as mock_vs:
        mock_loader.return_value.load.return_value = [
            Document(page_content="Airbnb disrupted the hotel industry.", metadata={"page": 0})
        ]
        index_pdf("file-123", fake_pdf)

    mock_vs.assert_called_once_with("file-123")
    (chunks,), _ = mock_store.add_documents.call_args
    assert len(chunks) == 1
    assert chunks[0].metadata["file_id"] == "file-123"


def test_get_retriever_uses_top_k_4():
    mock_store = MagicMock()
    with patch("src.rag_service._vectorstore", return_value=mock_store) as mock_vs:
        result = get_retriever("file-789")

    mock_vs.assert_called_once_with("file-789")
    assert result is mock_store.as_retriever.return_value
    mock_store.as_retriever.assert_called_once_with(search_kwargs={"k": 4})
