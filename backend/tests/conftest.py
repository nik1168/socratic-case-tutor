import pytest
from unittest.mock import AsyncMock, MagicMock
from fastapi.testclient import TestClient
from src.main import app


@pytest.fixture
def indexed_files():
    """file_ids the fake indexer has seen; stands in for pgvector collections."""
    return set()


@pytest.fixture
def mock_index_pdf(monkeypatch, indexed_files):
    import src.main as main_module

    def _fake_index(file_id, path):
        indexed_files.add(file_id)

    mock = MagicMock(side_effect=_fake_index)
    monkeypatch.setattr(main_module, "index_pdf", mock)
    return mock


@pytest.fixture
def mock_store_pdf(monkeypatch):
    import src.main as main_module
    mock = MagicMock(side_effect=lambda file_id, path: f"/fake/uploads/{file_id}.pdf")
    monkeypatch.setattr(main_module, "store_pdf", mock)
    return mock


@pytest.fixture
def client(monkeypatch, mock_index_pdf, mock_store_pdf, indexed_files):
    import src.main as main_module

    async def _file_exists(pool, file_id):
        return file_id in indexed_files

    monkeypatch.setattr(main_module, "file_exists", _file_exists)
    # Mock all DB functions so unit tests don't need a real Postgres connection.
    # Tests that need to assert specific DB behavior can override with patch().
    monkeypatch.setattr(main_module, "upsert_session", AsyncMock(return_value=None))
    monkeypatch.setattr(main_module, "get_messages", AsyncMock(return_value=[]))
    monkeypatch.setattr(main_module, "save_messages", AsyncMock(return_value=None))
    monkeypatch.setattr(main_module, "get_sessions", AsyncMock(return_value=[]))
    # Pool is not needed since all DB functions are mocked above.
    app.state.pool = None
    return TestClient(app)


@pytest.fixture
def fake_pdf_bytes():
    return b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n"
